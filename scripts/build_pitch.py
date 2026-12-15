"""Gera docs/pitch_bussola_publica.pptx (6 slides) na identidade visual da Xperiun.

Paleta e fontes lidas do site https://xperiun.com/pos/postech/ (fundo #00000A, destaques #9696FF/#6464FF,
texto claro #F5F5FF/#C8C8FF; titulos em Syne, texto em Poppins). Sem logotipo: so texto.
Rode: python scripts/build_pitch.py
"""
from pathlib import Path

import io

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

RAIZ = Path(__file__).resolve().parent.parent
DOCS, PR = RAIZ / "docs", RAIZ / "docs" / "prints_evidencias"

FUNDO, CARTAO = RGBColor(0x00, 0x00, 0x0A), RGBColor(0x12, 0x12, 0x2E)
ROXO, ROXO_FORTE = RGBColor(0x96, 0x96, 0xFF), RGBColor(0x64, 0x64, 0xFF)
LILAS, CLARO, BRANCO = RGBColor(0xC8, 0xC8, 0xFF), RGBColor(0xF5, 0xF5, 0xFF), RGBColor(0xFF, 0xFF, 0xFF)
TITULO, CORPO = "Syne", "Poppins"

TIME = "SQUAD 22001"
CURSO = "Pós Tech em Engenharia de Dados & IA · Xperiun"
INTEGRANTES = "Bernardo Castro · Filomena Bendje · Lucas Eduardo Prado Delfino"
PROFESSOR = "Prof. Iago Braz"
TOTAL = 6

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.33), Inches(7.5)
L, A = prs.slide_width, prs.slide_height


def retangulo(s, x, y, w, h, cor, forma=MSO_SHAPE.RECTANGLE):
    r = s.shapes.add_shape(forma, x, y, w, h)
    r.fill.solid(); r.fill.fore_color.rgb = cor; r.line.fill.background(); r.shadow.inherit = False
    return r


def texto(s, x, y, w, h, linhas, tam=16, cor=CLARO, fonte=CORPO, negrito=False, alinh=PP_ALIGN.LEFT,
          ancora=MSO_ANCHOR.TOP, espaco=6):
    caixa = s.shapes.add_textbox(x, y, w, h)
    tf = caixa.text_frame; tf.word_wrap = True; tf.vertical_anchor = ancora
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    if isinstance(linhas, str):
        linhas = [linhas]
    for i, t in enumerate(linhas):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = alinh; p.space_after = Pt(espaco)
        r = p.add_run(); r.text = t
        r.font.size = Pt(tam); r.font.bold = negrito; r.font.name = fonte; r.font.color.rgb = cor
    return caixa


def base(num, titulo, notas=None):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid(); s.background.fill.fore_color.rgb = FUNDO
    retangulo(s, 0, 0, Inches(0.18), A, ROXO)
    if titulo:
        texto(s, Inches(0.7), Inches(0.45), Inches(11.9), Inches(0.9), titulo, tam=32, cor=BRANCO, fonte=TITULO, negrito=True)
        retangulo(s, Inches(0.7), Inches(1.28), Inches(1.1), Inches(0.06), ROXO)
    retangulo(s, Inches(0.7), Inches(6.98), L - Inches(1.4), Inches(0.01), RGBColor(0x2A, 0x2A, 0x55))
    texto(s, Inches(0.7), Inches(7.07), Inches(10.5), Inches(0.3), f"{TIME} · {CURSO}", tam=10.5, cor=LILAS)
    texto(s, L - Inches(2.1), Inches(7.07), Inches(1.4), Inches(0.3), f"{num} / {TOTAL}", tam=10.5, cor=ROXO,
          negrito=True, alinh=PP_ALIGN.RIGHT)
    if notas:
        s.notes_slide.notes_text_frame.text = notas
    return s


def topicos(s, x, y, w, itens, tam=17, espaco=12):
    caixa = s.shapes.add_textbox(x, y, w, Inches(4.8))
    tf = caixa.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, (destaque, resto) in enumerate(itens):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(espaco)
        a = p.add_run(); a.text = destaque + " "
        a.font.size = Pt(tam); a.font.bold = True; a.font.name = CORPO; a.font.color.rgb = ROXO
        b = p.add_run(); b.text = resto
        b.font.size = Pt(tam); b.font.name = CORPO; b.font.color.rgb = CLARO


def numero(s, x, y, w, valor, rotulo, tam=30):
    retangulo(s, x, y, w, Inches(1.25), CARTAO, MSO_SHAPE.ROUNDED_RECTANGLE).adjustments[0] = 0.12
    texto(s, x, y + Inches(0.14), w, Inches(0.6), valor, tam=tam, cor=ROXO, fonte=TITULO, negrito=True, alinh=PP_ALIGN.CENTER)
    texto(s, x + Inches(0.1), y + Inches(0.78), w - Inches(0.2), Inches(0.4), rotulo, tam=11.5, cor=LILAS, alinh=PP_ALIGN.CENTER)


