from common import *
import requests, time
from concurrent.futures import ThreadPoolExecutor
P,D,dep,N = t("fact_proposicoes"),t("fact_despesas"),t("dim_deputados"),t("fact_votos_nominais")
x=P[(P.sigla_tipo=="PLP")&(P.numero==299)&(P.ano==2026)]
print("PLP 299/2026:",x[["nivel_criticidade","em_urgencia","alertado_em","tema_ia","data_apresentacao"]].to_dict("records"))
s=requests.Session(); s.headers["User-Agent"]="radar-legislativo/1.0"
def pages(url):
    out=[]
    while url:
        for k in range(4):
            r=s.get(url,timeout=40)
            if r.status_code==200: break
            time.sleep(2*(k+1))
        r.raise_for_status(); j=r.json(); out+=j["dados"]
        url=next((l["href"] for l in j["links"] if l["rel"]=="next"),None)
    return out
ids=D.id_deputado.drop_duplicates().sample(50,random_state=7).tolist()
def one(a):
    i,m=a
    r=pages(f"https://dadosabertos.camara.leg.br/api/v2/deputados/{i}/despesas?ano=2026&mes={m}&itens=100")
    return m,len(r),sum(abs(e["valorLiquido"] or 0) for e in r if (e["valorDocumento"] or 0)>0)
with ThreadPoolExecutor(4) as ex: R=list(ex.map(one,[(i,m) for i in ids for m in (9,10,11)]))
api=pd.DataFrame(R,columns=["mes","n","v"]).groupby("mes")[["n","v"]].sum()
base=D[D.id_deputado.isin(ids)].groupby("mes").valor_liquido.agg(["size","sum"])
print("\nCEAP amostra 50 deputados: banco x API hoje"); print(api.join(base).round(0))
# trocas de partido sem contar fusoes/renomeacoes
fus={"PTB":"PRD","PATRIOTA":"PRD","PATRI":"PRD","PSC":"PODE","PROS":"SOLIDARIEDADE","S.PART.":None,"SEM PARTIDO":None}
n=N.sort_values("data_registro_voto")[["id_deputado","sigla_partido"]].copy()
n["p"]=n.sigla_partido.map(lambda p: fus.get(p,p))
tr=n.dropna(subset=["p"]).groupby("id_deputado").p.agg(lambda s:list(dict.fromkeys(s)))
m=tr[tr.str.len()>1]
print("\ntrocas reais (sem fusoes):",len(m),"de",len(tr))
print("saldo liquido (primeira -> ultima sigla):")
sal=tr.str[-1].value_counts().sub(tr.str[0].value_counts(),fill_value=0).sort_values()
print(sal[sal.abs()>=5].astype(int).to_dict())
last=n.dropna(subset=["p"]).copy(); last["ano"]=N.loc[last.index,"data_registro_voto"].astype(str).str[:7]
print("trocas por mes (top):",last.groupby("id_deputado").apply(lambda g: g.ano[g.p.ne(g.p.shift())].iloc[1:].tolist(),include_groups=False).explode().value_counts().head(5).to_dict())
