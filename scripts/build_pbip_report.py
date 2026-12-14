"""Gera o RELATORIO do Power BI (PBIR): 8 paginas 1280x720 com cabecalho, navegacao, filtros, graficos nativos e paineis HTML.
Graficos sao visuais nativos. Cartoes, tabelas e textos sao medidas de scripts/build_pbip_html.py (rodar antes), mostradas como imagem.
Uso: python scripts/build_pbip_report.py   (com o Power BI Desktop fechado; depois reabra powerbi/Radar Legislativo.pbip)
Fonte: variavel RADAR_FONTE (padrao Poppins, que precisa estar instalada no computador que abre o relatorio)."""
import hashlib
import json
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REP = ROOT / "powerbi" / "Radar Legislativo.Report"
DEF = REP / "definition"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"

# ---------- identidade ----------
ROXO, ROXO_P, LILAS, ESCURO, CLARO, CINZA, CIANO = "#7C3AED", "#5B21B6", "#A78BFA", "#0F0F1A", "#F8F8FB", "#94A3B8", "#22D3EE"
CIANO_T = "#0E7490"      # ciano escuro: legivel como texto
FUNDO_PAG = "#ECE9F4"     # lilas-acinzentado: faz os cartoes brancos se destacarem
VERM_E = "#912018"
VERM, AMBAR, CINZA_F = "#B42318", "#F59E0B", "#D0D5DD"   # cores funcionais (criticidade)
FONTE = os.environ.get("RADAR_FONTE", "Poppins")

PALETA = [ROXO_P, ROXO, LILAS, CIANO, CIANO_T, "#475569", "#C4B5FD", "#67E8F9", CINZA, ESCURO]
THEME = {
    "name": "Lucas Delfino",
    "dataColors": PALETA,
    "background": "#FFFFFF", "foreground": ESCURO, "tableAccent": ROXO,
    "good": "#16A34A", "neutral": AMBAR, "bad": VERM,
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


def proj(field, entity, prop, active=None):
    p = {"field": field, "queryRef": f"{entity}.{prop}", "nativeQueryRef": prop}
    if active is not None:
        p["active"] = active
    return p


def name_id(*parts):
    return hashlib.md5("/".join(parts).encode()).hexdigest()[:20]


class Page:
    def __init__(self, key, titulo):
        self.key, self.titulo = key, titulo
        self.id = name_id("page", key)
        self.visuals = []
        self.z = 0

    def add(self, nome, x, y, w, h, visual, extra=None):
        self.z += 1
        vid = name_id(self.key, nome)
        self.visuals.append((vid, {"$schema": f"{SCHEMA}/visualContainer/2.13.0/schema.json", "name": vid,
                                   "position": {"x": x, "y": y, "z": self.z, "height": h, "width": w, "tabOrder": self.z}, "visual": visual, **(extra or {})}))


# ---------- visuais ----------
SEM_PADDING = [{"properties": {"top": lit(0), "bottom": lit(0), "left": lit(0), "right": lit(0)}}]
CINZA_T = "#5B6472"
HTML = "Medidas HTML"


def limpo(fundo=None, borda=None):
    bg = {"show": lit(True), "color": color(fundo), "transparency": lit(0)} if fundo else {"show": lit(False)}
    bd = {"show": lit(True), "color": color(borda), "radius": lit(8)} if borda else {"show": lit(False)}
    return {"background": [{"properties": bg}], "border": [{"properties": bd}], "title": [{"properties": {"show": lit(False)}}]}


def textbox(txt, tam=9, cor=CINZA_T, fundo=None, borda=None, align="left", bold=False):
    estilo = {"fontFamily": FONTE, "fontSize": f"{tam}pt", "color": cor}
    if bold:
        estilo["fontWeight"] = "bold"
    paragrafos = [{"textRuns": [{"value": txt, "textStyle": estilo}], "horizontalTextAlignment": align}]
    return {"visualType": "textbox", "drillFilterOtherVisuals": True, "objects": {"general": [{"properties": {"paragraphs": paragrafos}}]},
            "visualContainerObjects": limpo(fundo, borda)}


def painel(page, nome, x, y, w, h, medida):
    """Imagem ligada a uma medida (SVG com o HTML do painel, ou URL de foto)."""
    page.add(nome, x, y, w, h, {"visualType": "image", "drillFilterOtherVisuals": True,
             "objects": {"image": [{"properties": {"sourceType": lit("imageUrl"), "sourceUrl": {"expr": meas(HTML, medida)}}}],
                         "imageScaling": [{"properties": {"imageScalingType": lit("Fit")}}]},
             "visualContainerObjects": {**limpo(), "padding": SEM_PADDING}})


def slicer(entity, prop, sync, unico=False, inicial=None, busca=False):
    """Lista suspensa sem titulo nem cabecalho; o rotulo fica no proprio chip.
    unico: escolha obrigatoria de um item. Senao: varios, com "Selecionar tudo". busca: caixa para procurar pelo nome."""
    selecao = {"singleSelect": lit(unico), "strictSingleSelect": lit(unico), "selectAllCheckboxEnabled": lit(not unico)}
    geral = {}
    if busca:
        geral["selfFilterEnabled"] = lit(True)
    if inicial:
        geral["filter"] = {"filter": {"Version": 2, "From": [{"Name": "s", "Entity": entity, "Type": 0}],
            "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": prop}}],
                                            "Values": [[{"Literal": {"Value": "'" + inicial + "'"}}]]}}}]}}
    objs = {"data": [{"properties": {"mode": lit("Dropdown")}}], "selection": [{"properties": selecao}],
            "header": [{"properties": {"show": lit(False)}}],
            "items": [{"properties": {"fontFamily": lit(FONTE), "textSize": lit(9), "fontColor": color(ESCURO)}}]}
    if geral:
        objs["general"] = [{"properties": geral}]
    return {"visualType": "slicer", "query": {"queryState": {"Values": {"projections": [proj(col(entity, prop), entity, prop, True)]}}},
            "objects": objs, "visualContainerObjects": {**limpo(), "padding": SEM_PADDING},
            "syncGroup": {"groupName": sync, "fieldChanges": True, "filterChanges": True}, "drillFilterOtherVisuals": True}


