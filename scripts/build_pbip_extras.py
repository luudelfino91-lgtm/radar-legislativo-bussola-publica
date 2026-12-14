"""Acrescenta ao modelo do Power BI as tabelas de fidelidade, coesao e mapa (idempotente; nao regenera o resto do modelo)."""
import re, uuid
from pathlib import Path

DEF = Path("powerbi/Radar Legislativo.SemanticModel/definition")
T = "\t"


def tag(*p):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "extras/" + "/".join(p)))


def col(t, n, dt, fmt=None, summ="none", hidden=False):
    s = f"{T}column {n}\n{T*2}dataType: {dt}\n"
    if hidden:
        s += f"{T*2}isHidden\n"
    if fmt:
        s += f"{T*2}formatString: {fmt}\n"
    s += f"{T*2}lineageTag: {tag(t, n)}\n{T*2}summarizeBy: {summ}\n{T*2}sourceColumn: {n}\n\n"
    return s


def meas(t, n, dax, fmt):
    return f"{T}measure '{n}' = {dax}\n{T*2}formatString: {fmt}\n{T*2}lineageTag: {tag(t, 'm', n)}\n\n"


def table(name, cols, measures=""):
    body = f"table {name}\n{T}lineageTag: {tag(name)}\n\n{measures}" + "".join(col(name, *c[:1], *c[1:]) if False else col(name, *c) for c in cols)
    names = ", ".join(f'"{c[0]}"' for c in cols)
    body += (f"{T}partition {name} = m\n{T*2}mode: import\n{T*2}source =\n{T*4}let\n"
             f'{T*4}    Fonte = PostgreSQL.Database(Servidor, Banco),\n'
             f'{T*4}    Tab = Fonte{{[Schema="public", Item="{name}"]}}[Data],\n'
             f"{T*4}    Sel = Table.SelectColumns(Tab, {{{names}}})\n{T*4}in\n{T*4}    Sel\n")
    return body


def calc_table(name, dax, colname):
    """Tabela de parametro desconectada (M), alimentada pela lista de partidos da view de coesao."""
    nl = chr(10)
    q = chr(39)
    linhas = [
        f"table {q}{name}{q}", f"{T}lineageTag: {tag(name)}", "",
        f"{T}column {q}{colname}{q}", f"{T*2}dataType: string", f"{T*2}lineageTag: {tag(name, colname)}",
        f"{T*2}summarizeBy: none", f"{T*2}sourceColumn: {colname}", "",
        f"{T}partition {q}{name}{q} = m", f"{T*2}mode: import", f"{T*2}source =", f"{T*4}let",
        f'{T*4}    Fonte = PostgreSQL.Database(Servidor, Banco),',
        f'{T*4}    Tab = Fonte{{[Schema="public", Item="vw_coesao_partido"]}}[Data],',
        f'{T*4}    Sel = Table.RenameColumns(Table.SelectColumns(Tab, {{"sigla_partido"}}), {{{{"sigla_partido", "{colname}"}}}})',
        f"{T*4}in", f"{T*4}    Sel", ""]
    return nl.join(linhas)


V = "vw_fidelidade_deputado"
C = "vw_coesao_partido"
M = "dim_mapa_deputados"
fid = table(V, [("id_deputado", "int64", "0", "none", True), ("nome", "string"), ("sigla_partido", "string"), ("sigla_uf", "string"),
                ("votos_registrados", "int64", "0", "sum"), ("votos_com_orientacao_partido", "int64", "0", "sum"),
                ("votos_fieis_partido", "int64", "0", "sum"), ("pct_fidelidade_partido", "decimal", "0.0"),
                ("votos_com_orientacao_governo", "int64", "0", "sum"), ("pct_governismo", "decimal", "0.0")],
            meas(V, "Fidelidade ao partido", f"DIVIDE ( SUM ( {V}[votos_fieis_partido] ), SUM ( {V}[votos_com_orientacao_partido] ) ) * 100", '0.0"%"')
            + meas(V, "Governismo (deputado)", f"AVERAGE ( {V}[pct_governismo] )", '0.0"%"')
            + meas(V, "Votos registrados", f"SUM ( {V}[votos_registrados] )", "#,0")
            + meas(V, "Votos com orientacao do partido", f"SUM ( {V}[votos_com_orientacao_partido] )", "#,0"))
coe = table(C, [("sigla_partido", "string"), ("votacoes", "int64", "0", "sum"), ("indice_rice", "decimal", "0.000"),
                ("pct_governismo", "decimal", "0.0"), ("votos_base_governismo", "int64", "0", "sum")],
            meas(C, "Coesao (indice de Rice)", f"AVERAGE ( {C}[indice_rice] )", "0.00")
            + meas(C, "Governismo (partido)", f"AVERAGE ( {C}[pct_governismo] )", '0.0"%"'))
