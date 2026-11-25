"""Gera o RELATORIO do Power BI (PBIR) a partir de especificacoes simples: tema da identidade Lucas Delfino,
paginas 1280x720, visuais nativos ligados ao modelo semantico, formatacao condicional (medidas de cor) e
painel de filtros retratil (bookmarks).
Uso: python scripts/build_pbip_report.py   (depois reabra powerbi/Radar Legislativo.pbip no Power BI Desktop)
     python scripts/build_pbip_report.py --publico   (versao para publicar na web: sem as paginas CEAP e Ficha e sem a lista de deputados,
     gerada em powerbi_publico/ e ligada ao mesmo modelo semantico; a versao completa em powerbi/ nao muda)
Fonte: variavel RADAR_FONTE (padrao Poppins, que precisa estar instalada no computador que abre o relatorio; sem ela use RADAR_FONTE="Segoe UI")."""
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REP = ROOT / "powerbi" / "Radar Legislativo.Report"
DEF = REP / "definition"
PUBLICO = "--publico" in sys.argv   # versao sem deputados individuais
REP_COMPLETO = REP
if PUBLICO:
    REP = ROOT / "powerbi_publico" / "Radar Legislativo.Report"
    DEF = REP / "definition"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"

# ---------- identidade ----------
ROXO, ROXO_P, LILAS, ESCURO, CLARO, CINZA, CIANO = "#7C3AED", "#5B21B6", "#A78BFA", "#0F0F1A", "#F8F8FB", "#94A3B8", "#22D3EE"
CIANO_T = "#0E7490"      # ciano escuro: legivel como texto
FUNDO_PAG = "#ECE9F4"     # lilas-acinzentado: faz os cartoes brancos se destacarem
VERM_E = "#912018"
VERM, AMBAR, CINZA_F = "#B42318", "#F59E0B", "#D0D5DD"   # cores funcionais (criticidade)
FONTE = os.environ.get("RADAR_FONTE", "Poppins")
MV = "Medidas visuais"   # tabela de medidas de formatacao (scripts/build_pbip_extras.py)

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


def color_medida(entity, prop):
    """Formatacao condicional: a cor vem de uma medida (campo de cor)."""
    return {"solid": {"color": {"expr": meas(entity, prop)}}}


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


def seletor_categoria(entity, prop, valor):
    return {"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0, "Left": col(entity, prop),
                                                  "Right": {"Literal": {"Value": "'" + valor + "'"}}}}}]}


class Page:
    def __init__(self, key, titulo, ordem):
        self.key, self.titulo, self.ordem = key, titulo, ordem
        self.id = name_id("page", key)
        self.visuals = []
        self.z = 0
        self.bookmarks = []   # (nome, displayName, {visual_id: visualType}, ocultar?)

    def vid(self, nome):
        return name_id(self.key, nome)

    def add(self, nome, x, y, w, h, visual=None, extra=None, oculto=False):
        self.z += 1
        v = {"$schema": f"{SCHEMA}/visualContainer/2.13.0/schema.json", "name": self.vid(nome),
             "position": {"x": x, "y": y, "z": self.z, "height": h, "width": w, "tabOrder": self.z}}
        if oculto:
            v["isHidden"] = True
        if visual is not None:
            v["visual"] = visual
        if extra:
            v.update(extra)
        self.visuals.append((self.vid(nome), v))


# ---------- formatacao de container ----------
def title_objs(text, sub=None, show=True, sub_medida=None, tam=10, cor_t="#5B6472", cor_s="#5B6472"):
    o = {"title": [{"properties": {"show": lit(show), "text": lit(text), "fontSize": lit(tam), "fontFamily": lit(FONTE),
                                   "fontColor": color(cor_t)}}]}
    if sub_medida:
        o["subTitle"] = [{"properties": {"show": lit(True), "text": {"expr": meas(*sub_medida)}, "fontSize": lit(9),
                                         "fontFamily": lit(FONTE), "fontColor": color(cor_s)}}]
    elif sub:
        o["subTitle"] = [{"properties": {"show": lit(True), "text": lit(sub), "fontSize": lit(9), "fontFamily": lit(FONTE),
                                         "fontColor": color(cor_s)}}]
    return o


def limpo(fundo=None, borda=None):
    bg = {"show": lit(True), "color": color(fundo), "transparency": lit(0)} if fundo else {"show": lit(False)}
    bd = {"show": lit(True), "color": color(borda), "radius": lit(8)} if borda else {"show": lit(False)}
    return {"background": [{"properties": bg}], "border": [{"properties": bd}],
            "title": [{"properties": {"show": lit(False)}}]}


def shape(fill):
    return {"visualType": "shape", "drillFilterOtherVisuals": True, "objects": {
        "shape": [{"properties": {"tileShape": lit("rectangle")}}],
        "fill": [{"properties": {"show": lit(True), "fillColor": color(fill), "transparency": lit(0)}}],
        "outline": [{"properties": {"show": lit(False)}}],
        "rotation": [{"properties": {"angle": lit(0)}}]}}


def textbox(runs, align="left", fundo=None, borda=None):
    paragraphs = [{"textRuns": [{"value": t, "textStyle": s} for t, s in runs], "horizontalTextAlignment": align}]
    return {"visualType": "textbox", "drillFilterOtherVisuals": True,
            "objects": {"general": [{"properties": {"paragraphs": paragraphs}}]},
            "visualContainerObjects": limpo(fundo, borda)}


def ts(size, cor, bold=False):
    s = {"fontFamily": FONTE, "fontSize": f"{size}pt", "color": cor}
    if bold:
        s["fontWeight"] = "bold"
    return s


