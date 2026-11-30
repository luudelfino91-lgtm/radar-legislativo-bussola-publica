-- Views analiticas (consumidas pelo n8n e pelo BI)

-- Radar executivo: proposicoes classificadas, ordenadas por criticidade
CREATE OR REPLACE VIEW vw_radar_executivo AS
SELECT p.id_proposicao,
       p.sigla_tipo || ' ' || p.numero || '/' || p.ano AS proposicao,
       p.data_apresentacao,
       p.tema_ia, p.score_similaridade, p.nivel_criticidade,
       t.critico AS tema_critico,
       p.em_urgencia, p.pauta_comissao, p.regime, p.sigla_orgao_status,
       p.sigla_partido_autor, d.nome AS autor,
       p.ementa, p.resumo_executivo_ia, p.impacto_setorial,
       p.url_inteiro_teor, p.alertado_em, p.sinal_detectado_em
FROM fact_proposicoes p
LEFT JOIN dim_temas_oficiais t ON t.id_tema = p.id_tema
LEFT JOIN dim_deputados d ON d.id_deputado = p.id_deputado_autor
ORDER BY CASE p.nivel_criticidade WHEN 'ALTO' THEN 1 WHEN 'MEDIO' THEN 2 WHEN 'BAIXO' THEN 3 ELSE 4 END,
         p.data_apresentacao DESC;

-- Ranking de partidos: distribuicao de votos nominais + proposicoes apresentadas
CREATE OR REPLACE VIEW vw_ranking_partidos_votacoes AS
WITH v AS (
    SELECT sigla_partido,
           count(*)                                               AS total_votos,
           count(DISTINCT id_votacao)                             AS votacoes_participadas,
           count(*) FILTER (WHERE tipo_voto = 'Sim')              AS votos_sim,
           count(*) FILTER (WHERE tipo_voto LIKE 'N%o')           AS votos_nao,
           count(*) FILTER (WHERE tipo_voto <> 'Sim' AND tipo_voto NOT LIKE 'N%o') AS votos_outros
    FROM fact_votos_nominais GROUP BY sigla_partido
), pr AS (
    SELECT sigla_partido_autor AS sigla_partido, count(*) AS proposicoes_apresentadas
    FROM fact_proposicoes WHERE sigla_partido_autor IS NOT NULL GROUP BY 1
)
SELECT COALESCE(v.sigla_partido, pr.sigla_partido) AS sigla_partido,
       COALESCE(v.total_votos,0) AS total_votos, COALESCE(v.votacoes_participadas,0) AS votacoes_participadas,
       COALESCE(v.votos_sim,0) AS votos_sim, COALESCE(v.votos_nao,0) AS votos_nao, COALESCE(v.votos_outros,0) AS votos_outros,
       ROUND(100.0 * v.votos_sim / NULLIF(v.total_votos,0), 1) AS pct_sim,
       COALESCE(pr.proposicoes_apresentadas,0) AS proposicoes_apresentadas,
       RANK() OVER (ORDER BY COALESCE(pr.proposicoes_apresentadas,0) DESC, COALESCE(v.total_votos,0) DESC) AS ranking_atividade
FROM v FULL OUTER JOIN pr ON pr.sigla_partido = v.sigla_partido;

-- Auditoria CEAP: gasto por deputado, concentracao em fornecedor e outliers
CREATE OR REPLACE VIEW vw_auditoria_ceap_deputados AS
WITH base AS (
    SELECT d.id_deputado, d.nome, d.sigla_partido, d.sigla_uf,
           sum(f.valor_liquido) AS total_liquido, count(*) AS qtd_documentos,
           count(DISTINCT f.cnpj_cpf_fornecedor) AS qtd_fornecedores
    FROM fact_despesas f JOIN dim_deputados d USING (id_deputado)
    GROUP BY 1,2,3,4
), top_forn AS (
    SELECT id_deputado, cnpj_cpf_fornecedor, max(nome_fornecedor) AS nome_fornecedor, sum(valor_liquido) AS valor_fornecedor,
           ROW_NUMBER() OVER (PARTITION BY id_deputado ORDER BY sum(valor_liquido) DESC) AS rn
    FROM fact_despesas GROUP BY id_deputado, cnpj_cpf_fornecedor
)
SELECT b.*, tf.nome_fornecedor AS maior_fornecedor, tf.valor_fornecedor AS valor_maior_fornecedor,
       ROUND(100.0 * tf.valor_fornecedor / NULLIF(b.total_liquido,0), 1) AS pct_concentracao_fornecedor,
       ROUND(b.total_liquido / NULLIF(avg(b.total_liquido) OVER (),0), 2) AS razao_vs_media,
       (b.total_liquido > 2 * avg(b.total_liquido) OVER () OR (tf.valor_fornecedor > 0.7 * b.total_liquido AND b.total_liquido >= 10000)) AS flag_atencao
FROM base b LEFT JOIN top_forn tf ON tf.id_deputado = b.id_deputado AND tf.rn = 1
ORDER BY b.total_liquido DESC;

