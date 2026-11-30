-- Radar Legislativo - Bussola Publica | modelo estrela (PostgreSQL 15+/Supabase, pgvector)
-- Idempotente: pode ser executado varias vezes.
CREATE EXTENSION IF NOT EXISTS vector;

-- ===================== DIMENSOES =====================
CREATE TABLE IF NOT EXISTS dim_partidos (
    id_partido  integer PRIMARY KEY,
    sigla       text NOT NULL UNIQUE,
    nome        text,
    uri         text
);

CREATE TABLE IF NOT EXISTS dim_deputados (
    id_deputado    integer PRIMARY KEY,
    nome           text NOT NULL,
    sigla_partido  text,
    id_partido     integer REFERENCES dim_partidos(id_partido),
    sigla_uf       char(2),
    id_legislatura integer,
    url_foto       text,
    email          text
);
CREATE INDEX IF NOT EXISTS ix_dep_partido ON dim_deputados(id_partido);

CREATE TABLE IF NOT EXISTS dim_temas_oficiais (
    id_tema    smallint PRIMARY KEY,
    nome       text NOT NULL UNIQUE,
    descricao  text NOT NULL,
    critico    boolean NOT NULL DEFAULT false,
    embedding  vector(1536)          -- pre-calculado (text-embedding-3-small) pelo ai_enrichment
);

-- ===================== FATOS =====================
CREATE TABLE IF NOT EXISTS fact_proposicoes (
    id_proposicao         bigint PRIMARY KEY,
    sigla_tipo            text NOT NULL,
    numero                integer,
    ano                   integer,
    ementa                text,
    keywords              text,
    data_apresentacao     timestamptz NOT NULL,
    regime                text,
    apreciacao            text,
    sigla_orgao_status    text,
    descricao_tramitacao  text,
    despacho              text,
    data_status           timestamptz,
    url_inteiro_teor      text,
    uri                   text,
    em_urgencia           boolean NOT NULL DEFAULT false,
    pauta_comissao        boolean NOT NULL DEFAULT false,
    id_deputado_autor     integer REFERENCES dim_deputados(id_deputado),
    sigla_partido_autor   text,
    -- enriquecimento por IA (Etapa 4)
    id_tema               smallint REFERENCES dim_temas_oficiais(id_tema),
    tema_ia               text,
    score_similaridade    real,
    resumo_executivo_ia   text,
    impacto_setorial      text,
    nivel_criticidade     text CHECK (nivel_criticidade IN ('ALTO','MEDIO','BAIXO')),
    embedding             vector(1536),
    enriquecido_em        timestamptz,
    alertado_em           timestamptz,           -- preenchido pelo n8n apos enviar o card (evita alerta duplicado)
    carregado_em          timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_tipo CHECK (sigla_tipo IN ('PL','PLP','PEC','MPV'))
);
-- Quando uma proposicao ja gravada ganhou urgencia ou entrou em pauta (reabre a janela do alerta)
ALTER TABLE fact_proposicoes ADD COLUMN IF NOT EXISTS sinal_detectado_em timestamptz;
CREATE OR REPLACE FUNCTION fn_sinal_detectado() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.sinal_detectado_em IS NULL AND ((NEW.em_urgencia AND NOT OLD.em_urgencia)
                                        OR (NEW.pauta_comissao AND NOT OLD.pauta_comissao)) THEN
        NEW.sinal_detectado_em := now();
    END IF;
    RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS tg_sinal_detectado ON fact_proposicoes;
CREATE TRIGGER tg_sinal_detectado BEFORE UPDATE ON fact_proposicoes
    FOR EACH ROW EXECUTE FUNCTION fn_sinal_detectado();
CREATE INDEX IF NOT EXISTS ix_prop_data      ON fact_proposicoes(data_apresentacao DESC);
CREATE INDEX IF NOT EXISTS ix_prop_tema      ON fact_proposicoes(id_tema);
CREATE INDEX IF NOT EXISTS ix_prop_crit      ON fact_proposicoes(nivel_criticidade);
CREATE INDEX IF NOT EXISTS ix_prop_partido   ON fact_proposicoes(sigla_partido_autor);
CREATE INDEX IF NOT EXISTS ix_prop_embedding ON fact_proposicoes USING hnsw (embedding vector_cosine_ops);

