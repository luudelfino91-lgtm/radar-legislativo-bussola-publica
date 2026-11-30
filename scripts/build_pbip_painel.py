"""Acrescenta ao modelo do Power BI o que as paginas no padrao do projeto de design precisam (idempotente).
Nao regenera o resto do modelo. Rodar na raiz do projeto, com o Power BI Desktop FECHADO.
Uso: python scripts/build_pbip_painel.py"""
import json
import re
import uuid
from pathlib import Path

DEF = Path("powerbi/Radar Legislativo.SemanticModel/definition")
T = "\t"
NL = "\n"


def tag(*p):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "painel/" + "/".join(p)))


def q(nome):
    return f"'{nome}'" if " " in nome else nome


def ler(nome):
    return (DEF / "tables" / f"{nome}.tmdl").read_text(encoding="utf-8").replace("\r\n", NL)


def gravar(nome, texto):
    (DEF / "tables" / f"{nome}.tmdl").write_text(texto, encoding="utf-8")


def coluna(t, n, dt, extra=()):
    linhas = [f"{T}column {q(n)}", f"{T*2}dataType: {dt}", f"{T*2}lineageTag: {tag(t, n)}", f"{T*2}summarizeBy: none",
              f"{T*2}sourceColumn: {n}"] + [f"{T*2}{e}" for e in extra]
    return NL.join(linhas) + NL * 2


def calculada(t, n, dax, extra=()):
    linhas = [f"{T}column {q(n)} = {dax}", f"{T*2}dataType: string", f"{T*2}lineageTag: {tag(t, n)}", f"{T*2}summarizeBy: none"]
    return NL.join(linhas + [f"{T*2}{e}" for e in extra]) + NL * 2


def inserir_antes_da_particao(nome, bloco, marcador):
    s = ler(nome)
    if marcador in s:
        return
    i = s.index(f"{T}partition ")
    gravar(nome, s[:i] + bloco + s[i:])


def tabela_view(nome, cols):
    nomes = ", ".join(f'"{c}"' for c, _ in cols)
    corpo = f"table {nome}{NL}{T}lineageTag: {tag(nome)}{NL}{NL}" + "".join(
        coluna(nome, c, dt, ("isHidden",) if c == "id_deputado" else ()) for c, dt in cols)
    corpo += NL.join([f"{T}partition {nome} = m", f"{T*2}mode: import", f"{T*2}source =", f"{T*4}let",
                      f"{T*4}    Fonte = PostgreSQL.Database(Servidor, Banco),",
                      f'{T*4}    Tab = Fonte{{[Schema="public", Item="{nome}"]}}[Data],',
                      f"{T*4}    Sel = Table.SelectColumns(Tab, {{{nomes}}})", f"{T*4}in", f"{T*4}    Sel", ""])
    gravar(nome, corpo)


# ---------- tabelas novas ----------
RANK, ATIV = "vw_ranking_partidos_votacoes", "vw_deputados_atividade"
tabela_view(RANK, [("sigla_partido", "string"), ("total_votos", "int64"), ("votos_sim", "int64"), ("votos_nao", "int64"),
                   ("votos_outros", "int64"), ("proposicoes_apresentadas", "int64")])
tabela_view(ATIV, [("id_deputado", "int64"), ("nome", "string"), ("sigla_partido", "string"), ("sigla_uf", "string"),
                   ("votos_nominais", "int64"), ("votacoes_participadas", "int64"), ("proposicoes_autoria", "int64")])

LIN = "Linhas comparador"
INDICADORES = ["Proposições apresentadas", "Proposições por deputado", "Votos Sim", "Votos Não", "Votos sem registro e outros",
               "Gasto CEAP total", "CEAP por deputado", "Proposições de criticidade ALTO", "Alinhamento ao Governo",
               "Fidelidade à orientação", "Coesão interna (índice de Rice)", "Deputados com votos no mapa"]
linhas = ", ".join(f'{{"{n}", {i}}}' for i, n in enumerate(INDICADORES, 1))
gravar(LIN, f"table '{LIN}'{NL}{T}lineageTag: {tag(LIN)}{NL}{NL}"
       + coluna(LIN, "Indicador", "string", ("sortByColumn: Ordem",)) + coluna(LIN, "Ordem", "int64", ("isHidden",))
       + NL.join([f"{T}partition '{LIN}' = m", f"{T*2}mode: import", f"{T*2}source =",
                  f"{T*4}#table(type table [Indicador = text, Ordem = Int64.Type], {{{linhas}}})", ""]))

