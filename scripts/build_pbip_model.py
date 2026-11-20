"""Gera o modelo semantico (TMDL) do projeto Power BI em powerbi/Radar Legislativo.SemanticModel/definition.
Estrela: fatos (proposicoes, votos nominais, despesas, votacoes) + dimensoes (deputados, partidos, temas, calendario).
Nao inclui a coluna de embedding. A conexao usa dois parametros (Servidor, Banco); a credencial NAO e salva no arquivo."""
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEF = ROOT / "powerbi" / "Radar Legislativo.SemanticModel" / "definition"
NS = uuid.UUID("5d2b3f0e-8f8a-4c52-9d0e-0a1b2c3d4e5f")
T = "\t"


def tag(*parts):
    return str(uuid.uuid5(NS, "/".join(parts)))


def col(table, name, dtype, fmt=None, summarize="none", hidden=False, is_key=False):
    L = [f"{T}column {name}", f"{T*2}dataType: {dtype}"]
    if is_key:
        L.append(f"{T*2}isKey")
    if fmt:
        L.append(f"{T*2}formatString: {fmt}")
    if hidden:
        L.append(f"{T*2}isHidden")
    L += [f"{T*2}lineageTag: {tag(table, name)}", f"{T*2}summarizeBy: {summarize}", f"{T*2}sourceColumn: {name}", ""]
    return L


def measure(table, name, dax, fmt):
    q = f"'{name}'" if (" " in name or "%" in name) else name
    return [f"{T}measure {q} = {dax}", f"{T*2}formatString: {fmt}", f"{T*2}lineageTag: {tag(table, 'm', name)}", ""]


def m_source(item, select, extra=""):
    cols = ", ".join(f'"{c}"' for c in select)
    body = [
        "let",
        "    Fonte = PostgreSQL.Database(Servidor, Banco),",
        f'    Tab = Fonte{{[Schema="public", Item="{item}"]}}[Data],',
        f"    Sel = Table.SelectColumns(Tab, {{{cols}}})" + ("," if extra else ""),
    ]
    last = "Sel"
    if extra:
        body += extra
        last = extra[-1].split("=")[0].strip()
    body += ["in", f"    {last}"]
    return body


def table(name, columns, m_lines, measures=()):
    L = [f"table {name}", f"{T}lineageTag: {tag(name)}", ""]
    for c in columns:
        L += c
    for m in measures:
        L += m
    L += [f"{T}partition {name} = m", f"{T*2}mode: import", f"{T*2}source ="]
    L += [f"{T*4}{x}" for x in m_lines]
    L += ["", f"{T}annotation PBI_ResultType = Table", ""]
    return "\n".join(L)


tables = {}

tables["dim_partidos"] = table("dim_partidos", [
    col("dim_partidos", "id_partido", "int64", "0", hidden=True, is_key=True),
    col("dim_partidos", "sigla", "string"), col("dim_partidos", "nome", "string")],
    m_source("dim_partidos", ["id_partido", "sigla", "nome"]))

tables["dim_deputados"] = table("dim_deputados", [
    col("dim_deputados", "id_deputado", "int64", "0", hidden=True, is_key=True),
    col("dim_deputados", "nome", "string"), col("dim_deputados", "sigla_partido", "string"),
    col("dim_deputados", "id_partido", "int64", "0", hidden=True),
    col("dim_deputados", "sigla_uf", "string"), col("dim_deputados", "id_legislatura", "int64", "0", hidden=True)],
    m_source("dim_deputados", ["id_deputado", "nome", "sigla_partido", "id_partido", "sigla_uf", "id_legislatura"]))

tables["dim_temas_oficiais"] = table("dim_temas_oficiais", [
    col("dim_temas_oficiais", "id_tema", "int64", "0", hidden=True, is_key=True),
    col("dim_temas_oficiais", "nome", "string"), col("dim_temas_oficiais", "critico", "boolean")],
    m_source("dim_temas_oficiais", ["id_tema", "nome", "critico"]))