def imagem(s, caminho, x, y, largura=None, height=None):
    pic = s.shapes.add_picture(caminho if isinstance(caminho, io.BytesIO) else str(caminho), x, y, width=largura, height=height)
    pic.line.color.rgb = RGBColor(0x2A, 0x2A, 0x55); pic.line.width = Pt(1)
    return pic


# 1. Capa ---------------------------------------------------------------
s = base(1, None, "Capa. Projeto Integrador da Fase 1: pipeline de ETL com IA sobre os dados abertos da Câmara dos Deputados.")
texto(s, Inches(0.9), Inches(1.0), Inches(8), Inches(0.4), "PROJETO INTEGRADOR · FASE 1", tam=13, cor=ROXO, negrito=True)
texto(s, Inches(0.9), Inches(1.6), Inches(11.5), Inches(1.5), "Radar Legislativo", tam=60, cor=BRANCO, fonte=TITULO, negrito=True)
texto(s, Inches(0.9), Inches(2.85), Inches(11.5), Inches(0.9), "Bússola Pública", tam=34, cor=ROXO, fonte=TITULO, negrito=True)
texto(s, Inches(0.9), Inches(3.85), Inches(10.8), Inches(1.0),
      "Do dado público ao alerta no Telegram às 06h: pipeline de ETL com IA sobre a API de Dados Abertos da Câmara dos Deputados",
      tam=19, cor=CLARO)
retangulo(s, Inches(0.9), Inches(5.0), Inches(1.1), Inches(0.06), ROXO)
texto(s, Inches(0.9), Inches(5.25), Inches(11.5), Inches(1.6),
      [TIME, INTEGRANTES, f"{CURSO}  ·  {PROFESSOR}", "Dezembro de 2026"], tam=15, cor=LILAS, espaco=4)

# 2. Problema -----------------------------------------------------------
s = base(2, "O problema da Bússola Pública",
         "Cenário do guia: relatório semanal vendido a R$ 15 mil por mês por cliente, feito à mão por 2 analistas.")
numero(s, Inches(0.7), Inches(1.75), Inches(3.8), "R$ 15 mil", "por mês, por cliente")
numero(s, Inches(4.75), Inches(1.75), Inches(3.8), "2 analistas", "leem o site da Câmara à mão")
numero(s, Inches(8.8), Inches(1.75), Inches(3.8), "zero", "histórico ou indicador medido")
topicos(s, Inches(0.7), Inches(3.4), Inches(11.9), [
    ("Sem base de dados:", "tudo vive em planilhas pessoais; o que foi consultado se perde."),
    ("Classificação inconsistente:", "cada analista chama o tema do jeito que quer."),
    ("Alertas dependem da memória:", "se o analista esquece, o cliente é pego desprevenido."),
    ("Não escala:", "mais clientes significam mais horas de leitura manual."),
], tam=18, espaco=14)

# 3. Solução e arquitetura ---------------------------------------------
s = base(3, "Como o pipeline resolve",
         "Cinco etapas: exploração da API, extração com JSON bruto, transformação e carga, IA e automação.")
topicos(s, Inches(0.7), Inches(1.7), Inches(5.0), [
    ("Captura:", "API oficial da Câmara, com paginação e JSON bruto salvo antes de transformar."),
    ("Banco:", "PostgreSQL no Supabase, em estrela; reexecutar não duplica."),
    ("IA com função:", "embeddings dão o tema e o LLM resume e define a criticidade, que decidem o alerta."),
    ("Automação:", "ingestão diária no GitHub Actions; n8n alerta às 06h e envia o e-mail executivo na sexta."),
], tam=15, espaco=12)
fundo_img = retangulo(s, Inches(6.0), Inches(2.0), Inches(6.7), Inches(3.7), RGBColor(0xF5, 0xF5, 0xFF), MSO_SHAPE.ROUNDED_RECTANGLE)
fundo_img.adjustments[0] = 0.03
imagem(s, DOCS / "architecture_diagram.png", Inches(6.15), Inches(2.5), Inches(6.4))

# 4. Demonstração -------------------------------------------------------
s = base(4, "Demonstração com dados reais",
         "Dados do Supabase em 14/12/2026. A imagem do banco é a saída de consultas reais (scripts/render_banco_print.py). "
         "O print do n8n Cloud mostra o workflow unificado e as execuções automáticas até 14/12. Card real recebido no grupo do Telegram, com a foto do deputado autor.")
