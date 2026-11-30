"""Orquestrador: extract -> transform -> load -> IA. Cada etapa e um modulo separado.

Exemplos:
  python -m src.main --days 7                      # pipeline sem IA se nao houver OPENAI_API_KEY
  python -m src.main --days 7 --sample 10          # dry-run de IA em 10 proposicoes + relatorio de custo
  python -m src.main --days 30                     # producao (lote completo)
  python -m src.main --days 2 --despesas-n 513 --despesas-meses 4   # rotina diaria (GitHub Actions)
"""
import argparse
import logging
import sys
from datetime import datetime, timezone

from src import ai_enrichment, config, extract, load, refresh, transform

log = logging.getLogger("main")


def run(a) -> int:
    started = datetime.now(timezone.utc)
    engine = None
    try:
        raw = extract.run(a.days, a.despesas_n, votos_days=a.votos_days, despesas_meses=a.despesas_meses)
        data = transform.run(raw)
        for k, v in data.items():
            log.info("transform %-24s %6d linhas", k, len(v))

        if a.estimate_only:
            em = data["fact_proposicoes"]["ementa"].dropna().tolist()
            t = ai_enrichment.estimate_offline(em)
            print("ESTIMATIVA OFFLINE (4 chars/token, NAO e medicao real):\n" + t.report((1000, len(em))))
            return 0

        engine = load.get_engine()
        load.apply_schema(engine)
        load.load_all(engine, data)
        if a.status_days:  # depois da carga: o status da API prevalece sobre o bruto em cache
            refresh.refresh_status(engine, a.status_days)

        if a.no_ai or a.sample == 0:
            log.info("IA ignorada (--no-ai)")
        elif not config.OPENAI_API_KEY:
            log.warning("OPENAI_API_KEY ausente: etapa de IA PENDENTE (tema/criticidade ficam nulos).")
        else:
            from openai import OpenAI
            client = OpenAI(api_key=config.OPENAI_API_KEY)
            tracker, n = ai_enrichment.enrich(engine, client, sample=a.sample)
            with engine.connect() as c:
                pend = c.execute(load.text("SELECT count(*) FROM fact_proposicoes WHERE embedding IS NULL")).scalar()
            print("\n=== RELATORIO DE CUSTO DE IA ===\n" + tracker.report((1000, n + pend)))
            if a.sample:
                print(f"(dry-run com --sample {a.sample}; faltam {pend} proposicoes. Revise o custo e rode sem --sample.)")
        refresh.reapply_floor(engine)
        counts = load.table_counts(engine)
        load.log_run(engine, started, "OK", a.days, "; ".join(f"{t}={n}" for t, n in counts.items()))
        print("\n=== LINHAS POR TABELA ===")
        for t, n in counts.items():
            print(f"{t:24s} {n:>8d}")
        return 0
    except Exception as ex:
        if engine is not None:  # registra a falha para o n8n nao alertar sobre ingestao incompleta
            try:
                load.log_run(engine, started, "ERRO", a.days, f"{type(ex).__name__}: {ex}")
            except Exception:  # noqa: BLE001
                log.exception("nao foi possivel registrar a falha em pipeline_runs")
        raise


def main(argv=None):
    ap = argparse.ArgumentParser(description="Radar Legislativo - pipeline")
    ap.add_argument("--days", type=int, default=config.DAYS_BACK, help="janela em dias (7 padrao, 30 producao)")
    ap.add_argument("--sample", type=int, default=None, help="enriquece com IA apenas N proposicoes e imprime custo/projecao")
    ap.add_argument("--despesas-n", type=int, default=50, help="quantos deputados terao CEAP extraida (513 = todos; 0 = nenhum)")
    ap.add_argument("--votos-days", type=int, default=None, help="janela maior (em dias) so para votacoes/votos/orientacoes; acima de 89 dias e fatiada em janelas de 3 meses")
    ap.add_argument("--despesas-meses", type=int, default=None, help="CEAP: mes atual e os N-1 anteriores (padrao: meses da janela + o anterior)")
    ap.add_argument("--status-days", type=int, default=180, help="reconsulta o status das proposicoes apresentadas nos ultimos N dias (0 = nao)")
    ap.add_argument("--no-ai", action="store_true", help="pula a etapa de IA")
    ap.add_argument("--estimate-only", action="store_true", help="so estima custo de IA offline (sem chamar a API)")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    return run(a)


if __name__ == "__main__":
    sys.exit(main())