cal_m = [
    "let",
    "    Inicio = #date(2025, 1, 1),",
    "    Dias = Duration.Days(#date(2026, 12, 31) - Inicio) + 1,",
    "    Lista = List.Dates(Inicio, Dias, #duration(1, 0, 0, 0)),",
    '    T0 = Table.FromList(Lista, Splitter.SplitByNothing(), {"data"}, null, ExtraValues.Error),',
    '    Tipo = Table.TransformColumnTypes(T0, {{"data", type date}}),',
    '    Ano = Table.AddColumn(Tipo, "ano", each Date.Year([data]), Int64.Type),',
    '    Mes = Table.AddColumn(Ano, "mes", each Date.Month([data]), Int64.Type),',
    '    MesNome = Table.AddColumn(Mes, "mes_nome", each Text.Start(Date.MonthName([data], "pt-BR"), 3), type text),',
    '    Semana = Table.AddColumn(MesNome, "semana_inicio", each Date.StartOfWeek([data], Day.Monday), type date)',
    "in",
    "    Semana",
]
tables["dim_calendario"] = table("dim_calendario", [
    col("dim_calendario", "data", "dateTime", "dd/mm/yyyy", is_key=True), col("dim_calendario", "ano", "int64", "0"),
    col("dim_calendario", "mes", "int64", "0"), col("dim_calendario", "mes_nome", "string"),
    col("dim_calendario", "semana_inicio", "dateTime", "dd/mm/yyyy")], cal_m)

prop_extra = [
    '    Dia = Table.AddColumn(Sel, "dia_apresentacao", each Date.From(if Value.Is([data_apresentacao], type datetimezone) then DateTimeZone.SwitchZone([data_apresentacao], -3) else [data_apresentacao] - #duration(0, 3, 0, 0)), type date),',
    '    Rotulo = Table.AddColumn(Dia, "proposicao", each [sigla_tipo] & " " & Text.From([numero]) & "/" & Text.From([ano]), type text),',
    '    Final = Table.RemoveColumns(Rotulo, {"data_apresentacao"})',
]
tables["fact_proposicoes"] = table("fact_proposicoes", [
    col("fact_proposicoes", "id_proposicao", "int64", "0", hidden=True, is_key=True),
    col("fact_proposicoes", "proposicao", "string"), col("fact_proposicoes", "sigla_tipo", "string"),
    col("fact_proposicoes", "numero", "int64", "0", hidden=True), col("fact_proposicoes", "ano", "int64", "0", hidden=True),
    col("fact_proposicoes", "ementa", "string"), col("fact_proposicoes", "regime", "string"),
    col("fact_proposicoes", "apreciacao", "string"), col("fact_proposicoes", "sigla_orgao_status", "string"),
    col("fact_proposicoes", "url_inteiro_teor", "string"), col("fact_proposicoes", "em_urgencia", "boolean"),
    col("fact_proposicoes", "pauta_comissao", "boolean"),
    col("fact_proposicoes", "id_deputado_autor", "int64", "0", hidden=True),
    col("fact_proposicoes", "sigla_partido_autor", "string"),
    col("fact_proposicoes", "id_tema", "int64", "0", hidden=True), col("fact_proposicoes", "tema_ia", "string"),
    col("fact_proposicoes", "score_similaridade", "double", "0.00"), col("fact_proposicoes", "resumo_executivo_ia", "string"),
    col("fact_proposicoes", "impacto_setorial", "string"), col("fact_proposicoes", "nivel_criticidade", "string"),
    col("fact_proposicoes", "dia_apresentacao", "dateTime", "dd/mm/yyyy")],
    m_source("fact_proposicoes", ["id_proposicao", "sigla_tipo", "numero", "ano", "ementa", "regime", "apreciacao", "sigla_orgao_status",
                                  "url_inteiro_teor", "em_urgencia", "pauta_comissao", "id_deputado_autor", "sigla_partido_autor",
                                  "id_tema", "tema_ia", "score_similaridade", "resumo_executivo_ia", "impacto_setorial",
                                  "nivel_criticidade", "data_apresentacao"], prop_extra),
    [measure("fact_proposicoes", "Total proposicoes", "COUNTROWS ( fact_proposicoes )", "#,0"),
     measure("fact_proposicoes", "Proposicoes ALTO", 'CALCULATE ( [Total proposicoes], fact_proposicoes[nivel_criticidade] = "ALTO" )', "#,0"),
     measure("fact_proposicoes", "% ALTO", "DIVIDE ( [Proposicoes ALTO], [Total proposicoes] )", "0.0%"),
     measure("fact_proposicoes", "Em urgencia", "CALCULATE ( [Total proposicoes], fact_proposicoes[em_urgencia] = TRUE () )", "#,0"),
     measure("fact_proposicoes", "Score medio", "AVERAGE ( fact_proposicoes[score_similaridade] )", "0.00")])

