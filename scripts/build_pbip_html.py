"""Cartoes, tabelas e textos desenhados em HTML (projeto de design) como medidas DAX que devolvem uma imagem SVG.
Os graficos sao visuais nativos, em scripts/build_pbip_report.py.
As medidas respeitam os filtros da pagina. Nao ha visual de terceiros.
Rodar na raiz do projeto, com o Power BI Desktop FECHADO: python scripts/build_pbip_html.py"""
import uuid
from pathlib import Path

DEF = Path("powerbi/Radar Legislativo.SemanticModel/definition")
TAB = "Medidas HTML"
T, NL = "\t", "\n"
F, TEMA, DEP, CAL = "fact_proposicoes", "dim_temas_oficiais", "dim_deputados", "dim_calendario"
DESP, AUD, RK, ATV = "fact_despesas", "vw_auditoria_ceap_deputados", "vw_ranking_partidos_votacoes", "vw_deputados_atividade"
COE, FID, LIN = "vw_coesao_partido", "vw_fidelidade_deputado", "Linhas comparador"

FONTE = "font-family:Poppins,Segoe UI,sans-serif;color:#1F2937;box-sizing:border-box;"
CARTAO = "background:#FFFFFF;border-radius:10px;box-sizing:border-box;"
CINZA = "#5B6472"
ROXO_P, ROXO, LILAS, CIANO, CIANO_T = "#5B21B6", "#7C3AED", "#A78BFA", "#22D3EE", "#0E7490"
CORTA = "white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"


def tag(*p):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "html/" + "/".join(p)))


# ---------- pecas de DAX ----------
def s(texto):
    """Literal DAX. O HTML usa aspas simples, entao nada precisa de escape."""
    assert '"' not in texto, texto
    return f'"{texto}"'


def junta(*partes):
    return " & ".join(partes)


def escapa(expr):
    return f'SUBSTITUTE ( SUBSTITUTE ( SUBSTITUTE ( {expr}, "&", "&amp;" ), "<", "&lt;" ), ">", "&gt;" )'


def curto(expr):
    return escapa(f'SUBSTITUTE ( {expr}, "Saneamento", "Saneam." )')


def num(expr):
    return f'FORMAT ( {expr} + 0, "#,0", "pt-BR" )'


def dec(expr, casas="0.00"):
    return f'FORMAT ( {expr}, "{casas}", "pt-BR" )'


def pct(expr):
    return f'FORMAT ( {expr}, "0.0%", "pt-BR" )'


def css(expr):
    """Numero para dentro do CSS (ponto decimal)."""
    return f'FORMAT ( {expr}, "0.0", "en-US" )'


def reais(expr):
    return (f'"R$ " & IF ( {expr} >= 1000000, FORMAT ( DIVIDE ( {expr}, 1000000 ), "#,0.00", "pt-BR" ) & " mi", '
            f'IF ( {expr} >= 1000, FORMAT ( DIVIDE ( {expr}, 1000 ), "#,0.0", "pt-BR" ) & " mil", FORMAT ( {expr} + 0, "#,0", "pt-BR" ) ) )')


def svg(w, h, corpo, variaveis=""):
    """Envolve o HTML num SVG e codifica os caracteres que quebram uma URL de dados."""
    cabeca = s(f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='0 0 {w} {h}'>"
               f"<foreignObject width='{w}' height='{h}'><div xmlns='http://www.w3.org/1999/xhtml' style='width:{w}px;height:{h}px;{FONTE}'>")
    pe = s("</div></foreignObject></svg>")
    return (f'{variaveis} VAR _pagina = {junta(cabeca, corpo, pe)} '
            'RETURN "data:image/svg+xml;utf8," & SUBSTITUTE ( SUBSTITUTE ( _pagina, "%", "%25" ), "#", "%23" )')


# ---------- pecas de HTML ----------
def abre(titulo, sub="", altura="100%", extra=""):
    sub_html = f"<div style='font-size:11px;color:{CINZA};margin-bottom:10px'>{sub}</div>" if sub else "<div style='height:10px'></div>"
    return s(f"<div style='{CARTAO}height:{altura};padding:14px 18px;overflow:hidden;{extra}'>"
             f"<div style='font-size:14px;font-weight:600'>{titulo}</div>{sub_html}")


