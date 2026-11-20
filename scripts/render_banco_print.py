"""Gera docs/prints_evidencias/banco_supabase.png a partir de CONSULTAS REAIS no banco (DATABASE_URL).
Nao e captura do painel do Supabase: e a saida das consultas, renderizada em imagem."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sqlalchemy import text

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src import load  # noqa: E402

e = load.get_engine()
with e.connect() as c:
    counts = pd.DataFrame([(t, n) for t, n in load.table_counts(e).items()], columns=["tabela", "linhas"])
    periodo = c.execute(text("select min(data_apresentacao)::date, max(data_apresentacao)::date from fact_proposicoes")).fetchone()
    amostra = pd.read_sql(text(
        "select proposicao, tema_ia as tema, round(score_similaridade::numeric,2) as score, nivel_criticidade as criticidade, "
        "left(resumo_executivo_ia, 62) as resumo from vw_radar_executivo where resumo_executivo_ia is not null limit 5"), c)
    runs = pd.read_sql(text("select id_run, status, dias, finalizado_em::timestamp(0) as finalizado_em from pipeline_runs order by id_run desc limit 3"), c)

fig = plt.figure(figsize=(13, 4.4))
fig.suptitle(f"Supabase (PostgreSQL) - consultas reais  |  proposições de {periodo[0]} a {periodo[1]}", fontsize=12, x=0.01, ha="left")
ax1 = fig.add_axes([0.01, 0.38, 0.32, 0.5]); ax1.axis("off"); ax1.set_title("Linhas por tabela", loc="left", fontsize=10)
t1 = ax1.table(cellText=counts.values, colLabels=counts.columns, loc="upper left", cellLoc="left", colWidths=[0.65, 0.3]); t1.auto_set_font_size(False); t1.set_fontsize(9)
ax2 = fig.add_axes([0.36, 0.55, 0.63, 0.33]); ax2.axis("off"); ax2.set_title("vw_radar_executivo (amostra com IA)", loc="left", fontsize=10)
t2 = ax2.table(cellText=amostra.values, colLabels=amostra.columns, loc="upper left", cellLoc="left", colWidths=[0.14, 0.2, 0.06, 0.1, 0.5]); t2.auto_set_font_size(False); t2.set_fontsize(8)
ax3 = fig.add_axes([0.36, 0.12, 0.5, 0.3]); ax3.axis("off"); ax3.set_title("pipeline_runs (últimas execuções)", loc="left", fontsize=10)
t3 = ax3.table(cellText=runs.astype(str).values, colLabels=runs.columns, loc="upper left", cellLoc="left"); t3.auto_set_font_size(False); t3.set_fontsize(9)
fig.savefig(ROOT / "docs" / "prints_evidencias" / "banco_supabase.png", dpi=130, bbox_inches="tight")
print("ok")
