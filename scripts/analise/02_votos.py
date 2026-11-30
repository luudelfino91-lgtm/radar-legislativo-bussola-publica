from common import *
V,N,O,dep = t("fact_votacoes"),t("fact_votos_nominais"),t("fact_orientacoes"),t("dim_deputados")
VO = t("vw_votos_orientados")
V["data"]=pd.to_datetime(V["data"]); V["sem"]=V.data.dt.year.astype(str)+"S"+((V.data.dt.month>6)+1).astype(str)
N=N.merge(V[["id_votacao","data","sem","aprovacao","descricao"]],on="id_votacao")
sn=N[N.tipo_voto.isin(["Sim","Não"])]
c=sn.groupby(["id_votacao","tipo_voto"]).size().unstack(fill_value=0)
c=c.join(V.set_index("id_votacao")[["data","sem","aprovacao","descricao"]])
c["maj"]=np.where(c["Sim"]>c["Não"],"Sim","Não"); c["margem"]=(c["Sim"]-c["Não"]).abs()/(c["Sim"]+c["Não"])
g=O[O.sigla_partido_bloco.str.upper().eq("GOVERNO") & O.orientacao.isin(["Sim","Não"])].set_index("id_votacao").orientacao
c["gov"]=g.reindex(c.index)
cg=c[c.gov.notna()].copy(); cg["vence"]=cg.maj==cg.gov
print("votacoes nominais",len(c),"com orientacao do governo",len(cg))
print("\nGOVERNO: maioria simples dos votos acompanha a orientacao, por semestre")
print(cg.groupby("sem").agg(n=("vence","size"),vence_pct=("vence","mean"),margem_med=("margem","median")).round(3))
print("\nvotacoes apertadas (margem<10%):", (c.margem<.1).sum(), "| unanimes (>90%):", (c.margem>.8).sum())
# apoio ao governo por partido por semestre
VO=VO.merge(V[["id_votacao","sem"]],on="id_votacao")
b=VO[VO.tipo_voto.isin(["Sim","Não"])&VO.orientacao_governo.isin(["Sim","Não"])].copy()
b["ok"]=b.tipo_voto==b.orientacao_governo
big=b.sigla_partido.value_counts().head(13).index
pv=b[b.sigla_partido.isin(big)].pivot_table(index="sigla_partido",columns="sem",values="ok",aggfunc="mean")
print("\nAPOIO AO GOVERNO (% votos iguais a orientacao) por semestre"); print((pv*100).round(1))
# estratificado: so votacoes disputadas (governo x PL em lados opostos)
pl=O[(O.sigla_partido_bloco.str.upper()=="PL")&(O.tipo_lideranca=="P")&O.orientacao.isin(["Sim","Não"])].set_index("id_votacao").orientacao
disp=[i for i in g.index if i in pl.index and pl[i]!=g[i]]
bd=b[b.id_votacao.isin(disp)&b.sigla_partido.isin(big)]
print("\nSO votacoes em que PL e Governo orientaram o oposto:",len(set(bd.id_votacao)))
print((bd.pivot_table(index="sigla_partido",columns="sem",values="ok",aggfunc="mean")*100).round(1))
n_sem=bd.drop_duplicates("id_votacao")["sem"].value_counts().sort_index(); print(n_sem.to_dict())
cd=cg[cg.index.isin(disp)]; print("governo vence nas disputadas por semestre:", cd.groupby("sem").vence.agg(["size","mean"]).round(3).to_dict("index"))
# partido pivo: divisao interna nas disputadas
r=sn[sn.id_votacao.isin(disp)].groupby(["sigla_partido","id_votacao","tipo_voto"]).size().unstack(fill_value=0)
r=r[(r.Sim+r["Não"])>=5]; rice=((r.Sim-r["Não"]).abs()/(r.Sim+r["Não"])).groupby("sigla_partido").agg(["mean","size"])
print("\ncoesao (Rice) nas disputadas"); print(rice[rice["size"]>50].sort_values("mean").round(3))
# presenca
nv=N.groupby("id_deputado").agg(votos=("id_votacao","size"),ini=("data","min"),fim=("data","max"))
datas=np.sort(c.data.values)
nv["possiveis"]=np.searchsorted(datas,nv.fim.values,"right")-np.searchsorted(datas,nv.ini.values,"left")
nv["presenca"]=nv.votos/nv.possiveis
q=nv[nv.possiveis>=200]
print("\nPRESENCA (entre 1o e ultimo voto) quantis", q.presenca.quantile([0,.05,.25,.5,.75,.95]).round(3).to_dict(), "| deputados", len(q), "| <50%:", (q.presenca<.5).sum())
pres_sem=N.groupby("sem").size()/c.groupby("sem").size(); print("quorum medio por votacao por semestre", pres_sem.round(0).to_dict())
# troca de partido
tr=N.sort_values("data").groupby("id_deputado").sigla_partido.agg(lambda s: list(dict.fromkeys(s.dropna())))
print("\nTROCA DE SIGLA entre votos: deputados com 2+:", (tr.str.len()>1).sum(), "de", len(tr))
last=N.sort_values("data").groupby("id_deputado").sigla_partido.last()
d=dep.set_index("id_deputado").sigla_partido
mm=(last!=d.reindex(last.index)); print("partido do cadastro != partido no ultimo voto:", mm.sum())
# governismo individual vs partido
ind=b.groupby(["id_deputado","sigla_partido"]).ok.agg(["mean","size"]).query("size>=200")
sp=ind.groupby("sigla_partido")["mean"].agg(["count","mean","std","min","max"]); print("\ndispersao interna do governismo"); print(sp[sp["count"]>=15].sort_values("std",ascending=False).round(3))
# queda individual: 2023-24 vs 2026
b["per"]=b["sem"].str[:4]
x=b.pivot_table(index="id_deputado",columns="per",values="ok",aggfunc=["mean","size"])
m=(x[("size","2023")].fillna(0)>=50)&(x[("size","2026")].fillna(0)>=50)
delta=x[("mean","2026")][m]-x[("mean","2023")][m]
print("\ngovernismo 2026-2023 por deputado: n",m.sum(),"mediana",round(delta.median(),3),"| caiu >20pp:",(delta<-.2).sum(),"| subiu >20pp:",(delta>.2).sum())
print("votacoes sem orientacao Gov por ano", (c.gov.isna().groupby(c.data.dt.year).mean()*100).round(1).to_dict())

# testes
from scipy import stats
for nome,tab in [("todas",cg),("disputadas",cd)]:
    a=tab[tab["sem"]=="2025S2"].vence; o=tab[tab["sem"]!="2025S2"].vence
    print("teste 2025S2 vs demais",nome,round(a.mean(),3),round(o.mean(),3),"p=%.1e"%stats.fisher_exact([[a.sum(),len(a)-a.sum()],[o.sum(),len(o)-o.sum()]])[1])
print("disputadas total: governo vence", round(cd.vence.mean(),3), len(cd))
