"""Gera docs/fluxo_n8n.png: o fluxo do n8n redesenhado em alta resolucao (para o pitch), com as mesmas etapas e
cores do workflow (verde gatilho, azul consulta, roxo transformacao, laranja decisao, marrom notificacao, vermelho gravacao).
Fonte: workflows/n8n_radar_legislativo.json. Rode: python scripts/build_fluxo_n8n_png.py"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

SAIDA = Path(__file__).resolve().parent.parent / "docs" / "fluxo_n8n.png"
FUNDO, TEXTO, SUAVE = "#00000A", "#F5F5FF", "#C8C8FF"
COR = {"gatilho": "#1F8A4C", "consulta": "#2F6FE0", "transf": "#8A3FD1", "decisao": "#E8871E",
       "notifica": "#9C6B3F", "grava": "#D6453D"}

fig, ax = plt.subplots(figsize=(20, 9), dpi=150)
fig.patch.set_facecolor(FUNDO); ax.set_facecolor(FUNDO)
ax.set_xlim(0, 20); ax.set_ylim(0, 9); ax.axis("off")
W, H = 2.5, 1.15


def no(x, y, rotulo, tipo, sub=""):
    ax.add_patch(FancyBboxPatch((x, y), W, H, boxstyle="round,pad=0.02,rounding_size=0.18", fc=COR[tipo], ec="none"))
    ax.text(x + W / 2, y + H / 2 + (0.14 if sub else 0), rotulo, ha="center", va="center", color="white",
            fontsize=12.5, fontweight="bold")
    if sub:
        ax.text(x + W / 2, y + H / 2 - 0.27, sub, ha="center", va="center", color="#F0F0FF", fontsize=10)
    return (x, y)


def seta(a, b, de="r", para="l"):
    def ponto(p, lado):
        x, y = p
        return {"r": (x + W, y + H / 2), "l": (x, y + H / 2), "t": (x + W / 2, y + H), "b": (x + W / 2, y)}[lado]
    ax.add_patch(FancyArrowPatch(ponto(a, de), ponto(b, para), arrowstyle="-|>", mutation_scale=18, lw=2,
                                 color=SUAVE, shrinkA=2, shrinkB=2, connectionstyle="arc3,rad=0"))


# titulo e legenda
ax.text(0.5, 8.45, "Fluxo diário · 06h00 (America/Sao_Paulo)", color=TEXTO, fontsize=17, fontweight="bold", va="center")
ax.text(0.5, 8.0, "Alerta no Telegram só se houve ingestão OK nas últimas 24 h; envio com 3 tentativas; marca \"alertado_em\" depois de enviar.",
        color=SUAVE, fontsize=11.5, va="center")

# fluxo diario
a = no(0.5, 5.3, "Diário 06h00", "gatilho", "gatilho")
b = no(3.5, 5.3, "Proposições novas", "consulta", "consulta ao banco")
c = no(6.5, 5.3, "Montar card", "transf", "transformação")
d = no(9.5, 5.3, "Card individual?", "decisao", "decisão")
e = no(12.5, 6.45, "Tem foto?", "decisao", "decisão")
f = no(15.5, 7.05, "Telegram: foto", "notifica", "notificação")
g = no(15.5, 5.55, "Telegram: card", "notifica", "notificação")
h = no(12.5, 4.0, "Telegram: resumo", "notifica", "notificação")
i = no(17.3, 4.0, "Marcar alertada", "grava", "gravação")
seta(a, b); seta(b, c); seta(c, d); seta(d, e, "r", "l"); seta(e, f, "r", "l"); seta(e, g, "r", "l")
seta(d, h, "r", "l"); seta(h, i, "r", "l"); seta(g, i, "b", "t")

# separador
ax.plot([0.5, 19.5], [3.2, 3.2], color="#2A2A55", lw=1.2)

# fluxo semanal
ax.text(0.5, 2.75, "Relatório semanal · sexta 17h00", color=TEXTO, fontsize=17, fontweight="bold", va="center")
ax.text(0.5, 2.3, "E-mail executivo em HTML: volume por tema, as 5 proposições mais críticas e o partido mais ativo.",
        color=SUAVE, fontsize=11.5, va="center")
xs = [0.5, 3.6, 6.7, 9.8, 12.9, 16.0]
nos = [no(xs[0], 0.55, "Sexta 17h00", "gatilho", "gatilho"),
       no(xs[1], 0.55, "Volume por tema", "consulta", "consulta ao banco"),
       no(xs[2], 0.55, "Top 5 críticas", "consulta", "consulta ao banco"),
       no(xs[3], 0.55, "Partido mais ativo", "consulta", "consulta ao banco"),
       no(xs[4], 0.55, "Montar HTML", "transf", "transformação"),
       no(xs[5], 0.55, "E-mail executivo", "notifica", "notificação (SMTP)")]
for p, q in zip(nos, nos[1:]):
    seta(p, q)

fig.savefig(SAIDA, facecolor=FUNDO, bbox_inches="tight", pad_inches=0.25)
print("ok:", SAIDA)