mapa = table(M, [("id_deputado", "int64", "0", "none", True), ("x", "double", "0.00"), ("y", "double", "0.00"), ("nome", "string"),
                 ("sigla_partido", "string"), ("sigla_uf", "string"), ("pct_variacao_eixo1", "double", "0.0"),
                 ("pct_variacao_eixo2", "double", "0.0"), ("participacao", "double", "0.0")],
             meas(M, "Deputados no mapa", f"COUNTROWS ( {M} )", "#,0"))
MP = "vw_mapa_partidos"
mp_tab = table(MP, [("sigla_partido", "string"), ("deputados", "int64", "0", "sum"), ("x", "decimal", "0.00"), ("y", "decimal", "0.00"), ("grupo", "string")])
pa = calc_table("Partido A", f'SELECTCOLUMNS ( DISTINCT ( {C}[sigla_partido] ), "Partido A", [sigla_partido] )', "Partido A")
pb = calc_table("Partido B", f'SELECTCOLUMNS ( DISTINCT ( {C}[sigla_partido] ), "Partido B", [sigla_partido] )', "Partido B")
sel = lambda t, c: f"SELECTEDVALUE ( '{t}'[{c}] )"
cmp_meas = ""
for lado, t in (("A", "Partido A"), ("B", "Partido B")):
    s = sel(t, t)
    cmp_meas += meas("cmp", f"{lado} governismo", f"CALCULATE ( AVERAGE ( {C}[pct_governismo] ), {C}[sigla_partido] = {s} )", '0.0"%"')
    cmp_meas += meas("cmp", f"{lado} coesao", f"CALCULATE ( AVERAGE ( {C}[indice_rice] ), {C}[sigla_partido] = {s} )", "0.00")
    cmp_meas += meas("cmp", f"{lado} fidelidade media", f"CALCULATE ( [Fidelidade ao partido], {V}[sigla_partido] = {s} )", '0.0"%"')
    cmp_meas += meas("cmp", f"{lado} gasto medio CEAP", f"CALCULATE ( AVERAGE ( vw_auditoria_ceap_deputados[total_liquido] ), vw_auditoria_ceap_deputados[sigla_partido] = {s} )", '"R$" #,0')
    cmp_meas += meas("cmp", f"{lado} deputados", f"CALCULATE ( COUNTROWS ( {M} ), {M}[sigla_partido] = {s} )", "#,0")
    cmp_meas += meas("cmp", f"{lado} rotulo", f'COALESCE ( {s}, "escolha" )', "@")
IND = "Indicadores"
sw = lambda lado: ('SWITCH ( SELECTEDVALUE ( Indicadores[Indicador] ), "Alinhamento ao Governo", [' + lado + ' governismo], '
                   '"Fidelidade à orientação", [' + lado + ' fidelidade media], "Coesão interna (0 a 100)", [' + lado + ' coesao] * 100 )')
cmp_meas += meas("cmp", "Comp A", "- " + sw("A"), '"0.0;0.0"')
cmp_meas += meas("cmp", "Comp B", sw("B"), '"0.0;0.0"')
linhas = [f"table {IND}", f"{T}lineageTag: {tag(IND)}", "",
          f"{T}column Indicador", f"{T*2}dataType: string", f"{T*2}lineageTag: {tag(IND,'i')}", f"{T*2}summarizeBy: none", f"{T*2}sourceColumn: Indicador", f"{T*2}sortByColumn: Ordem", "",
          f"{T}column Ordem", f"{T*2}dataType: int64", f"{T*2}isHidden", f"{T*2}lineageTag: {tag(IND,'o')}", f"{T*2}summarizeBy: none", f"{T*2}sourceColumn: Ordem", "",
          f"{T}partition {IND} = m", f"{T*2}mode: import", f"{T*2}source =",
          f'{T*4}#table(type table [Indicador = text, Ordem = Int64.Type], {{{{"Alinhamento ao Governo", 1}}, {{"Fidelidade à orientação", 2}}, {{"Coesão interna (0 a 100)", 3}}}})', ""]
(DEF / "tables" / f"{IND}.tmdl").write_text(chr(10).join(linhas), encoding="utf-8")
medidas = (DEF / "tables" / "Medidas comparador.tmdl")
medidas.write_text(f"table 'Medidas comparador'\n{T}lineageTag: {tag('cmp')}\n\n{cmp_meas}"
                   f"{T}column Id\n{T*2}dataType: int64\n{T*2}isHidden\n{T*2}lineageTag: {tag('cmp','id')}\n{T*2}summarizeBy: none\n{T*2}sourceColumn: Id\n\n"
                   f"{T}partition 'Medidas comparador' = calculated\n{T*2}mode: import\n{T*2}source = ROW ( \"Id\", 1 )\n", encoding="utf-8")