def aviso(texto, fundo="#F8FAFC", borda="#E5E7EB"):
    return f"<div style='font-size:11px;line-height:1.5;color:#374151;background:{fundo};border:1px solid {borda};border-radius:6px;padding:8px 10px'>{texto}</div>"


def cartao(rotulo, valor, nota, cor="#1F2937", tam=32, tam_rotulo=12):
    return junta(s(f"<div style='flex:1;min-width:0;{CARTAO}padding:12px 16px'><div style='font-size:{tam_rotulo}px;color:{CINZA};{CORTA}'>{rotulo}</div>"
                   f"<div style='display:flex;align-items:baseline;gap:8px;margin-top:2px'><span style='font-size:{tam}px;font-weight:700;color:{cor};white-space:nowrap'>"),
                 valor, s(f"</span><span style='font-size:11px;color:{CINZA};{CORTA}'>"), nota, s("</span></div></div>"))


def fileira(*cartoes, w=1232, h=88):
    return svg(w, h, junta(s("<div style='display:flex;gap:16px;height:100%'>"), *cartoes, s("</div>")))


# ===================== 1 · Radar =====================
def kpis_radar():
    total, alto = "[Total proposicoes]", "[Proposicoes ALTO]"
    return fileira(
        cartao("Proposições no período", num(total),
               f'FORMAT ( MIN ( {F}[dia_apresentacao] ), "dd/MM" ) & " a " & FORMAT ( MAX ( {F}[dia_apresentacao] ), "dd/MM/yyyy" )'),
        cartao("Criticidade ALTO", num(alto), f'{pct(f"DIVIDE ( {alto}, {total} )")} & " do total"', "#B42318"),
        cartao("Em regime de urgência", num("[Em urgencia]"), s("MPVs e PLs com urgência")),
        cartao("Alertas enviados ao Telegram", num("[Alertas enviados]"), f'"de " & {num(total)} & " proposições"'))


def criticas_radar():
    linha = junta(
        s("<div style='display:flex;gap:12px;align-items:center;height:44px;border-bottom:1px solid #EEF0F3;font-size:12px'><b style='width:108px'>"),
        f"{F}[proposicao]", s(f"</b><span style='width:148px;{CORTA}'>"), curto(f"{F}[tema_ia]"),
        s("</span><span style='width:62px'><span style='background:#FDE7E4;color:#912018;padding:3px 9px;border-radius:10px;font-weight:600;font-size:11px'>ALTO</span></span>"
          "<span style='flex:1;min-width:0;color:#374151;line-height:1.35;max-height:34px;overflow:hidden'>"),
        escapa(f'IF ( LEN ( {F}[resumo_executivo_ia] ) > 105, LEFT ( {F}[resumo_executivo_ia], 102 ) & "…", {F}[resumo_executivo_ia] )'),
        s("</span></div>"))
    variaveis = (f'VAR _altas = FILTER ( {F}, {F}[nivel_criticidade] = "ALTO" ) '
                 f"VAR _seis = TOPN ( 5, _altas, {F}[dia_apresentacao], DESC, {F}[proposicao], DESC )")
    corpo = junta(
        abre("Mais críticas (criticidade ALTO)", "as mais recentes primeiro · resumo gerado por IA, confira o texto oficial"),
        s(f"<div style='display:flex;gap:12px;font-size:11px;font-weight:600;color:{CINZA};border-bottom:1px solid #E5E7EB;padding-bottom:6px'>"
          "<span style='width:108px'>Proposição</span><span style='width:148px'>Tema</span><span style='width:62px'>Criticidade</span>"
          "<span style='flex:1'>Resumo executivo (IA)</span></div>"),
        f'IF ( COUNTROWS ( _altas ) > 0, CONCATENATEX ( _seis, {linha}, "", {F}[dia_apresentacao], DESC, {F}[proposicao], DESC ), '
        + s(f"<div style='font-size:12px;color:{CINZA};padding:16px 0'>Nenhuma proposição de criticidade ALTO neste recorte.</div>") + " )",
        s("</div>"))
    return svg(746, 316, corpo, variaveis)