-- Deputado mais ativo: votos nominais registrados e proposicoes de autoria (indicador pedido no desafio)
CREATE OR REPLACE VIEW vw_deputados_atividade AS
WITH v AS (
    SELECT id_deputado, count(*) AS votos_nominais, count(DISTINCT id_votacao) AS votacoes_participadas
    FROM fact_votos_nominais GROUP BY id_deputado
), p AS (
    SELECT id_deputado_autor AS id_deputado, count(*) AS proposicoes_autoria
    FROM fact_proposicoes WHERE id_deputado_autor IS NOT NULL GROUP BY 1
)
SELECT d.id_deputado, d.nome, d.sigla_partido, d.sigla_uf,
       COALESCE(v.votos_nominais, 0) AS votos_nominais,
       COALESCE(v.votacoes_participadas, 0) AS votacoes_participadas,
       COALESCE(p.proposicoes_autoria, 0) AS proposicoes_autoria,
       RANK() OVER (ORDER BY COALESCE(p.proposicoes_autoria, 0) DESC, COALESCE(v.votos_nominais, 0) DESC) AS ranking_atividade
FROM dim_deputados d
LEFT JOIN v ON v.id_deputado = d.id_deputado
LEFT JOIN p ON p.id_deputado = d.id_deputado
WHERE v.id_deputado IS NOT NULL OR p.id_deputado IS NOT NULL;

-- Volume semanal por tema (indicador: quantas proposicoes por tema entram por semana)
CREATE OR REPLACE VIEW vw_volume_semanal_tema AS
SELECT date_trunc('week', data_apresentacao)::date AS semana,
       COALESCE(tema_ia, 'Sem classificação') AS tema,
       count(*) AS proposicoes,
       count(*) FILTER (WHERE nivel_criticidade = 'ALTO') AS criticas_alto,
       count(*) FILTER (WHERE em_urgencia) AS em_urgencia
FROM fact_proposicoes
GROUP BY 1, 2;

-- ===== Fidelidade, governismo e coesao (base: votos nominais + orientacao das bancadas) =====
-- Cada voto com a orientacao do proprio partido (tipo P) ou, na falta dela, da federacao a que o partido pertence
-- (rotulos "Fdr PT-PCdoB-PV", "Fdr PSOL-REDE", "Fdr PSDB-CIDADANIA"), e com a orientacao do Governo.
-- Blocos "Bl ..." sao decodificados pelos partidos visiveis no rotulo; rotulos ambiguos (com PT/PL juntos) ficam de fora.
CREATE OR REPLACE VIEW vw_votos_orientados AS
WITH tokens(token, sigla) AS (VALUES ('Uni','UNIÃO'),('Pp','PP'),('Psd','PSD'),('Mdb','MDB'),('Rep','REPUBLICANOS'),
    ('Pode','PODE'),('Psc','PSC'),('Avan','AVANTE'),('Solid','SOLIDARIEDADE'),('Prd','PRD'),('Psdb','PSDB'),('Cid','CIDADANIA'),('Pl','PL')),
-- Partidos escondidos pelo truncamento. Fonte: API da Camara, /blocos/589/partidos (consulta em 30/11/2026), o bloco
-- "UNIAO, PP, PSD, REPUBLICANOS, MDB, Federacao PSDB CIDADANIA, PODE". So entra rotulo com composicao publicada.
truncados(rotulo, sigla) AS (VALUES ('Bl UniPpPsd...','REPUBLICANOS'),('Bl UniPpPsd...','MDB'),('Bl UniPpPsd...','PODE'),
    ('Bl UniPpPsd...','PSDB'),('Bl UniPpPsd...','CIDADANIA')),
blocos AS (  -- bloco "Bl ..." -> partidos visiveis no rotulo + os de composicao publicada; nada se infere pelo comportamento
    SELECT DISTINCT o.id_votacao, o.sigla_partido_bloco AS bloco, t.sigla, o.orientacao
    FROM fact_orientacoes o
    CROSS JOIN LATERAL regexp_matches(substr(o.sigla_partido_bloco, 4), '[A-Z][a-z]*', 'g') AS m(tok)
    JOIN tokens t ON t.token = m.tok[1]
    WHERE o.tipo_lideranca = 'B' AND o.sigla_partido_bloco LIKE 'Bl %' AND o.sigla_partido_bloco !~ 'P[tT]'
    UNION
    SELECT o.id_votacao, o.sigla_partido_bloco, h.sigla, o.orientacao
    FROM fact_orientacoes o JOIN truncados h ON h.rotulo = o.sigla_partido_bloco
    WHERE o.tipo_lideranca = 'B'
)
SELECT v.id_votacao, v.id_deputado, v.sigla_partido, v.tipo_voto,
       COALESCE(NULLIF(op.orientacao, ''), NULLIF(ofd.orientacao, ''), NULLIF(ob.orientacao, '')) AS orientacao_partido,
       NULLIF(og.orientacao, '') AS orientacao_governo
