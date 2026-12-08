"""Etapa 3a - Transformacao: raw (dicts) -> DataFrames limpos no modelo estrela. Nao extrai nem carrega."""
import hashlib
import logging
import re
import unicodedata
from datetime import date
from pathlib import Path

import pandas as pd

from src import config

log = logging.getLogger("transform")

INICIO_LEGISLATURA = date(2023, 2, 1)  # 57a legislatura: nada na base pode ser anterior


def clean_text(v):
    """Remove quebras/espacos sujos e caracteres de controle; vazio vira None."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    t = unicodedata.normalize("NFC", str(v))
    t = re.sub(r"[\x00-\x1f\x7f]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t or None


def to_utc(series: pd.Series) -> pd.Series:
    """Datas da API vem sem fuso (horario de Brasilia): interpreta como America/Sao_Paulo e converte p/ UTC."""
    s = pd.to_datetime(series, errors="coerce")
    return s.dt.tz_localize(config.TZ_LOCAL, ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC")


def _id_from_uri(u):
    return int(u.rstrip("/").rsplit("/", 1)[1]) if isinstance(u, str) and u else None


def _norm(rows):
    return pd.json_normalize(list(rows), sep="_") if len(rows) else pd.DataFrame()


def exigir(df, colunas, tabela):
    """Campos obrigatorios: descarta (e registra no log) a linha com qualquer um deles nulo ou vazio."""
    ruim = df[colunas].isna().any(axis=1) | df[colunas].astype(str).apply(lambda c: c.str.strip()).eq("").any(axis=1)
    if ruim.any():
        log.warning("%s: %d linha(s) sem campo obrigatorio %s -> descartadas", tabela, ruim.sum(), colunas)
    return df[~ruim].copy()


def datas_no_intervalo(series, tabela):
    """Data anterior a legislatura ou no futuro vira nula (o registro fica) e vai para o log."""
    dt = pd.to_datetime(series, errors="coerce", utc=True)
    fora = (dt < pd.Timestamp(INICIO_LEGISLATURA, tz="UTC")) | (dt > pd.Timestamp.now(tz="UTC") + pd.Timedelta(days=2))
    if fora.any():
        log.warning("%s: %d data(s) fora do intervalo aceito -> gravadas como nulas", tabela, fora.sum())
    return series.mask(fora)


def dim_partidos(rows):
    df = _norm(rows)
    if df.empty:
        return pd.DataFrame(columns=["id_partido", "sigla", "nome", "uri"])
    df = df.rename(columns={"id": "id_partido"})[["id_partido", "sigla", "nome", "uri"]]
    df["nome"] = df["nome"].map(clean_text)
    return exigir(df, ["id_partido", "sigla"], "dim_partidos").drop_duplicates("id_partido")


def dim_deputados(rows, votos_rows=()):
    """Deputados da legislatura + deputados que apareceram em votos (suplentes), sem duplicar."""
    unicos = {d["id"]: d for d in rows}
    for v in votos_rows:  # suplentes que votaram: primeiro registro de cada id (evita normalizar centenas de milhares de linhas)
        dep = v.get("deputado_")
        if dep and dep.get("id") not in unicos:
            unicos[dep["id"]] = dep
    df = _norm(list(unicos.values()))
    cols = ["id_deputado", "nome", "sigla_partido", "id_partido", "sigla_uf", "id_legislatura", "url_foto", "email"]
    if df.empty:
        return pd.DataFrame(columns=cols)
    df["id_partido"] = df["uriPartido"].map(_id_from_uri)
    df = df.rename(columns={"id": "id_deputado", "siglaPartido": "sigla_partido", "siglaUf": "sigla_uf",
                            "idLegislatura": "id_legislatura", "urlFoto": "url_foto"})
    df["nome"] = df["nome"].map(clean_text)
    df = exigir(df.reindex(columns=cols), ["id_deputado", "nome"], "dim_deputados")
    return df.drop_duplicates("id_deputado", keep="first").reset_index(drop=True)


def sinais_tramitacao(regime, descricao_tramitacao, orgao):
    """(em_urgencia, pauta_comissao) a partir do status atual. Usada na carga e na reconsulta diaria.
    Pauta em comissao: tramitacao atual menciona 'pauta' num orgao que nao seja MESA/PLEN/CN (despacho NAO entra: MPV traz "Sobrestar Pauta")."""
    urgencia = "urg" in (regime or "").lower()
    pauta = "pauta" in (descricao_tramitacao or "").lower() and (orgao or "") not in ("PLEN", "MESA", "CN")
    return urgencia, pauta


def fact_proposicoes(detalhes, autores, deps_df, window):
    """Uma linha por proposicao (chave natural = id). Datas fora da janela sao descartadas e logadas."""
    df = _norm(detalhes)
    if df.empty:
        return df
    df = exigir(df, ["id", "siglaTipo"], "fact_proposicoes").drop_duplicates("id", keep="last")
    df["data_apresentacao"] = to_utc(df["dataApresentacao"])
    ini = pd.Timestamp(window[0], tz="UTC") - pd.Timedelta(days=1)
    fim = pd.Timestamp(window[1], tz="UTC") + pd.Timedelta(days=2)
    bad = df["data_apresentacao"].isna() | (df["data_apresentacao"] < ini) | (df["data_apresentacao"] > fim)
    if bad.any():
        log.warning("%d proposicoes com data fora da janela %s -> descartadas: %s", bad.sum(), window, df.loc[bad, "id"].tolist())
        df = df[~bad].copy()
    df["data_status"] = to_utc(df["statusProposicao_dataHora"])
    for c in ["ementa", "keywords", "statusProposicao_despacho", "statusProposicao_regime",
              "statusProposicao_descricaoTramitacao", "statusProposicao_apreciacao"]:
        df[c] = df[c].map(clean_text)
    sinais = [sinais_tramitacao(*(x if isinstance(x, str) else None for x in linha)) for linha in
              zip(df["statusProposicao_regime"], df["statusProposicao_descricaoTramitacao"], df["statusProposicao_siglaOrgao"])]
    df["em_urgencia"] = [u for u, _ in sinais]
    df["pauta_comissao"] = [p for _, p in sinais]
    aut = _norm(autores)
    df["id_deputado_autor"], df["sigla_partido_autor"] = None, None
    if not aut.empty:
        aut = aut[aut["uri"].fillna("").str.contains("/deputados/")].copy()
        aut["id_dep"] = aut["uri"].map(_id_from_uri)
        aut = aut.sort_values(["idProposicao", "ordemAssinatura"]).drop_duplicates("idProposicao")
        m = dict(zip(aut["idProposicao"], aut["id_dep"]))
        pm = dict(zip(deps_df["id_deputado"], deps_df["sigla_partido"]))
        df["id_deputado_autor"] = df["id"].map(m)
        df["sigla_partido_autor"] = df["id_deputado_autor"].map(pm)
    out = df.rename(columns={
        "id": "id_proposicao", "siglaTipo": "sigla_tipo",
        "statusProposicao_regime": "regime", "statusProposicao_apreciacao": "apreciacao",
        "statusProposicao_siglaOrgao": "sigla_orgao_status", "statusProposicao_descricaoTramitacao": "descricao_tramitacao",
        "statusProposicao_despacho": "despacho", "urlInteiroTeor": "url_inteiro_teor"})
    cols = ["id_proposicao", "sigla_tipo", "numero", "ano", "ementa", "keywords", "data_apresentacao", "regime", "apreciacao",
            "sigla_orgao_status", "descricao_tramitacao", "despacho", "data_status", "url_inteiro_teor", "uri",
            "em_urgencia", "pauta_comissao", "id_deputado_autor", "sigla_partido_autor"]
    out = out[cols].reset_index(drop=True)
    out["id_deputado_autor"] = pd.to_numeric(out["id_deputado_autor"]).astype("Int64")
    return out


def fact_votacoes(rows):
    cols = ["id_votacao", "data", "data_hora_registro", "sigla_orgao", "id_proposicao_objeto", "descricao", "aprovacao"]
    df = _norm(rows)
    if df.empty:
        return pd.DataFrame(columns=cols)
    df = exigir(df, ["id"], "fact_votacoes").drop_duplicates("id", keep="last")
    df["data_hora_registro"] = datas_no_intervalo(to_utc(df["dataHoraRegistro"]), "fact_votacoes")
    df["data"] = datas_no_intervalo(pd.to_datetime(df["data"], errors="coerce"), "fact_votacoes").dt.date
    df["descricao"] = df["descricao"].map(clean_text)
    df["id_proposicao_objeto"] = df["uriProposicaoObjeto"].map(_id_from_uri).astype("Int64")
    df["aprovacao"] = pd.to_numeric(df["aprovacao"], errors="coerce").astype("Int64")
    df = df.rename(columns={"id": "id_votacao", "siglaOrgao": "sigla_orgao"})
    return df[cols].reset_index(drop=True)


def fact_votos(votos_rows):
    cols = ["id_votacao", "id_deputado", "tipo_voto", "data_registro_voto", "sigla_partido"]
    # a API devolve o deputado na chave 'deputado_' (com underscore) - ver ADR
    items = [v for v in votos_rows if v.get("deputado_")]
    if not items:
        return pd.DataFrame(columns=cols)
    df = pd.DataFrame([{"id_votacao": v["idVotacao"], "id_deputado": v["deputado_"]["id"], "tipo_voto": clean_text(v["tipoVoto"]),
                        "data_registro_voto": v.get("dataRegistroVoto"), "sigla_partido": v["deputado_"].get("siglaPartido")}
                       for v in items])
    df["data_registro_voto"] = datas_no_intervalo(to_utc(df["data_registro_voto"]), "fact_votos_nominais")
    df = exigir(df, ["id_votacao", "id_deputado"], "fact_votos_nominais")
    return df.drop_duplicates(["id_votacao", "id_deputado"], keep="last").reset_index(drop=True)


def fact_orientacoes(rows):
    """Orientacao de voto de cada partido/bloco/lideranca (tipo P = partido; B = bloco, federacao, Governo, Maioria, Oposicao, Minoria)."""
    cols = ["id_votacao", "sigla_partido_bloco", "tipo_lideranca", "orientacao"]
    if not len(rows):
        return pd.DataFrame(columns=cols)
    df = pd.DataFrame([{"id_votacao": r["idVotacao"], "sigla_partido_bloco": clean_text(r.get("siglaPartidoBloco")),
                        "tipo_lideranca": clean_text(r.get("codTipoLideranca")), "orientacao": clean_text(r.get("orientacaoVoto"))}
                       for r in rows])
    df = df.dropna(subset=["sigla_partido_bloco", "tipo_lideranca"])
    return df.drop_duplicates(["id_votacao", "sigla_partido_bloco", "tipo_lideranca"], keep="last").reset_index(drop=True)


def fact_despesas(rows, quarantine_dir=None, tag=None):
    """Quarentena: valorLiquido <= 0 (estornos) vai para data/quarantine/ + log; nao entra na fato."""
    cols = ["id_deputado", "cod_documento", "parcela", "num_ressarcimento", "cod_lote", "ano", "mes", "tipo_despesa",
            "tipo_documento", "data_documento", "nome_fornecedor", "cnpj_cpf_fornecedor", "valor_documento",
            "valor_glosa", "valor_liquido", "liquido_corrigido", "url_documento"]
    df = _norm(rows)
    if df.empty:
        return pd.DataFrame(columns=cols), pd.DataFrame()
    df = df.rename(columns={"idDeputado": "id_deputado", "codDocumento": "cod_documento", "numRessarcimento": "num_ressarcimento",
                            "codLote": "cod_lote", "tipoDespesa": "tipo_despesa", "tipoDocumento": "tipo_documento",
                            "dataDocumento": "data_documento", "nomeFornecedor": "nome_fornecedor",
                            "cnpjCpfFornecedor": "cnpj_cpf_fornecedor", "numDocumento": "num_documento", "valorDocumento": "valor_documento",
                            "valorGlosa": "valor_glosa", "valorLiquido": "valor_liquido", "urlDocumento": "url_documento"})
    df = exigir(df, ["id_deputado"], "fact_despesas")
    df["num_ressarcimento"] = df["num_ressarcimento"].fillna("").astype(str)
    # algumas despesas (ex.: auxilio-moradia) vem sem codDocumento/parcela/codLote: gera chave natural estavel por hash
    df["parcela"] = pd.to_numeric(df["parcela"], errors="coerce").fillna(0).astype(int)
    df["cod_lote"] = pd.to_numeric(df["cod_lote"], errors="coerce").astype("Int64")
    sem_doc = df["cod_documento"].isna() | df["cod_documento"].astype(str).str.strip().isin(["", "0", "nan", "None"])
    h = (df["id_deputado"].astype(str) + "|" + df["ano"].astype(str) + "|" + df["mes"].astype(str) + "|" + df["tipo_despesa"].astype(str)
         + "|" + df["cnpj_cpf_fornecedor"].astype(str) + "|" + df["valor_documento"].astype(str) + "|" + df["num_documento"].astype(str)
         if "num_documento" in df.columns else df["id_deputado"].astype(str) + "|" + df["ano"].astype(str) + "|" + df["mes"].astype(str)
         + "|" + df["tipo_despesa"].astype(str) + "|" + df["cnpj_cpf_fornecedor"].astype(str) + "|" + df["valor_documento"].astype(str))
    df["cod_documento"] = df["cod_documento"].astype(str)
    df.loc[sem_doc, "cod_documento"] = "sd-" + h[sem_doc].map(lambda x: hashlib.md5(x.encode()).hexdigest()[:12])
    df["data_documento"] = datas_no_intervalo(to_utc(df["data_documento"]), "fact_despesas")
    for c in ["tipo_despesa", "nome_fornecedor", "tipo_documento"]:
        df[c] = df[c].map(clean_text)
    for c in ["valor_liquido", "valor_documento", "valor_glosa"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    # ADR-008: a API devolve valorLiquido com sinal invertido (= -(valorDocumento - valorGlosa)) em ~88% das linhas.
    # Corrige o sinal nesse padrao exato antes da regra de quarentena; o resto segue a regra (<= 0 -> quarentena).
    esperado = (df["valor_documento"] - df["valor_glosa"].fillna(0)).round(2)
    inv = (df["valor_documento"] > 0) & (df["valor_liquido"].round(2) == -esperado)
    df["liquido_corrigido"] = inv
    df.loc[inv, "valor_liquido"] = -df.loc[inv, "valor_liquido"]
    if inv.any():
        log.warning("valorLiquido com sinal invertido corrigido em %d de %d despesas (ADR-008)", inv.sum(), len(df))
    qmask = df["valor_liquido"].isna() | (df["valor_liquido"] <= 0)
    q, ok = df[qmask], df[~qmask]
    if len(q):
        qd = Path(quarantine_dir or config.QUARANTINE_DIR)
        qd.mkdir(parents=True, exist_ok=True)
        f = qd / f"despesas_{tag or date.today().isoformat()}.csv"
        q.to_csv(f, index=False, encoding="utf-8")
        log.warning("QUARENTENA: %d despesas com valorLiquido <= 0 (de %d) -> %s", len(q), len(df), f)
    ok = ok.drop_duplicates(["id_deputado", "cod_documento", "parcela", "num_ressarcimento"], keep="last")
    return ok[cols].reset_index(drop=True), q


def run(raw: dict, quarantine_dir=None):
    votos_rows = raw.get("votos", [])
    deps = dim_deputados(raw["deputados"], votos_rows)
    desp, quar = fact_despesas(raw.get("despesas", []), quarantine_dir, raw["window"][1])
    return {
        "dim_partidos": dim_partidos(raw["partidos"]),
        "dim_deputados": deps,
        "fact_proposicoes": fact_proposicoes(raw["proposicoes_detalhe"], raw.get("proposicoes_autores", []), deps, raw["window"]),
        "fact_votacoes": fact_votacoes(raw.get("votacoes", [])),
        "fact_votos_nominais": fact_votos(votos_rows),
        "fact_orientacoes": fact_orientacoes(raw.get("orientacoes", [])),
        "fact_despesas": desp,
        "_quarentena_despesas": quar,
    }
