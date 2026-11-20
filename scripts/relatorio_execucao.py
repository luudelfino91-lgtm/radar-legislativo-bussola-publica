"""Gera docs/relatorio_execucao.md: volumes por tabela, distribuicao de tema/criticidade e execucoes do pipeline,
lidos do banco real (DATABASE_URL). Os custos de IA sao os MEDIDOS em execucoes anteriores (fonte indicada)."""
import sys
from datetime import date
from pathlib import Path

import pandas as pd
from sqlalchemy import text

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src import load  # noqa: E402

e = load.get_engine()


def md(df):
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for r in df.itertuples(index=False):
        lines.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(lines)


with e.connect() as c:
    counts = pd.DataFrame(list(load.table_counts(e).items()), columns=["tabela", "linhas"])
    per = c.execute(text("select min(data_apresentacao)::date, max(data_apresentacao)::date from fact_proposicoes")).fetchone()
    temas = pd.read_sql(text("select coalesce(tema_ia,'(sem tema)') as tema, count(*) as proposicoes from fact_proposicoes group by 1 order by 2 desc"), c)
    crit = pd.read_sql(text("select coalesce(nivel_criticidade,'(sem)') as criticidade, count(*) as proposicoes from fact_proposicoes group by 1 order by 2 desc"), c)
    runs = pd.read_sql(text("select id_run, status, dias, finalizado_em::timestamp(0) as finalizado_em from pipeline_runs order by id_run desc limit 5"), c)
    alert = c.execute(text("select count(*) filter (where alertado_em is not null), count(*) from fact_proposicoes")).fetchone()
    resumos = c.execute(text("select count(*) from fact_proposicoes where resumo_executivo_ia is not null")).scalar()

out = f"""# Relatório de execução ({date.today().strftime('%d/%m/%Y')})

Gerado por `scripts/relatorio_execucao.py` a partir do banco real (Supabase). Contagens são do momento da geração.

## Volumes por tabela
{md(counts)}

Proposições apresentadas de **{per[0]}** a **{per[1]}**. Resumos executivos de IA: **{resumos}**. Proposições já alertadas pelo n8n: **{alert[0]}** de {alert[1]}.

## Distribuição por tema (IA)
{md(temas)}

## Distribuição por criticidade
{md(crit)}

## Últimas execuções do pipeline (`pipeline_runs`)
{md(runs)}

## Rejeições e qualidade (Bronze real de CEAP, 14.911 despesas únicas)
- Sinal de `valorLiquido` invertido corrigido: 14.137 (94,8%); já positivas: 684.
- Quarentena (`data/quarantine/`): **90** = 83 estornos (`valorDocumento < 0`) + 7 fora da fórmula. Detalhe: `docs/prints_evidencias/validacao_despesas.txt`.
- Idempotência: reexecuções (7d, 30d, incremental, GitHub Actions) não duplicaram linhas.

## Custo de IA (medido pela API; preços de `.env.example`)
| Execução | Itens | Custo |
|---|---|---|
| Dry-run `--sample 10` (15/11) | 10 | US$ 0,0011 |
| Lote 30 dias (15/11) | 251 | US$ 0,0320 |
| Incremental (20/11) | 30 | US$ 0,0033 |
| **Total** | **291** | **≈ US$ 0,0364** (≈ US$ 0,125 por 1.000) |

## Duração
- GitHub Actions `--days 2` (20/11): ~1 min 13 s (testes + pipeline), conclusão `success`.
- Ingestão local 30 dias com CEAP completa: alguns minutos (depende do cache Bronze).
"""
(ROOT / "docs" / "relatorio_execucao.md").write_text(out, encoding="utf-8")
print("ok")