# ===================== 2 · Evolucao =====================
def matriz():
    celulas = lambda total, alto, urg: junta(
        s("</span><span style='width:44px;text-align:right'>"), total,
        s("</span><span style='width:44px;text-align:right;color:"), f'IF ( {alto} > 0, "#B42318", "#1F2937" )',
        s("'>"), num(alto), s("</span><span style='width:60px;text-align:right'>"), num(urg), s("</span></div>"))
    linha = junta(s(f"<div style='display:flex;align-items:center;height:40px;border-bottom:1px solid #EEF0F3;font-size:12px'><span style='flex:1;{CORTA}'>"),
                  curto(f"{TEMA}[nome]"), celulas(num("[Total proposicoes]"), "[Proposicoes ALTO]", "[Em urgencia]"))
    corpo = junta(
        abre("Total por tema", "tema × criticidade e urgência"),
        s(f"<div style='display:flex;font-size:11px;color:{CINZA};font-weight:600;border-bottom:1px solid #E5E7EB;padding-bottom:6px'><span style='flex:1'>Tema</span>"
          "<span style='width:44px;text-align:right'>Total</span><span style='width:44px;text-align:right'>ALTO</span><span style='width:60px;text-align:right'>Urgência</span></div>"),
        f'CONCATENATEX ( FILTER ( VALUES ( {TEMA}[nome] ), [Total proposicoes] > 0 ), {linha}, "", [Total proposicoes], DESC )',
        s("<div style='display:flex;align-items:center;height:40px;font-size:12px;font-weight:700'><span style='flex:1'>Total"),
        celulas(num("[Total proposicoes]"), "[Proposicoes ALTO]", "[Em urgencia]"), s("</div>"))
    return svg(380, 590, corpo)


# ===================== 3 · Partidos =====================
def kpis_partidos():
    return fileira(
        cartao("Partidos cadastrados", num("[Partidos cadastrados]"), s("na base da Câmara")),
        cartao("Votos nominais registrados", num("[Votos nominais (partidos)]"), s("legislatura inteira")),
        cartao("Partido que mais propõe", "[Partido que mais propoe]", "[Nota partido que mais propoe]"))


def deputados_ativos():
    base = (f'ADDCOLUMNS ( {ATV}, "@p", VAR _id = {ATV}[id_deputado] RETURN CALCULATE ( COUNTROWS ( {F} ), {F}[id_deputado_autor] = _id ) + 0 )')
    linha = junta(
        s(f"<div style='display:flex;align-items:center;height:48px;border-bottom:1px solid #EEF0F3;font-size:12px'><span style='flex:1;min-width:0;line-height:1.35'><b style='display:block;{CORTA}'>"),
        escapa(f"{ATV}[nome]"), s(f"</b><span style='color:{CINZA}'>"), f"{ATV}[sigla_partido]",
        s("</span></span><span style='width:48px;text-align:right;font-weight:600'>"), num("[@p]"),
        s("</span><span style='width:56px;text-align:right'>"), num(f"{ATV}[votos_nominais]"), s("</span></div>"))
    variaveis = (f"VAR _top = TOPN ( 8, FILTER ( {base}, [@p] > 0 ), [@p], DESC, {ATV}[votos_nominais], DESC )")
    corpo = junta(
        abre("Deputados mais ativos", "ordem: proposições de autoria, depois votos"),
        s(f"<div style='display:flex;font-size:11px;color:{CINZA};font-weight:600;border-bottom:1px solid #E5E7EB;padding-bottom:6px'><span style='flex:1'>Deputado</span>"
          "<span style='width:48px;text-align:right'>Prop.</span><span style='width:56px;text-align:right'>Votos</span></div>"),
        f'CONCATENATEX ( _top, {linha}, "", [@p], DESC, {ATV}[votos_nominais], DESC )', s("</div>"))
    return svg(400, 488, corpo, variaveis)


# ===================== 4 · CEAP =====================
def kpis_ceap():
    return fileira(
        cartao("Gasto líquido total (CEAP)", reais("[Gasto CEAP]"), s(""), tam=30),
        cartao("Documentos", num("[Documentos CEAP]"), s("estornos separados")),
        cartao("Deputados com despesas", num("[Deputados com despesas]"), s("ao menos 1 documento")),
        cartao("Em atenção (indicador)", num("[Deputados em atencao]"), "[Pct em atencao]", "#B54708"))


def periodo_cota():
    """Meses de referencia da cota na base, em portugues (ex.: ago a nov/2026)."""
    chave = f"{DESP}[ano] * 100 + {DESP}[mes]"

    def mes(funcao, formato):
        valor = f"{funcao} ( ALL ( {DESP} ), {chave} )"
        return f'FORMAT ( DATE ( INT ( {valor} / 100 ), MOD ( {valor}, 100 ), 1 ), "{formato}", "pt-BR" )'

    return mes("MINX", "MMM") + ' & " a " & ' + mes("MAXX", "MMM/yyyy")


