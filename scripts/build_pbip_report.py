"""Gera o RELATORIO do Power BI (PBIR) a partir de especificacoes simples: tema da identidade Lucas Delfino,
paginas 1280x720 e visuais nativos ligados ao modelo semantico de powerbi/Radar Legislativo.SemanticModel.
Uso: python scripts/build_pbip_report.py   (depois reabra powerbi/Radar Legislativo.pbip no Power BI Desktop)"""
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REP = ROOT / "powerbi" / "Radar Legislativo.Report"
DEF = REP / "definition"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"

# ---------- identidade ----------
ROXO, ROXO_P, LILAS, ESCURO, CLARO, CINZA, CIANO = "#7C3AED", "#5B21B6", "#A78BFA", "#0F0F1A", "#F8F8FB", "#94A3B8", "#22D3EE"
FONTE = "Segoe UI"  # troque por "Poppins" se a fonte estiver instalada (no Power BI Service fontes customizadas nao carregam)

THEME = {
    "name": "Lucas Delfino",
    "dataColors": [ROXO, ROXO_P, LILAS, CIANO, CINZA, "#C4B5FD", ESCURO, "#CBD5E1"],
    "background": "#FFFFFF", "foreground": ESCURO, "tableAccent": ROXO,
    "good": "#16A34A", "neutral": "#B54708", "bad": "#B42318",
    "maximum": ROXO_P, "center": LILAS, "minimum": "#EDE9FE",
    "textClasses": {
        "callout": {"fontSize": 26, "fontFace": FONTE, "color": ESCURO},
        "title": {"fontSize": 12, "fontFace": FONTE, "color": ESCURO},
        "header": {"fontSize": 11, "fontFace": FONTE, "color": ESCURO},
        "label": {"fontSize": 10, "fontFace": FONTE, "color": "#374151"},
    },
    "visualStyles": {"*": {"*": {
        "border": [{"show": True, "color": {"solid": {"color": "#E5E7EB"}}, "radius": 10}],
        "background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
        "title": [{"fontFamily": FONTE, "fontSize": 12, "fontColor": {"solid": {"color": ESCURO}}}],
    }}},
}


# ---------- primitivas ----------
def lit(v):
    if isinstance(v, bool):
        return {"expr": {"Literal": {"Value": "true" if v else "false"}}}
    if isinstance(v, (int, float)):
        return {"expr": {"Literal": {"Value": f"{v}D"}}}
    return {"expr": {"Literal": {"Value": "'" + str(v).replace("'", "''") + "'"}}}


def color(hexa):
    return {"solid": {"color": lit(hexa)}}


def col(entity, prop):
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def meas(entity, prop):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def meas_agg(entity, prop, fn=1):
    return {"Aggregation": {"Expression": col(entity, prop), "Function": fn}}


def proj(field, entity, prop, active=None):
    p = {"field": field, "queryRef": f"{entity}.{prop}", "nativeQueryRef": prop}
    if active is not None:
        p["active"] = active
    return p


def name_id(*parts):
    return hashlib.md5("/".join(parts).encode()).hexdigest()[:20]


class Page:
    def __init__(self, key, titulo, ordem):
        self.key, self.titulo, self.ordem = key, titulo, ordem
        self.id = name_id("page", key)
        self.visuals = []
        self.z = 0

    def add(self, nome, x, y, w, h, visual=None, extra=None, group=None):
        self.z += 1
        v = {"$schema": f"{SCHEMA}/visualContainer/2.13.0/schema.json", "name": name_id(self.key, nome),
             "position": {"x": x, "y": y, "z": self.z, "height": h, "width": w, "tabOrder": self.z}}
        if visual is not None:
            v["visual"] = visual
        if extra:
            v.update(extra)
        self.visuals.append((name_id(self.key, nome), v))


