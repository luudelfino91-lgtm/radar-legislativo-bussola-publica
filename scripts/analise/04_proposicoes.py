from common import *
import ast
P,V,Tm,dep = t("fact_proposicoes"), t("fact_votacoes"), t("dim_temas_oficiais"), t("dim_deputados")
vec=lambda s: np.array(ast.literal_eval(s),dtype=float)
E=np.vstack(P.embedding.map(vec)); E/=np.linalg.norm(E,axis=1,keepdims=True)
S=E@E.T; np.fill_diagonal(S,0)
from scipy.sparse.csgraph import connected_components
for th in [.97,.93,.90,.85]:
    n,lab=connected_components(S>=th); sz=pd.Series(lab).value_counts()
    print(f"sim>={th}: {int(sz[sz>1].sum())} proposicoes em {int((sz>1).sum())} grupos (maior {sz.max()})")
n,lab=connected_components(S>=.90); P["grupo"]=lab
for g,x in sorted(P.groupby("grupo"),key=lambda k:-len(k[1]))[:6]:
    if len(x)>1: print("  grupo",len(x),"autores",x.id_deputado_autor.nunique(),x.sigla_partido_autor.value_counts().to_dict(),"|",str(x.ementa.iloc[0])[:130])
P=P.merge(dep[["id_deputado","nome"]],left_on="id_deputado_autor",right_on="id_deputado",how="left")
a=P.groupby("nome").agg(prop=("id_proposicao","size"),dias=("data_apresentacao",lambda s: s.astype(str).str[:10].nunique()),max_dia=("data_apresentacao",lambda s:s.astype(str).str[:10].value_counts().iloc[0])).sort_values("prop",ascending=False)
print("\nautores top"); print(a.head(8)); print("autores distintos",len(a),"| top10 =",round(100*a.prop.head(10).sum()/len(P),1),"% | com 1 so:",(a.prop==1).sum())
pc=P.sigla_partido_autor.value_counts(); print("partidos top",pc.head(5).to_dict())
for partido in ["PT","PDT","PL"]:
    x=P[P.sigla_partido_autor==partido]; top=x.nome.value_counts()
    print(f"  {partido}: {len(x)} prop, {x.nome.nunique()} autores; maior autor {top.index[0]} {top.iloc[0]}")
# confianca da classificacao: margem entre 1o e 2o tema
T=np.vstack(Tm.embedding.map(vec)); T/=np.linalg.norm(T,axis=1,keepdims=True)
C=E@T.T; o=np.sort(C,axis=1); m=o[:,-1]-o[:,-2]
print("\nmargem 1o-2o tema: <0.02:",round((m<.02).mean(),3),"| <0.01:",round((m<.01).mean(),3))
amb=(m<.02)|(P.score_similaridade<.33)
print("tema pouco confiavel (margem<0.02 ou score<0.33):",int(amb.sum()),round(amb.mean(),3))
print((amb.groupby(P.tema_ia).mean().sort_values(ascending=False)*100).round(0).to_dict())
print("MPVs:"); print(P[P.sigla_tipo=="MPV"][["numero","tema_ia","score_similaridade","nivel_criticidade","em_urgencia"]].to_string(index=False))
b=lambda s:s.astype(str).str.startswith("t")|s.astype(str).eq("True")
P["urg"]=b(P.em_urgencia); P["pau"]=b(P.pauta_comissao)
print("\nurgencia",int(P.urg.sum()),"pauta",int(P.pau.sum()))
al=P[(P.nivel_criticidade=="ALTO")|P.urg]
print("ALTO/urg:",len(al),"alertados:",int(al.alertado_em.notna().sum()))
print("sem resumo:",int(P.resumo_executivo_ia.isna().sum()),"| TESTECOM:",P[P.sigla_orgao_status=="TESTECOM"][["sigla_tipo","numero","ano","ementa"]].to_dict("records"))
P["d"]=pd.to_datetime(P.data_apresentacao,utc=True,format="mixed")
print("por dia da semana",P.d.dt.dayofweek.value_counts().sort_index().to_dict())
# votacoes ligadas a proposicoes da base
V["pid"]=V.id_proposicao_objeto
lk=V[V.pid.isin(P.id_proposicao)]; print("votacoes que apontam para proposicao da base:",len(lk),"| proposicoes:",lk.pid.nunique())
V["pref"]=pd.to_numeric(V.id_votacao.str.split("-").str[0],errors="coerce")
print("pelo prefixo do id:",V[V.pref.isin(P.id_proposicao)].pref.nunique())