CREATE TABLE IF NOT EXISTS fact_votacoes (
    id_votacao            text PRIMARY KEY,
    data                  date,
    data_hora_registro    timestamptz,
    sigla_orgao           text,
    id_proposicao_objeto  bigint,   -- sem FK de proposito: a votacao pode tratar de proposicao fora da janela carregada
    descricao             text,
    aprovacao             smallint
);
CREATE INDEX IF NOT EXISTS ix_vot_data ON fact_votacoes(data DESC);
CREATE INDEX IF NOT EXISTS ix_vot_prop ON fact_votacoes(id_proposicao_objeto);

CREATE TABLE IF NOT EXISTS fact_votos_nominais (
    id_votacao          text    NOT NULL REFERENCES fact_votacoes(id_votacao) ON DELETE CASCADE,
    id_deputado         integer NOT NULL REFERENCES dim_deputados(id_deputado),
    tipo_voto           text,
    data_registro_voto  timestamptz,
    sigla_partido       text,   -- partido no momento do voto
    PRIMARY KEY (id_votacao, id_deputado)
);
CREATE INDEX IF NOT EXISTS ix_votos_dep     ON fact_votos_nominais(id_deputado);
CREATE INDEX IF NOT EXISTS ix_votos_partido ON fact_votos_nominais(sigla_partido);

CREATE TABLE IF NOT EXISTS fact_despesas (
    id_deputado          integer NOT NULL REFERENCES dim_deputados(id_deputado),
    cod_documento        text    NOT NULL,
    parcela              integer NOT NULL DEFAULT 0,
    num_ressarcimento    text    NOT NULL DEFAULT '',
    cod_lote             bigint,
    ano                  integer,
    mes                  integer,
    tipo_despesa         text,
    tipo_documento       text,
    data_documento       timestamptz,
    nome_fornecedor      text,
    cnpj_cpf_fornecedor  text,
    valor_documento      numeric(14,2),
    valor_glosa          numeric(14,2),
    valor_liquido        numeric(14,2) NOT NULL CHECK (valor_liquido > 0),
    liquido_corrigido    boolean NOT NULL DEFAULT false,
    url_documento        text,
    PRIMARY KEY (id_deputado, cod_documento, parcela, num_ressarcimento)
);
CREATE INDEX IF NOT EXISTS ix_desp_forn    ON fact_despesas(cnpj_cpf_fornecedor);
CREATE INDEX IF NOT EXISTS ix_desp_ano_mes ON fact_despesas(ano, mes);

-- Controle de execucao do pipeline: o n8n so alerta se houve ingestao recente com sucesso
CREATE TABLE IF NOT EXISTS pipeline_runs (
    id_run        bigserial PRIMARY KEY,
    iniciado_em   timestamptz NOT NULL,
    finalizado_em timestamptz,
    status        text NOT NULL CHECK (status IN ('OK','ERRO')),
    dias          integer,
    detalhe       text
);
CREATE INDEX IF NOT EXISTS ix_runs_fim ON pipeline_runs(finalizado_em DESC);

-- Orientacao de voto de cada partido/bloco/lideranca por votacao (base de fidelidade partidaria e governismo)
CREATE TABLE IF NOT EXISTS fact_orientacoes (
    id_votacao           text NOT NULL REFERENCES fact_votacoes(id_votacao) ON DELETE CASCADE,
    sigla_partido_bloco  text NOT NULL,
    tipo_lideranca       text NOT NULL,   -- P = partido; B = bloco, federacao, Governo, Maioria, Oposicao, Minoria
    orientacao           text,            -- Sim, Nao, Liberado, Obstrucao... (nulo = sem orientacao)
    PRIMARY KEY (id_votacao, sigla_partido_bloco, tipo_lideranca)
);
CREATE INDEX IF NOT EXISTS ix_orient_sigla ON fact_orientacoes(sigla_partido_bloco, tipo_lideranca);