def title_objs(text, sub=None, show=True):
    o = {"title": [{"properties": {"show": lit(show), "text": lit(text), "fontSize": lit(10), "fontFamily": lit(FONTE),
                                   "fontColor": color("#5B6472")}}]}
    if sub:
        o["subTitle"] = [{"properties": {"show": lit(True), "text": lit(sub)}}]
    return o


def shape(fill, radius=0, borda=False):
    return {"visualType": "shape", "drillFilterOtherVisuals": True, "objects": {
        "shape": [{"properties": {"tileShape": lit("rectangle")}}],
        "fill": [{"properties": {"fillColor": color(fill), "transparency": lit(0)}}],
        "outline": [{"properties": {"show": lit(borda)}}],
        "rotation": [{"properties": {"angle": lit(0)}}]}}


def limpo(fundo=None):
    bg = {"show": lit(True), "color": color(fundo), "transparency": lit(0)} if fundo else {"show": lit(False)}
    return {"background": [{"properties": bg}], "border": [{"properties": {"show": lit(False)}}],
            "title": [{"properties": {"show": lit(False)}}]}


def textbox(runs, align="left", fundo=None):
    paragraphs = [{"textRuns": [{"value": t, "textStyle": s} for t, s in runs], "horizontalTextAlignment": align}]
    return {"visualType": "textbox", "drillFilterOtherVisuals": True,
            "objects": {"general": [{"properties": {"paragraphs": paragraphs}}]},
            "visualContainerObjects": limpo(fundo)}


def ts(size, cor, bold=False):
    s = {"fontFamily": FONTE, "fontSize": f"{size}pt", "color": cor}
    if bold:
        s["fontWeight"] = "bold"
    return s


def card(entity, medida, titulo):
    return {"visualType": "card", "query": {"queryState": {"Values": {"projections": [proj(meas(entity, medida), entity, medida)]}}},
            "objects": {"labels": [{"properties": {"fontSize": lit(18), "fontFamily": lit(FONTE), "color": color(ESCURO)}}],
                        "categoryLabels": [{"properties": {"show": lit(False)}}]},
            "visualContainerObjects": title_objs(titulo), "drillFilterOtherVisuals": True}


def slicer(entity, prop, titulo, sync, modo="Dropdown", unico=False):
    return {"visualType": "slicer", "query": {"queryState": {"Values": {"projections": [proj(col(entity, prop), entity, prop, True)]}}},
            "objects": {"data": [{"properties": {"mode": lit(modo)}}],
                        "selection": [{"properties": {"strictSingleSelect": lit(unico), "selectAllCheckboxEnabled": lit(False)}}],
                        "header": [{"properties": {"show": lit(False)}}]},
            "visualContainerObjects": title_objs(titulo),
            "syncGroup": {"groupName": sync, "fieldChanges": True, "filterChanges": True}, "drillFilterOtherVisuals": True}


def bars(tipo, cat, valor, titulo, sub=None, desc=True, labels=True, cor=None):
    (ce, cp), (ve, vp) = cat, valor
    q = {"queryState": {"Category": {"projections": [proj(col(ce, cp), ce, cp, True)]},
                        "Y": {"projections": [proj(meas(ve, vp), ve, vp)]}},
         "sortDefinition": {"sort": [{"field": meas(ve, vp), "direction": "Descending" if desc else "Ascending"}], "isDefaultSort": True}}
    objs = {"labels": [{"properties": {"show": lit(labels), "fontFamily": lit(FONTE), "fontSize": lit(10)}}],
            "valueAxis": [{"properties": {"show": lit(False)}}],
            "categoryAxis": [{"properties": {"fontFamily": lit(FONTE), "fontSize": lit(10)}}]}
    if cor:
        objs["dataPoint"] = [{"properties": {"fill": color(cor)}}]
    return {"visualType": tipo, "query": q, "objects": objs, "visualContainerObjects": title_objs(titulo, sub), "drillFilterOtherVisuals": True}


