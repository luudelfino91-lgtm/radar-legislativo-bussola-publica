"""Coleta evidencias REAIS do banco (DATABASE_URL) em docs/prints_evidencias/evidencias_execucao.txt."""
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import text

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src import load  # noqa: E402

e = load.get_engine()
pd.set_option("display.width", 220); pd.set_option("display.max_colwidth", 60); pd.set_option("display.max_columns", 30)
out = ["# Evidencias de execucao (geradas por scripts/collect_evidence.py)", ""]


def q(title, sql):
    with e.connect() as c:
        df = pd.read_sql(text(sql), c)
    out.extend([f"## {title}", df.to_string(index=False), ""])


q("Linhas por tabela", " UNION ALL ".join(f"SELECT '{t}' AS tabela, count(*) AS linhas FROM {t}" for t in load.LOAD_ORDER + ["dim_temas_oficiais"]))
q("Proposicoes por tipo e regime", "SELECT sigla_tipo, coalesce(nullif(regime,'.'),'(sem regime especial)') AS regime, count(*) AS qtd FROM fact_proposicoes GROUP BY 1,2 ORDER BY 3 DESC LIMIT 10")
q("vw_ranking_partidos_votacoes (top 8)", "SELECT sigla_partido, proposicoes_apresentadas, total_votos, ranking_atividade FROM vw_ranking_partidos_votacoes ORDER BY ranking_atividade LIMIT 8")
q("vw_auditoria_ceap_deputados (top 5 por gasto)", "SELECT nome, sigla_partido, total_liquido, qtd_documentos, pct_concentracao_fornecedor, razao_vs_media, flag_atencao FROM vw_auditoria_ceap_deputados LIMIT 5")
q("vw_radar_executivo (3 linhas, IA pendente = nulos)", "SELECT proposicao, data_apresentacao::date AS data, em_urgencia, tema_ia, nivel_criticidade, left(ementa,70) AS ementa FROM vw_radar_executivo LIMIT 3")
q("Partido autor com mais proposicoes", "SELECT sigla_partido_autor, count(*) FROM fact_proposicoes GROUP BY 1 ORDER BY 2 DESC LIMIT 3")
(ROOT / "docs" / "prints_evidencias" / "evidencias_execucao.txt").write_text("\n".join(out), encoding="utf-8")
print("\n".join(out))
