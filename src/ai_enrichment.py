"""Etapa 4 - IA aplicada. Caminho A (embeddings + similaridade de cosseno) + Caminho B (LLM com JSON estruturado)."""
import json
import logging
from dataclasses import dataclass, field

import jsonschema
import numpy as np
from sqlalchemy import text

from src import config

log = logging.getLogger("ai")

SYSTEM_PROMPT = (
    "Você é analista sênior de inteligência legislativa de uma consultoria que atende empresas. "
    "Leia a proposição e responda SOMENTE com JSON válido, sem texto fora do JSON, com as chaves: "
    "resumo_executivo (até 3 linhas, português claro, SEM juridiquês, foco em impacto de negócio), "
    "impacto_setorial (quais setores/tipos de empresa são afetados e como, em 1-2 frases) e "
    "nivel_criticidade (exatamente ALTO, MEDIO ou BAIXO). "
    "Critérios de criticidade: ALTO = muda custos, tributos, obrigações ou regras de mercado de forma ampla e/ou tem tramitação acelerada; "
    "MEDIO = impacto relevante mas restrito a nichos ou ainda em fase inicial; BAIXO = simbólico, pontual ou sem efeito econômico direto. "
    "Considere o regime de urgência e a pauta em comissão: urgência e pauta aumentam a criticidade. "
    "Use apenas as informações fornecidas; não invente fatos nem números."
)

USER_TEMPLATE = (
    "Proposição: {proposicao}\n"
    "Ementa: {ementa}\n"
    "Palavras-chave: {keywords}\n"
    "Tema (classificação por similaridade): {tema} (score {score:.2f})\n"
    "Regime de tramitação: {regime}\n"
    "Em regime de urgência: {urgencia}\n"
    "Em pauta de comissão: {pauta}\n"
    "Órgão/situação atual: {orgao} - {tramitacao}\n"
    "Responda no JSON especificado."
)

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "resumo_executivo": {"type": "string", "minLength": 10, "maxLength": 600},
        "impacto_setorial": {"type": "string", "minLength": 5, "maxLength": 500},
        "nivel_criticidade": {"type": "string", "enum": ["ALTO", "MEDIO", "BAIXO"]},
    },
    "required": ["resumo_executivo", "impacto_setorial", "nivel_criticidade"],
    "additionalProperties": False,
}
OPENAI_RESPONSE_FORMAT = {"type": "json_schema", "json_schema": {"name": "analise_proposicao", "strict": True, "schema": OUTPUT_SCHEMA}}


@dataclass
class CostTracker:
    embed_tokens: int = 0
    chat_in: int = 0
    chat_out: int = 0
    chat_calls: int = 0
    failures: int = 0
    n_items: int = 0
    details: list = field(default_factory=list)

    @property
    def cost_usd(self):
        return (self.embed_tokens * config.PRICE_EMBED_PER_M + self.chat_in * config.PRICE_CHAT_IN_PER_M
                + self.chat_out * config.PRICE_CHAT_OUT_PER_M) / 1e6

    def project(self, n):
        per = self.cost_usd / self.n_items if self.n_items else 0.0
        return per * n

    def report(self, projections=(1000,)):
        lines = [f"Itens processados: {self.n_items} | chamadas LLM: {self.chat_calls} | falhas: {self.failures}",
                 f"Tokens embeddings: {self.embed_tokens} | tokens chat in/out: {self.chat_in}/{self.chat_out}",
                 f"Custo estimado: US$ {self.cost_usd:.6f} (por item: US$ {self.project(1):.6f})"]
        for n in projections:
            lines.append(f"Projeção para {n} proposições: US$ {self.project(n):.4f}")
        return "\n".join(lines)