def tabela(colunas, titulo, sub=None, filtro=None):
    projs = [proj(col(e, p), e, p) for e, p in colunas]
    v = {"visualType": "tableEx", "query": {"queryState": {"Values": {"projections": projs}}},
         "objects": {"grid": [{"properties": {"outlineColor": color("#E5E7EB"), "rowPadding": lit(4)}}],
                     "columnHeaders": [{"properties": {"fontFamily": lit(FONTE), "fontColor": color(ROXO_P), "bold": lit(True)}}],
                     "values": [{"properties": {"fontFamily": lit(FONTE), "fontSize": lit(10)}}]},
         "visualContainerObjects": title_objs(titulo, sub), "drillFilterOtherVisuals": True}
    extra = None
    if filtro:
        e, p, valores = filtro
        extra = {"filterConfig": {"filters": [{"name": name_id("flt", e, p), "field": col(e, p), "type": "Categorical", "filter": {
            "Version": 2, "From": [{"Name": "f", "Entity": e, "Type": 0}],
            "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": p}}],
                                            "Values": [[{"Literal": {"Value": "'" + x + "'"}}] for x in valores]}}}]}}]}}
    return v, extra


def navegador():
    return {"visualType": "pageNavigator", "objects": {}, "visualContainerObjects": limpo(), "drillFilterOtherVisuals": True}


def cabecalho(page, subtitulo=None):
    page.add("hdr_fundo", 0, 0, 1280, 60, textbox([(" ", ts(10, "#FFFFFF"))], fundo=ESCURO))
    page.add("hdr_marca", 24, 8, 380, 44, textbox([("Radar Legislativo  ", ts(15, "#FFFFFF", True)),
                                                    ("Bússola Pública · por Lucas Delfino", ts(9, "#CBD5E1"))]))
    page.add("hdr_nav", 560, 12, 700, 38, navegador())


# ---------- paginas ----------
def pagina_radar():
    p = Page("radar", "Radar", 1)
    cabecalho(p)
    sy = 68
    p.add("sl_periodo", 24, sy, 300, 64, slicer("dim_calendario", "semana_inicio", "Semana de apresentação", "g_periodo"))
    p.add("sl_tema", 340, sy, 250, 64, slicer("dim_temas_oficiais", "nome", "Tema", "g_tema"))
    p.add("sl_crit", 606, sy, 220, 64, slicer("fact_proposicoes", "nivel_criticidade", "Criticidade", "g_crit"))
    p.add("sl_partido", 842, sy, 250, 64, slicer("fact_proposicoes", "sigla_partido_autor", "Partido do autor", "g_partido"))
    ky, kw, kh, gap = 134, 296, 92, 16
    for i, (m, t) in enumerate([("Total proposicoes", "Proposições no período"), ("Proposicoes ALTO", "Criticidade ALTO"),
                                 ("Em urgencia", "Em regime de urgência"), ("Alertas enviados", "Alertas enviados ao Telegram")]):
        p.add(f"kpi{i}", 24 + i * (kw + gap), ky, kw, kh, card("fact_proposicoes", m, t))
    p.add("bar_tema", 24, 238, 470, 462, bars("clusteredBarChart", ("dim_temas_oficiais", "nome"), ("fact_proposicoes", "Total proposicoes"),
                                                "Proposições por tema", "classificação por IA, 10 temas fixos", cor=ROXO))
    t, extra = tabela([("fact_proposicoes", "proposicao"), ("fact_proposicoes", "tema_ia"), ("fact_proposicoes", "nivel_criticidade"),
                       ("fact_proposicoes", "resumo_executivo_ia")], "Mais críticas (criticidade ALTO)",
                      "resumo gerado por IA; o link do inteiro teor abre ao detalhar", ("fact_proposicoes", "nivel_criticidade", ["ALTO"]))
    p.add("tab_criticas", 510, 238, 746, 272, t, extra)
    p.add("bar_crit", 510, 526, 746, 174, bars("clusteredBarChart", ("fact_proposicoes", "nivel_criticidade"), ("fact_proposicoes", "Total proposicoes"),
                                                 "Distribuição de criticidade", "proposições por nível", cor=ROXO))
    return p