def maiores_ceap():
    linha = junta(
        s(f"<div style='display:flex;gap:10px;align-items:center;height:38px;border-bottom:1px solid #EEF0F3;font-size:12px'><span style='flex:1;{CORTA}'><b>"),
        escapa(f"{AUD}[nome]"), s(f"</b> <span style='color:{CINZA}'>"), f"{AUD}[sigla_partido]",
        s("</span></span><span style='width:110px;text-align:right'>"), f'"R$ " & FORMAT ( {AUD}[total_liquido], "#,0", "pt-BR" )',
        s("</span><span style='width:130px;text-align:right;font-weight:"), f'IF ( {AUD}[pct_concentracao_fornecedor] >= 70, "700", "400" )',
        s("'>"), f'FORMAT ( {AUD}[pct_concentracao_fornecedor], "0.0", "pt-BR" ) & "%"',
        s("</span><span style='width:76px;text-align:right'>"),
        f'IF ( {AUD}[flag_atencao] = TRUE (), "<span style=\'background:#FEF0C7;color:#93370D;padding:2px 9px;border-radius:10px;font-weight:600\'>sim</span>", '
        f'"<span style=\'color:#98A2B3\'>não</span>" )',
        s("</span></div>"))
    corpo = junta(
        abre("Maiores gastos por deputado e concentração em fornecedor", "atenção = gasto acima de 2x a média OU mais de 70% num só fornecedor"),
        s(f"<div style='display:flex;gap:10px;font-size:11px;color:{CINZA};font-weight:600;border-bottom:1px solid #E5E7EB;padding-bottom:6px'><span style='flex:1'>Deputado</span>"
          "<span style='width:110px;text-align:right'>Gasto líquido</span><span style='width:130px;text-align:right'>% num fornecedor</span>"
          "<span style='width:76px;text-align:right'>Atenção</span></div>"),
        f'CONCATENATEX ( TOPN ( 8, {AUD}, {AUD}[total_liquido], DESC, {AUD}[id_deputado], ASC ), {linha}, "", {AUD}[total_liquido], DESC )',
        s("<div style='margin-top:12px'>" + aviso("Sinal de atenção pede conferência; não prova irregularidade. Concentração é a parcela do gasto "
                                                  "que foi para um único fornecedor.", "#FFF7E6", "#F5D58A") + "</div></div>"))
    return svg(746, 488, corpo)


# ===================== 5 · Ficha =====================
def nome_ficha():
    corpo = junta(s("<div style='display:flex;flex-direction:column;justify-content:center;height:100%'><div style='font-size:22px;font-weight:700'>"),
                  escapa("[Ficha nome]"), s(f"</div><div style='font-size:13px;color:{CINZA}'>"), escapa("[Ficha linha]"), s("</div></div>"))
    return svg(740, 62, corpo)


def kpis_ficha():
    posicao = (f"CALCULATE ( COUNTROWS ( {ATV} ), ALL ( {ATV} ), ALL ( {DEP} ), {ATV}[proposicoes_autoria] > _autoria ) + 1")
    ordem = (f'IF ( HASONEVALUE ( {DEP}[nome] ) && _autoria > 0, {posicao} & "º em autoria", "no período" )')
    cards = [cartao("Proposições de autoria", num("_autoria"), ordem, tam=26, tam_rotulo=11),
             cartao("Votos nominais", num("[Votos do deputado]"), s("na legislatura"), tam=26, tam_rotulo=11),
             cartao("Fidelidade ao partido", f'{dec("[Fidelidade ao partido]", "0.0")} & "%"', s("com orientação"), ROXO_P, 26, 11),
             cartao("Alinhamento ao Governo", f'{dec("[Governismo (deputado)]", "0.0")} & "%"', s("com orientação"), ROXO_P, 26, 11),
             cartao("Cota parlamentar (CEAP)", reais("[Gasto CEAP auditado]"), 'FORMAT ( [Documentos CEAP] + 0, "#,0", "pt-BR" ) & " doc."', tam=24, tam_rotulo=11)]
    corpo = junta(s("<div style='display:flex;gap:16px;height:100%'>"), *cards, s("</div>"))
    return svg(1232, 84, corpo, "VAR _autoria = [Total proposicoes] + 0")


