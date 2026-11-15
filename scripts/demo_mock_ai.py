"""DEMO SIMULADO: roda a etapa de IA com um cliente OpenAI FALSO e deterministico (hash de palavras -> vetor).

ATENCAO: os temas/criticidades produzidos aqui NAO sao resultado de modelo real. Serve apenas para validar o
encanamento (UPDATEs, views, consultas do n8n) sem chave OpenAI. Use sempre um banco separado (ex.: radar_mock).

Uso: DATABASE_URL=postgresql://.../radar_mock python scripts/demo_mock_ai.py
"""
import hashlib
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import ai_enrichment, load  # noqa: E402


def _vec(text):
    v = np.zeros(1536, dtype=np.float32)
    for w in re.findall(r"\w{4,}", text.lower()):
        v[int(hashlib.md5(w[:6].encode()).hexdigest(), 16) % 1536] += 1.0
    return v


class MockOpenAI:
    def __init__(self):
        self.embeddings = NS(create=self._emb)
        self.chat = NS(completions=NS(create=self._chat))

    def _emb(self, model, input):
        data = [NS(embedding=_vec(t).tolist()) for t in input]
        return NS(data=data, usage=NS(total_tokens=sum(len(t) // 4 for t in input)))

    def _chat(self, **kw):
        user = kw["messages"][1]["content"]
        nivel = "ALTO" if re.search(r"imposto|tribut|urg[eê]ncia|energia", user.lower()) else "MEDIO"
        out = {"resumo_executivo": "[SIMULADO] Resumo gerado por mock deterministico para teste de encanamento.",
               "impacto_setorial": "[SIMULADO] Impacto setorial ficticio.", "nivel_criticidade": nivel}
        return NS(usage=NS(prompt_tokens=300, completion_tokens=80),
                  choices=[NS(message=NS(content=json.dumps(out)))])


if __name__ == "__main__":
    eng = load.get_engine()
    tracker, n = ai_enrichment.enrich(eng, MockOpenAI())
    print(f"[SIMULADO] {n} proposicoes enriquecidas com mock")
    print(tracker.report())
