"""Etapa 3b - Carga no PostgreSQL com SQLAlchemy. Upsert (ON CONFLICT DO UPDATE): rodar 2x nao duplica."""
import logging
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import MetaData, Table, create_engine, text
from sqlalchemy.dialects import postgresql, sqlite

from src import config

log = logging.getLogger("load")
SQL_DIR = Path(__file__).resolve().parent.parent / "sql"

PKS = {
    "dim_partidos": ["id_partido"],
    "dim_deputados": ["id_deputado"],
    "fact_proposicoes": ["id_proposicao"],
    "fact_votacoes": ["id_votacao"],
    "fact_votos_nominais": ["id_votacao", "id_deputado"],
    "fact_orientacoes": ["id_votacao", "sigla_partido_bloco", "tipo_lideranca"],
    "fact_despesas": ["id_deputado", "cod_documento", "parcela", "num_ressarcimento"],
}
LOAD_ORDER = list(PKS)


def get_engine(url: str | None = None):
    url = url or config.DATABASE_URL
    if not url:
        raise RuntimeError("DATABASE_URL nao definida (veja .env.example)")
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return create_engine(url, pool_pre_ping=True, future=True)


def apply_schema(engine):
    """Executa DDL + views (idempotentes)."""
    with engine.begin() as c:
        cur = c.connection.cursor()  # cursor cru, sem parametros: preserva '%' dos LIKE nas views
        for f in ("ddl_schema.sql", "analytical_views.sql"):
            cur.execute((SQL_DIR / f).read_text(encoding="utf-8"))
    log.info("schema e views aplicados")


def _records(df: pd.DataFrame):
    """DataFrame -> lista de dicts com NaN/NA/NaT -> None e Timestamps -> datetime nativo."""
    out = []
    for rec in df.to_dict("records"):
        r = {}
        for k, v in rec.items():
            if v is None or v is pd.NaT or (isinstance(v, float) and np.isnan(v)):
                r[k] = None
            elif v is pd.NA:
                r[k] = None
            elif isinstance(v, pd.Timestamp):
                r[k] = v.to_pydatetime()
            elif isinstance(v, np.generic):
                r[k] = v.item()
            else:
                r[k] = v
        out.append(r)
    return out


def upsert(engine, table: str, df: pd.DataFrame, pk=None, chunk=2000) -> int:
    """INSERT ... ON CONFLICT (pk) DO UPDATE SET <colunas presentes no df>. Colunas ausentes (ex.: campos de IA) nao sao tocadas."""
    if df is None or df.empty:
        return 0
    pk = pk or PKS[table]
    meta = MetaData()
    tbl = Table(table, meta, autoload_with=engine)
    mod = postgresql if engine.dialect.name == "postgresql" else sqlite
    recs = _records(df)
    upd_cols = [c for c in df.columns if c not in pk]
    with engine.begin() as c:
        for i in range(0, len(recs), chunk):
            stmt = mod.insert(tbl).values(recs[i:i + chunk])
            if upd_cols:
                stmt = stmt.on_conflict_do_update(index_elements=pk, set_={k: stmt.excluded[k] for k in upd_cols})
            else:
                stmt = stmt.on_conflict_do_nothing(index_elements=pk)
            c.execute(stmt)
    return len(recs)


def load_all(engine, data: dict) -> dict:
    """Carrega na ordem das FKs, saneando referencias que nao existem nas dimensoes."""
    part = data["dim_partidos"]
    deps = data["dim_deputados"].copy()
    deps["id_partido"] = deps["id_partido"].where(deps["id_partido"].isin(part["id_partido"]), None)
    props = data["fact_proposicoes"].copy()
    if not props.empty:
        ok = props["id_deputado_autor"].isin(deps["id_deputado"])
        props["id_deputado_autor"] = props["id_deputado_autor"].where(ok, pd.NA).astype("object")
    votos = data["fact_votos_nominais"]
    if not votos.empty:
        votos = votos[votos["id_votacao"].isin(data["fact_votacoes"]["id_votacao"])]
    desp = data["fact_despesas"]
    if not desp.empty:
        desp = desp[desp["id_deputado"].isin(deps["id_deputado"])]
    parts = {"dim_partidos": part, "dim_deputados": deps, "fact_proposicoes": props,
             "fact_votacoes": data["fact_votacoes"], "fact_votos_nominais": votos, "fact_despesas": desp,
             "fact_orientacoes": data["fact_orientacoes"][data["fact_orientacoes"]["id_votacao"].isin(data["fact_votacoes"]["id_votacao"])] if len(data["fact_orientacoes"]) else data["fact_orientacoes"]}
    counts = {t: upsert(engine, t, parts[t]) for t in LOAD_ORDER}
    log.info("carga (linhas enviadas ao upsert): %s", counts)
    return counts


def table_counts(engine) -> dict:
    with engine.connect() as c:
        return {t: c.execute(text(f"SELECT count(*) FROM {t}")).scalar() for t in LOAD_ORDER + ["dim_temas_oficiais"]}


def log_run(engine, iniciado_em, status: str, dias: int, detalhe: str = ""):
    """Registra a execucao do pipeline (status OK/ERRO). O n8n consulta esta tabela antes de alertar."""
    with engine.begin() as c:
        c.execute(text("INSERT INTO pipeline_runs (iniciado_em, finalizado_em, status, dias, detalhe) "
                       "VALUES (:i, now(), :s, :d, :t)"),
                  {"i": iniciado_em, "s": status, "d": dias, "t": (detalhe or "")[:500]})