P_ = "fact_proposicoes"
A_ = "vw_auditoria_ceap_deputados"
niv = f"SELECTEDVALUE ( {P_}[nivel_criticidade] )"
vis = "".join([
    meas("vis", "Cor fundo criticidade", f'SWITCH ( {niv}, "ALTO", "#FDE7E4", "MEDIO", "#FEF0C7", "BAIXO", "#F2F4F7", "#FFFFFF" )', "@"),
    meas("vis", "Cor texto criticidade", f'SWITCH ( {niv}, "ALTO", "#912018", "MEDIO", "#93370D", "BAIXO", "#475467", "#0F0F1A" )', "@"),
    meas("vis", "Pct ALTO texto", f'FORMAT ( DIVIDE ( [Proposicoes ALTO], [Total proposicoes] ), "0.0%" ) & " do total"', "@"),
    meas("vis", "Fundo concentracao CEAP", f'IF ( MAX ( {A_}[pct_concentracao_fornecedor] ) >= 70, "#FEF0C7", "#FFFFFF" )', "@"),
    meas("vis", "Fundo razao CEAP", f'IF ( MAX ( {A_}[razao_vs_media] ) >= 2, "#FDE7E4", "#FFFFFF" )', "@"),
    meas("vis", "Cor razao CEAP", f'IF ( MAX ( {A_}[razao_vs_media] ) >= 2, "#912018", "#0F0F1A" )', "@"),
    meas("vis", "Deputados no recorte", f"COUNTROWS ( {A_} )", "#,0"),
    meas("vis", "Qtd ALTO", f'CALCULATE ( [Total proposicoes], {P_}[nivel_criticidade] = "ALTO" )', "#,0"),
    meas("vis", "Qtd MEDIO", f'CALCULATE ( [Total proposicoes], {P_}[nivel_criticidade] = "MEDIO" )', "#,0"),
    meas("vis", "Qtd BAIXO", f'CALCULATE ( [Total proposicoes], {P_}[nivel_criticidade] = "BAIXO" )', "#,0"),
    meas("vis", "Rotulo criticidade", 'VAR _t = [Total proposicoes] RETURN '
         + '    " & '.join(f'"{r} " & FORMAT ( [Qtd {m}] + 0, "#,0" ) & " (" & FORMAT ( DIVIDE ( [Qtd {m}], _t ), "0.0%", "pt-BR" ) & ")'
                            for r, m in (("ALTO", "ALTO"), ("MÉDIO", "MEDIO"), ("BAIXO", "BAIXO"))) + '"', "@"),
    meas("vis", "Fundo poucos fornecedores", f'IF ( MIN ( {A_}[qtd_fornecedores] ) <= 3, "#FDE7E4", "#FFFFFF" )', "@")])
(DEF / "tables" / "Medidas visuais.tmdl").write_text(
    f"table 'Medidas visuais'\n{T}lineageTag: {tag('vis')}\n\n{vis}"
    f"{T}column Id\n{T*2}dataType: int64\n{T*2}isHidden\n{T*2}lineageTag: {tag('vis','id')}\n{T*2}summarizeBy: none\n{T*2}sourceColumn: Id\n\n"
    f"{T}partition 'Medidas visuais' = calculated\n{T*2}mode: import\n{T*2}source = ROW ( \"Id\", 1 )\n", encoding="utf-8")
for n, c in ((V, fid), (C, coe), (M, mapa), (MP, mp_tab), ("Partido A", pa), ("Partido B", pb)):
    (DEF / "tables" / f"{n}.tmdl").write_text(c, encoding="utf-8")

new = [V, C, M, MP, "Partido A", "Partido B", "Medidas comparador", "Medidas visuais", "Indicadores"]
mp = DEF / "model.tmdl"
s = mp.read_text(encoding="utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
for n in new:
    ref = f"ref table {'' if ' ' not in n else chr(39)}{n}{'' if ' ' not in n else chr(39)}"
    if ref not in s:
        s = s.replace(f"ref table vw_volume_semanal_tema{nl}", f"ref table vw_volume_semanal_tema{nl}{ref}{nl}")
q = re.search(r'annotation PBI_QueryOrder = (\[.*?\])', s)
if q:
    import json
    order = json.loads(q.group(1))
    for n in new:
        if n not in order:
            order.insert(order.index("vw_volume_semanal_tema") + 1, n)
    s = s.replace(q.group(1), json.dumps(order, ensure_ascii=False, separators=(",", ":")))
mp.write_text(s, encoding="utf-8")
print("tabelas acrescentadas:", new)

rp = DEF / "relationships.tmdl"
r = rp.read_text(encoding="utf-8")
nl = chr(13) + chr(10) if chr(13) in r else chr(10)
for a in (V, M, "vw_auditoria_ceap_deputados"):
    if f"fromColumn: {a}.id_deputado" not in r:
        r = r.rstrip() + f"{nl}{nl}relationship {tag('rel', a)}{nl}{T}fromColumn: {a}.id_deputado{nl}{T}toColumn: dim_deputados.id_deputado{nl}"
rp.write_text(r, encoding="utf-8")
print("relacionamentos ok")