def linha(cat, valor, serie, titulo, sub=None):
    (ce, cp), (ve, vp), (se, sp) = cat, valor, serie
    q = {"queryState": {"Category": {"projections": [proj(col(ce, cp), ce, cp, True)]},
                        "Series": {"projections": [proj(col(se, sp), se, sp)]},
                        "Y": {"projections": [proj(meas(ve, vp), ve, vp)]}}}
    objs = {"legend": [{"properties": {"position": lit("Bottom"), "fontFamily": lit(FONTE), "fontSize": lit(9)}}],
            "categoryAxis": [{"properties": {"fontFamily": lit(FONTE), "fontSize": lit(9)}}],
            "valueAxis": [{"properties": {"fontFamily": lit(FONTE), "fontSize": lit(9)}}]}
    return {"visualType": "columnChart", "query": q, "objects": objs, "visualContainerObjects": title_objs(titulo, sub), "drillFilterOtherVisuals": True}


def nota(texto_titulo, linhas, fundo="#FFFFFF", tam=10):
    runs = [(texto_titulo + chr(10), ts(12, ESCURO, True))] + [(l + chr(10), ts(tam, "#374151")) for l in linhas]
    return textbox(runs, fundo=fundo)


def pagina_semanal():
    p = Page("semanal", "Evolução", 2)
    cabecalho(p)
    p.add("sl_tema", 24, 68, 300, 64, slicer("vw_volume_semanal_tema", "tema", "Tema", "g_tema_sem"))
    for i, (m, t) in enumerate([("Proposicoes na semana", "Proposições (período)"), ("Criticas na semana", "Criticidade ALTO"),
                                 ("Urgencias na semana", "Em urgência")]):
        p.add(f"kpi{i}", 340 + i * 304, 68, 288, 92, card("vw_volume_semanal_tema", m, t))
    p.add("linha", 24, 168, 1232, 360, linha(("vw_volume_semanal_tema", "semana"), ("vw_volume_semanal_tema", "Proposicoes na semana"),
                                             ("vw_volume_semanal_tema", "tema"), "Proposições por semana e tema",
                                             "volume apresentado à Câmara; fonte: API de dados abertos"))
    p.add("bar", 24, 544, 1232, 156, bars("clusteredColumnChart", ("vw_volume_semanal_tema", "semana"),
                                           ("vw_volume_semanal_tema", "Criticas na semana"), "Proposições de criticidade ALTO por semana", "total por semana", cor=ROXO_P, desc=False))
    return p


def pagina_partidos():
    p = Page("partidos", "Partidos", 3)
    cabecalho(p)
    p.add("sl_partido", 24, 68, 300, 64, slicer("vw_auditoria_ceap_deputados", "sigla_partido", "Partido", "g_partido_ceap"))
    p.add("sl_uf", 340, 68, 200, 64, slicer("vw_auditoria_ceap_deputados", "sigla_uf", "UF", "g_uf_ceap"))
    p.add("kpi0", 556, 68, 330, 92, card("vw_auditoria_ceap_deputados", "Gasto medio por deputado", "Gasto médio por deputado (CEAP)"))
    p.add("kpi1", 902, 68, 354, 92, card("vw_auditoria_ceap_deputados", "Gasto CEAP auditado", "Gasto CEAP no recorte"))
    p.add("bar", 24, 168, 600, 532, bars("clusteredBarChart", ("vw_auditoria_ceap_deputados", "sigla_partido"),
                                          ("vw_auditoria_ceap_deputados", "Gasto medio por deputado"), "Gasto médio por deputado, por partido",
                                          "valores por deputado: não favorece bancadas grandes", cor=ROXO))
    t, extra = tabela([("vw_auditoria_ceap_deputados", c) for c in ("nome", "sigla_partido", "sigla_uf", "total_liquido", "qtd_fornecedores")],
                      "Deputados no recorte", "ordem alfabética neutra; clique no cabeçalho para reordenar")
    p.add("tab", 640, 168, 616, 532, t, extra)
    return p