# ---------- colunas novas em tabelas existentes ----------
s = ler("dim_deputados")
if "url_foto" not in s:
    s = s.replace('"id_legislatura"})', '"id_legislatura", "url_foto"})')
    i = s.index(f"{T}partition ")
    s = s[:i] + coluna("dim_deputados", "url_foto", "string", ("dataCategory: ImageUrl",)) + s[i:]
    gravar("dim_deputados", s)

inserir_antes_da_particao("dim_calendario",
                          calculada("dim_calendario", "semana_rotulo", 'FORMAT ( dim_calendario[semana_inicio], "dd/MM" )',
                                    ("sortByColumn: semana_inicio",)), "column semana_rotulo")
F = "fact_proposicoes"
por_tema = f"CALCULATE ( COUNTROWS ( {F} ), ALLEXCEPT ( {F}, {F}[tema_ia] ) )"
grupo = (f'VAR n = {por_tema} VAR acima = COUNTROWS ( FILTER ( ADDCOLUMNS ( ALL ( {F}[tema_ia] ), "@n", {por_tema} ), [@n] > n ) ) '
         f'RETURN IF ( acima < 4, {F}[tema_ia], "Outros" )')
inserir_antes_da_particao(F, calculada(F, "tema_grupo", grupo), "column tema_grupo")

T_DESP = "fact_despesas[tipo_despesa]"
curtos = [("DIVULGA", "Divulgação do mandato"), ("AERONAVES", "Aluguel de aeronaves"), ("VEÍCULOS", "Aluguel de veículos"),
          ("MANUTENÇÃO DE ESCRITÓRIO", "Escritório de apoio"), ("COMBUSTÍVEIS", "Combustíveis"), ("SIGEPA", "Passagem aérea (SIGEPA)"),
          ("PASSAGEM AÉREA - REEMBOLSO", "Passagem (reembolso)"), ("HOSPEDAGEM", "Hospedagem"), ("TELEFONIA", "Telefonia"),
          ("SEGURANÇA", "Segurança privada"), ("TÁXI", "Táxi e estacionamento"), ("MORADIA", "Auxílio-moradia")]
casos = ", ".join(f'CONTAINSSTRING ( {T_DESP}, "{k}" ), "{v}"' for k, v in curtos)
inserir_antes_da_particao("fact_despesas", calculada("fact_despesas", "tipo_curto", f"SWITCH ( TRUE (), {casos}, {T_DESP} )"),
                          "column tipo_curto")
resumo = "fact_proposicoes[resumo_executivo_ia]"
inserir_antes_da_particao(F, calculada(F, "resumo_curto", f'IF ( LEN ( {resumo} ) > 100, LEFT ( {resumo}, 97 ) & "...", {resumo} )'),
                          "column resumo_curto")

# semanas para o filtro: so as que tem proposicao (usa a coluna dia_apresentacao direto, sem relacionamento)
ini = "dim_calendario[semana_inicio]"
tem = (f'VAR _s = {ini} RETURN IF ( COUNTROWS ( FILTER ( ALL ( fact_proposicoes[dia_apresentacao] ), '
       f'fact_proposicoes[dia_apresentacao] >= _s && fact_proposicoes[dia_apresentacao] < _s + 7 ) ) > 0, "sim", "nao" )')
inserir_antes_da_particao("dim_calendario", calculada("dim_calendario", "semana_com_dados", tem), "column semana_com_dados")
inserir_antes_da_particao("dim_calendario",
                          calculada("dim_calendario", "semana_periodo", f'FORMAT ( {ini}, "dd/MM" ) & " a " & FORMAT ( {ini} + 6, "dd/MM" )',
                                    ("sortByColumn: semana_inicio",)), "column semana_periodo")

inserir_antes_da_particao("fact_proposicoes", calculada("fact_proposicoes", "todas", '"Todas"'), "column todas")

# ---------- medidas ----------
A, V, R, D = "vw_auditoria_ceap_deputados", "vw_fidelidade_deputado", RANK, "dim_deputados"
BR = '"pt-BR"'
medidas = []


def m(nome, dax, fmt=None):
    medidas.append((nome, dax, fmt))