def caixas_ficha():
    corpo = junta(s("<div style='display:flex;gap:16px;height:100%'>"),
                  cartao("Concentração", "[Concentracao do deputado]", s("1 fornecedor"), tam=24, tam_rotulo=11),
                  cartao("Gasto vs média", "[Gasto vs media]", s("dos deputados"), tam=24, tam_rotulo=11), s("</div>"))
    return svg(400, 100, corpo)


def recentes_ficha():
    linha = junta(s("<div style='display:flex;gap:10px;align-items:center;height:44px;border-bottom:1px solid #EEF0F3;font-size:12px'><b style='width:108px'>"),
                  f"{F}[proposicao]", s(f"</b><span style='flex:1;{CORTA}'>"), curto(f"{F}[tema_ia]"),
                  s(f"</span><span style='color:{CINZA}'>"), f'FORMAT ( {F}[dia_apresentacao], "dd/MM" )', s("</span></div>"))
    corpo = junta(abre("Proposições recentes", "da mais nova para a mais antiga"),
                  f'CONCATENATEX ( TOPN ( 8, {F}, {F}[dia_apresentacao], DESC, {F}[proposicao], DESC ), {linha}, "", '
                  f"{F}[dia_apresentacao], DESC, {F}[proposicao], DESC )", s("</div>"))
    return svg(400, 450, corpo)


# ===================== 6 · Comparador =====================
def _numero(i, p):
    prop = f"CALCULATE ( COUNTROWS ( {F} ), {F}[sigla_partido_autor] = {p} ) + 0"
    deps = f"CALCULATE ( COUNTROWS ( dim_mapa_deputados ), dim_mapa_deputados[sigla_partido] = {p} )"
    soma = lambda c: f"CALCULATE ( SUM ( {RK}[{c}] ), {RK}[sigla_partido] = {p} )"
    return [prop, f"DIVIDE ( {prop}, {deps} )",
            f'DIVIDE ( {soma("votos_sim")}, {soma("total_votos")} )', f'DIVIDE ( {soma("votos_nao")}, {soma("total_votos")} )',
            f'DIVIDE ( {soma("votos_outros")}, {soma("total_votos")} )',
            f"CALCULATE ( SUM ( {AUD}[total_liquido] ), {AUD}[sigla_partido] = {p} )",
            f"CALCULATE ( AVERAGE ( {AUD}[total_liquido] ), {AUD}[sigla_partido] = {p} )",
            f'CALCULATE ( COUNTROWS ( {F} ), {F}[sigla_partido_autor] = {p}, {F}[nivel_criticidade] = "ALTO" ) + 0',
            f"CALCULATE ( AVERAGE ( {COE}[pct_governismo] ), {COE}[sigla_partido] = {p} )",
            f"CALCULATE ( [Fidelidade ao partido], {FID}[sigla_partido] = {p} )",
            f"CALCULATE ( AVERAGE ( {COE}[indice_rice] ), {COE}[sigla_partido] = {p} )", deps][i - 1]


NOMES_INDICADORES = ["Proposições apresentadas", "Proposições por deputado", "Votaram Sim (nominais)", "Votaram Não (nominais)",
                     "Sem registro e outros", "Gasto CEAP total", "CEAP por deputado com despesas", "Proposições com criticidade ALTO",
                     "Alinhamento ao Governo", "Fidelidade à orientação", "Coesão interna (índice de Rice)", "Deputados com votos no mapa"]