def pagina_ceap():
    p = Page("ceap", "CEAP", 4)
    cabecalho(p)
    p.add("sl_partido", 24, 68, 300, 64, slicer("vw_auditoria_ceap_deputados", "sigla_partido", "Partido", "g_partido_ceap"))
    p.add("sl_uf", 340, 68, 200, 64, slicer("vw_auditoria_ceap_deputados", "sigla_uf", "UF", "g_uf_ceap"))
    p.add("kpi0", 556, 68, 330, 92, card("vw_auditoria_ceap_deputados", "Deputados em atencao", "Deputados com sinal de atenção"))
    p.add("kpi1", 902, 68, 354, 92, card("vw_auditoria_ceap_deputados", "Concentracao maxima", "Maior concentração em um fornecedor"))
    t, extra = tabela([("vw_auditoria_ceap_deputados", c) for c in ("nome", "sigla_partido", "total_liquido", "maior_fornecedor",
                                                                    "pct_concentracao_fornecedor", "razao_vs_media")],
                      "Sinais de atenção na cota parlamentar", "sinal não é prova de irregularidade; confira o documento na fonte")
    extra = {"filterConfig": {"filters": [{"name": name_id("flt", "ceap", "atencao"), "field": col("vw_auditoria_ceap_deputados", "flag_atencao"),
                                           "type": "Categorical", "filter": {"Version": 2, "From": [{"Name": "f", "Entity": "vw_auditoria_ceap_deputados", "Type": 0}],
                                           "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": "flag_atencao"}}],
                                                                           "Values": [[{"Literal": {"Value": "true"}}]]}}}]}}]}}
    p.add("tab", 24, 168, 1232, 400, t, extra)
    p.add("aviso", 24, 584, 1232, 116, nota("Como ler", ["Concentração: parcela do gasto de um deputado que foi para um único fornecedor. Razão vs média: gasto do deputado dividido pela média do conjunto.",
                                                      "Estornos e glosas totais ficam fora dos totais. Um sinal de atenção pede conferência, não indica irregularidade."]))
    return p


def pagina_metodologia():
    p = Page("metodologia", "Sobre", 8)
    cabecalho(p)
    p.add("n1", 24, 76, 400, 300, nota("De onde vêm os dados", [
        "Fonte única: API de dados abertos da Câmara dos Deputados.", "Atualização: ingestão diária às 05h30.",
        "Votos nominais só existem em votações nominais; 18% dos registros chegam sem tipo de voto e nunca são contados como Sim, Não ou abstenção.",
        "Estornos da CEAP: 90 lançamentos ficam fora dos totais e são guardados à parte.", "Atualização por legislatura: 8.563 votações nominais e de plenário, 455 mil votos."], tam=11))
    p.add("n2", 440, 76, 400, 300, nota("Como cada indicador é calculado", [
        "Tema: IA compara a ementa com 10 temas fixos. Em amostra de 25, 15 estavam certos, 5 discutíveis e 5 errados.",
        "Resumo executivo: gerado por IA; sempre há link para o texto oficial.",
        "Criticidade: avaliação da IA mais regra fixa (urgência nunca fica em BAIXO). É sinal de atenção, não juízo de mérito.",
        "Comparações entre partidos usam valores por deputado.",
        "Sinal de atenção na CEAP: gasto acima de 2x a média, ou mais de 70% com um só fornecedor (com gasto de ao menos R$ 10 mil)."], tam=11))
    p.add("n3", 856, 76, 400, 300, nota("O que este painel não diz", [
        "Não avalia qualidade, mérito ou honestidade de parlamentar.", "Concentração de gasto não prova irregularidade.",
        "Muitas proposições não significam bom desempenho.", "Não recomenda voto nem ranqueia melhores e piores.",
        "Temas e resumos de IA podem errar: confira o texto oficial.", "Projeto independente; não é canal oficial da Câmara."], fundo="#FEF3F2", tam=11))
    return p