def nota(texto_titulo, linhas, fundo="#FFFFFF", tam=10):
    runs = [(texto_titulo + chr(10), ts(tam + 2, ESCURO, True))] + [(l + chr(10), ts(tam, "#374151")) for l in linhas]
    return textbox(runs, fundo=fundo)


def botao(texto, bookmark, fundo, cor_texto="#FFFFFF", borda=None):
    """Botao = forma retangular com texto e link para bookmark (Ctrl+clique no Desktop; clique simples no Service)."""
    v = shape(fundo)
    v["objects"]["text"] = [{"properties": {"show": lit(True), "text": lit(texto), "fontSize": lit(10), "fontFamily": lit(FONTE),
                                            "fontColor": color(cor_texto), "bold": lit(True), "horizontalAlignment": lit("Center"),
                                            "verticalAlignment": lit("Middle")}}]
    if borda:
        v["objects"]["outline"] = [{"properties": {"show": lit(True), "lineColor": color(borda), "weight": lit(1)}}]
    v["visualContainerObjects"] = {**limpo(), "visualLink": [{"properties": {"show": lit(True), "type": lit("Bookmark"), "bookmark": lit(bookmark)}}]}
    return v


# ---------- visuais ----------
def card(entity, medida, titulo, cor=ESCURO, sub=None, sub_medida=None, tam=22, fundo=None):
    """Cartao de KPI. Com 'fundo' vira cartao colorido (numero branco, titulo em lilas claro)."""
    cor_v = "#FFFFFF" if fundo else cor
    vc = title_objs(titulo, sub, sub_medida=sub_medida, cor_t="#EDE9FE" if fundo else "#5B6472", cor_s="#C4B5FD" if fundo else "#5B6472")
    if fundo:
        vc["background"] = [{"properties": {"show": lit(True), "color": color(fundo), "transparency": lit(0)}}]
        vc["border"] = [{"properties": {"show": lit(False)}}]
    return {"visualType": "card", "query": {"queryState": {"Values": {"projections": [proj(meas(entity, medida), entity, medida)]}}},
            "objects": {"labels": [{"properties": {"fontSize": lit(tam), "fontFamily": lit(FONTE), "color": color(cor_v), "bold": lit(True)}}],
                        "categoryLabels": [{"properties": {"show": lit(False)}}]},
            "visualContainerObjects": vc, "drillFilterOtherVisuals": True}


def slicer(entity, prop, titulo, sync, modo="Dropdown", unico=False, inicial=None):
    estilo = {"background": [{"properties": {"show": lit(True), "color": color("#FFFFFF"), "transparency": lit(0)}}],
              "border": [{"properties": {"show": lit(True), "color": color("#D0D5DD"), "radius": lit(6)}}]}
    v = {"visualType": "slicer", "query": {"queryState": {"Values": {"projections": [proj(col(entity, prop), entity, prop, True)]}}},
            "objects": {"data": [{"properties": {"mode": lit(modo)}}],
                        "selection": [{"properties": {"strictSingleSelect": lit(unico), "selectAllCheckboxEnabled": lit(False)}}],
                        "header": [{"properties": {"show": lit(False)}}],
                        "items": [{"properties": {"fontFamily": lit(FONTE), "fontSize": lit(10), "fontColor": color(ESCURO)}}]},
            "visualContainerObjects": {**title_objs(titulo, tam=9), **estilo},
            "syncGroup": {"groupName": sync, "fieldChanges": True, "filterChanges": True}, "drillFilterOtherVisuals": True}
    if inicial:
        v["objects"]["general"] = [{"properties": {"filter": {"filter": {"Version": 2, "From": [{"Name": "s", "Entity": entity, "Type": 0}],
            "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": prop}}],
                                            "Values": [[{"Literal": {"Value": "'" + inicial + "'"}}]]}}}]}}}}]
    return v