def indicadores_comparador():
    variaveis = ['VAR _a = SELECTEDVALUE ( \'Partido A\'[Partido A] ) VAR _b = SELECTEDVALUE ( \'Partido B\'[Partido B] )']
    linhas = []
    for i, nome in enumerate(NOMES_INDICADORES, 1):
        variaveis.append(f"VAR _x{i} = {_numero(i, '_a')} VAR _y{i} = {_numero(i, '_b')}")
        metade = []
        for lado, v, cor in (("A", f"_x{i}", ROXO), ("B", f"_y{i}", CIANO)):
            metade.append(junta(
                s("<span style='flex:1;display:flex;align-items:center;gap:8px'><span style='width:110px;background:#EEF0F3;height:13px;border-radius:3px'>"
                  f"<span style='display:block;height:13px;background:{cor};border-radius:3px;width:"),
                css(f"DIVIDE ( {v}, MAX ( _x{i}, _y{i} ) ) * 100"), s("%'></span></span><b style='white-space:nowrap'>"),
                f"CALCULATE ( [Lado {lado}], '{LIN}'[Ordem] = {i} )", s("</b></span>")))
        linhas.append(junta(s(f"<div style='display:flex;align-items:center;height:36px;border-bottom:1px solid #EEF0F3;font-size:12px'>"
                              f"<span style='width:236px;{CORTA}'>{nome}</span>"), *metade, s("</div>")))
    corpo = junta(
        abre("Indicadores lado a lado", "valores por deputado ajudam a compensar o tamanho das bancadas"),
        s(f"<div style='display:flex;font-size:11px;color:{CINZA};font-weight:600;border-bottom:1px solid #E5E7EB;padding-bottom:6px'>"
          "<span style='width:236px'>Indicador</span><span style='flex:1'>"), "_a", s("</span><span style='flex:1'>"), "_b", s("</span></div>"),
        *linhas,
        s("<div style='margin-top:10px'>" + aviso("Leitura cuidadosa: os valores descrevem o que está na base. Nenhum indicador, sozinho, mostra "
                                                  "posição política nem qualidade.") + "</div></div>"))
    return svg(700, 590, corpo, " ".join(variaveis))


# ===================== 8 · Sobre =====================
def sobre():
    def coluna(titulo, itens, vermelho=False):
        caixas = "".join(
            f"<div style='background:#FEF3F2;border:1px solid #FECDCA;border-radius:6px;padding:8px 10px'>{t}</div>" if vermelho
            else f"<div><b>{t.split(':', 1)[0]}:</b>{t.split(':', 1)[1]}</div>" for t in itens)
        return (f"<div style='flex:1;{CARTAO}height:480px;padding:14px 18px'><div style='font-size:14px;font-weight:700;margin-bottom:10px'>{titulo}</div>"
                f"<div style='display:flex;flex-direction:column;gap:10px;font-size:12px;line-height:1.55;color:#374151'>{caixas}</div></div>")

    c1 = coluna("De onde vêm os dados", [
        "Fonte única: API de dados abertos da Câmara dos Deputados.",
        "Atualização: ingestão diária automática (GitHub Actions); o horário de início pode atrasar. O painel só muda quando é atualizado e republicado.",
        "Janelas: proposições desde @INICIO@; votos nominais da legislatura inteira; cota parlamentar de @COTA@.",
        "Votos nominais: só existem em votações nominais. Na base: @VOTACOES@ votações e @VOTOS@ votos.",
        "Votos vazios: parte dos registros chega sem tipo de voto e nunca é contada como Sim, Não ou abstenção.",
        "Estornos da CEAP: ficam fora dos totais e são guardados à parte."])
    c2 = coluna("Como cada indicador é calculado", [
        "Tema: uma IA compara a ementa com 10 temas fixos. Em amostra de 25, 15 estavam certos, 5 discutíveis e 5 errados.",
        "Resumo executivo: gerado por IA a partir da ementa; confira o texto oficial.",
        "Criticidade: avaliação da IA mais regra fixa: urgência nunca fica em BAIXO. É sinal de atenção, não juízo de mérito.",
        "Atenção na CEAP: gasto acima de 2x a média, ou mais de 70% com um só fornecedor (gasto de ao menos R$ 10 mil).",
        "Coesão e mapa: baseados nos votos Sim e Não; medem semelhança de voto, não ideologia.",
        "Por deputado: o comparador mostra também valores por deputado, para não favorecer bancadas grandes."])
    c3 = coluna("O que este painel não diz", [
        "Não avalia a qualidade, o mérito ou a honestidade de nenhum parlamentar.",
        "Concentração de gasto ou gasto acima da média não prova irregularidade.",
        "Muitas proposições não significam bom desempenho; poucas não significam o contrário.",
        "Não recomenda voto nem ranqueia melhores e piores.",
        "Temas e resumos de IA podem errar: confira o texto oficial antes de citar."], vermelho=True)
    topo = ("<div style='font-size:22px;font-weight:700'>Sobre os dados: o que este painel mede e o que ele não diz</div>"
            f"<div style='font-size:13px;color:{CINZA};margin:2px 0 14px 0'>Mesmos indicadores para todos, ordem neutra, fonte à vista e erros corrigíveis.</div>"
            "<div style='display:flex;gap:16px'>")
    dinamicos = {
        "@INICIO@": f'FORMAT ( CALCULATE ( MIN ( {F}[dia_apresentacao] ), ALL ( {F} ) ), "dd/MM/yyyy" )',
        "@COTA@": periodo_cota(),
        "@VOTACOES@": 'FORMAT ( CALCULATE ( [Total votacoes], ALL ( fact_votacoes ) ), "#,0", "pt-BR" )',
        "@VOTOS@": 'FORMAT ( CALCULATE ( [Total votos], ALL ( vw_votos_partido ) ), "#,0", "pt-BR" )'}
    inicio = s(topo + c1)
    for marca, dax in dinamicos.items():
        assert marca in inicio, marca
        inicio = inicio.replace(marca, '" & ' + dax + ' & "')
    corpo = junta(inicio, s(c2), s(c3),
                  s(f"</div><div style='display:flex;justify-content:space-between;font-size:12px;color:{CINZA};margin-top:14px'><span>Proposições na base até "),
                  f'FORMAT ( CALCULATE ( MAX ( {F}[dia_apresentacao] ), ALL ( {F} ) ), "dd/MM/yyyy" )',
                  s(" · código e documentação no repositório do projeto</span><span>Projeto independente; não é um canal oficial da Câmara dos Deputados.</span></div>"),
                  s(f"<div style='margin-top:8px;padding-top:8px;border-top:1px solid #E5E7EB;font-size:12px;color:{CINZA}'>"
                    f"<b style='color:{ROXO_P}'>SQUAD 22001</b> · Bernardo Castro, Filomena Bendje e Lucas Eduardo Prado Delfino · "
                    "Pós Tech em Engenharia de Dados &amp; IA · Xperiun · Prof. Iago Braz</div>"))
    return svg(1232, 630, corpo)