def parse_llm_json(raw: str) -> dict:
    """Valida o JSON do LLM contra o schema. Levanta ValueError se invalido."""
    try:
        d = json.loads(raw)
    except (TypeError, json.JSONDecodeError) as e:
        raise ValueError(f"JSON invalido: {e}") from e
    try:
        jsonschema.validate(d, OUTPUT_SCHEMA)
    except jsonschema.ValidationError as e:
        raise ValueError(f"JSON fora do schema: {e.message}") from e
    d["resumo_executivo"] = " ".join(d["resumo_executivo"].split())
    return d


def cosine_scores(vecs: np.ndarray, themes: np.ndarray):
    """Retorna (indice do tema mais proximo, score) para cada vetor."""
    a = vecs / np.linalg.norm(vecs, axis=1, keepdims=True)
    b = themes / np.linalg.norm(themes, axis=1, keepdims=True)
    sim = a @ b.T
    idx = sim.argmax(axis=1)
    return idx, sim[np.arange(len(a)), idx]


def apply_criticality_floor(nivel, em_urgencia, pauta_comissao, tema_critico):
    """Regra deterministica sobre a saida do LLM: urgencia/pauta nunca ficam em BAIXO; urgencia + tema critico => ALTO."""
    order = {"BAIXO": 0, "MEDIO": 1, "ALTO": 2}
    n = order[nivel]
    if em_urgencia or pauta_comissao:
        n = max(n, 1)
    if em_urgencia and tema_critico:
        n = 2
    return ["BAIXO", "MEDIO", "ALTO"][n]


def embed_texts(client, texts, tracker: CostTracker, batch=100):
    out = []
    for i in range(0, len(texts), batch):
        r = client.embeddings.create(model=config.EMBED_MODEL, input=texts[i:i + batch])
        tracker.embed_tokens += r.usage.total_tokens
        out.extend(d.embedding for d in r.data)
    return np.array(out, dtype=np.float32)


def _vec(v):
    return "[" + ",".join(f"{x:.8f}" for x in v) + "]"


def seed_temas(engine, client, tracker=None):
    """Garante dim_temas_oficiais com os 10 temas e vetor pre-calculado (gera so o que falta)."""
    tracker = tracker or CostTracker()
    with engine.begin() as c:
        for i, (nome, desc) in enumerate(config.TEMAS, 1):
            c.execute(text("INSERT INTO dim_temas_oficiais (id_tema, nome, descricao, critico) VALUES (:i,:n,:d,:k) "
                           "ON CONFLICT (id_tema) DO UPDATE SET nome=EXCLUDED.nome, descricao=EXCLUDED.descricao, critico=EXCLUDED.critico"),
                      dict(i=i, n=nome, d=desc, k=nome in config.TEMAS_CRITICOS))
        faltam = c.execute(text("SELECT id_tema, nome, descricao FROM dim_temas_oficiais WHERE embedding IS NULL ORDER BY id_tema")).fetchall()
    if faltam:
        vecs = embed_texts(client, [f"{r.nome}. {r.descricao}" for r in faltam], tracker)
        with engine.begin() as c:
            for r, v in zip(faltam, vecs):
                c.execute(text("UPDATE dim_temas_oficiais SET embedding = CAST(:v AS vector) WHERE id_tema=:i"), dict(v=_vec(v), i=r.id_tema))
    return tracker


def load_temas(engine):
    with engine.connect() as c:
        rows = c.execute(text("SELECT id_tema, nome, critico, embedding::text FROM dim_temas_oficiais ORDER BY id_tema")).fetchall()
    return ([(r.id_tema, r.nome, r.critico) for r in rows],
            np.array([json.loads(r[3]) for r in rows], dtype=np.float32))


