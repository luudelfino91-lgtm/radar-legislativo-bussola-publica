import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import create_engine, text

from src import ai_enrichment as ai
from src import extract, load, refresh, transform

FX = Path(__file__).parent / "fixtures"


def fx(name):
    return json.loads((FX / f"{name}.json").read_text(encoding="utf-8"))


# ---------- extracao: paginacao + idempotencia ----------
class FakeResp:
    def __init__(self, payload, status=200):
        self._p, self.status_code = payload, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise extract.requests.HTTPError(str(self.status_code))

    def json(self):
        return self._p


class FakeSession:
    """Serve as 3 paginas REAIS salvas em fixtures, encadeadas por links.next (ultima nao tem next)."""

    def __init__(self):
        self.calls = []
        pages = [fx(f"proposicoes_page_{i}") for i in (1, 2, 3)]
        pages[-1]["links"] = [l for l in pages[-1]["links"] if l["rel"] != "next"]
        self.by_url = {}
        self.first = pages[0]
        for i, p in enumerate(pages[:-1]):
            nxt = [l["href"] for l in p["links"] if l["rel"] == "next"][0]
            self.by_url[nxt] = pages[i + 1]

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        return FakeResp(self.first if params else self.by_url[url])


def test_paginacao_segue_links_next_ate_acabar(tmp_path):
    s = FakeSession()
    rows = extract.fetch_paginated(s, "proposicoes", "/proposicoes", {"itens": 3}, "t", raw_dir=tmp_path)
    assert len(rows) == 9 and len(s.calls) == 3
    assert sorted(p.name for p in (tmp_path / "proposicoes").iterdir()) == ["t_page_1.json", "t_page_2.json", "t_page_3.json"]


def test_extracao_idempotente_nao_refaz_chamadas(tmp_path):
    s1 = FakeSession()
    extract.fetch_paginated(s1, "proposicoes", "/proposicoes", {"itens": 3}, "t", raw_dir=tmp_path)
    s2 = FakeSession()
    rows = extract.fetch_paginated(s2, "proposicoes", "/proposicoes", {"itens": 3}, "t", raw_dir=tmp_path)
    assert len(rows) == 9 and s2.calls == []


def test_fetch_one_404_vira_vazio_e_cacheia(tmp_path):
    class S404:
        n = 0

        def get(self, *a, **k):
            S404.n += 1
            return FakeResp({}, 404)

    s = S404()
    assert extract.fetch_one(s, "votos", "/votacoes/x/votos", "x", raw_dir=tmp_path)["dados"] == []
    extract.fetch_one(s, "votos", "/votacoes/x/votos", "x", raw_dir=tmp_path)
    assert S404.n == 1


# ---------- transformacao ----------
def test_dedup_proposicoes_por_chave_natural():
    det = fx("proposicoes_detalhe")
    janela = (det[1]["dataApresentacao"][:10], det[1]["dataApresentacao"][:10])
    df = transform.fact_proposicoes(det + det, [], pd.DataFrame(columns=["id_deputado", "sigla_partido"]), janela)
    assert df["id_proposicao"].is_unique and len(df) <= len(det)


def test_data_fora_da_janela_e_descartada():
    det = fx("proposicoes_detalhe")
    df = transform.fact_proposicoes(det, [], pd.DataFrame(columns=["id_deputado", "sigla_partido"]), ("2020-01-01", "2020-01-07"))
    assert df.empty


def test_urgencia_detectada_no_regime():
    det = fx("proposicoes_detalhe")
    mpv = [d for d in det if d["siglaTipo"] == "MPV"][0]
    d = mpv["dataApresentacao"][:10]
    df = transform.fact_proposicoes([mpv], [], pd.DataFrame(columns=["id_deputado", "sigla_partido"]), (d, d))
    assert bool(df.iloc[0]["em_urgencia"]) is True


def test_quarentena_valor_liquido_nao_positivo(tmp_path):
    rows = fx("despesas")[:2]
    ruim = dict(rows[0], codDocumento="999", valorDocumento=-100.0, valorLiquido=-100.0, idDeputado=1)
    zero = dict(rows[0], codDocumento="998", valorDocumento=0.0, valorLiquido=0.0, idDeputado=1)
    ok = dict(rows[1], codDocumento="997", valorDocumento=50.0, valorLiquido=50.0, valorGlosa=0.0, idDeputado=1)
    f, q = transform.fact_despesas([ruim, zero, ok], quarantine_dir=tmp_path, tag="t")
    assert len(q) == 2 and len(f) == 1 and (f["valor_liquido"] > 0).all()
    assert (tmp_path / "despesas_t.csv").exists()


