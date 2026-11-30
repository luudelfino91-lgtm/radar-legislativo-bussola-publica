"""Compara o status gravado com o status atual na API publica da Camara (so leitura; envia apenas IDs de proposicao)."""
from common import *
import requests, time
from concurrent.futures import ThreadPoolExecutor
P=t("fact_proposicoes")
s=requests.Session(); s.headers["User-Agent"]="radar-legislativo/1.0"
def get(i):
    for k in range(4):
        try:
            r=s.get(f"https://dadosabertos.camara.leg.br/api/v2/proposicoes/{i}",timeout=30)
            if r.status_code==200:
                st=r.json()["dados"].get("statusProposicao") or {}
                return {"id_proposicao":i,"regime_api":st.get("regime"),"orgao_api":st.get("siglaOrgao"),"sit_api":st.get("descricaoSituacao"),"tram_api":st.get("descricaoTramitacao"),"data_api":st.get("dataHora")}
        except requests.RequestException: pass
        time.sleep(2*(k+1))
    return {"id_proposicao":i}
with ThreadPoolExecutor(4) as ex: R=pd.DataFrame(ex.map(get,P.id_proposicao))
R.to_pickle(DB/"status_api.pkl")
M=P.merge(R,on="id_proposicao"); M=M[M.orgao_api.notna()]
print("consultadas",len(M),"de",len(P))
urg_db=M.em_urgencia.astype(str).str.lower().str.startswith("t"); urg_api=M.regime_api.fillna("").str.contains("Urg",case=False)
print("urgencia no banco:",int(urg_db.sum()),"| na API hoje:",int(urg_api.sum()),"| URGENTES HOJE E NAO MARCADAS:",int((urg_api&~urg_db).sum()))
print("orgao mudou:",int((M.sigla_orgao_status!=M.orgao_api).sum()))
print("regime ausente '.' no banco:",int((M.regime=='.').sum()),"| desses com regime definido hoje:",int(((M.regime=='.')&(M.regime_api.fillna('.')!='.')).sum()))
print("regime hoje:",M.regime_api.value_counts().head(8).to_dict())
print("orgao hoje:",M.orgao_api.value_counts().head(10).to_dict())
x=M[urg_api&~urg_db]
print(x[["sigla_tipo","numero","ano","tema_ia","nivel_criticidade","regime_api","orgao_api","data_api"]].to_string(index=False))
