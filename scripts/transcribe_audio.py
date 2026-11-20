"""Transcreve os trechos de local_notes/audio/*.mp3 (OpenAI whisper-1, pt) para local_notes/datacast_transcricao.txt.
Material local do usuario: a pasta local_notes/ e ignorada pelo git."""
import sys
from pathlib import Path

from openai import OpenAI

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src import config  # noqa: E402

client = OpenAI(api_key=config.OPENAI_API_KEY)
parts = sorted((ROOT / "local_notes" / "audio").glob("part_*.mp3"))
texts = []
for p in parts:
    with open(p, "rb") as f:
        r = client.audio.transcriptions.create(model="whisper-1", file=f, language="pt")
    texts.append(r.text)
    print(f"{p.name}: {len(r.text)} caracteres")
out = ROOT / "local_notes" / "datacast_transcricao.txt"
out.write_text("\n\n".join(texts), encoding="utf-8")
print("salvo em", out)
