from common import *
D,dep=t("fact_despesas"),t("dim_deputados")
g=D.groupby("id_deputado").valor_liquido.sum().to_frame("v").join(dep.set_index("id_deputado").sigla_uf)
nac=g.v/g.v.mean()>2; uf=g.v/g.groupby("sigla_uf").v.transform("mean")>2
print("mesma estatistica (media): >2x nacional",int(nac.sum()),"| >2x media da UF",int(uf.sum()),"| nos dois",int((nac&uf).sum()),"| so nacional",int((nac&~uf).sum()),"| so UF",int((uf&~nac).sum()))