def filtro_categorico(entity, prop, valor):
    return {"filterConfig": {"filters": [{"name": name_id("flt", entity, prop), "field": col(entity, prop), "type": "Categorical", "filter": {
        "Version": 2, "From": [{"Name": "f", "Entity": entity, "Type": 0}],
        "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": prop}}],
                                        "Values": [[{"Literal": {"Value": "'" + valor + "'"}}]]}}}]}}]}}


def sem_vazio(entity, prop):
    """Filtro do visual que tira o item em branco da lista."""
    f = filtro_categorico(entity, prop, "x")
    cond = f["filterConfig"]["filters"][0]["filter"]["Where"][0]["Condition"]
    cond["In"]["Values"] = [[{"Literal": {"Value": "null"}}]]
    f["filterConfig"]["filters"][0]["filter"]["Where"][0]["Condition"] = {"Not": {"Expression": dict(cond)}}
    return f


def chip(page, nome, x, rotulo, w_rotulo, w, extra=None, **kw):
    page.add(nome + "_rt", x + 4, 82, w_rotulo, 30, textbox(rotulo))  # sem caixa externa; rotulo na linha do valor
    page.add(nome, x + w_rotulo, 72, w - w_rotulo - 4, 32, slicer(**kw), extra)


def nota_direita(page, x, txt):
    page.add("nota_filtros", x, 76, 1256 - x, 28, textbox(txt, 8, align="right"))


# ---------- graficos nativos ----------
def texto_f(tam, cor):
    return {"fontFamily": lit(FONTE), "fontSize": lit(tam), "color": color(cor)}


def moldura(titulo, sub):
    """Cartao branco arredondado, com titulo e subtitulo, no mesmo padrao dos paineis HTML."""
    return {"title": [{"properties": {"show": lit(True), "text": lit(titulo), "fontFamily": lit(FONTE), "fontSize": lit(11), "bold": lit(True),
                                      "fontColor": color("#1F2937")}}],
            "subTitle": [{"properties": {"show": lit(True), "text": lit(sub), "fontFamily": lit(FONTE), "fontSize": lit(8),
                                         "fontColor": color(CINZA_T)}}],
            "background": [{"properties": {"show": lit(True), "color": color("#FFFFFF"), "transparency": lit(0)}}],
            "border": [{"properties": {"show": lit(True), "color": color("#FFFFFF"), "radius": lit(10)}}],
            "padding": [{"properties": {"top": lit(10), "bottom": lit(10), "left": lit(14), "right": lit(14)}}]}


