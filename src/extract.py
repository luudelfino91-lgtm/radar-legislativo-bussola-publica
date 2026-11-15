"""Etapa 2 - Extracao resiliente (camada Raw/Bronze). So extrai: nao limpa nem carrega."""
import argparse
import json
import logging
from datetime import date, timedelta
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src import config

log = logging.getLogger("extract")


def make_session() -> requests.Session:
    s = requests.Session()
    retry = Retry(total=5, backoff_factor=1.0, status_forcelist=(429, 500, 502, 503),
                  allowed_methods=("GET",), respect_retry_after_header=True)
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.headers.update({"Accept": "application/json", "User-Agent": "radar-legislativo/1.0"})
    return s


def _next_link(payload: dict):
    for link in payload.get("links", []):
        if link.get("rel") == "next":
            return link.get("href")
    return None


def fetch_paginated(session, endpoint, path, params, tag, raw_dir=None, max_pages=None):
    """Segue links.next ate acabar. Cada pagina vira data/raw/{endpoint}/{tag}_page_{n}.json.
    Paginas ja salvas sao relidas do disco (idempotencia: nao refaz chamada). Retorna lista de 'dados'."""
    raw_dir = Path(raw_dir or config.RAW_DIR) / endpoint
    raw_dir.mkdir(parents=True, exist_ok=True)
    rows, page, url, p = [], 1, config.API_BASE + path, dict(params)
    while url:
        f = raw_dir / f"{tag}_page_{page}.json"
        if f.exists():
            payload = json.loads(f.read_text(encoding="utf-8"))
            log.info("cache %s", f.name)
        else:
            try:
                r = session.get(url, params=p or None, timeout=config.TIMEOUT)
                r.raise_for_status()
                payload = r.json()
            except (requests.RequestException, ValueError) as e:
                log.error("falha em %s: %s", url, e)
                break
            f.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        rows.extend(payload.get("dados", []))
        url, p = _next_link(payload), None  # o link next ja carrega os parametros
        page += 1
        if max_pages and page > max_pages:
            break
    return rows


def fetch_one(session, endpoint, path, key, raw_dir=None):
    """Recurso unitario (ex.: /proposicoes/{id}) salvo em data/raw/{endpoint}/{key}.json."""
    d = Path(raw_dir or config.RAW_DIR) / endpoint
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{key}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    try:
        r = session.get(config.API_BASE + path, timeout=config.TIMEOUT)
        if r.status_code == 404:  # recurso inexistente (ex.: votacao sem votos nominais): cacheia vazio
            payload = {"dados": [], "_status": 404}
        else:
            r.raise_for_status()
            payload = r.json()
    except (requests.RequestException, ValueError) as e:
        log.error("falha em %s: %s", path, e)
        return None
    f.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return payload


def run(days: int, despesas_n: int = 50, today: date | None = None, raw_dir=None, votos_days: int | None = None):
    today = today or date.today()
    ini, fim = today - timedelta(days=days), today
    tag = f"{fim.isoformat()}_d{days}"
    s = make_session()
    out = {"window": (ini.isoformat(), fim.isoformat())}

    out["partidos"] = fetch_paginated(s, "partidos", "/partidos", {"itens": config.PAGE_SIZE}, fim.isoformat(), raw_dir)
    deps = fetch_paginated(s, "deputados", "/deputados", {"itens": config.PAGE_SIZE}, fim.isoformat(), raw_dir)
    out["deputados"] = deps

    props = fetch_paginated(s, "proposicoes", "/proposicoes", {
        "dataApresentacaoInicio": ini.isoformat(), "dataApresentacaoFim": fim.isoformat(),
        "siglaTipo": config.SIGLAS_TIPO, "itens": config.PAGE_SIZE, "ordenarPor": "id", "ordem": "ASC"}, tag, raw_dir)
    out["proposicoes"] = props
    det = []
    for p in props:  # tramitacao atual (statusProposicao) + inteiro teor
        d = fetch_one(s, "proposicoes_detalhe", f"/proposicoes/{p['id']}", p["id"], raw_dir)
        if d:
            det.append(d["dados"])
    out["proposicoes_detalhe"] = det
    aut = []
    for p in props:  # autoria: permite atribuir partido a cada proposicao (digest: partido mais ativo)
        d = fetch_one(s, "proposicoes_autores", f"/proposicoes/{p['id']}/autores", p["id"], raw_dir)
        aut.extend({**a, "idProposicao": p["id"]} for a in (d or {}).get("dados", []))
    out["proposicoes_autores"] = aut

    # votos nominais sao esporadicos: --votos-days permite uma janela maior so para votacoes/votos
    vdays = max(days, votos_days or 0)
    vini = today - timedelta(days=vdays)
    vots = fetch_paginated(s, "votacoes", "/votacoes", {
        "dataInicio": vini.isoformat(), "dataFim": fim.isoformat(), "itens": config.PAGE_SIZE}, f"{fim.isoformat()}_d{vdays}", raw_dir)
    out["votacoes"] = vots
    votos = []
    for v in vots:
        if v.get("siglaOrgao") != "PLEN":  # votos nominais so fazem sentido no plenario; limita chamadas
            continue
        # ADR: /votacoes/{id}/votos nao aceita 'itens' (retorna 400) - chamada sem parametro
        d = fetch_one(s, "votos", f"/votacoes/{v['id']}/votos", v["id"], raw_dir)
        for item in (d or {}).get("dados", []):
            votos.append({**item, "idVotacao": v["id"]})
    out["votos"] = votos

    desp = []
    # CEAP e publicada com defasagem: inclui tambem o mes anterior ao inicio da janela (ADR-007)
    prev = ini.replace(day=1) - timedelta(days=1)
    anos_meses = sorted({(prev.year, prev.month), (ini.year, ini.month), (fim.year, fim.month)})
    for dep in deps[:despesas_n]:
        for ano, mes in anos_meses:
            rows = fetch_paginated(s, "despesas", f"/deputados/{dep['id']}/despesas",
                                   {"ano": ano, "mes": mes, "itens": config.PAGE_SIZE},
                                   f"{dep['id']}_{ano}-{mes:02d}", raw_dir)
            desp.extend({**r, "idDeputado": dep["id"]} for r in rows)
    out["despesas"] = desp
    log.info("extraido: %s", {k: len(v) for k, v in out.items() if isinstance(v, list)})
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=config.DAYS_BACK)
    ap.add_argument("--despesas-n", type=int, default=50)
    ap.add_argument("--votos-days", type=int, default=None)
    a = ap.parse_args()
    run(a.days, a.despesas_n, votos_days=a.votos_days)