FROM fact_votos_nominais v
LEFT JOIN fact_orientacoes op  ON op.id_votacao = v.id_votacao AND op.tipo_lideranca = 'P'
                               AND upper(op.sigla_partido_bloco) = upper(v.sigla_partido)
LEFT JOIN fact_orientacoes ofd ON ofd.id_votacao = v.id_votacao AND ofd.tipo_lideranca = 'B'
                               AND ofd.sigla_partido_bloco ILIKE 'Fdr %'
                               AND position('-' || upper(v.sigla_partido) || '-' IN '-' || upper(substr(ofd.sigla_partido_bloco, 5)) || '-') > 0
LEFT JOIN blocos ob ON ob.id_votacao = v.id_votacao AND upper(ob.sigla) = upper(v.sigla_partido)
LEFT JOIN fact_orientacoes og  ON og.id_votacao = v.id_votacao AND upper(og.sigla_partido_bloco) = 'GOVERNO';

-- Por deputado: fidelidade ao partido e alinhamento ao Governo (so votos Sim/Nao com orientacao Sim/Nao)
CREATE OR REPLACE VIEW vw_fidelidade_deputado AS
SELECT d.id_deputado, d.nome, d.sigla_partido, d.sigla_uf,
       count(*) FILTER (WHERE o.tipo_voto IS NOT NULL)                                   AS votos_registrados,
       count(*) FILTER (WHERE o.tipo_voto IN ('Sim','Não') AND o.orientacao_partido IN ('Sim','Não')) AS votos_com_orientacao_partido,
       count(*) FILTER (WHERE o.tipo_voto IN ('Sim','Não') AND o.orientacao_partido IN ('Sim','Não')
                         AND o.tipo_voto = o.orientacao_partido)                          AS votos_fieis_partido,
       ROUND(100.0 * count(*) FILTER (WHERE o.tipo_voto IN ('Sim','Não') AND o.orientacao_partido IN ('Sim','Não')
                                       AND o.tipo_voto = o.orientacao_partido)
             / NULLIF(count(*) FILTER (WHERE o.tipo_voto IN ('Sim','Não') AND o.orientacao_partido IN ('Sim','Não')), 0), 1) AS pct_fidelidade_partido,
       count(*) FILTER (WHERE o.tipo_voto IN ('Sim','Não') AND o.orientacao_governo IN ('Sim','Não')) AS votos_com_orientacao_governo,
       ROUND(100.0 * count(*) FILTER (WHERE o.tipo_voto IN ('Sim','Não') AND o.orientacao_governo IN ('Sim','Não')
                                       AND o.tipo_voto = o.orientacao_governo)
             / NULLIF(count(*) FILTER (WHERE o.tipo_voto IN ('Sim','Não') AND o.orientacao_governo IN ('Sim','Não')), 0), 1) AS pct_governismo
FROM vw_votos_orientados o
JOIN dim_deputados d ON d.id_deputado = o.id_deputado
GROUP BY d.id_deputado, d.nome, d.sigla_partido, d.sigla_uf;

-- Por partido: coesao (indice de Rice medio: 1 = bancada vota unida, 0 = dividida) e governismo
CREATE OR REPLACE VIEW vw_coesao_partido AS
WITH vp AS (
    SELECT id_votacao, sigla_partido,
           count(*) FILTER (WHERE tipo_voto = 'Sim') AS sim,
           count(*) FILTER (WHERE tipo_voto = 'Não') AS nao
    FROM fact_votos_nominais GROUP BY id_votacao, sigla_partido
), rice AS (
    SELECT sigla_partido, count(*) AS votacoes, ROUND(AVG(abs(sim - nao)::numeric / (sim + nao)), 3) AS indice_rice
    FROM vp WHERE sim + nao >= 5 GROUP BY sigla_partido
), gov AS (
    SELECT sigla_partido,
           ROUND(100.0 * count(*) FILTER (WHERE tipo_voto = orientacao_governo)
                 / NULLIF(count(*), 0), 1) AS pct_governismo,
           count(*) AS votos_base_governismo
    FROM vw_votos_orientados
    WHERE tipo_voto IN ('Sim','Não') AND orientacao_governo IN ('Sim','Não') GROUP BY sigla_partido
)
SELECT r.sigla_partido, r.votacoes, r.indice_rice, g.pct_governismo, g.votos_base_governismo
FROM rice r LEFT JOIN gov g USING (sigla_partido);


-- Mapa por partido: centro do partido no plano do PCA (tabela dim_mapa_deputados, gerada por scripts/build_mapa_votos.py)
-- Criada pelo script do mapa, junto com a tabela de deputados, para existir apos o PCA.

-- Votos agregados por votacao, partido e tipo de voto: base leve para o Power BI (o detalhe por deputado continua em fact_votos_nominais)
CREATE OR REPLACE VIEW vw_votos_partido AS
SELECT id_votacao, COALESCE(sigla_partido, 'Sem partido') AS sigla_partido, COALESCE(tipo_voto, 'Sem registro') AS tipo_voto, count(*)::int AS votos
FROM fact_votos_nominais GROUP BY 1, 2, 3;