def medida_proj(m):
    pj = proj(meas(m[0], m[1]), m[0], m[1])
    pj["displayName"] = m[2]
    return pj


def barras(tipo, categoria, series, titulo, sub, dicas=(), ordem=None, legenda=False, margem=40, unidade=None, cor_rotulo="#1F2937"):
    """series: [(entidade, medida, rotulo, cor)]; dicas: [(entidade, medida, rotulo)]; ordem: (campo, direcao)."""
    q = {"queryState": {"Y": {"projections": [medida_proj(s) for s in series]}}}
    if categoria:
        q["queryState"]["Category"] = {"projections": [proj(col(*categoria), categoria[0], categoria[1], True)]}
    if dicas:
        q["queryState"]["Tooltips"] = {"projections": [medida_proj(d) for d in dicas]}
    campo, direcao = ordem or (meas(series[0][0], series[0][1]), "Descending")
    q["sortDefinition"] = {"sort": [{"field": campo, "direction": direcao}], "isDefaultSort": True}
    cores = ([{"properties": {"fill": color(series[0][3])}}] if len(series) == 1 else
             [{"properties": {"fill": color(c)}, "selector": {"metadata": f"{e}.{m}"}} for e, m, _, c in series])
    rotulos = texto_f(9, cor_rotulo)
    rotulos["show"] = lit(True)
    if unidade:
        rotulos["labelDisplayUnits"] = lit(unidade)
    objs = {"legend": [{"properties": {"show": lit(legenda), "position": lit("Top"), "showTitle": lit(False), "fontFamily": lit(FONTE), "fontSize": lit(9)}}],
            "labels": [{"properties": rotulos}], "dataPoint": cores,
            "valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False)}}],
            "categoryAxis": [{"properties": {"fontFamily": lit(FONTE), "fontSize": lit(9), "showAxisTitle": lit(False), "gridlineShow": lit(False),
                                             "maxMarginFactor": lit(margem), "labelColor": color("#374151")}}]}
    return {"visualType": tipo, "query": q, "objects": objs, "visualContainerObjects": moldura(titulo, sub), "drillFilterOtherVisuals": True}


def colunas_semana(titulo, sub):
    semana, grupo = ("dim_calendario", "semana_rotulo"), (F, "tema_grupo")
    q = {"queryState": {"Category": {"projections": [proj(col(*semana), semana[0], semana[1], True)]},
                        "Series": {"projections": [proj(col(*grupo), grupo[0], grupo[1])]},
                        "Y": {"projections": [medida_proj((F, "Total proposicoes", "Proposições"))]}},
         "sortDefinition": {"sort": [{"field": col(*semana), "direction": "Ascending"}], "isDefaultSort": True}}
    cores = {"Segurança Pública": ROXO_P, "Tributário & Fiscal": ROXO, "Meio Ambiente & Saneamento": LILAS, "Saúde": CIANO, "Outros": "#C7CCD4"}
    objs = {"legend": [{"properties": {"show": lit(True), "position": lit("Top"), "showTitle": lit(False), "fontFamily": lit(FONTE), "fontSize": lit(9)}}],
            "categoryAxis": [{"properties": {"fontFamily": lit(FONTE), "fontSize": lit(9), "showAxisTitle": lit(False), "gridlineShow": lit(False)}}],
            "valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False)}}],
            "totalLabels": [{"properties": {"show": lit(True), "fontFamily": lit(FONTE), "fontSize": lit(10)}}],
            "labels": [{"properties": {"show": lit(True), "fontFamily": lit(FONTE), "fontSize": lit(9), "color": color("#FFFFFF")}}],
            "dataPoint": [{"properties": {"fill": color(c)}, "selector": {"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0,
                          "Left": col(*grupo), "Right": {"Literal": {"Value": "'" + k + "'"}}}}}]}} for k, c in cores.items()]}
    return {"visualType": "columnChart", "query": q, "objects": objs, "visualContainerObjects": moldura(titulo, sub), "drillFilterOtherVisuals": True}


