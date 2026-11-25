"""Mapa de alinhamentos: PCA dos votos Sim/Nao por deputado -> tabela dim_mapa_deputados (coordenadas pre-calculadas)."""
import numpy as np, pandas as pd
from sqlalchemy import text
from src.load import get_engine

MIN_VOTACAO, MIN_PART = 50, 0.30

def main():
    e = get_engine()
    q = "select id_votacao, id_deputado, tipo_voto from fact_votos_nominais where tipo_voto in ('Sim','Não')"
    with e.connect().execution_options(stream_results=True) as c:
        df = pd.concat(pd.read_sql(q, c, chunksize=50000), ignore_index=True)
    df["v"] = np.where(df.tipo_voto == "Sim", 1.0, -1.0)
    m = df.pivot_table(index="id_deputado", columns="id_votacao", values="v", aggfunc="first")
    m = m.loc[:, m.notna().sum() >= MIN_VOTACAO]
    m = m.loc[m.notna().mean(axis=1) >= MIN_PART]
    x = m.fillna(m.mean()).fillna(0).values
    x = x - x.mean(axis=0)
    u, s, vt = np.linalg.svd(x, full_matrices=False)
    var = s**2 / (s**2).sum()
    coord = u[:, :2] * s[:2]
    # orienta o eixo 1: PL a esquerda, PT a direita (convencao de leitura, nao ideologia)
    dep = pd.read_sql("select id_deputado, nome, sigla_partido, sigla_uf from dim_deputados", e).set_index("id_deputado")
    out = pd.DataFrame({"id_deputado": m.index, "x": coord[:, 0], "y": coord[:, 1]}).join(dep, on="id_deputado")
    if out[out.sigla_partido == "PT"].x.mean() < out[out.sigla_partido == "PL"].x.mean():
        out["x"] = -out["x"]
    out["pct_variacao_eixo1"] = round(float(var[0]) * 100, 1)
    out["pct_variacao_eixo2"] = round(float(var[1]) * 100, 1)
    out["participacao"] = (m.notna().mean(axis=1).values * 100).round(1)
    out = out.round({"x": 4, "y": 4})
    out.to_sql("dim_mapa_deputados", e, if_exists="replace", index=False)
    with e.begin() as c:
        c.execute(text("GRANT SELECT ON dim_mapa_deputados TO radar_leitura"))
        c.execute(text("""CREATE OR REPLACE VIEW vw_mapa_partidos AS
            SELECT sigla_partido, count(*) AS deputados, round(avg(x)::numeric, 2) AS x, round(avg(y)::numeric, 2) AS y,
                   CASE WHEN avg(x) < -10 THEN 'Perto do PL' WHEN avg(x) > 5 THEN 'Perto do PT' ELSE 'Centro do mapa' END AS grupo
            FROM dim_mapa_deputados WHERE sigla_partido IS NOT NULL GROUP BY sigla_partido HAVING count(*) >= 3"""))
        c.execute(text("GRANT SELECT ON vw_mapa_partidos TO radar_leitura"))
    print(len(out), "deputados;", m.shape[1], "votacoes; variancia eixos:", var[:2].round(3))
    print(out.groupby("sigla_partido").agg(n=("x", "size"), x=("x", "mean"), y=("y", "mean")).round(2).sort_values("n", ascending=False).head(14))

if __name__ == "__main__":
    main()