def dispersao(detalhe, x, y, legenda, titulo, sub=None, tamanho=None):
    (de, dp), (xe, xp), (ye, yp), (le, lp) = detalhe, x, y, legenda
    q = {"queryState": {"Category": {"projections": [proj(col(de, dp), de, dp, True)]},
                        "Series": {"projections": [proj(col(le, lp), le, lp)]},
                        "X": {"projections": [proj(meas_agg(xe, xp), xe, xp)]},
                        "Y": {"projections": [proj(meas_agg(ye, yp), ye, yp)]}}}
    if tamanho:
        q["queryState"].pop("Series", None)
        q["queryState"]["Size"] = {"projections": [proj(meas_agg(tamanho[0], tamanho[1], 0), tamanho[0], tamanho[1])]}
    objs = {"legend": [{"properties": {"show": lit(not tamanho), "position": lit("Right"), "fontFamily": lit(FONTE), "fontSize": lit(9)}}],
            "categoryLabels": [{"properties": {"show": lit(bool(tamanho)), "fontSize": lit(10), "fontFamily": lit(FONTE)}}],
            "categoryAxis": [{"properties": {"showAxisTitle": lit(False), "fontSize": lit(9)}}],
            "valueAxis": [{"properties": {"showAxisTitle": lit(False), "fontSize": lit(9)}}],
            "bubbles": [{"properties": {"bubbleSize": lit(4)}}]}
    return {"visualType": "scatterChart", "query": q, "objects": objs, "visualContainerObjects": title_objs(titulo, sub), "drillFilterOtherVisuals": True}


def pagina_ficha():
    p = Page("ficha", "Ficha", 5)
    cabecalho(p)
    p.add("sl_dep", 24, 68, 420, 64, slicer("dim_deputados", "nome", "Parlamentar (escolha um; sem escolha, mostra o total)", "g_dep", unico=True))
    ks = [("vw_fidelidade_deputado", "Fidelidade ao partido", "Fidelidade ao partido"), ("vw_fidelidade_deputado", "Governismo (deputado)", "Alinhamento ao Governo"),
          ("vw_fidelidade_deputado", "Votos registrados", "Votos registrados"), ("vw_auditoria_ceap_deputados", "Gasto CEAP auditado", "Gasto na cota (CEAP)")]
    for i, (e, m, t) in enumerate(ks):
        p.add(f"kpi{i}", 460 + i * 200, 68, 188, 92, card(e, m, t))
    p.add("bar_tipo", 24, 168, 620, 380, bars("clusteredBarChart", ("fact_despesas", "tipo_despesa"), ("fact_despesas", "Gasto CEAP"),
                                               "Onde o parlamentar gasta a cota", "por tipo de despesa", cor=ROXO))
    p.add("bar_mes", 660, 168, 596, 380, bars("clusteredColumnChart", ("fact_despesas", "mes"), ("fact_despesas", "Gasto CEAP"),
                                               "Gasto por mês", "R$ por mês de 2026", desc=False, cor=ROXO_P))
    p.add("aviso", 24, 564, 1232, 136, nota("Como ler a ficha", [
        "Fidelidade: votos Sim/Não iguais à orientação do partido (ou do bloco/federação), só nas votações em que houve orientação.",
        "Alinhamento ao Governo: votos Sim/Não iguais à orientação do Governo. Os dois números descrevem votos, não qualidade do mandato.",
        "Os mesmos indicadores e a mesma ordem valem para todos os parlamentares."]))
    return p