def llm_enrich(client, ctx: dict, tracker: CostTracker, retries=2):
    """Chama o LLM (temperature=0.1, JSON estruturado), valida e tenta de novo em caso de falha. Retorna dict ou None."""
    user = USER_TEMPLATE.format(**ctx)
    for attempt in range(retries + 1):
        try:
            r = client.chat.completions.create(
                model=config.CHAT_MODEL, temperature=0.1, response_format=OPENAI_RESPONSE_FORMAT,
                messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}])
            tracker.chat_calls += 1
            tracker.chat_in += r.usage.prompt_tokens
            tracker.chat_out += r.usage.completion_tokens
            return parse_llm_json(r.choices[0].message.content)
        except Exception as e:  # JSON invalido, rate limit, rede...
            log.warning("LLM falhou (tentativa %d/%d) id=%s: %s", attempt + 1, retries + 1, ctx.get("proposicao"), e)
    tracker.failures += 1
    return None


def estimate_offline(ementas, n_targets=(1000,)):
    """ESTIMATIVA sem chamar a API (~4 caracteres/token). Nao substitui o dry-run real com --sample."""
    emb = sum(len(e) / 4 for e in ementas)
    chat_in = sum((len(SYSTEM_PROMPT) + len(USER_TEMPLATE) + len(e) * 1.3) / 4 for e in ementas)
    chat_out = 170 * len(ementas)
    t = CostTracker(embed_tokens=int(emb), chat_in=int(chat_in), chat_out=int(chat_out), chat_calls=len(ementas), n_items=len(ementas))
    return t


def enrich(engine, client, sample=None, tracker=None):
    """Enriquece proposicoes pendentes (embedding IS NULL). Retorna (tracker, n_enriquecidas)."""
    tracker = tracker or CostTracker()
    seed_temas(engine, client, tracker)
    temas, tvecs = load_temas(engine)
    q = ("SELECT id_proposicao, sigla_tipo, numero, ano, ementa, keywords, regime, em_urgencia, pauta_comissao, "
         "sigla_orgao_status, descricao_tramitacao FROM fact_proposicoes WHERE embedding IS NULL AND ementa IS NOT NULL "
         "ORDER BY data_apresentacao DESC" + (f" LIMIT {int(sample)}" if sample else ""))
    with engine.connect() as c:
        rows = c.execute(text(q)).mappings().all()
    if not rows:
        log.info("nenhuma proposicao pendente")
        return tracker, 0
    vecs = embed_texts(client, [r["ementa"] for r in rows], tracker)
    idx, score = cosine_scores(vecs, tvecs)
    tracker.n_items = len(rows)
    for r, v, i, s in zip(rows, vecs, idx, score):
        id_tema, tema, critico = temas[i]
        s = float(s)
        relevante = s >= config.RELEVANCE_THRESHOLD or r["em_urgencia"] or r["pauta_comissao"]
        res, imp, nivel = None, None, "BAIXO"
        if relevante:
            ctx = dict(proposicao=f"{r['sigla_tipo']} {r['numero']}/{r['ano']}", ementa=r["ementa"], keywords=r["keywords"] or "n/d",
                       tema=tema, score=s, regime=r["regime"] or "n/d", urgencia="sim" if r["em_urgencia"] else "não",
                       pauta="sim" if r["pauta_comissao"] else "não", orgao=r["sigla_orgao_status"] or "n/d",
                       tramitacao=r["descricao_tramitacao"] or "n/d")
            out = llm_enrich(client, ctx, tracker)
            if not out:  # falha do LLM: deixa pendente (embedding continua NULL) para a proxima execucao
                continue
            res, imp, nivel = out["resumo_executivo"], out["impacto_setorial"], out["nivel_criticidade"]
        nivel = apply_criticality_floor(nivel, r["em_urgencia"], r["pauta_comissao"], critico)
        with engine.begin() as c:
            c.execute(text("UPDATE fact_proposicoes SET id_tema=:t, tema_ia=:tn, score_similaridade=:s, resumo_executivo_ia=:r, "
                           "impacto_setorial=:im, nivel_criticidade=:n, embedding=CAST(:e AS vector), enriquecido_em=now() "
                           "WHERE id_proposicao=:id"),
                      dict(t=id_tema, tn=tema, s=s, r=res, im=imp, n=nivel, e=_vec(v), id=r["id_proposicao"]))
    return tracker, len(rows)
