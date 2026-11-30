"""Gera docs/architecture_diagram.png (matplotlib) e docs/pitch_bussola_publica.pptx (6 slides, so premissas declaradas)."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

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

# ---------------- Pitch 6 slides ----------------
NAVY, TEAL, GREY = RGBColor(0x0F, 0x17, 0x2A), RGBColor(0x0D, 0x94, 0x88), RGBColor(0x47, 0x55, 0x69)
prs = Presentation(); prs.slide_width, prs.slide_height = Inches(13.33), Inches(7.5)


def slide(title, bullets, notes=None, image=None, images=None):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bar = s.shapes.add_shape(1, 0, 0, prs.slide_width, Inches(1.2)); bar.fill.solid(); bar.fill.fore_color.rgb = NAVY; bar.line.fill.background()
    tf = s.shapes.add_textbox(Inches(0.6), Inches(0.25), Inches(12), Inches(0.8)).text_frame
    tf.text = title; tf.paragraphs[0].runs[0].font.size = Pt(30); tf.paragraphs[0].runs[0].font.bold = True
    tf.paragraphs[0].runs[0].font.color.rgb = RGBColor(255, 255, 255)
    w = Inches(12) if not image else Inches(5.6)
    box = s.shapes.add_textbox(Inches(0.6), Inches(1.6), w, Inches(5.4)).text_frame; box.word_wrap = True
    for i, b in enumerate(bullets):
        p = box.paragraphs[0] if i == 0 else box.add_paragraph()
        p.text = "• " + b; p.font.size = Pt(19); p.font.color.rgb = GREY; p.space_after = Pt(10)
    if image:
        s.shapes.add_picture(str(image), Inches(6.4), Inches(1.7), width=Inches(6.6))
    for path, left, top, width in (images or []):
        s.shapes.add_picture(str(path), Inches(left), Inches(top), width=Inches(width))
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


slide("1. O problema da Bússola Pública", [
    "Produto: relatório semanal de inteligência legislativa (R$ 15 mil/mês por cliente).",
    "Hoje: 2 analistas leem o site da Câmara à mão e consolidam em planilhas dispersas.",
    "Dores: perda de histórico, classificação temática inconsistente, alertas manuais, nenhuma métrica.",
    "Risco de negócio: o cliente descobre a urgência antes da consultoria avisar.",
])
slide("2. A solução técnica", [
    "Pipeline automatizado em 5 etapas: exploração → extração raw → transformação/carga → IA → automação.",
    "Fonte oficial e gratuita: API de Dados Abertos da Câmara (PL, PLP, PEC, MPV).",
    "IA com função de negócio: embeddings classificam o tema; LLM resume e define criticidade.",
    "Tema e criticidade disparam o alerta diário e alimentam o digest semanal — não são só colunas.",
])
slide("3. Arquitetura", [
    "Raw (JSON) → limpeza → PostgreSQL/Supabase em estrela (pgvector).",
    "Upsert idempotente: reexecutar não duplica.",
    "Quarentena de despesas inválidas; ADRs documentam divergências da API.",
    "n8n orquestra: 06h00 alerta no Telegram, sexta 17h e-mail executivo.",
], images=[(DOCS / "architecture_diagram.png", 1.77, 3.9, 9.8)])
PR = DOCS / "prints_evidencias"
slide("4. Demonstração com resultados reais", [
    "Dados reais no Supabase (30/11/2026): 385 proposições (16/10 a 27/11), 644 deputados, 8.597 votações e 460.821 votos nominais, 14.819 despesas CEAP e 12.050 orientações de bancada.",
    "IA ligada ao negócio: tema e criticidade decidem o alerta; card com foto do autor para ALTO ou urgência e resumo por tema para as demais (o print é do formato anterior).",
    "Automação: n8n consulta o banco, monta o card, envia ao Telegram e marca como alertado; ingestão diária no GitHub Actions; reexecução não duplica.",
], notes="Prints reais em docs/prints_evidencias/: consultas ao banco, execução verde no n8n e card recebido no Telegram.",
    images=[(PR / "banco_supabase.png", 0.4, 4.45, 6.1), (PR / "n8n_execucao_ok.jpg", 6.85, 4.45, 3.7), (PR / "card_telegram_n8n_real.jpg", 10.65, 4.45, 2.35)])
slide("5. ROI (premissas declaradas, sem números inventados)", [
    "Premissa A (dada pelo CEO): 2 analistas dedicados ao relatório semanal manual. O custo deles não foi informado: preencher com o valor real.",
    "Premissa B (medida): custo de IA de US$ 0,036 para classificar e resumir 291 proposições, cerca de US$ 0,13 por 1.000. Reexecutar sem novidades custa zero.",
    "Alerta: ingestão diária automática e envio ao Telegram às 06h00, em vez de leitura manual semanal.",
    "Escala: mais clientes e temas custam processamento, não horas de analista. ROI = (horas manuais x custo/hora - custo de infra e IA) / (custo de infra e IA).",
])
slide("6. Painel no Power BI e próximos passos", [
    "Painel de 8 páginas sobre o Supabase: radar executivo, evolução, partidos, CEAP, ficha do parlamentar, comparador e mapa de votos. Mapa e coesão medem semelhança de voto, não ideologia.",
    "Publicado na web (link no README). Próximos: amostra rotulada à mão para calibrar tema e criticidade, n8n em servidor permanente e Senado.",
], notes="Prints reais do Power BI Desktop em docs/prints_evidencias/powerbi_*.jpg.",
    images=[(PR / "powerbi_1_radar.jpg", 1.6, 4.3, 4.6), (PR / "powerbi_7_mapa.jpg", 7.1, 4.3, 4.6)])
prs.save(DOCS / "pitch_bussola_publica.pptx")
print("ok: png + pptx")