# Uma cor por partido, em ordem alfabetica, sem relacao com as cores oficiais das legendas: so servem para distinguir.
CORES_PARTIDO = {
    "AVANTE": "#4E79A7", "CIDADANIA": "#9C755F", "MDB": "#F28E2B", "MISSÃO": "#BAB0AC", "NOVO": "#59A14F", "PATRIOTA": "#8CD17D",
    "PCdoB": "#B07AA1", "PDT": "#76B7B2", "PL": "#B6992D", "PODE": "#D37295", "PP": "#499894", "PRD": "#A0CBE8",
    "PSB": "#E15759", "PSD": "#7C3AED", "PSDB": "#FFBE7D", "PSOL": "#86BCB6", "PT": "#1F6FB2", "PV": "#C44E8A",
    "REPUBLICANOS": "#8C6D31", "SOLIDARIEDADE": "#6B6ECF", "UNIÃO": "#D4A6C8", "PSC": "#79706E", "PROS": "#FF9D9A",
    "PTB": "#A5A5A5", "REDE": "#2CA58D", "PMB": "#C7B42C", "SEM PARTIDO": "#CBD5E1",
}


def cores_por_partido(entidade):
    return [{"properties": {"fill": color(c)}, "selector": {"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0,
             "Left": col(entidade, "sigla_partido"), "Right": {"Literal": {"Value": "'" + k + "'"}}}}}]}} for k, c in CORES_PARTIDO.items()]


def bolhas(titulo, sub, tamanho_bolha=-20):
    """Mapa de partidos nativo: uma cor por partido; ao passar o mouse aparecem os indicadores de cada um."""
    V = "vw_mapa_partidos"

    def soma(campo, rotulo, funcao=0):
        pj = proj({"Aggregation": {"Expression": col(V, campo), "Function": funcao}}, V, campo)
        pj["displayName"] = rotulo
        return pj

    q = {"queryState": {"Category": {"projections": [proj(col(V, "sigla_partido"), V, "sigla_partido", True)]},
                        "Series": {"projections": [proj(col(V, "sigla_partido"), V, "sigla_partido")]},
                        "X": {"projections": [soma("x", "Eixo 1")]}, "Y": {"projections": [soma("y", "Eixo 2")]},
                        "Size": {"projections": [medida_proj((MP, "Mapa deputados", "Deputados"))]},
                        "Tooltips": {"projections": [medida_proj((MP, "Mapa coesao", "Coesão (Rice)")),
                                                     medida_proj((MP, "Mapa governismo", "Alinhamento ao Governo")),
                                                     medida_proj((MP, "Mapa fidelidade", "Fidelidade à orientação")),
                                                     medida_proj((MP, "Mapa proposicoes", "Proposições no período"))]}}}
    eixo = {"show": lit(False), "gridlineShow": lit(False), "showAxisTitle": lit(False)}
    objs = {"legend": [{"properties": {"show": lit(False)}}], "categoryAxis": [{"properties": eixo}], "valueAxis": [{"properties": eixo}],
            "categoryLabels": [{"properties": {"show": lit(True), "fontSize": lit(9), "fontFamily": lit(FONTE)}}],
            "bubbles": [{"properties": {"bubbleSize": lit(tamanho_bolha)}}], "dataPoint": cores_por_partido(V)}
    return {"visualType": "scatterChart", "query": q, "objects": objs, "visualContainerObjects": moldura(titulo, sub), "drillFilterOtherVisuals": True}