tables["fact_votacoes"] = table("fact_votacoes", [
    col("fact_votacoes", "id_votacao", "string", hidden=True, is_key=True), col("fact_votacoes", "data", "dateTime", "dd/mm/yyyy"),
    col("fact_votacoes", "sigla_orgao", "string"), col("fact_votacoes", "id_proposicao_objeto", "int64", "0", hidden=True),
    col("fact_votacoes", "descricao", "string"), col("fact_votacoes", "aprovacao", "int64", "0")],
    m_source("fact_votacoes", ["id_votacao", "data", "sigla_orgao", "id_proposicao_objeto", "descricao", "aprovacao"]),
    [measure("fact_votacoes", "Total votacoes", "COUNTROWS ( fact_votacoes )", "#,0")])

tables["fact_votos_nominais"] = table("fact_votos_nominais", [
    col("fact_votos_nominais", "id_votacao", "string", hidden=True), col("fact_votos_nominais", "id_deputado", "int64", "0", hidden=True),
    col("fact_votos_nominais", "tipo_voto", "string"), col("fact_votos_nominais", "sigla_partido", "string")],
    m_source("fact_votos_nominais", ["id_votacao", "id_deputado", "tipo_voto", "sigla_partido"]),
    [measure("fact_votos_nominais", "Total votos", "COUNTROWS ( fact_votos_nominais )", "#,0"),
     measure("fact_votos_nominais", "% Sim", 'DIVIDE ( CALCULATE ( [Total votos], fact_votos_nominais[tipo_voto] = "Sim" ), [Total votos] )', "0.0%")])

desp_extra = [
    '    Dia = Table.AddColumn(Sel, "dia_documento", each try Date.From(if Value.Is([data_documento], type datetimezone) then DateTimeZone.SwitchZone([data_documento], -3) else [data_documento] - #duration(0, 3, 0, 0)) otherwise null, type nullable date),',
    '    Final = Table.RemoveColumns(Dia, {"data_documento"})',
]
tables["fact_despesas"] = table("fact_despesas", [
    col("fact_despesas", "id_deputado", "int64", "0", hidden=True), col("fact_despesas", "cod_documento", "string", hidden=True),
    col("fact_despesas", "parcela", "int64", "0", hidden=True), col("fact_despesas", "ano", "int64", "0"),
    col("fact_despesas", "mes", "int64", "0"), col("fact_despesas", "tipo_despesa", "string"),
    col("fact_despesas", "nome_fornecedor", "string"), col("fact_despesas", "cnpj_cpf_fornecedor", "string"),
    col("fact_despesas", "valor_liquido", "decimal", "#,0.00", summarize="sum"),
    col("fact_despesas", "valor_glosa", "decimal", "#,0.00", summarize="sum"),
    col("fact_despesas", "liquido_corrigido", "boolean"), col("fact_despesas", "dia_documento", "dateTime", "dd/mm/yyyy")],
    m_source("fact_despesas", ["id_deputado", "cod_documento", "parcela", "ano", "mes", "tipo_despesa", "nome_fornecedor",
                               "cnpj_cpf_fornecedor", "valor_liquido", "valor_glosa", "liquido_corrigido", "data_documento"], desp_extra),
    [measure("fact_despesas", "Gasto CEAP", "SUM ( fact_despesas[valor_liquido] )", '"R$" #,0.00'),
     measure("fact_despesas", "Documentos CEAP", "COUNTROWS ( fact_despesas )", "#,0")])