m("Qtd demais", "[Total proposicoes] - [Proposicoes ALTO]", "#,0")
m("Pct ALTO nota", f'FORMAT ( DIVIDE ( [Proposicoes ALTO], [Total proposicoes] ), "0.0%", {BR} ) & " do total"')
m("Alertas nota", f'"de " & FORMAT ( [Total proposicoes], "#,0", {BR} ) & " proposições"')
m("Periodo dos dados", f'"Proposições de " & FORMAT ( MIN ( {F}[dia_apresentacao] ), "dd/MM", {BR} ) & " a " & FORMAT ( MAX ( {F}[dia_apresentacao] ), "dd/MM/yyyy", {BR} )')
m("Partidos cadastrados", "COUNTROWS ( dim_partidos )", "#,0")
m("Votos nominais (partidos)", f"SUM ( {R}[total_votos] )", "#,0")
prop_partido = f"CALCULATE ( [Total proposicoes], TREATAS ( VALUES ( {R}[sigla_partido] ), {F}[sigla_partido_autor] ) )"
m("Proposicoes do partido", prop_partido, "#,0")
ordem8 = f"RANKX ( ALL ( {R}[sigla_partido] ), CALCULATE ( SUM ( {R}[proposicoes_apresentadas] ) ) )"
m("Proposicoes (8 maiores)", f"IF ( {ordem8} <= 8, [Proposicoes do partido] )", "#,0")
m("Votos (8 maiores)", f"IF ( {ordem8} <= 8, [Votos nominais (partidos)] )", "#,0")
top = f"TOPN ( 1, ALL ( {R}[sigla_partido] ), [Proposicoes do partido] )"
m("Partido que mais propoe", f"CONCATENATEX ( {top}, {R}[sigla_partido], \", \" )")
m("Nota partido que mais propoe", f'FORMAT ( MAXX ( {top}, [Proposicoes do partido] ), "#,0", {BR} ) & " proposições"')
m("Autoria", f"SUM ( {ATIV}[proposicoes_autoria] )", "#,0")
m("Votos do deputado", f"SUM ( {ATIV}[votos_nominais] )", "#,0")
m("Documentos nota", 'FORMAT ( [Documentos CEAP], "#,0", "pt-BR" ) & " documentos"')
m("Deputados com despesas", "DISTINCTCOUNT ( fact_despesas[id_deputado] )", "#,0")
m("Pct em atencao", f'FORMAT ( DIVIDE ( [Deputados em atencao], COUNTROWS ( {A} ) ), "0.0%", {BR} ) & " dos deputados"')
m("Gasto CEAP (6 maiores tipos)", "IF ( RANKX ( ALL ( fact_despesas[tipo_curto] ), CALCULATE ( [Gasto CEAP], ALL ( fact_despesas[tipo_despesa] ) ) ) <= 6, [Gasto CEAP] )", '"R$" #,0')
atencao = f"SELECTEDVALUE ( {A}[flag_atencao] ) = TRUE ()"
m("ALTO (tabela)", "[Proposicoes ALTO] + 0", "#,0")
m("Urgencia (tabela)", "[Em urgencia] + 0", "#,0")
m("Atencao", f'IF ( {atencao}, "sim" )')
m("Fundo atencao", f'IF ( {atencao}, "#FEF0C7", "#FFFFFF" )')
m("Texto atencao", '"#93370D"')
m("Ficha nome", f'SELECTEDVALUE ( {D}[nome], "Todos os parlamentares" )')
m("Ficha linha", f'IF ( HASONEVALUE ( {D}[nome] ), "Deputado federal · " & SELECTEDVALUE ( {D}[sigla_partido] ) & " · " & SELECTEDVALUE ( {D}[sigla_uf] ), "escolha um parlamentar na caixa ao lado" )')
m("Concentracao do deputado", f'IF ( HASONEVALUE ( {D}[nome] ), FORMAT ( MAX ( {A}[pct_concentracao_fornecedor] ) / 100, "0.0%", {BR} ), "-" )')
m("Gasto vs media", f'IF ( HASONEVALUE ( {D}[nome] ), FORMAT ( MAX ( {A}[razao_vs_media] ), "0.00", {BR} ) & "x", "-" )')