def faixa_central():
    V = "vw_mapa_partidos"
    x = {"Column": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": "x"}}
    lado = lambda tipo, valor: {"Comparison": {"ComparisonKind": tipo, "Left": x, "Right": {"Literal": {"Value": valor}}}}
    return {"filterConfig": {"filters": [{"name": name_id("flt", "centro", "x"), "field": col(V, "x"), "type": "Advanced", "filter": {
        "Version": 2, "From": [{"Name": "m", "Entity": V, "Type": 0}],
        "Where": [{"Condition": {"And": {"Left": lado(2, "-5D"), "Right": lado(4, "5D")}}}]}}]}}


def navegador():
    estados = [("default", ESCURO, "#CBD5E1"), ("hover", "#2A2A3C", "#FFFFFF"), ("selected", "#FFFFFF", ESCURO)]
    return {"visualType": "pageNavigator", "drillFilterOtherVisuals": True, "visualContainerObjects": limpo(), "objects": {
        "fill": [{"properties": {"show": lit(True), "fillColor": color(f), "transparency": lit(0)}, "selector": {"id": i}} for i, f, _ in estados],
        "text": [{"properties": {"fontFamily": lit(FONTE), "fontSize": lit(8), "fontColor": color(c), "bold": lit(i == "selected")}, "selector": {"id": i}}
                 for i, _, c in estados],
        "outline": [{"properties": {"show": lit(False)}}]}}


def cabecalho(page):
    page.add("hdr_fundo", 0, 0, 1280, 60, textbox(" ", 10, "#FFFFFF", ESCURO))
    marca = textbox("Radar Legislativo  ", 13, "#FFFFFF", bold=True)
    marca["objects"]["general"][0]["properties"]["paragraphs"][0]["textRuns"].append(
        {"value": "Bússola Pública · por Lucas Delfino", "textStyle": {"fontFamily": FONTE, "fontSize": "8pt", "color": "#CBD5E1"}})
    page.add("hdr_marca", 12, 12, 370, 40, marca)
    page.add("hdr_linha", 0, 60, 1280, 3, textbox(" ", 2, CIANO, CIANO))
    page.add("hdr_nav", 384, 12, 884, 38, navegador())


# ---------- paginas (layout do projeto de design "Painel Radar Legislativo") ----------
F, DEP, TEMA = "fact_proposicoes", "dim_deputados", "dim_temas_oficiais"
MP, MV, RK, DESP = "Medidas painel", "Medidas visuais", "vw_ranking_partidos_votacoes", "fact_despesas"


def nova(key, titulo):
    p = Page(key, titulo)
    cabecalho(p)
    return p


def filtros_proposicoes(p, criticidade=True, partido=False):
    chip(p, "sl_periodo", 24, "Semana", 56, 190, entity="dim_calendario", prop="semana_periodo", sync="g_periodo",
         extra=filtro_categorico("dim_calendario", "semana_com_dados", "sim"))
    chip(p, "sl_tema", 224, "Tema", 44, 260, entity=TEMA, prop="nome", sync="g_tema", busca=True)
    if criticidade:
        chip(p, "sl_crit", 494, "Criticidade", 74, 200, entity=F, prop="nivel_criticidade", sync="g_crit")
    if partido:
        chip(p, "sl_partido", 704, "Partido do autor", 104, 240, entity=F, prop="sigla_partido_autor", sync="g_partido", busca=True)


TOTAL_DICA = [(F, "Total proposicoes", "Proposições"), (F, "Proposicoes ALTO", "Criticidade ALTO"), (F, "Em urgencia", "Em urgência")]


def temas_empilhado(titulo, sub):
    return barras("barChart", (TEMA, "nome"), [(MP, "Qtd demais", "Demais", ROXO), (MV, "Qtd ALTO", "Criticidade ALTO", VERM)], titulo, sub,
                  dicas=TOTAL_DICA, ordem=(meas(F, "Total proposicoes"), "Descending"), margem=42, cor_rotulo="#FFFFFF")


def pagina_radar():
    p = nova("radar", "Radar")
    filtros_proposicoes(p, partido=True)
    nota_direita(p, 954, "Filtros valem para a página inteira")
    painel(p, "kpis", 24, 118, 1232, 88, "HTML Radar KPIs")
    p.add("temas", 24, 220, 470, 488, temas_empilhado("Proposições por tema", "número: demais proposições · em vermelho, criticidade ALTO"))
    painel(p, "criticas", 510, 220, 746, 316, "HTML Radar Criticas")
    distribuicao = barras("hundredPercentStackedBarChart", (F, "todas"),
          [(MV, "Qtd ALTO", "ALTO", VERM), (MV, "Qtd MEDIO", "MÉDIO", AMBAR), (MV, "Qtd BAIXO", "BAIXO", "#C4C9D4")],
          "Distribuição de criticidade", "", legenda=True, margem=12, cor_rotulo="#1F2937")
    distribuicao["objects"]["categoryAxis"] = [{"properties": {"show": lit(False)}}]
    # subtitulo dinamico: quantidade e percentual de cada nivel, sempre visiveis
    sub_d = distribuicao["visualContainerObjects"]["subTitle"][0]["properties"]
    sub_d["text"] = {"expr": {"Measure": {"Expression": {"SourceRef": {"Entity": MV}}, "Property": "Rotulo criticidade"}}}
    sub_d["fontSize"], sub_d["fontColor"] = lit(10), color("#1F2937")
    p.add("distribuicao", 510, 548, 746, 160, distribuicao)
    return p


def pagina_semanal():
    p = nova("semanal", "Evolução")
    filtros_proposicoes(p)
    nota_direita(p, 704, "Clique numa coluna ou na legenda para filtrar")
    p.add("semanas", 24, 118, 836, 520, colunas_semana("Proposições por semana, empilhadas por tema",
                                                       "semana indicada pela segunda-feira · 4 temas maiores + Outros"))
    p.add("aviso", 24, 646, 836, 62, textbox("A primeira e a última semana podem estar incompletas (os dados não começam nem terminam numa segunda-feira). "
                                             "Uma coluna menor nas pontas não significa, sozinha, queda real de volume.", 9, "#374151", "#FFFFFF", "#E5E7EB"))
    painel(p, "matriz", 876, 118, 380, 590, "HTML Matriz")
    return p


def pagina_partidos():
    p = nova("partidos", "Partidos")
    filtros_proposicoes(p, criticidade=False)
    nota_direita(p, 494, "Semana e Tema filtram as proposições; os votos nominais são da legislatura inteira")
    painel(p, "kpis", 24, 118, 1232, 88, "HTML Partidos KPIs")
    p.add("proposicoes", 24, 220, 400, 488, barras("clusteredBarChart", (RK, "sigla_partido"),
          [(MP, "Proposicoes (8 maiores)", "Proposições", ROXO_P)], "Proposições apresentadas por partido", "8 partidos que mais propõem",
          dicas=[(MP, "Votos nominais (partidos)", "Votos nominais")], margem=30))
    p.add("votos", 440, 220, 400, 488, barras("clusteredBarChart", (RK, "sigla_partido"), [(MP, "Votos (8 maiores)", "Votos nominais", ROXO)],
          "Votos nominais por partido", "mesmos 8 partidos · o total reflete o tamanho da bancada",
          dicas=[(MP, "Proposicoes do partido", "Proposições no período")], margem=30))
    painel(p, "deputados", 856, 220, 400, 488, "HTML Partidos Deputados")
    return p


def cota_por_tipo(titulo, sub, cor, unidade=None):
    return barras("clusteredBarChart", (DESP, "tipo_curto"), [(MP, "Gasto CEAP (6 maiores tipos)", "Gasto líquido", cor)], titulo, sub,
                  dicas=[(DESP, "Documentos CEAP", "Documentos")], margem=48, unidade=unidade)


def pagina_ceap():
    p = nova("ceap", "CEAP")
    chip(p, "sl_partido", 24, "Partido", 56, 240, entity=DEP, prop="sigla_partido", sync="g_partido_ceap", busca=True)
    chip(p, "sl_uf", 274, "UF", 32, 160, entity=DEP, prop="sigla_uf", sync="g_uf_ceap", busca=True)
    nota_direita(p, 450, "Valores líquidos · estornos ficam fora dos totais")
    painel(p, "kpis", 24, 118, 1232, 88, "HTML CEAP KPIs")
    p.add("tipos", 24, 220, 470, 488, cota_por_tipo("Gasto por tipo de despesa", "6 maiores tipos · gasto líquido", ROXO))
    painel(p, "maiores", 510, 220, 746, 488, "HTML CEAP Maiores")
    return p


def pagina_ficha():
    p = nova("ficha", "Ficha")
    painel(p, "foto", 24, 68, 52, 66, "HTML Ficha Foto")
    painel(p, "nome", 90, 68, 740, 62, "HTML Ficha Nome")
    chip(p, "sl_dep", 856, "Parlamentar", 84, 400, extra=sem_vazio(DEP, "nome"), entity=DEP, prop="nome", sync="g_dep", unico=True, busca=True,
         inicial="Rubens Pereira Júnior")
    painel(p, "kpis", 24, 142, 1232, 84, "HTML Ficha KPIs")
    p.add("perfil", 24, 240, 400, 450, barras("clusteredBarChart", (TEMA, "nome"), [(F, "Total proposicoes", "Proposições", ROXO)],
          "Perfil temático", "proposições de autoria por tema (IA)", dicas=TOTAL_DICA[1:], margem=45))
    p.add("cota", 440, 240, 400, 336, cota_por_tipo("Cota parlamentar (CEAP)", "6 maiores tipos de despesa", ROXO_P, 1000))
    painel(p, "caixas", 440, 590, 400, 100, "HTML Ficha Caixas")
    painel(p, "recentes", 856, 240, 400, 450, "HTML Ficha Recentes")
    p.add("fonte", 20, 692, 1236, 26, textbox("Fonte: Câmara dos Deputados, dados abertos. Tema e resumo são gerados por IA e podem conter erros. "
                                              "Concentração alta não prova irregularidade; os números não medem a qualidade do mandato.", 8))
    return p


def pagina_comparador():
    p = nova("comparador", "Comparar")
    chip(p, "sl_a", 24, "Partido A (roxo)", 108, 260, entity="Partido A", prop="Partido A", sync="g_pa", unico=True, busca=True, inicial="PT")
    chip(p, "sl_b", 296, "Partido B (ciano)", 108, 260, entity="Partido B", prop="Partido B", sync="g_pb", unico=True, busca=True, inicial="PL")
    nota_direita(p, 570, "Escolha os dois partidos. As cores só identificam os lados; não são cores partidárias.")
    painel(p, "indicadores", 24, 118, 700, 590, "HTML Comparador Indicadores")
    for letra, y, cor in (("A", 118, ROXO), ("B", 418, CIANO)):
        p.add(f"perfil_{letra}", 740, y, 516, 290, barras("clusteredBarChart", (TEMA, "nome"), [(MP, f"{letra} pct tema", "% das proposições", cor)],
              f"Perfil temático · Partido {letra}", "% das proposições do partido no período", margem=40))
    return p


def pagina_mapa():
    p = nova("mapa", "Mapa")
    p.add("banner", 24, 70, 480, 36, textbox("Semelhança de voto nas votações nominais da legislatura.", 9, CIANO_T, "#FFF7E6", "#F5D58A", bold=True))
    nota_direita(p, 520, "Passe o mouse sobre um partido para ver os indicadores (só entram deputados com ao menos 30% de presença)")
    p.add("mapa", 24, 118, 560, 590, bolhas("Quem vota parecido com quem", "quanto mais perto, mais parecido o voto · bolha = nº de deputados"))
    p.add("centro", 600, 118, 340, 590, bolhas("Ampliação do centro", "mesmos dados, só o trecho central", -15), faixa_central())
    coesao = barras("clusteredBarChart", ("vw_coesao_partido", "sigla_partido"),
          [("vw_coesao_partido", "Coesao (indice de Rice)", "Coesão (Rice)", ROXO_P)], "Coesão interna dos partidos", "1 = todos votam igual",
          dicas=[("vw_coesao_partido", "Governismo (partido)", "Alinhamento ao Governo (%)")], margem=35)
    coesao["objects"]["dataPoint"] = cores_por_partido("vw_coesao_partido")
    p.add("coesao", 956, 118, 300, 470, coesao)
    p.add("aviso", 956, 598, 300, 110, textbox("Como ler: bolhas próximas votaram de forma parecida. Mede semelhança de voto, não ideologia; "
                                               "a posição nos eixos não indica esquerda ou direita.", 9, "#374151", "#FFFFFF", "#E5E7EB"))
    return p


def pagina_metodologia():
    p = nova("metodologia", "Sobre")
    painel(p, "sobre", 24, 76, 1232, 630, "HTML Sobre")
    return p


PAGES = [pagina_radar, pagina_semanal, pagina_partidos, pagina_ceap, pagina_ficha, pagina_comparador, pagina_mapa, pagina_metodologia]


# ---------- escrita ----------
def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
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
    pdir = DEF / "pages"
    for d in (pdir, DEF / "bookmarks"):
        if d.exists():
            shutil.rmtree(d)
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