def pagina_comparador():
    p = Page("comparador", "Comparar", 6)
    cabecalho(p)
    p.add("sl_a", 24, 68, 300, 64, slicer("Partido A", "Partido A", "Partido A", "g_pa", unico=True))
    p.add("sl_b", 340, 68, 300, 64, slicer("Partido B", "Partido B", "Partido B", "g_pb", unico=True))
    mets = [("governismo", "Alinhamento ao Governo"), ("coesao", "Coesão (índice de Rice; 1 = vota unido)"),
            ("fidelidade media", "Fidelidade à orientação do partido"), ("gasto medio CEAP", "Gasto médio por deputado (CEAP)"), ("deputados", "Deputados com voto no mapa")]
    for i, (m, t) in enumerate(mets):
        y = 130 + i * 114
        p.add(f"a{i}", 24, y, 600, 100, card("Medidas comparador", f"A {m}", "A · " + t))
        p.add(f"b{i}", 656, y, 600, 100, card("Medidas comparador", f"B {m}", "B · " + t))
    return p


def pagina_mapa():
    p = Page("mapa", "Mapa", 7)
    cabecalho(p)
    p.add("kpi0", 24, 68, 300, 92, card("dim_mapa_deputados", "Deputados no mapa", "Deputados no mapa"))
    p.add("mapa", 24, 168, 820, 532, dispersao(("vw_mapa_partidos", "sigla_partido"), ("vw_mapa_partidos", "x"), ("vw_mapa_partidos", "y"),
                                              ("vw_mapa_partidos", "sigla_partido"), "Quem vota parecido com quem",
                                              "cada bolha é um partido (tamanho = nº de deputados); mais perto = padrão de voto mais parecido",
                                              tamanho=("vw_mapa_partidos", "deputados")))
    p.add("bar_rice", 860, 168, 396, 340, bars("clusteredBarChart", ("vw_coesao_partido", "sigla_partido"), ("vw_coesao_partido", "Coesao (indice de Rice)"),
                                                "Coesão do partido", "1 = todos votam igual", cor=ROXO))
    p.add("aviso", 860, 520, 396, 180, nota("Como ler", [
        "Mede semelhança de voto, não ideologia. A posição dos eixos não indica esquerda ou direita.",
        "Só entram parlamentares presentes em pelo menos 30% das votações nominais."]))
    return p


PAGES = [pagina_radar, pagina_semanal, pagina_partidos, pagina_ceap, pagina_ficha, pagina_comparador, pagina_mapa, pagina_metodologia]


# ---------- escrita ----------
def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    # tema
    tdir = REP / "StaticResources" / "RegisteredResources"
    write(tdir / "LucasDelfino.json", THEME)
    rep = json.loads((DEF / "report.json").read_text(encoding="utf-8"))
    rep["themeCollection"]["customTheme"] = {"name": "LucasDelfino.json", "reportVersionAtImport": rep["themeCollection"]["baseTheme"]["reportVersionAtImport"],
                                             "type": "RegisteredResources"}
    pk = [r for r in rep["resourcePackages"] if r["name"] != "RegisteredResources"]
    pk.append({"name": "RegisteredResources", "type": "RegisteredResources",
               "items": [{"name": "LucasDelfino.json", "path": "LucasDelfino.json", "type": "CustomTheme"}]})
    rep["resourcePackages"] = pk
    write(DEF / "report.json", rep)
    # paginas (limpa as antigas)
    pdir = DEF / "pages"
    if pdir.exists():
        shutil.rmtree(pdir)
    pages = [f() for f in PAGES]
    for pg in pages:
        write(pdir / pg.id / "page.json", {
            "$schema": f"{SCHEMA}/page/2.1.0/schema.json", "name": pg.id, "displayName": pg.titulo, "displayOption": "FitToPage",
            "height": 720, "width": 1280,
            "objects": {"background": [{"properties": {"color": color(CLARO), "transparency": lit(0)}}]}})
        for vid, v in pg.visuals:
            write(pdir / pg.id / "visuals" / vid / "visual.json", v)
    write(pdir / "pages.json", {"$schema": f"{SCHEMA}/pagesMetadata/1.1.0/schema.json",
                                "pageOrder": [p.id for p in pages], "activePageName": pages[0].id})
    print(f"relatorio gerado: {len(pages)} pagina(s), {sum(len(p.visuals) for p in pages)} visuais")


if __name__ == "__main__":
    main()