def lado(letra):
    t = f"Partido {letra}"
    p = f"SELECTEDVALUE ( '{t}'[{t}] )"
    prop = f"CALCULATE ( [Total proposicoes], {F}[sigla_partido_autor] = p )"
    soma = lambda c: f"CALCULATE ( SUM ( {R}[{c}] ), {R}[sigla_partido] = p )"
    pct = lambda c: f'FORMAT ( DIVIDE ( {soma(c)}, {soma("total_votos")} ), "0.0%", {BR} )'
    fmt = lambda e, f: f'FORMAT ( {e}, "{f}", {BR} )'
    casos = [fmt(prop + " + 0", "#,0"), fmt(f"DIVIDE ( {prop} + 0, [{letra} deputados] )", "0.00"), pct("votos_sim"), pct("votos_nao"), pct("votos_outros"),
             f'"R$ " & ' + fmt(f"CALCULATE ( SUM ( {A}[total_liquido] ), {A}[sigla_partido] = p )", "#,0"),
             f'"R$ " & ' + fmt(f"[{letra} gasto medio CEAP]", "#,0"),
             fmt(f"CALCULATE ( [Proposicoes ALTO], {F}[sigla_partido_autor] = p ) + 0", "#,0"),
             fmt(f"[{letra} governismo] / 100", "0.0%"), fmt(f"[{letra} fidelidade media] / 100", "0.0%"),
             fmt(f"[{letra} coesao]", "0.00"), fmt(f"[{letra} deputados]", "#,0")]
    corpo = ", ".join(f"{i}, {c}" for i, c in enumerate(casos, 1))
    m(f"Lado {letra}", f"VAR p = {p} RETURN SWITCH ( SELECTEDVALUE ( '{LIN}'[Ordem] ), {corpo} )")
    m(f"{letra} pct tema", f"VAR p = {p} RETURN DIVIDE ( CALCULATE ( [Total proposicoes], {F}[sigla_partido_autor] = p ), "
                           f"CALCULATE ( [Total proposicoes], {F}[sigla_partido_autor] = p, ALL ( dim_temas_oficiais ) ) )", "0%")


lado("A")
lado("B")
MPV = "vw_mapa_partidos"
sigla = f"TREATAS ( VALUES ( {MPV}[sigla_partido] ), "
m("Mapa deputados", f"SUM ( {MPV}[deputados] )", "#,0")
m("Mapa coesao", f"CALCULATE ( AVERAGE ( vw_coesao_partido[indice_rice] ), {sigla}vw_coesao_partido[sigla_partido] ) )", "0.00")
m("Mapa governismo", f"CALCULATE ( AVERAGE ( vw_coesao_partido[pct_governismo] ), {sigla}vw_coesao_partido[sigla_partido] ) ) / 100", "0.0%")
m("Mapa fidelidade", f"CALCULATE ( [Fidelidade ao partido], {sigla}{V}[sigla_partido] ) ) / 100", "0.0%")
m("Mapa proposicoes", f"CALCULATE ( [Total proposicoes], {sigla}{F}[sigla_partido_autor] ) ) + 0", "#,0")
MP = "Medidas painel"
corpo = f"table '{MP}'{NL}{T}lineageTag: {tag(MP)}{NL}{NL}"
for nome, dax, fmt in medidas:
    corpo += f"{T}measure '{nome}' = {dax}{NL}"
    if fmt:
        corpo += f"{T*2}formatString: {fmt}{NL}"
    corpo += f"{T*2}lineageTag: {tag(MP, nome)}{NL}{NL}"
corpo += (f"{T}column Id{NL}{T*2}dataType: int64{NL}{T*2}isHidden{NL}{T*2}lineageTag: {tag(MP, 'id')}{NL}{T*2}summarizeBy: none{NL}"
          f"{T*2}sourceColumn: [Id]{NL}{NL}{T}partition '{MP}' = calculated{NL}{T*2}mode: import{NL}{T*2}source = ROW ( \"Id\", 1 ){NL}")
gravar(MP, corpo)

# ---------- registro no modelo e relacionamento ----------
novas = [RANK, ATIV, LIN, MP]
mp = DEF / "model.tmdl"
s = mp.read_text(encoding="utf-8").replace("\r\n", NL)
for n in novas:
    if f"ref table {q(n)}{NL}" not in s:
        s = s.replace(f"ref table vw_volume_semanal_tema{NL}", f"ref table vw_volume_semanal_tema{NL}ref table {q(n)}{NL}")
achado = re.search(r"annotation PBI_QueryOrder = (\[.*?\])", s)
if achado:
    ordem = json.loads(achado.group(1))
    ordem += [n for n in novas if n not in ordem]
    s = s.replace(achado.group(1), json.dumps(ordem, ensure_ascii=False, separators=(",", ":")))
mp.write_text(s, encoding="utf-8")

rp = DEF / "relationships.tmdl"
r = rp.read_text(encoding="utf-8").replace("\r\n", NL)
if f"fromColumn: {ATIV}.id_deputado" not in r:
    r = r.rstrip() + f"{NL}{NL}relationship {tag('rel', ATIV)}{NL}{T}fromColumn: {ATIV}.id_deputado{NL}{T}toColumn: dim_deputados.id_deputado{NL}"
rp.write_text(r, encoding="utf-8")
print(f"modelo atualizado: {len(medidas)} medidas, tabelas {novas}")
