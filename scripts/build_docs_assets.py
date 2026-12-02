"""Gera docs/architecture_diagram.png (matplotlib). O pitch (pptx) e gerado por scripts/build_pitch.py."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

DOCS = Path(__file__).resolve().parent.parent / "docs"

# ---------------- PNG da arquitetura ----------------
fig, ax = plt.subplots(figsize=(13, 4.8))
ax.set_xlim(0, 13); ax.set_ylim(0, 4.8); ax.axis("off")
boxes = [
    (0.2, "API Dados Abertos\nda Câmara\n(REST + links.next)", "#dbeafe"),
    (2.7, "extract.py\nretry/backoff\ncache raw (JSON)", "#e0e7ff"),
    (5.2, "transform.py\nlimpeza · dedup\nquarentena", "#ede9fe"),
    (7.7, "load.py\nupsert idempotente\nPostgres + pgvector", "#fce7f3"),
    (10.2, "ai_enrichment.py\nembeddings + LLM\ntema · criticidade", "#fef3c7"),
]
for x, t, c in boxes:
    ax.add_patch(FancyBboxPatch((x, 2.6), 2.2, 1.6, boxstyle="round,pad=0.05", fc=c, ec="#334155"))
    ax.text(x + 1.1, 3.4, t, ha="center", va="center", fontsize=9.5)
for x in (2.4, 4.9, 7.4, 9.9):
    ax.annotate("", xy=(x + 0.3, 3.4), xytext=(x, 3.4), arrowprops=dict(arrowstyle="->", color="#334155"))
ax.add_patch(FancyBboxPatch((5.2, 0.4), 4.0, 1.2, boxstyle="round,pad=0.05", fc="#dcfce7", ec="#334155"))
ax.text(7.2, 1.0, "Supabase (PostgreSQL)\nestrela + views analíticas", ha="center", va="center", fontsize=9.5)
ax.add_patch(FancyBboxPatch((10.2, 0.4), 2.2, 1.2, boxstyle="round,pad=0.05", fc="#fee2e2", ec="#334155"))
ax.text(11.3, 1.0, "n8n\n06h00 alerta Telegram\nsex 17h digest e-mail", ha="center", va="center", fontsize=8.5)
ax.annotate("", xy=(8.5, 1.65), xytext=(8.8, 2.55), arrowprops=dict(arrowstyle="<->", color="#334155"))
ax.annotate("", xy=(10.15, 1.0), xytext=(9.25, 1.0), arrowprops=dict(arrowstyle="->", color="#334155"))
ax.annotate("", xy=(9.2, 1.45), xytext=(10.6, 2.55), arrowprops=dict(arrowstyle="->", color="#334155"))
ax.text(0.2, 0.9, "data/raw (Bronze, não versionado)\ndata/quarantine (rejeitados)", fontsize=8.5, color="#475569")
ax.set_title("Radar Legislativo · Bússola Pública — arquitetura", fontsize=12, loc="left")
fig.savefig(DOCS / "architecture_diagram.png", dpi=150, bbox_inches="tight")

print("ok: png (o pitch agora e gerado por scripts/build_pitch.py)")
