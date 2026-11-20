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
       p.url_inteiro_teor, p.alertado_em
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
       (b.total_liquido > 2 * avg(b.total_liquido) OVER () OR tf.valor_fornecedor > 0.5 * b.total_liquido) AS flag_atencao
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