MEDIDAS = {
    "HTML Radar KPIs": kpis_radar(), "HTML Radar Criticas": criticas_radar(), "HTML Matriz": matriz(),
    "HTML Partidos KPIs": kpis_partidos(), "HTML Partidos Deputados": deputados_ativos(),
    "HTML CEAP KPIs": kpis_ceap(), "HTML CEAP Maiores": maiores_ceap(),
    "HTML Ficha Nome": nome_ficha(), "HTML Ficha KPIs": kpis_ficha(), "HTML Ficha Caixas": caixas_ficha(), "HTML Ficha Recentes": recentes_ficha(),
    "HTML Comparador Indicadores": indicadores_comparador(), "HTML Sobre": sobre(),
}
# imagem externa nao carrega dentro do SVG: a foto da Ficha e um visual a parte, com a URL oficial
SIMPLES = {"HTML Ficha Foto": f"SELECTEDVALUE ( {DEP}[url_foto] )"}


def main():
    corpo = f"table '{TAB}'{NL}{T}lineageTag: {tag(TAB)}{NL}{NL}"
    for nome, dax in {**MEDIDAS, **SIMPLES}.items():
        corpo += f"{T}measure '{nome}' = {dax}{NL}{T*2}lineageTag: {tag(TAB, nome)}{NL}{T*2}dataCategory: ImageUrl{NL}{NL}"
    corpo += (f"{T}column Id{NL}{T*2}dataType: int64{NL}{T*2}isHidden{NL}{T*2}lineageTag: {tag(TAB, 'id')}{NL}{T*2}summarizeBy: none{NL}"
              f"{T*2}sourceColumn: [Id]{NL}{NL}{T}partition '{TAB}' = calculated{NL}{T*2}mode: import{NL}{T*2}source = ROW ( \"Id\", 1 ){NL}")
    (DEF / "tables" / f"{TAB}.tmdl").write_text(corpo, encoding="utf-8")
    modelo = DEF / "model.tmdl"
    m = modelo.read_text(encoding="utf-8").replace("\r\n", NL)
    if f"ref table '{TAB}'" not in m:
        m = m.replace(f"ref table 'Medidas painel'{NL}", f"ref table 'Medidas painel'{NL}ref table '{TAB}'{NL}")
        assert f"ref table '{TAB}'" in m
        modelo.write_text(m, encoding="utf-8")
    print(f"{len(MEDIDAS) + len(SIMPLES)} medidas HTML gravadas")


if __name__ == "__main__":
    main()