larg, gap, x0 = Inches(2.2), Inches(0.15), Inches(0.7)
for i, (v, r) in enumerate([("626", "proposições"), ("645", "deputados"), ("8.835", "votações"),
                            ("471.175", "votos nominais"), ("40.146", "despesas CEAP")]):
    numero(s, x0 + i * (larg + gap), Inches(1.6), larg, v, r, tam=26)
Y, ALT = Inches(3.05), Inches(2.1)
banco = imagem(s, PR / "banco_supabase.png", Inches(0.7), Y, height=ALT)
# print das execucoes do n8n sem a barra lateral e o rodape
_orig = Image.open(PR / "n8n_cloud_unificado_execucoes.jpg").convert("RGB")
_buf = io.BytesIO(); _orig.crop((42, 66, 1130, 710)).save(_buf, "PNG"); _buf.seek(0)
n8n = imagem(s, _buf, banco.left + banco.width + Inches(0.2), Y, height=ALT)
tg = imagem(s, PR / "telegram_grupo_card_foto.jpg", n8n.left + n8n.width + Inches(0.2), Y, height=Inches(3.2))
for img, legenda in [(banco, "Banco no Supabase: linhas, IA e execuções"), (n8n, "n8n Cloud: execuções automáticas com sucesso")]:
    texto(s, img.left, Y + ALT + Inches(0.07), img.width, Inches(0.3), legenda, tam=11, cor=LILAS)
texto(s, tg.left, Inches(6.35), tg.width + Inches(0.3), Inches(0.3), "Card no grupo do Telegram", tam=11, cor=LILAS)
topicos(s, Inches(0.7), Inches(5.7), tg.left - Inches(0.95), [
    ("IA no negócio:", "tema e criticidade decidem quem recebe card com foto e quem entra no resumo."),
    ("Automação:", "o n8n consulta, envia e marca como alertado."),
], tam=13, espaco=8)

# 5. ROI ----------------------------------------------------------------
s = base(5, "Retorno: premissas declaradas",
         "O custo dos analistas não foi informado no guia; por isso o ROI aparece como fórmula.")
numero(s, Inches(0.7), Inches(1.75), Inches(3.8), "US$ 0,13", "de IA por 1.000 proposições")
numero(s, Inches(4.75), Inches(1.75), Inches(3.8), "US$ 0", "para reexecutar sem novidades")
numero(s, Inches(8.8), Inches(1.75), Inches(3.8), "06h00", "alerta diário, sem leitura manual")
topicos(s, Inches(0.7), Inches(3.4), Inches(11.9), [
    ("Medido:", "US$ 0,036 para classificar e resumir 291 proposições (carga de 20/11)."),
    ("Premissa do CEO:", "2 analistas no relatório semanal manual, com custo não informado."),
    ("Escala:", "mais clientes e temas custam processamento, não horas de analista."),
    ("Fórmula:", "ROI = (horas manuais × custo/hora − custo de infra e IA) ÷ (custo de infra e IA)."),
], tam=17, espaco=12)

# 6. Painel e próximos passos ------------------------------------------
s = base(6, "Painel no Power BI e próximos passos",
         "Painel de 8 páginas publicado na web. A atualização é manual: o Power BI Service recusa o certificado SSL do Supabase sem gateway.")
colw = Inches(3.9)
for k, itens in enumerate([
        [("Painel de 8 páginas:", "radar executivo, evolução, partidos, CEAP, ficha, comparador e mapa de votos.")],
        [("Limites:", "mapa e coesão medem semelhança de voto, não ideologia; a atualização do painel é manual.")],
        [("Próximos passos:", "amostra rotulada à mão para calibrar a IA, atualização automática do painel e o Senado.")]]):
    topicos(s, Inches(0.7) + k * (colw + Inches(0.2)), Inches(1.65), colw, itens, tam=13.5)
LARG = Inches(3.9)
for k, (arq, legenda) in enumerate([("powerbi_1_radar.jpg", "Radar executivo"), ("powerbi_6_comparar.jpg", "Comparador"),
                                    ("powerbi_7_mapa.jpg", "Mapa de votos")]):
    x = Inches(0.7) + k * (LARG + Inches(0.2))
    imagem(s, PR / arq, x, Inches(3.25), largura=LARG)
    texto(s, x, Inches(5.58), LARG, Inches(0.3), legenda, tam=11, cor=LILAS)
texto(s, Inches(0.7), Inches(6.3), Inches(11.9), Inches(0.3), f"Obrigado!  ·  {TIME}  ·  {INTEGRANTES}", tam=12, cor=ROXO, negrito=True)

import sys
saida = Path(sys.argv[1]) if len(sys.argv) > 1 else DOCS / "pitch_bussola_publica.pptx"
prs.save(saida)
print("ok:", saida)
