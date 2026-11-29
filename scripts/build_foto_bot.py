"""Gera a foto do bot do Telegram (bussola, cores da marca), legivel no recorte circular. Saida: docs/foto_bot_telegram.png"""
import math
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "docs" / "foto_bot_telegram.png"
S, K = 640, 4  # tamanho final e superamostragem (bordas suaves)
L = S * K
C = L / 2


def ponto(raio, graus):
    a = math.radians(graus - 90)  # 0 grau = norte
    return (C + raio * K * math.cos(a), C + raio * K * math.sin(a))


def circulo(d, raio, **kw):
    d.ellipse([C - raio * K, C - raio * K, C + raio * K, C + raio * K], **kw)


# fundo em degrade vertical roxo -> roxo profundo
topo, base = (124, 58, 237), (91, 33, 182)
img = Image.new("RGB", (L, L))
d = ImageDraw.Draw(img)
for y in range(L):
    f = y / (L - 1)
    d.line([(0, y), (L, y)], fill=tuple(round(a + (b - a) * f) for a, b in zip(topo, base)))

circulo(d, 232, outline=(255, 255, 255), width=18 * K)
for g in range(0, 360, 45):  # marcas dos pontos cardeais e intermediarios
    d.line([ponto(196 if g % 90 == 0 else 206, g), ponto(220, g)], fill=(167, 139, 250), width=(12 if g % 90 == 0 else 7) * K)

# agulha inclinada 45 graus: ponta ciano (nordeste), cauda branca
ang = 45
d.polygon([ponto(182, ang), ponto(48, ang + 90), ponto(48, ang - 90)], fill=(34, 211, 238))
d.polygon([ponto(182, ang + 180), ponto(48, ang + 90), ponto(48, ang - 90)], fill=(255, 255, 255))
circulo(d, 20, fill=(15, 15, 26))

img.resize((S, S), Image.LANCZOS).save(OUT)
print("escrito", OUT)