def bars(tipo, cat, valor, titulo, sub=None, desc=True, labels=True, cor=None, serie=None, cores_serie=None):
    (ce, cp), (ve, vp) = cat, valor
    qs = {"Category": {"projections": [proj(col(ce, cp), ce, cp, True)]},
          "Y": {"projections": [proj(meas(ve, vp), ve, vp)]}}
    if serie:
        qs["Series"] = {"projections": [proj(col(*serie), serie[0], serie[1])]}
    q = {"queryState": qs,
         "sortDefinition": {"sort": [{"field": meas(ve, vp), "direction": "Descending" if desc else "Ascending"}], "isDefaultSort": True}}
    objs = {"labels": [{"properties": {"show": lit(labels), "fontFamily": lit(FONTE), "fontSize": lit(10)}}],
            "valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False)}}],
            "categoryAxis": [{"properties": {"fontFamily": lit(FONTE), "fontSize": lit(10), "gridlineShow": lit(False), "showAxisTitle": lit(False)}}]}
    if serie:
        objs["legend"] = [{"properties": {"show": lit(True), "position": lit("Top"), "fontFamily": lit(FONTE), "fontSize": lit(9)}}]
    if cor and not serie:
        if cor == ROXO:
            objs["legend"] = [{"properties": {"show": lit(False)}}]   # sem a escala do gradiente
        if cor == ROXO:   # gradiente lilas -> roxo profundo conforme o valor
            grad = {"FillRule": {"Input": meas(ve, vp), "FillRule": {"linearGradient2": {
                "min": {"color": {"Literal": {"Value": "'#C4B5FD'"}}}, "max": {"color": {"Literal": {"Value": "'#4C1D95'"}}},
                "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'asZero'"}}}}}}}
            objs["dataPoint"] = [{"properties": {"fill": {"solid": {"color": {"expr": grad}}}},
                                  "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}}]
        else:
            objs["dataPoint"] = [{"properties": {"fill": color(cor)}}]
    if cores_serie:
        objs["dataPoint"] = [{"properties": {"fill": color(c)}, "selector": seletor_categoria(serie[0], serie[1], k)} for k, c in cores_serie.items()]
    return {"visualType": tipo, "query": q, "objects": objs, "visualContainerObjects": title_objs(titulo, sub), "drillFilterOtherVisuals": True}


def rosca(cat, valor, titulo, sub, cores):
    (ce, cp), (ve, vp) = cat, valor
    q = {"queryState": {"Category": {"projections": [proj(col(ce, cp), ce, cp, True)]},
                        "Y": {"projections": [proj(meas(ve, vp), ve, vp)]}}}
    objs = {"legend": [{"properties": {"show": lit(False)}}],
            "labels": [{"properties": {"show": lit(True), "labelStyle": lit("Category, data value, percent of total"), "fontFamily": lit(FONTE), "fontSize": lit(9)}}],
            "dataPoint": [{"properties": {"fill": color(c)}, "selector": seletor_categoria(ce, cp, k)} for k, c in cores.items()]}
    return {"visualType": "pieChart", "query": q, "objects": objs, "visualContainerObjects": title_objs(titulo, sub), "drillFilterOtherVisuals": True}


def linha_barras(cat, valor, serie, titulo, sub=None):
    (ce, cp), (ve, vp), (se, sp) = cat, valor, serie
    q = {"queryState": {"Category": {"projections": [proj(col(ce, cp), ce, cp, True)]},
                        "Series": {"projections": [proj(col(se, sp), se, sp)]},
                        "Y": {"projections": [proj(meas(ve, vp), ve, vp)]}}}
    objs = {"legend": [{"properties": {"position": lit("Bottom"), "fontFamily": lit(FONTE), "fontSize": lit(9)}}],
            "categoryAxis": [{"properties": {"fontFamily": lit(FONTE), "fontSize": lit(9), "gridlineShow": lit(False), "showAxisTitle": lit(False)}}],
            "valueAxis": [{"properties": {"fontFamily": lit(FONTE), "fontSize": lit(9), "gridlineShow": lit(False), "showAxisTitle": lit(False)}}]}
    return {"visualType": "columnChart", "query": q, "objects": objs, "visualContainerObjects": title_objs(titulo, sub), "drillFilterOtherVisuals": True}


CORES_GRUPO = {"Perto do PL": "#4a3aa7", "Centro do mapa": "#1baf7a", "Perto do PT": "#eb6834"}


def dispersao(detalhe, x, y, titulo, sub=None, tamanho=None, bolha=-20, grupo=None):
    (de, dp), (xe, xp), (ye, yp) = detalhe, x, y
    q = {"queryState": {"Category": {"projections": [proj(col(de, dp), de, dp, True)]},
                        "X": {"projections": [proj(meas_agg(xe, xp), xe, xp)]},
                        "Y": {"projections": [proj(meas_agg(ye, yp), ye, yp)]}}}
    if tamanho:
        q["queryState"]["Size"] = {"projections": [proj(meas_agg(tamanho[0], tamanho[1], 0), tamanho[0], tamanho[1])]}
    objs = {"legend": [{"properties": {"show": lit(bool(grupo)), "position": lit("Top"), "showTitle": lit(False), "fontFamily": lit(FONTE), "fontSize": lit(9)}}],
            "categoryLabels": [{"properties": {"show": lit(True), "fontSize": lit(10), "fontFamily": lit(FONTE)}}],
            "categoryAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False), "showAxisTitle": lit(False)}}],
            "valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False), "showAxisTitle": lit(False)}}],
            "bubbles": [{"properties": {"bubbleSize": lit(bolha)}}]}
    if grupo:
        q["queryState"]["Series"] = {"projections": [proj(col(*grupo), grupo[0], grupo[1])]}
        objs["dataPoint"] = [{"properties": {"fill": color(c)}, "selector": seletor_categoria(grupo[0], grupo[1], k)} for k, c in CORES_GRUPO.items()]
    else:
        objs["dataPoint"] = [{"properties": {"fill": color(ROXO)}}]
    return {"visualType": "scatterChart", "query": q, "objects": objs, "visualContainerObjects": title_objs(titulo, sub), "drillFilterOtherVisuals": True}


ROTULOS = {"proposicao": "Proposição", "tema_ia": "Tema", "nivel_criticidade": "Criticidade", "resumo_executivo_ia": "Resumo executivo (IA)",
          "nome": "Parlamentar", "sigla_partido": "Partido", "sigla_uf": "UF", "total_liquido": "Gasto na cota", "qtd_fornecedores": "Fornecedores",
          "maior_fornecedor": "Maior fornecedor", "pct_concentracao_fornecedor": "% no maior fornecedor", "razao_vs_media": "Razão vs média"}


def tabela(colunas, titulo, sub=None, filtro=None, largura=None, condicional=None, rotulos=ROTULOS, ordem=None):
    """colunas: [(entidade, coluna)]; largura: {coluna: px}; condicional: {coluna: (medida_fundo, medida_texto|None)}"""
    projs = [proj(col(e, p), e, p) for e, p in colunas]
    for pj, (e, p) in zip(projs, colunas):
        if rotulos and p in rotulos:
            pj["displayName"] = rotulos[p]
    valores = [{"properties": {"fontFamily": lit(FONTE), "fontSize": lit(10), "fontColor": color("#1F2937")}}]
    for (e, p) in colunas:
        if condicional and p in condicional:
            fundo, texto = condicional[p]
            props = {"backColor": color_medida(MV, fundo), "fontFamily": lit(FONTE), "fontSize": lit(10), "bold": lit(True)}
            if texto:
                props["fontColor"] = color_medida(MV, texto)
            valores.append({"properties": props, "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"{e}.{p}"}})
    objs = {"grid": [{"properties": {"outlineColor": color("#EEF0F3"), "rowPadding": lit(5), "textSize": lit(10),
                                     "gridVertical": lit(False), "gridHorizontal": lit(False)}}],
            "columnHeaders": [{"properties": {"fontFamily": lit(FONTE), "fontSize": lit(10), "fontColor": color(ROXO_P),
                                              "bold": lit(True), "backColor": color("#EDE9FE")}}],
            "values": valores, "total": [{"properties": {"totals": lit(False)}}]}
    if largura:
        objs["columnWidth"] = [{"properties": {"value": lit(w)}, "selector": {"metadata": f"{e}.{p}"}}
                               for (e, p) in colunas if p in largura for w in [largura[p]]]
    v = {"visualType": "tableEx", "query": {"queryState": {"Values": {"projections": projs}}}, "objects": objs,
         "visualContainerObjects": title_objs(titulo, sub), "drillFilterOtherVisuals": True}
    if ordem:
        v["query"]["sortDefinition"] = {"sort": [{"field": col(e, c), "direction": d} for (e, c), d in ordem], "isDefaultSort": True}
    extra = None
    if filtro:
        e, p, vals = filtro
        lits = [[{"Literal": {"Value": ("'" + x + "'") if isinstance(x, str) and x not in ("true", "false") else x}}] for x in vals]
        extra = {"filterConfig": {"filters": [{"name": name_id("flt", e, p), "field": col(e, p), "type": "Categorical", "filter": {
            "Version": 2, "From": [{"Name": "f", "Entity": e, "Type": 0}],
            "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": p}}],
                                            "Values": lits}}}]}}]}}
    return v, extra