def test_sinal_invertido_da_api_e_corrigido():
    r = dict(fx("despesas")[0], idDeputado=1, valorDocumento=100.0, valorGlosa=10.0, valorLiquido=-90.0)
    f, q = transform.fact_despesas([r])
    assert len(q) == 0 and f.iloc[0]["valor_liquido"] == 90.0 and bool(f.iloc[0]["liquido_corrigido"])


def test_despesa_sem_cod_documento_ganha_chave_estavel():
    base = dict(fx("despesas")[0], idDeputado=1, codDocumento=None, parcela=None, codLote=None, valorDocumento=10.0, valorLiquido=10.0, valorGlosa=0.0)
    f1, _ = transform.fact_despesas([base])
    f2, _ = transform.fact_despesas([dict(base)])
    assert f1.iloc[0]["cod_documento"].startswith("sd-") and f1.iloc[0]["cod_documento"] == f2.iloc[0]["cod_documento"]
    assert f1.iloc[0]["parcela"] == 0


def test_votos_usam_chave_deputado_com_underscore():
    v = transform.fact_votos(fx("votos_2611313-31"))
    assert len(v) == 30 and v["id_deputado"].is_unique and v["tipo_voto"].notna().all()
    deps = transform.dim_deputados([], fx("votos_2611313-31"))
    assert len(deps) == 30


def test_clean_text():
    assert transform.clean_text("  a\n\n b\t c \x00") == "a b c"
    assert transform.clean_text("  ") is None


# ---------- carga: upsert idempotente ----------
@pytest.fixture
def eng():
    e = create_engine("sqlite://")
    with e.begin() as c:
        c.exec_driver_sql("CREATE TABLE dim_partidos (id_partido INTEGER PRIMARY KEY, sigla TEXT, nome TEXT, uri TEXT)")
        c.exec_driver_sql("CREATE TABLE fact_votos_nominais (id_votacao TEXT, id_deputado INTEGER, tipo_voto TEXT, "
                          "data_registro_voto TIMESTAMP, sigla_partido TEXT, extra_ia TEXT, PRIMARY KEY (id_votacao, id_deputado))")
    return e


def count(e, t):
    with e.connect() as c:
        return c.execute(text(f"SELECT count(*) FROM {t}")).scalar()


def test_upsert_duas_vezes_nao_duplica_e_atualiza(eng):
    df = transform.dim_partidos(fx("partidos"))
    load.upsert(eng, "dim_partidos", df)
    load.upsert(eng, "dim_partidos", df)
    assert count(eng, "dim_partidos") == len(df)
    df2 = df.copy()
    df2.loc[df2.index[0], "nome"] = "NOME NOVO"
    load.upsert(eng, "dim_partidos", df2)
    with eng.connect() as c:
        assert c.execute(text("SELECT nome FROM dim_partidos WHERE id_partido=:i"), {"i": int(df2.iloc[0]["id_partido"])}).scalar() == "NOME NOVO"
    assert count(eng, "dim_partidos") == len(df)


def test_upsert_chave_composta_e_nao_toca_colunas_ausentes(eng):
    v = transform.fact_votos(fx("votos_2611313-31"))
    load.upsert(eng, "fact_votos_nominais", v)
    with eng.begin() as c:
        c.execute(text("UPDATE fact_votos_nominais SET extra_ia='tema'"))
    load.upsert(eng, "fact_votos_nominais", v)
    assert count(eng, "fact_votos_nominais") == 30
    with eng.connect() as c:
        assert c.execute(text("SELECT count(*) FROM fact_votos_nominais WHERE extra_ia='tema'")).scalar() == 30


# ---------- IA: parsing, criticidade, custo ----------
VALIDO = json.dumps({"resumo_executivo": "Muda a regra do imposto para varejistas e aumenta custo.",
                     "impacto_setorial": "Varejo e e-commerce.", "nivel_criticidade": "ALTO"})


def test_parse_json_valido():
    d = ai.parse_llm_json(VALIDO)
    assert d["nivel_criticidade"] == "ALTO"


@pytest.mark.parametrize("raw", ["nao e json", "{}", json.dumps({"resumo_executivo": "texto longo suficiente", "impacto_setorial": "setor x",
                                                                  "nivel_criticidade": "CRITICO"}), None])
def test_parse_json_invalido_levanta(raw):
    with pytest.raises(ValueError):
        ai.parse_llm_json(raw)


def test_piso_de_criticidade():
    assert ai.apply_criticality_floor("BAIXO", False, False, False) == "BAIXO"
    assert ai.apply_criticality_floor("BAIXO", True, False, False) == "MEDIO"
    assert ai.apply_criticality_floor("BAIXO", False, True, False) == "MEDIO"
    assert ai.apply_criticality_floor("MEDIO", True, False, True) == "ALTO"
    assert ai.apply_criticality_floor("ALTO", False, False, False) == "ALTO"


