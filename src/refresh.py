"""Reconsulta o status das proposicoes ja gravadas. O regime de urgencia costuma ser aprovado depois da
apresentacao, e a carga incremental so ve os ultimos dias: sem isto, o alerta nunca dispara."""
import logging
from concurrent.futures import ThreadPoolExecutor

import requests
from sqlalchemy import bindparam, text

from src import ai_enrichment, config, extract, transform

log = logging.getLogger("refresh")

CAMPOS = ["regime", "apreciacao", "sigla_orgao_status", "descricao_tramitacao", "despacho", "em_urgencia", "pauta_comissao"]
MAX_FALHAS = 0.2  # acima disto a execucao vira ERRO (o n8n nao alerta sobre status desatualizado)


def fetch_status(session, id_proposicao):
    """statusProposicao atual, sempre da API (sem cache). None se a chamada falhar."""
    try:
        r = session.get(f"{config.API_BASE}/proposicoes/{id_proposicao}", timeout=config.TIMEOUT)
        r.raise_for_status()
        return r.json()["dados"]["statusProposicao"] or None
    except (requests.RequestException, ValueError, KeyError) as e:
        log.warning("status da proposicao %s indisponivel: %s", id_proposicao, e)
        return None


def status_row(st: dict) -> dict:
    """statusProposicao da API -> colunas de fact_proposicoes (mesma limpeza da carga)."""
    row = {"regime": transform.clean_text(st.get("regime")), "apreciacao": transform.clean_text(st.get("apreciacao")),
           "sigla_orgao_status": st.get("siglaOrgao"), "descricao_tramitacao": transform.clean_text(st.get("descricaoTramitacao")),
           "despacho": transform.clean_text(st.get("despacho"))}
    row["em_urgencia"], row["pauta_comissao"] = transform.sinais_tramitacao(
        row["regime"], row["descricao_tramitacao"], row["sigla_orgao_status"])
    data = transform.to_utc(transform.pd.Series([st.get("dataHora")])).iloc[0]
    row["data_status"] = None if transform.pd.isna(data) else data.to_pydatetime()
    return row


def refresh_status(engine, dias: int = 180, session=None) -> int:
    """Atualiza o status das proposicoes apresentadas nos ultimos `dias`. Retorna quantas mudaram."""
    session = session or extract.make_session()
    corte = bindparam("corte", transform.pd.Timestamp.now(tz="UTC").to_pydatetime() - transform.pd.Timedelta(days=dias))
    with engine.connect() as c:
        atuais = c.execute(text(f"SELECT id_proposicao, {', '.join(CAMPOS)} FROM fact_proposicoes "
                                "WHERE data_apresentacao >= :corte").bindparams(corte)).mappings().all()
    if not atuais:
        return 0
    with ThreadPoolExecutor(extract.WORKERS) as pool:
        status = list(pool.map(lambda a: fetch_status(session, a["id_proposicao"]), atuais))
    falhas = sum(s is None for s in status)
    if falhas > MAX_FALHAS * len(atuais):
        raise RuntimeError(f"reconsulta de status falhou em {falhas} de {len(atuais)} proposicoes")
    mudancas = []
    for antes, st in zip(atuais, status):
        if st is None:
            continue
        novo = status_row(st)
        if any(antes[k] != novo[k] for k in CAMPOS):
            mudancas.append({**novo, "id": antes["id_proposicao"]})
    if mudancas:
        sets = ", ".join(f"{k}=:{k}" for k in CAMPOS + ["data_status"])
        with engine.begin() as c:
            c.execute(text(f"UPDATE fact_proposicoes SET {sets} WHERE id_proposicao=:id"), mudancas)
    log.info("status: %d consultadas, %d alteradas, %d falhas", len(atuais), len(mudancas), falhas)
    return len(mudancas)


def reapply_floor(engine) -> int:
    """Reaplica o piso de criticidade (ADR-013) a quem ganhou urgencia ou pauta depois de classificado. Nunca rebaixa."""
    with engine.connect() as c:
        rows = c.execute(text("SELECT p.id_proposicao, p.nivel_criticidade, p.em_urgencia, p.pauta_comissao, t.critico "
                              "FROM fact_proposicoes p JOIN dim_temas_oficiais t ON t.id_tema = p.id_tema "
                              "WHERE p.nivel_criticidade IS NOT NULL AND (p.em_urgencia OR p.pauta_comissao)")).mappings().all()
    sobe = []
    for r in rows:
        nivel = ai_enrichment.apply_criticality_floor(r["nivel_criticidade"], bool(r["em_urgencia"]),
                                                      bool(r["pauta_comissao"]), bool(r["critico"]))
        if nivel != r["nivel_criticidade"]:
            sobe.append({"n": nivel, "id": r["id_proposicao"]})
    if sobe:
        with engine.begin() as c:
            c.execute(text("UPDATE fact_proposicoes SET nivel_criticidade=:n WHERE id_proposicao=:id"), sobe)
    return len(sobe)