def navegador():
    estados = [("default", ESCURO, "#CBD5E1"), ("hover", "#2A2A3C", "#FFFFFF"), ("selected", "#FFFFFF", ESCURO)]
    return {"visualType": "pageNavigator", "drillFilterOtherVisuals": True, "visualContainerObjects": limpo(), "objects": {
        "fill": [{"properties": {"show": lit(True), "fillColor": color(f), "transparency": lit(0)}, "selector": {"id": i}} for i, f, _ in estados],
        "text": [{"properties": {"fontFamily": lit(FONTE), "fontSize": lit(8), "fontColor": color(c), "bold": lit(i == "selected")}, "selector": {"id": i}}
                 for i, _, c in estados],
        "outline": [{"properties": {"show": lit(False)}}]}}


def cabecalho(page, com_filtros=False):
    page.add("hdr_fundo", 0, 0, 1280, 60, textbox([(" ", ts(10, "#FFFFFF"))], fundo=ESCURO))
    page.add("hdr_marca", 12, 12, 370, 40, textbox([("Radar Legislativo  ", ts(13, "#FFFFFF", True)),
                                                    ("Bússola Pública · por Lucas Delfino", ts(8, "#CBD5E1"))]))
    page.add("hdr_linha", 0, 60, 1280, 3, textbox([(" ", ts(2, CIANO))], fundo=CIANO))
    x_nav, w_nav = (384, 722) if com_filtros else (384, 876)
    page.add("hdr_nav", x_nav, 12, w_nav, 38, navegador())


def rotulo(texto, bookmark, cor_texto="#FFFFFF"):
    """Texto sobre o botao (a forma nao exibe texto); leva o mesmo link de bookmark."""
    v = textbox([(texto, ts(10, cor_texto, True))], align="center")
    v["visualContainerObjects"]["visualLink"] = [{"properties": {"show": lit(True), "type": lit("Bookmark"), "bookmark": lit(bookmark)}}]
    return v


def painel_filtros(page, filtros, altura_slicer=64):
    """Botao 'Filtros' no cabecalho + painel flutuante retratil (bookmarks abrir/fechar). filtros: lista de kwargs de slicer()."""
    n = len(filtros)
    h = 60 + n * (altura_slicer + 10)
    x, y, w = 968, 66, 288
    bk_abrir, bk_fechar = f"bm_{page.key}_abrir", f"bm_{page.key}_fechar"
    page.add("btn_filtros", 1110, 12, 146, 38, botao("", bk_abrir, ROXO))
    page.add("btn_filtros_txt", 1110, 20, 146, 22, rotulo("Filtros  ▾", bk_abrir))
    ocultaveis = {}
    page.add("pnl_fundo", x, y, w, h, textbox([(" ", ts(10, ESCURO))], fundo="#FFFFFF", borda="#D0D5DD"), oculto=True)
    ocultaveis["pnl_fundo"] = "textbox"
    page.add("pnl_titulo", x + 12, y + 8, 150, 30, textbox([("Filtros", ts(12, ESCURO, True))]), oculto=True)
    ocultaveis["pnl_titulo"] = "textbox"
    page.add("pnl_fechar", x + w - 96, y + 8, 84, 28, botao("", bk_fechar, "#EDE9FE"), oculto=True)
    ocultaveis["pnl_fechar"] = "shape"
    page.add("pnl_fechar_txt", x + w - 96, y + 12, 84, 20, rotulo("Fechar ✕", bk_fechar, ROXO_P), oculto=True)
    ocultaveis["pnl_fechar_txt"] = "textbox"
    for i, f in enumerate(filtros):
        nome = f.pop("nome")
        page.add(nome, x + 12, y + 48 + i * (altura_slicer + 10), w - 24, altura_slicer, slicer(**f), oculto=True)
        ocultaveis[nome] = "slicer"
    ids = {page.vid(n): t for n, t in ocultaveis.items()}
    page.bookmarks.append((bk_abrir, f"Abrir filtros ({page.titulo})", ids, False))
    page.bookmarks.append((bk_fechar, f"Fechar filtros ({page.titulo})", ids, True))