def test_cosseno_escolhe_tema_mais_proximo():
    themes = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=np.float32)
    idx, sc = ai.cosine_scores(np.array([[0.1, 0.9, 0.0], [1, 0, 0.1]], dtype=np.float32), themes)
    assert list(idx) == [1, 0] and sc[0] > 0.9


class FakeChat:
    def __init__(self, outputs):
        self.outputs, self.i = outputs, 0
        self.chat = type("C", (), {"completions": self})()

    def create(self, **kw):
        assert kw["temperature"] == 0.1 and kw["response_format"]["type"] == "json_schema"
        out = self.outputs[self.i]
        self.i += 1
        usage = type("U", (), {"prompt_tokens": 100, "completion_tokens": 50})()
        msg = type("M", (), {"content": out})()
        return type("R", (), {"usage": usage, "choices": [type("Ch", (), {"message": msg})()]})()


CTX = dict(proposicao="PL 1/2026", ementa="x", keywords="k", tema="Energia", score=0.5, regime=".", urgencia="não", pauta="não", orgao="MESA", tramitacao="t")


def test_llm_retry_apos_json_invalido_e_custo():
    t = ai.CostTracker()
    r = ai.llm_enrich(FakeChat(["lixo", VALIDO]), CTX, t)
    assert r["nivel_criticidade"] == "ALTO" and t.chat_calls == 2 and t.chat_in == 200 and t.failures == 0


def test_llm_falha_total_retorna_none():
    t = ai.CostTracker()
    assert ai.llm_enrich(FakeChat(["x", "y", "z"]), CTX, t) is None and t.failures == 1


def test_projecao_de_custo():
    t = ai.CostTracker(embed_tokens=1000, chat_in=2000, chat_out=1000, n_items=10)
    assert t.cost_usd > 0 and t.project(1000) == pytest.approx(t.cost_usd * 100)


# ---------- controle de execucao (pipeline_runs) ----------
def test_log_run_registra_ok_e_erro(eng):
    from datetime import datetime, timezone
    with eng.begin() as c:
        c.exec_driver_sql("CREATE TABLE pipeline_runs (id_run INTEGER PRIMARY KEY AUTOINCREMENT, iniciado_em TIMESTAMP, "
                          "finalizado_em TIMESTAMP, status TEXT, dias INTEGER, detalhe TEXT)")
    # sqlite nao tem now(): cria funcao equivalente para o teste
    import sqlite3  # noqa: F401
    raw = eng.raw_connection()
    raw.create_function("now", 0, lambda: datetime.now(timezone.utc).isoformat())
    raw.close()
    with eng.begin() as c:
        c.connection.create_function("now", 0, lambda: datetime.now(timezone.utc).isoformat())
    load.log_run(eng, datetime.now(timezone.utc), "OK", 2, "ok")
    load.log_run(eng, datetime.now(timezone.utc), "ERRO", 2, "x" * 900)
    with eng.connect() as c:
        rows = c.execute(text("SELECT status, length(detalhe) FROM pipeline_runs ORDER BY id_run")).fetchall()
    assert [r[0] for r in rows] == ["OK", "ERRO"] and rows[1][1] == 500


# ---------- votacoes longas: janelas de 3 meses e orientacoes ----------
def test_janelas_respeitam_limite_de_3_meses_e_cobrem_tudo():
    from datetime import date
    js = list(extract.janelas(date(2023, 2, 1), date(2026, 11, 19)))
    assert all((f - i).days <= 89 for i, f in js)
    assert js[0][0] == date(2023, 2, 1) and js[-1][1] == date(2026, 11, 19)
    assert all(js[k + 1][0] == js[k][1] + __import__("datetime").timedelta(days=1) for k in range(len(js) - 1))
    assert len(js) == 16


def test_orientacoes_normaliza_e_deduplica():
    rows = [{"idVotacao": "v1", "siglaPartidoBloco": "PL", "codTipoLideranca": "P", "orientacaoVoto": "Sim"},
            {"idVotacao": "v1", "siglaPartidoBloco": "Governo", "codTipoLideranca": "B", "orientacaoVoto": ""},
            {"idVotacao": "v1", "siglaPartidoBloco": "PL", "codTipoLideranca": "P", "orientacaoVoto": "Sim"}]
    df = transform.fact_orientacoes(rows)
    assert len(df) == 2 and df.loc[df.sigla_partido_bloco == "Governo", "orientacao"].isna().all()