tables["vw_auditoria_ceap_deputados"] = table("vw_auditoria_ceap_deputados", [
    col("vw_auditoria_ceap_deputados", "id_deputado", "int64", "0", hidden=True), col("vw_auditoria_ceap_deputados", "nome", "string"),
    col("vw_auditoria_ceap_deputados", "sigla_partido", "string"), col("vw_auditoria_ceap_deputados", "sigla_uf", "string"),
    col("vw_auditoria_ceap_deputados", "total_liquido", "decimal", '"R$" #,0.00', summarize="sum"),
    col("vw_auditoria_ceap_deputados", "qtd_documentos", "int64", "0"), col("vw_auditoria_ceap_deputados", "qtd_fornecedores", "int64", "0"),
    col("vw_auditoria_ceap_deputados", "maior_fornecedor", "string"),
    col("vw_auditoria_ceap_deputados", "pct_concentracao_fornecedor", "decimal", "0.0"),
    col("vw_auditoria_ceap_deputados", "razao_vs_media", "decimal", "0.00"), col("vw_auditoria_ceap_deputados", "flag_atencao", "boolean")],
    m_source("vw_auditoria_ceap_deputados", ["id_deputado", "nome", "sigla_partido", "sigla_uf", "total_liquido", "qtd_documentos",
                                              "qtd_fornecedores", "maior_fornecedor", "pct_concentracao_fornecedor", "razao_vs_media", "flag_atencao"]),
    [measure("vw_auditoria_ceap_deputados", "Deputados em atencao",
             "CALCULATE ( COUNTROWS ( vw_auditoria_ceap_deputados ), vw_auditoria_ceap_deputados[flag_atencao] = TRUE () )", "#,0")])

tables["vw_volume_semanal_tema"] = table("vw_volume_semanal_tema", [
    col("vw_volume_semanal_tema", "semana", "dateTime", "dd/mm/yyyy"), col("vw_volume_semanal_tema", "tema", "string"),
    col("vw_volume_semanal_tema", "proposicoes", "int64", "0", summarize="sum"),
    col("vw_volume_semanal_tema", "criticas_alto", "int64", "0", summarize="sum"),
    col("vw_volume_semanal_tema", "em_urgencia", "int64", "0", summarize="sum")],
    m_source("vw_volume_semanal_tema", ["semana", "tema", "proposicoes", "criticas_alto", "em_urgencia"]))

rels = [
    ("fact_proposicoes", "id_tema", "dim_temas_oficiais", "id_tema"),
    ("fact_proposicoes", "id_deputado_autor", "dim_deputados", "id_deputado"),
    ("fact_proposicoes", "dia_apresentacao", "dim_calendario", "data"),
    ("fact_votos_nominais", "id_votacao", "fact_votacoes", "id_votacao"),
    ("fact_votos_nominais", "id_deputado", "dim_deputados", "id_deputado"),
    ("fact_despesas", "id_deputado", "dim_deputados", "id_deputado"),
    ("fact_despesas", "dia_documento", "dim_calendario", "data"),
    ("dim_deputados", "id_partido", "dim_partidos", "id_partido"),
]

(DEF / "tables").mkdir(exist_ok=True)
for n, content in tables.items():
    (DEF / "tables" / f"{n}.tmdl").write_text(content, encoding="utf-8")

rel_text = ""
for a, ac, b, bc in rels:
    rel_text += f"relationship {tag('rel', a, ac, b, bc)}\n{T}fromColumn: {a}.{ac}\n{T}toColumn: {b}.{bc}\n\n"
(DEF / "relationships.tmdl").write_text(rel_text, encoding="utf-8")

expr = (f'expression Servidor = "aws-0-us-east-1.pooler.supabase.com:5432" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
        f"{T}lineageTag: {tag('expr', 'Servidor')}\n\n"
        f'expression Banco = "postgres" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
        f"{T}lineageTag: {tag('expr', 'Banco')}\n")
(DEF / "expressions.tmdl").write_text(expr, encoding="utf-8")

model = (DEF / "model.tmdl").read_text(encoding="utf-8")
keep = [ln for ln in model.splitlines() if not ln.startswith("ref table") and not ln.startswith("ref expression")]
head = "\n".join(keep).rstrip("\n")
order = ["dim_partidos", "dim_deputados", "dim_temas_oficiais", "dim_calendario", "fact_proposicoes", "fact_votacoes",
         "fact_votos_nominais", "fact_despesas", "vw_auditoria_ceap_deputados", "vw_volume_semanal_tema"]
refs = "\n".join(f"ref table {n}" for n in order) + "\nref expression Servidor\nref expression Banco\n"
if "ref cultureInfo" in head:
    head = head.replace("ref cultureInfo en-US", refs + "\nref cultureInfo en-US")
else:
    head += "\n\n" + refs
(DEF / "model.tmdl").write_text(head + "\n", encoding="utf-8")
print("modelo gerado:", len(tables), "tabelas,", len(rels), "relacionamentos")