def kpis(page, itens, y=72, x0=24, w=296, h=112, gap=16):
    for i, it in enumerate(itens):
        page.add(f"kpi{i}", x0 + i * (w + gap), y, w, h, card(**it))


# ---------- paginas ----------
def barras_criticidade():
    series = [("Qtd ALTO", "ALTO", VERM), ("Qtd MEDIO", "MÉDIO", AMBAR), ("Qtd BAIXO", "BAIXO", CINZA_F)]
    ys = []
    for medida, nome, _ in series:
        pj = proj(meas(MV, medida), MV, medida)
        pj["displayName"] = nome
        ys.append(pj)
    q = {"queryState": {"Category": {"projections": [proj(col("dim_temas_oficiais", "nome"), "dim_temas_oficiais", "nome", True)]},
                        "Y": {"projections": ys},
                        "Tooltips": {"projections": [proj(meas("fact_proposicoes", "Total proposicoes"), "fact_proposicoes", "Total proposicoes")]}},
         "sortDefinition": {"sort": [{"field": meas("fact_proposicoes", "Total proposicoes"), "direction": "Descending"}], "isDefaultSort": True}}
    objs = {"legend": [{"properties": {"show": lit(True), "position": lit("Top"), "showTitle": lit(False), "fontFamily": lit(FONTE), "fontSize": lit(9)}}],
            "labels": [{"properties": {"show": lit(True), "fontFamily": lit(FONTE), "fontSize": lit(9)}}],
            "valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False)}}],
            "categoryAxis": [{"properties": {"fontFamily": lit(FONTE), "fontSize": lit(10), "showAxisTitle": lit(False)}}],
            "dataPoint": [{"properties": {"fill": color(c)}, "selector": {"metadata": f"{MV}.{m}"}} for m, _, c in series]}
    return {"visualType": "barChart", "query": q, "objects": objs, "drillFilterOtherVisuals": True,
            "visualContainerObjects": title_objs("Proposições por tema", "vermelho: ALTO · âmbar: MÉDIO · cinza: BAIXO")}


def pagina_radar():
    p = Page("radar", "Radar", 1)
    cabecalho(p, com_filtros=True)
    kpis(p, [
        dict(entity="fact_proposicoes", medida="Total proposicoes", titulo="Proposições no período", sub="todas as monitoradas"),
        dict(entity="fact_proposicoes", medida="Proposicoes ALTO", titulo="Criticidade ALTO", cor=VERM, sub_medida=(MV, "Pct ALTO texto")),
        dict(entity="fact_proposicoes", medida="Em urgencia", titulo="Em regime de urgência", sub="MPVs e PLs com urgência"),
        dict(entity="fact_proposicoes", medida="Alertas enviados", titulo="Alertas enviados ao Telegram", sub="cards de criticidade ALTO"),
    ])
    p.add("bar_tema", 24, 200, 470, 500, barras_criticidade())
    t, extra = tabela([("fact_proposicoes", "proposicao"), ("fact_proposicoes", "tema_ia"), ("fact_proposicoes", "nivel_criticidade"),
                       ("fact_proposicoes", "resumo_executivo_ia")], "Mais críticas (criticidade ALTO)",
                      "resumo gerado por IA; o texto oficial está no link do inteiro teor",
                      ("fact_proposicoes", "nivel_criticidade", ["ALTO"]),
                      largura={"proposicao": 110, "tema_ia": 170, "nivel_criticidade": 96},
                      condicional={"nivel_criticidade": ("Cor fundo criticidade", "Cor texto criticidade")})
    p.add("tab_criticas", 510, 200, 746, 290, t, extra)
    p.add("rosca_crit", 510, 506, 372, 194, rosca(("fact_proposicoes", "nivel_criticidade"), ("fact_proposicoes", "Total proposicoes"),
                                                   "Distribuição de criticidade", "quantidade e % do total",
                                                   {"ALTO": VERM, "MEDIO": AMBAR, "BAIXO": CINZA_F}))
    p.add("bar_tipo", 898, 506, 358, 194, bars("clusteredBarChart", ("fact_proposicoes", "sigla_tipo"), ("fact_proposicoes", "Total proposicoes"),
                                                "Por tipo de proposição", "PL, PLP, PEC e MPV", cor=ROXO))
    painel_filtros(p, [
        dict(nome="sl_periodo", entity="dim_calendario", prop="semana_inicio", titulo="Semana de apresentação", sync="g_periodo"),
        dict(nome="sl_tema", entity="dim_temas_oficiais", prop="nome", titulo="Tema", sync="g_tema"),
        dict(nome="sl_crit", entity="fact_proposicoes", prop="nivel_criticidade", titulo="Criticidade", sync="g_crit"),
        dict(nome="sl_partido", entity="fact_proposicoes", prop="sigla_partido_autor", titulo="Partido do autor", sync="g_partido")])
    return p