def test_dim_deputados_nao_duplica_suplente_que_votou():
    deps = [{"id": 1, "nome": "A", "siglaPartido": "X", "uriPartido": "u/5", "siglaUf": "SP", "idLegislatura": 57}]
    votos = [{"deputado_": {"id": 1, "nome": "A", "siglaPartido": "X", "uriPartido": "u/5", "siglaUf": "SP", "idLegislatura": 57}},
             {"deputado_": {"id": 2, "nome": "B", "siglaPartido": "Y", "uriPartido": "u/6", "siglaUf": "RJ", "idLegislatura": 57}},
             {"deputado_": {"id": 2, "nome": "B", "siglaPartido": "Y", "uriPartido": "u/6", "siglaUf": "RJ", "idLegislatura": 57}}]
    assert sorted(transform.dim_deputados(deps, votos)["id_deputado"]) == [1, 2]


# ---------- reconsulta de status e meses da CEAP ----------
def test_meses_despesas_padrao_e_ampliado():
    from datetime import date
    assert extract.meses_despesas(date(2026, 11, 28), date(2026, 11, 30)) == [(2026, 10), (2026, 11)]
    assert extract.meses_despesas(date(2027, 1, 30), date(2027, 2, 1), 4) == [(2026, 11), (2026, 12), (2027, 1), (2027, 2)]


class StatusSession:
    def __init__(self, status, falha=False):
        self.status, self.falha = status, falha

    def get(self, url, timeout=None):
        return FakeResp({"dados": {"statusProposicao": self.status}}, 500 if self.falha else 200)


@pytest.fixture
def eng_props():
    e = create_engine("sqlite://")
    with e.begin() as c:
        c.exec_driver_sql("CREATE TABLE fact_proposicoes (id_proposicao INTEGER PRIMARY KEY, data_apresentacao TIMESTAMP, regime TEXT, "
                          "apreciacao TEXT, sigla_orgao_status TEXT, descricao_tramitacao TEXT, despacho TEXT, data_status TIMESTAMP, "
                          "em_urgencia BOOLEAN, pauta_comissao BOOLEAN, id_tema INTEGER, nivel_criticidade TEXT)")
        c.exec_driver_sql("CREATE TABLE dim_temas_oficiais (id_tema INTEGER PRIMARY KEY, critico BOOLEAN)")
        c.exec_driver_sql("INSERT INTO dim_temas_oficiais VALUES (1, 1), (2, 0)")
        c.exec_driver_sql("INSERT INTO fact_proposicoes VALUES (10, datetime('now','-10 days'), '.', NULL, 'MESA', 't', NULL, NULL, 0, 0, 1, 'BAIXO'), "
                          "(11, datetime('now','-400 days'), '.', NULL, 'MESA', 't', NULL, NULL, 0, 0, 2, 'BAIXO')")
    return e


URGENTE = {"regime": "Urgência (Art. 155, RICD)", "siglaOrgao": "MESA", "descricaoTramitacao": "t", "dataHora": "2026-11-25T10:30"}


def test_refresh_marca_urgencia_posterior_e_sobe_criticidade(eng_props):
    s = StatusSession(URGENTE)
    assert refresh.refresh_status(eng_props, 180, s) == 1  # a de 400 dias fica fora
    assert refresh.refresh_status(eng_props, 180, s) == 0  # idempotente
    assert refresh.reapply_floor(eng_props) == 1 and refresh.reapply_floor(eng_props) == 0
    with eng_props.connect() as c:
        rows = c.execute(text("SELECT em_urgencia, nivel_criticidade FROM fact_proposicoes ORDER BY id_proposicao")).fetchall()
    assert [tuple(r) for r in rows] == [(1, "ALTO"), (0, "BAIXO")]


def test_refresh_com_api_fora_do_ar_levanta(eng_props):
    with pytest.raises(RuntimeError):
        refresh.refresh_status(eng_props, 180, StatusSession(URGENTE, falha=True))


def test_campo_obrigatorio_nulo_ou_vazio_e_descartado():
    rows = [{"id": 1, "sigla": "AA", "nome": "A", "uri": "u"}, {"id": 2, "sigla": None, "nome": "B", "uri": "u"},
            {"id": 3, "sigla": " ", "nome": "C", "uri": "u"}]
    assert transform.dim_partidos(rows)["id_partido"].tolist() == [1]


def test_data_de_votacao_fora_do_intervalo_vira_nula_sem_perder_a_linha():
    base = {"siglaOrgao": "PLEN", "uriProposicaoObjeto": None, "descricao": "d", "aprovacao": 1}
    rows = [dict(base, id="a", data="2025-03-10", dataHoraRegistro="2025-03-10T10:00:00"),
            dict(base, id="b", data="1999-01-01", dataHoraRegistro="2099-01-01T10:00:00")]
    df = transform.fact_votacoes(rows).set_index("id_votacao")
    assert len(df) == 2
    assert str(df.loc["a", "data"]) == "2025-03-10"
    assert pd.isna(df.loc["b", "data"]) and pd.isna(df.loc["b", "data_hora_registro"])

