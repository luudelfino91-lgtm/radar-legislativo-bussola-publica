"""Valida a regra de normalizacao do valorLiquido contra o Bronze (JSON bruto da CEAP).
Classifica cada despesa por padrao (valorDocumento, valorGlosa, valorLiquido) e mostra amostras reais.
Saida: docs/prints_evidencias/validacao_despesas.txt"""
import glob
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
rows = []
for f in glob.glob(str(ROOT / "data" / "raw" / "despesas" / "*.json")):
    for r in json.load(open(f, encoding="utf-8")).get("dados", []):
        rows.append(r)
df = pd.DataFrame(rows).drop_duplicates(["codDocumento", "numDocumento", "valorDocumento", "valorLiquido", "dataDocumento", "cnpjCpfFornecedor"])
for c in ["valorDocumento", "valorGlosa", "valorLiquido"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
esp = (df["valorDocumento"] - df["valorGlosa"].fillna(0)).round(2)
liq = df["valorLiquido"].round(2)


def padrao(i):
    d, g, l, e = df.at[i, "valorDocumento"], df.at[i, "valorGlosa"], liq[i], esp[i]
    if d < 0:
        return "ESTORNO_DOC_NEGATIVO (valorDocumento < 0)"
    if d == 0:
        return "DOC_ZERADO"
    if l == -e:
        return "SINAL_INVERTIDO (liquido = -(doc - glosa))"
    if l == e:
        return "OK_JA_POSITIVO (liquido = doc - glosa)"
    return "OUTRO (nao segue a formula)"


df["padrao"] = [padrao(i) for i in df.index]
out = ["# Validacao da normalizacao de valorLiquido (CEAP) - Bronze real", f"Linhas unicas analisadas: {len(df)}", ""]
out += ["## Contagem por padrao", df["padrao"].value_counts().to_string(), ""]
pd.set_option("display.width", 200)
cols = ["tipoDespesa", "valorDocumento", "valorGlosa", "valorLiquido"]
for p in df["padrao"].unique():
    s = df[df["padrao"] == p].head(5)[cols].copy()
    s["tipoDespesa"] = s["tipoDespesa"].str[:38]
    s["valorLiquido_corrigido"] = [(-v if p.startswith("SINAL") else v) for v in s["valorLiquido"]]
    out += [f"## Amostra: {p}", s.to_string(index=False), ""]
q = df[df["padrao"].isin(["ESTORNO_DOC_NEGATIVO (valorDocumento < 0)", "DOC_ZERADO", "OUTRO (nao segue a formula)"])]
out += ["## Registros que NAO sao corrigidos (continuam <= 0 e vao para a quarentena)", f"Total: {len(q)}", ""]
text = "\n".join(out)
(ROOT / "docs" / "prints_evidencias" / "validacao_despesas.txt").write_text(text, encoding="utf-8")
print(text)