def pagina_semanal():
    p = Page("semanal", "Evolução", 2)
    cabecalho(p, com_filtros=True)
    kpis(p, [
        dict(entity="vw_volume_semanal_tema", medida="Proposicoes na semana", titulo="Proposições (período)"),
        dict(entity="vw_volume_semanal_tema", medida="Criticas na semana", titulo="Criticidade ALTO", cor=VERM),
        dict(entity="vw_volume_semanal_tema", medida="Urgencias na semana", titulo="Em urgência")], w=400)
    p.add("coluna", 24, 200, 1232, 320, linha_barras(("vw_volume_semanal_tema", "semana"), ("vw_volume_semanal_tema", "Proposicoes na semana"),
                                                      ("vw_volume_semanal_tema", "tema"), "Proposições por semana e tema",
                                                      "volume apresentado à Câmara; fonte: API de dados abertos"))
    p.add("bar", 24, 536, 1232, 164, bars("clusteredColumnChart", ("vw_volume_semanal_tema", "semana"),
                                           ("vw_volume_semanal_tema", "Criticas na semana"), "Proposições de criticidade ALTO por semana",
                                           "total por semana", cor=VERM, desc=False))
    painel_filtros(p, [dict(nome="sl_tema", entity="vw_volume_semanal_tema", prop="tema", titulo="Tema", sync="g_tema_sem")])
    return p


def _filtros_ceap():
    return [dict(nome="sl_partido", entity="vw_auditoria_ceap_deputados", prop="sigla_partido", titulo="Partido", sync="g_partido_ceap"),
            dict(nome="sl_uf", entity="vw_auditoria_ceap_deputados", prop="sigla_uf", titulo="UF", sync="g_uf_ceap")]


def pagina_partidos():
    p = Page("partidos", "Partidos", 3)
    cabecalho(p, com_filtros=True)
    A = "vw_auditoria_ceap_deputados"
    kpis(p, [dict(entity=A, medida="Gasto medio por deputado", titulo="Gasto médio por deputado (CEAP)", cor=ROXO_P),
             dict(entity=A, medida="Gasto CEAP auditado", titulo="Gasto CEAP no recorte"),
             dict(entity=MV, medida="Deputados no recorte", titulo="Deputados no recorte")], w=400)
    p.add("bar", 24, 200, 1232 if PUBLICO else 600, 500, bars("clusteredBarChart", (A, "sigla_partido"), (A, "Gasto medio por deputado"),
                                          "Gasto médio por deputado, por partido", "valores por deputado: não favorece bancadas grandes", cor=ROXO))
    if PUBLICO:   # a lista nominal de deputados fica só na versão completa
        painel_filtros(p, _filtros_ceap())
        return p
    t, extra = tabela([(A, c) for c in ("nome", "sigla_partido", "sigla_uf", "total_liquido", "qtd_fornecedores")],
                      "Deputados no recorte", "do maior gasto para o menor; empate: menos fornecedores primeiro", ordem=[((A, "total_liquido"), "Descending"), ((A, "qtd_fornecedores"), "Ascending")],
                      largura={"nome": 160, "sigla_partido": 122, "sigla_uf": 40, "total_liquido": 112, "qtd_fornecedores": 108})
    p.add("tab", 640, 200, 616, 500, t, extra)
    painel_filtros(p, _filtros_ceap())
    return p


def pagina_ceap():
    p = Page("ceap", "CEAP", 4)
    cabecalho(p, com_filtros=True)
    A = "vw_auditoria_ceap_deputados"
    kpis(p, [dict(entity=A, medida="Deputados em atencao", titulo="Deputados com sinal de atenção", cor=VERM,
                  sub="gasto acima de 2x a média ou 70%+ em um fornecedor"),
             dict(entity=MV, medida="Deputados no recorte", titulo="Deputados no recorte"),
             dict(entity=A, medida="Gasto CEAP auditado", titulo="Gasto CEAP no recorte")], w=400)
    t, extra = tabela([(A, c) for c in ("nome", "sigla_partido", "total_liquido", "qtd_fornecedores", "maior_fornecedor", "pct_concentracao_fornecedor", "razao_vs_media")],
                      "Onde olhar primeiro: maior gasto e menos fornecedores", "só deputados com sinal de atenção; sinal não é prova de irregularidade", ordem=[((A, "total_liquido"), "Descending"), ((A, "qtd_fornecedores"), "Ascending")],
                      filtro=(A, "flag_atencao", ["true"]),
                      largura={"nome": 190, "sigla_partido": 110, "total_liquido": 120, "qtd_fornecedores": 110, "maior_fornecedor": 340, "pct_concentracao_fornecedor": 130, "razao_vs_media": 90},
                      condicional={"qtd_fornecedores": ("Fundo poucos fornecedores", None), "pct_concentracao_fornecedor": ("Fundo concentracao CEAP", None), "razao_vs_media": ("Fundo razao CEAP", "Cor razao CEAP")})
    p.add("tab", 24, 200, 1232, 376, t, extra)
    p.add("aviso", 24, 588, 1232, 120, nota("Como ler", [
        "Concentração: parcela do gasto de um deputado que foi para um único fornecedor (destaque a partir de 70%). Razão vs média: gasto do deputado dividido pela média do conjunto (destaque a partir de 2).",
        "Estornos e glosas totais ficam fora dos totais. Fornecedores em vermelho claro: 3 ou menos. Um sinal de atenção pede conferência, não indica irregularidade."], tam=9))
    painel_filtros(p, _filtros_ceap())
    return p


