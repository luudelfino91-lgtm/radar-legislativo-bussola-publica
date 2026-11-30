from common import *
from scipy import stats
D,dep,A = t("fact_despesas"), t("dim_deputados"), t("vw_auditoria_ceap_deputados")
D=D.merge(dep[["id_deputado","nome","sigla_partido","sigla_uf"]],on="id_deputado")
A["flag"]=A.flag_atencao.astype(str).str.startswith("t")
g=D.groupby(["id_deputado","sigla_uf"]).agg(total=("valor_liquido","sum"),meses=("mes","nunique")).reset_index()
H,p=stats.kruskal(*[x.total.values for _,x in g.groupby("sigla_uf") if len(x)>=5])
eps=(H)/(len(g)-1)
uf=g.groupby("sigla_uf").total.median().sort_values()
print("KRUSKAL gasto por UF: H=%.1f p=%.2e epsilon2=%.3f"%(H,p,eps))
print("mediana por UF (menores/maiores):", uf.head(5).round(0).to_dict(), uf.tail(5).round(0).to_dict())
g["r_nac"]=g.total/g.total.mean(); g["r_uf"]=g.total/g.groupby("sigla_uf").total.transform("median")
print(">2x media nacional:",(g.r_nac>2).sum(),"| >2x mediana da UF:",(g.r_uf>2).sum(),"| em comum:",((g.r_nac>2)&(g.r_uf>2)).sum())
print("flag da view:", A.flag.sum(), "de", len(A), "| conc>70:", ((A.pct_concentracao_fornecedor>70)&(A.total_liquido>=10000)).sum(), "| razao>2:", (A.razao_vs_media>2).sum())
print("flag por n docs <=5:", A[A.qtd_documentos<=5].flag.sum(), "de", (A.qtd_documentos<=5).sum())
print("meses por deputado:", g.meses.value_counts().sort_index().to_dict())
print("deputados do cadastro sem despesa:", 513-len(g))
# duplicidade
k=["id_deputado","cnpj_cpf_fornecedor","valor_documento","data_documento"]
dup=D[D.duplicated(k,keep=False)&D.cnpj_cpf_fornecedor.notna()]
alta=dup[~dup.tipo_despesa.str.contains("PASSAGEM|TÁXI|ALIMENTA|TELEFONIA|COMBUST|POSTAIS")]
print("\nDUPLICIDADE (mesmo dep, fornecedor, valor, data): linhas",len(dup),"| fora de passagem/taxi/comb/alim/telefonia:",len(alta),"valor excedente R$",round(alta.valor_liquido.sum()-alta.drop_duplicates(k).valor_liquido.sum(),2))
x=alta.groupby(k+["tipo_despesa","nome","sigla_partido","nome_fornecedor"]).agg(n=("cod_documento","size"),docs_distintos=("cod_documento","nunique"),urls=("url_documento","nunique"),parc=("parcela","nunique"),v=("valor_liquido","sum")).reset_index().sort_values("v",ascending=False)
print(x.head(10)[["nome","tipo_despesa","valor_documento","data_documento","n","docs_distintos","urls","parc","nome_fornecedor"]].to_string())
# divulgacao e periodo eleitoral (1o turno 04/10/2026)
D["dt"]=pd.to_datetime(D.data_documento,errors="coerce",utc=True,format="mixed").dt.tz_localize(None)
dv=D[D.tipo_despesa.str.startswith("DIVULGA")]
print("\nDIVULGACAO por mes de competencia:", dv.groupby("mes").valor_liquido.agg(["size","sum"]).round(0).to_dict("index"))
print("datas do documento:", dv.dt.min(), dv.dt.max())
bins=[pd.Timestamp("2026-01-01"),pd.Timestamp("2026-09-01"),pd.Timestamp("2026-10-04"),pd.Timestamp("2026-10-26"),pd.Timestamp("2027-01-01")]
dv2=dv.assign(j=pd.cut(dv.dt,bins,labels=["<set","01set-03out","04-25out","26out+"],right=False))
print(dv2.groupby("j",observed=False).agg(n=("valor_liquido","size"),v=("valor_liquido","sum"),deps=("id_deputado","nunique")))
tot=D.groupby("mes").valor_liquido.sum(); print("total por mes", tot.round(0).to_dict())
mm=D.groupby(["mes","tipo_despesa"]).valor_liquido.sum().unstack(0).sort_values(9,ascending=False).head(6); print(mm.round(0))
# fornecedores
D["pf"]=D.cnpj_cpf_fornecedor.astype(str).str.replace(r"\.0$","",regex=True).str.replace(r"\D","",regex=True).str.len()<=11
f=D.groupby("cnpj_cpf_fornecedor").agg(v=("valor_liquido","sum"),deps=("id_deputado","nunique"),n=("valor_liquido","size"))
s=f.v.sort_values(ascending=False)/f.v.sum()
print("\nFORNECEDORES:",len(f),"| top1%% concentram %.1f%% | HHI %.4f"%(100*s.head(len(f)//100).sum(),(s**2).sum()))
print("categoria com mais gasto: HHI por tipo")
for tp,x in D.groupby("tipo_despesa"):
    sh=x.groupby("cnpj_cpf_fornecedor").valor_liquido.sum()/x.valor_liquido.sum()
    if x.valor_liquido.sum()>1e6: print("  ",tp[:45],"HHI",round((sh**2).sum(),4),"top5 %",round(100*sh.nlargest(5).sum(),1))
# valores redondos e tetos
for tp in ["DIVULGA","LOCAÇÃO OU FRETAMENTO DE VEÍ","COMBUST"]:
    x=D[D.tipo_despesa.str.startswith(tp)].valor_documento
    print(tp,"| redondos (mult. 1000):",round(100*(x%1000==0).mean(),1),"% | moda:",x.value_counts().head(3).to_dict())
v=D[D.tipo_despesa.str.startswith("LOCAÇÃO OU FRETAMENTO DE VEÍ")]
print("veiculos: >12.713,00:", (v.valor_documento>12713).sum(), "| por dep-mes >12713:", (v.groupby(["id_deputado","mes"]).valor_liquido.sum()>12713).sum())
print("sem url do documento: %.1f%% das linhas, %.1f%% do valor"%(100*D.url_documento.isna().mean(),100*D[D.url_documento.isna()].valor_liquido.sum()/D.valor_liquido.sum()))
