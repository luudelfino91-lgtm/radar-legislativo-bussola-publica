from common import *
V,VO=t("fact_votacoes"),t("vw_votos_orientados")
V["data"]=pd.to_datetime(V.data); V["sem"]=V.data.dt.year.astype(str)+"S"+((V.data.dt.month>6)+1).astype(str)
x=VO[VO.tipo_voto.isin(["Sim","Não"])].merge(V[["id_votacao","sem"]],on="id_votacao")
x=x[x.sigla_partido.isin(["PL","PT","UNIÃO","PP","PSD","MDB","REPUBLICANOS","PSB","PDT"])]
print((x.orientacao_partido.isin(["Sim","Não"]).groupby([x.sigla_partido,x["sem"]]).mean().unstack()*100).round(0).to_string())
