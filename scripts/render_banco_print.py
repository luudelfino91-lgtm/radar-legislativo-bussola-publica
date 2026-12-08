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
    periodo = c.execute(text("select min((data_apresentacao at time zone 'America/Sao_Paulo')::date), max((data_apresentacao at time zone 'America/Sao_Paulo')::date) from fact_proposicoes")).fetchone()
    amostra = pd.read_sql(text(
        "select proposicao, tema_ia as tema, round(score_similaridade::numeric,2) as score, nivel_criticidade as criticidade, "
        "left(resumo_executivo_ia, 62) as resumo from vw_radar_executivo where resumo_executivo_ia is not null limit 5"), c)
    runs = pd.read_sql(text("select id_run, status, dias, finalizado_em::timestamp(0) as finalizado_em from pipeline_runs order by id_run desc limit 3"), c)

fig = plt.figure(figsize=(8.6, 3.5))
fig.suptitle(f"Supabase (PostgreSQL) - consultas reais | proposições de {periodo[0]} a {periodo[1]}", fontsize=10, x=0.01, ha="left")
amostra["resumo"] = amostra["resumo"].str[:34] + "..."
amostra["tema"] = amostra["tema"].str[:22]
ax1 = fig.add_axes([0.01, 0.1, 0.27, 0.78]); ax1.axis("off"); ax1.set_title("Linhas por tabela", loc="left", fontsize=9)
t1 = ax1.table(cellText=counts.values, colLabels=counts.columns, loc="upper left", cellLoc="left", colWidths=[0.68, 0.3]); t1.auto_set_font_size(False); t1.set_fontsize(8); t1.scale(1, 1.35)
ax2 = fig.add_axes([0.31, 0.45, 0.68, 0.43]); ax2.axis("off"); ax2.set_title("vw_radar_executivo (amostra com IA)", loc="left", fontsize=9)
t2 = ax2.table(cellText=amostra.values, colLabels=amostra.columns, loc="upper left", cellLoc="left", colWidths=[0.17, 0.25, 0.08, 0.12, 0.38]); t2.auto_set_font_size(False); t2.set_fontsize(7); t2.scale(1, 1.3)
ax3 = fig.add_axes([0.31, 0.05, 0.5, 0.3]); ax3.axis("off"); ax3.set_title("pipeline_runs (últimas execuções)", loc="left", fontsize=9)
t3 = ax3.table(cellText=runs.astype(str).values, colLabels=runs.columns, loc="upper left", cellLoc="left", colWidths=[0.14, 0.14, 0.12, 0.6]); t3.auto_set_font_size(False); t3.set_fontsize(7.5); t3.scale(1, 1.3)
fig.savefig(ROOT / "docs" / "prints_evidencias" / "banco_supabase.png", dpi=130, bbox_inches="tight")
print("ok")