def pagina_ficha():
    p = Page("ficha", "Ficha", 5)
    cabecalho(p, com_filtros=True)
    F, A = "vw_fidelidade_deputado", "vw_auditoria_ceap_deputados"
    kpis(p, [dict(entity=F, medida="Fidelidade ao partido", titulo="Fidelidade ao partido", cor=ROXO_P),
             dict(entity=F, medida="Governismo (deputado)", titulo="Alinhamento ao Governo", cor=ROXO_P),
             dict(entity=F, medida="Votos registrados", titulo="Votos nominais registrados"),
             dict(entity=A, medida="Gasto CEAP auditado", titulo="Gasto na cota (CEAP)")])
    p.add("bar_tipo", 24, 200, 620, 364, bars("clusteredBarChart", ("fact_despesas", "tipo_despesa"), ("fact_despesas", "Gasto CEAP"),
                                               "Onde o parlamentar gasta a cota", "por tipo de despesa", cor=ROXO))
    p.add("bar_mes", 660, 200, 596, 364, bars("clusteredColumnChart", ("fact_despesas", "mes"), ("fact_despesas", "Gasto CEAP"),
                                               "Gasto por mês", "R$ por mês de 2026", desc=False, cor=ROXO_P))
    p.add("aviso", 24, 580, 1232, 120, nota("Como ler a ficha", [
        "Escolha um parlamentar em Filtros; sem escolha, os cartões mostram o total de todos.",
        "Fidelidade: votos Sim/Não iguais à orientação do partido (ou do bloco/federação), só nas votações em que houve orientação.",
        "Alinhamento ao Governo: votos Sim/Não iguais à orientação do Governo. Os dois números descrevem votos, não a qualidade do mandato."]))
    painel_filtros(p, [dict(nome="sl_dep", entity="dim_deputados", prop="nome", titulo="Parlamentar", sync="g_dep", unico=True)])
    return p


def borboleta():
    ys = []
    for medida, nome in (("Comp A", "Partido A"), ("Comp B", "Partido B")):
        pj = proj(meas("Medidas comparador", medida), "Medidas comparador", medida)
        pj["displayName"] = nome
        ys.append(pj)
    q = {"queryState": {"Category": {"projections": [proj(col("Indicadores", "Indicador"), "Indicadores", "Indicador", True)]}, "Y": {"projections": ys}}}
    objs = {"legend": [{"properties": {"show": lit(True), "position": lit("TopCenter"), "showTitle": lit(False), "fontFamily": lit(FONTE), "fontSize": lit(11)}}],
            "labels": [{"properties": {"show": lit(True), "fontFamily": lit(FONTE), "fontSize": lit(14), "labelPosition": lit("InsideEnd"), "color": color("#FFFFFF")}}],
            "valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False)}}],
            "categoryAxis": [{"properties": {"fontFamily": lit(FONTE), "fontSize": lit(11), "showAxisTitle": lit(False), "maxMarginFactor": lit(30)}}],
            "dataPoint": [{"properties": {"fill": color(c)}, "selector": {"metadata": "Medidas comparador." + m}} for m, c in (("Comp A", ROXO_P), ("Comp B", CIANO_T))]}
    return {"visualType": "barChart", "query": q, "objects": objs, "drillFilterOtherVisuals": True,
            "visualContainerObjects": title_objs("Frente a frente", "cada linha é um indicador; barra maior = valor maior")}


def pagina_comparador():
    p = Page("comparador", "Comparar", 6)
    cabecalho(p)
    p.add("sl_a", 24, 72, 300, 66, slicer("Partido A", "Partido A", "Partido A (roxo)", "g_pa", unico=True, inicial="PL"))
    p.add("sl_b", 340, 72, 300, 66, slicer("Partido B", "Partido B", "Partido B (azul-petróleo)", "g_pb", unico=True, inicial="PT"))
    p.add("dica", 656, 72, 600, 66, textbox([("Abre com as duas maiores bancadas (PL e PT); troque à vontade. Mesmos indicadores e mesma escala para todos.", ts(10, "#5B6472"))]))
    p.add("borboleta", 24, 150, 1232, 350, borboleta())
    extras = [("A gasto medio CEAP", "Partido A · gasto médio por deputado", ROXO_P), ("B gasto medio CEAP", "Partido B · gasto médio por deputado", CIANO_T),
              ("A deputados", "Partido A · deputados no mapa", ROXO_P), ("B deputados", "Partido B · deputados no mapa", CIANO_T)]
    for i, (m, t, c) in enumerate(extras):
        p.add(f"c{i}", 24 + i * 312, 516, 296, 100, card("Medidas comparador", m, t, cor=c, tam=22))
    p.add("aviso", 24, 632, 1232, 68, textbox([("Como ler: Partido A (roxo) à esquerda e Partido B (azul-petróleo) à direita, na mesma escala de 0 a 100. "
                                                 "Coesão é o índice de Rice multiplicado por 100. Os números descrevem votos, não a qualidade dos partidos.", ts(9, "#475467"))]))
    return p


