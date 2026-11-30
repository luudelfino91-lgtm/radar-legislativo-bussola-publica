"""Etapa 2 - Extracao resiliente (camada Raw/Bronze). So extrai: nao limpa nem carrega."""
import argparse
import json
import logging
from concurrent.futures import ThreadPoolExecutor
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


MAX_JANELA_DIAS = 89  # ADR-014: /votacoes recusa intervalos maiores que 3 meses (HTTP 400)


def janelas(ini: date, fim: date, passo: int = MAX_JANELA_DIAS):
    """Divide [ini, fim] em janelas consecutivas de ate `passo`+1 dias (limite da API: 3 meses)."""
    d = ini
    while d <= fim:
        f = min(d + timedelta(days=passo), fim)
        yield d, f
        d = f + timedelta(days=1)


def _slim_voto(item: dict, id_votacao) -> dict:
    """Mantem so o necessario do voto (reduz memoria em cargas longas)."""
    dep = item.get("deputado_") or {}
    return {"idVotacao": id_votacao, "tipoVoto": item.get("tipoVoto"), "dataRegistroVoto": item.get("dataRegistroVoto"),
            "deputado_": {k: dep.get(k) for k in ("id", "nome", "siglaPartido", "uriPartido", "siglaUf", "idLegislatura")}}


def fetch_plenario(session, ini: date, fim: date, raw_dir=None):
    """Votacoes do PLENARIO em janelas de ate 3 meses + votos nominais + orientacao das bancadas.
    So busca votos das votacoes de plenario; orientacoes so das que tem voto nominal. Tudo cacheado em data/raw."""
    vots, votos, orient = [], [], []
    for wini, wfim in janelas(ini, fim):
        rows = fetch_paginated(session, "votacoes", "/votacoes", {
            "dataInicio": wini.isoformat(), "dataFim": wfim.isoformat(), "idOrgao": 180, "itens": config.PAGE_SIZE},
            f"{wfim.isoformat()}_{wini.isoformat()}", raw_dir)
        vots.extend(rows)
        for v in rows:
            if v.get("siglaOrgao") != "PLEN":
                continue
            # ADR-009: /votacoes/{id}/votos nao aceita 'itens' (400) - chamada sem parametro
            d = fetch_one(session, "votos", f"/votacoes/{v['id']}/votos", v["id"], raw_dir)
            itens = (d or {}).get("dados", [])
            if not itens:
                continue
            votos.extend(_slim_voto(i, v["id"]) for i in itens)
            o = fetch_one(session, "orientacoes", f"/votacoes/{v['id']}/orientacoes", v["id"], raw_dir)
            orient.extend({**x, "idVotacao": v["id"]} for x in (o or {}).get("dados", []))
        log.info("janela %s a %s: %d votacoes PLEN | acumulado: %d votos, %d orientacoes", wini, wfim, len(rows), len(votos), len(orient))
    return vots, votos, orient


WORKERS = 4  # chamadas simultaneas a API (CEAP e reconsulta de status)


def meses_despesas(ini: date, fim: date, meses: int | None = None):
    """(ano, mes) a consultar na CEAP. Sem `meses`: os meses da janela + o anterior (ADR-007).
    Com `meses`=N: o mes atual e os N-1 anteriores (a publicacao atrasa mais de um mes)."""
    if not meses:
        prev = ini.replace(day=1) - timedelta(days=1)
        return sorted({(prev.year, prev.month), (ini.year, ini.month), (fim.year, fim.month)})
    base = fim.year * 12 + fim.month - 1
    return sorted((m // 12, m % 12 + 1) for m in range(base - meses + 1, base + 1))


def run(days: int, despesas_n: int = 50, today: date | None = None, raw_dir=None, votos_days: int | None = None,
        despesas_meses: int | None = None):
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
    vots, votos, orient = fetch_plenario(s, vini, fim, raw_dir)
    out["votacoes"] = vots
    out["votos"] = votos
    out["orientacoes"] = orient

    # CEAP e publicada com defasagem e o mes ja publicado ainda recebe notas: a data da execucao entra no
    # nome do arquivo bruto, para que o cache nao congele os valores (no mesmo dia, nao refaz a chamada)
    anos_meses = meses_despesas(ini, fim, despesas_meses)

    def despesas_de(pedido):
        id_dep, ano, mes = pedido
        rows = fetch_paginated(s, "despesas", f"/deputados/{id_dep}/despesas",
                               {"ano": ano, "mes": mes, "itens": config.PAGE_SIZE},
                               f"{id_dep}_{ano}-{mes:02d}_{fim.isoformat()}", raw_dir)
        return [{**r, "idDeputado": id_dep} for r in rows]

    pedidos = [(d["id"], ano, mes) for d in deps[:despesas_n] for ano, mes in anos_meses]
    with ThreadPoolExecutor(WORKERS) as pool:
        out["despesas"] = [r for rows in pool.map(despesas_de, pedidos) for r in rows]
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