def pagina_mapa():
    p = Page("mapa", "Mapa", 7)
    cabecalho(p)
    p.add("kpi0", 24, 72, 300, 112, card("dim_mapa_deputados", "Deputados no mapa", "Deputados no mapa"))
    MP = "vw_mapa_partidos"
    campos = ((MP, "sigla_partido"), (MP, "x"), (MP, "y"))
    p.add("mapa", 24, 200, 520, 500, dispersao(*campos, "Quem vota parecido com quem",
                                              "bolha = partido (tamanho = deputados); cor = com quem vota parecido", tamanho=(MP, "deputados"), grupo=(MP, "grupo")))
    faixa = {"filterConfig": {"filters": [{"name": name_id("flt", "zoom", "x"), "field": col(MP, "x"), "type": "Advanced", "filter": {
        "Version": 2, "From": [{"Name": "m", "Entity": MP, "Type": 0}], "Where": [{"Condition": {"And": {
            "Left": {"Comparison": {"ComparisonKind": 2, "Left": {"Column": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": "x"}}, "Right": {"Literal": {"Value": "-5D"}}}},
            "Right": {"Comparison": {"ComparisonKind": 4, "Left": {"Column": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": "x"}}, "Right": {"Literal": {"Value": "5D"}}}}}}}]}}]}}
    p.add("mapa_zoom", 560, 200, 340, 500, dispersao(*campos, "Zoom no centro do mapa", "mesmos dados, só o trecho central",
                                                    tamanho=(MP, "deputados"), bolha=-5, grupo=(MP, "grupo")), faixa)
    p.add("bar_rice", 916, 200, 340, 330, bars("clusteredBarChart", ("vw_coesao_partido", "sigla_partido"), ("vw_coesao_partido", "Coesao (indice de Rice)"),
                                                "Coesão do partido", "1 = todos votam igual", cor=ROXO))
    p.add("aviso", 916, 546, 340, 154, nota("Como ler", [
        "Mede semelhança de voto, não ideologia. A posição dos eixos não indica esquerda ou direita.",
        "Só entram parlamentares presentes em pelo menos 30% das votações nominais."]))
    return p


def pagina_metodologia():
    p = Page("metodologia", "Sobre", 8)
    cabecalho(p)
    p.add("n1", 24, 80, 400, 380, nota("De onde vêm os dados", [
        "Fonte única: API de dados abertos da Câmara dos Deputados.", "Atualização: ingestão diária às 05h30.",
        "Votos nominais só existem em votações nominais; 18% dos registros chegam sem tipo de voto e nunca são contados como Sim, Não ou abstenção.",
        "Estornos da CEAP: 90 lançamentos ficam fora dos totais e são guardados à parte.",
        "Legislatura inteira: 8.563 votações e 455 mil votos nominais."], tam=11))
    p.add("n2", 440, 80, 400, 380, nota("Como cada indicador é calculado", [
        "Tema: IA compara a ementa com 10 temas fixos. Em amostra de 25, 15 estavam certos, 5 discutíveis e 5 errados.",
        "Resumo executivo: gerado por IA; sempre há link para o texto oficial.",
        "Criticidade: avaliação da IA mais regra fixa (urgência nunca fica em BAIXO). É sinal de atenção, não juízo de mérito.",
        "Comparações entre partidos usam valores por deputado."]
        + ([] if PUBLICO else ["Sinal de atenção na CEAP: gasto acima de 2x a média, ou mais de 70% com um só fornecedor (gasto de ao menos R$ 10 mil)."]), tam=11))
    p.add("n3", 856, 80, 400, 380, nota("O que este painel não diz", [
        "Não avalia qualidade, mérito ou honestidade de parlamentar.", "Concentração de gasto não prova irregularidade.",
        "Muitas proposições não significam bom desempenho.", "Não recomenda voto nem ranqueia melhores e piores.",
        "Temas e resumos de IA podem errar: confira o texto oficial.", "Projeto independente; não é canal oficial da Câmara."], fundo="#FEF3F2", tam=11))
    return p


PAGES = [pagina_radar, pagina_semanal, pagina_partidos] + ([] if PUBLICO else [pagina_ceap, pagina_ficha]) + [pagina_comparador, pagina_mapa, pagina_metodologia]


# ---------- escrita ----------
def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def bookmark_json(pagina, nome, titulo, ids, ocultar):
    visuais = {}
    for vid, tipo in ids.items():
        sv = {"visualType": tipo}
        if ocultar:
            sv["display"] = {"mode": "hidden"}
        visuais[vid] = {"singleVisual": sv}
    return {"$schema": f"{SCHEMA}/bookmark/2.1.0/schema.json", "displayName": titulo, "name": nome,
            "options": {"applyOnlyToTargetVisuals": True, "targetVisualNames": list(ids), "suppressData": True, "suppressActiveSection": True},
            "explorationState": {"version": "1.3", "activeSection": pagina.id, "sections": {pagina.id: {"visualContainers": visuais}}}}


def preparar_publico():
    """Copia a casca do relatorio completo (definition.pbir, report.json, tema) e liga ao mesmo modelo semantico."""
    if REP.exists():
        shutil.rmtree(REP)
    shutil.copytree(REP_COMPLETO, REP, ignore=shutil.ignore_patterns(".pbi"))
    pbir = REP / "definition.pbir"
    obj = json.loads(pbir.read_text(encoding="utf-8"))
    obj["datasetReference"]["byPath"]["path"] = "../../powerbi/Radar Legislativo.SemanticModel"
    write(pbir, obj)
    write(ROOT / "powerbi_publico" / "Radar Legislativo (publico).pbip", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0", "artifacts": [{"report": {"path": "Radar Legislativo.Report"}}], "settings": {"enableAutoRecovery": True}})


def main():
    if PUBLICO:
        preparar_publico()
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
    marcadores = []
    for pg in pages:
        write(pdir / pg.id / "page.json", {
            "$schema": f"{SCHEMA}/page/2.1.0/schema.json", "name": pg.id, "displayName": pg.titulo, "displayOption": "FitToPage",
            "height": 720, "width": 1280,
            "objects": {"background": [{"properties": {"color": color(CLARO), "transparency": lit(0)}}]}})
        for vid, v in pg.visuals:
            write(pdir / pg.id / "visuals" / vid / "visual.json", v)
        for nome, titulo, ids, ocultar in pg.bookmarks:
            write(DEF / "bookmarks" / f"{nome}.bookmark.json", bookmark_json(pg, nome, titulo, ids, ocultar))
            marcadores.append({"name": nome})
    write(pdir / "pages.json", {"$schema": f"{SCHEMA}/pagesMetadata/1.1.0/schema.json",
                                "pageOrder": [p.id for p in pages], "activePageName": pages[0].id})
    if marcadores:
        write(DEF / "bookmarks" / "bookmarks.json", {"$schema": f"{SCHEMA}/bookmarksMetadata/1.0.0/schema.json", "items": marcadores})
    print(f"relatorio gerado: {len(pages)} pagina(s), {sum(len(p.visuals) for p in pages)} visuais, {len(marcadores)} bookmarks")


if __name__ == "__main__":
    main()
