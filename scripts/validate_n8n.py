"""Valida o JSON do n8n (estrutura, conexoes, ausencia de segredos) e EXECUTA as consultas SQL dele no banco de DATABASE_URL.
Opcional: roda o JS dos nos Code em Node com dados reais do banco (se `node` existir) e grava a saida em docs/prints_evidencias/."""
import json
import re
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src import load  # noqa: E402

wf = json.loads((ROOT / "workflows" / "n8n_radar_legislativo.json").read_text(encoding="utf-8"))
nodes = {n["name"]: n for n in wf["nodes"]}
assert len(nodes) == len(wf["nodes"]), "nomes de nos duplicados"
assert len({n["id"] for n in wf["nodes"]}) == len(wf["nodes"]), "ids duplicados"
for a, c in wf["connections"].items():
    assert a in nodes, f"origem inexistente {a}"
    for outs in c["main"]:
        for o in outs:
            assert o["node"] in nodes, f"destino inexistente {o['node']}"
triggers = [n for n in wf["nodes"] if n["type"].endswith("scheduleTrigger")]
assert sorted(t["parameters"]["rule"]["interval"][0]["expression"] for t in triggers) == ["0 17 * * 5", "0 5 * * *", "0 6 * * *", "45 5 * * *"]
assert sum(n["type"].endswith("errorTrigger") for n in wf["nodes"]) == 1, "falta o gatilho de erro"
assert sum(n["type"].endswith("telegramTrigger") for n in wf["nodes"]) == 1, "falta o gatilho do grupo"
blob = json.dumps(wf)
assert not re.search(r"(sk-[A-Za-z0-9]{20,}|\d{8,10}:[A-Za-z0-9_-]{30,}|postgres(ql)?://[^\"]*:[^\"@]+@)", blob), "possivel segredo no JSON"
for n in wf["nodes"]:
    for cred in n.get("credentials", {}).values():
        assert set(cred) == {"id", "name"}, "credencial deve ter so id/nome"
print(f"estrutura OK: {len(nodes)} nos, {sum(len(o) for c in wf['connections'].values() for o in c['main'])} conexoes, 4 triggers cron e 1 de erro, sem segredos")

eng = load.get_engine()
results = {}
for name, n in nodes.items():
    if n["type"] != "n8n-nodes-base.postgres":
        continue
    q = n["parameters"]["query"]
    with eng.connect() as c:
        if "$1" in q:  # consulta com parametro (marcacao ou periodo): testa em transacao com rollback
            tx = c.begin()
            r = c.exec_driver_sql(q.replace("$1", "%s"), ("-1",))
            tx.rollback()
            print(f"SQL OK  [{name}] (com parametro, em transacao com rollback, {r.rowcount} linhas)")
            continue
        rows = [dict(r._mapping) for r in c.execute(text(q))]
        results[name] = rows
        print(f"SQL OK  [{name}] -> {len(rows)} linhas")

ev = {"alertas": results.get("Proposicoes novas criticas", []), "volume": results.get("Volume por tema", []),
      "top5": results.get("Top 5 criticas", []), "partido": results.get("Partido mais ativo", [])}
(ROOT / "docs" / "prints_evidencias").mkdir(parents=True, exist_ok=True)

try:
    def run_js(code, inp, refs=None):
        harness = ("const $input={all:()=>%s.map(json=>({json}))};const __r=%s;const $=(n)=>({all:()=>__r[n].map(json=>({json}))});"
                   "const out=(()=>{%s})();console.log(JSON.stringify(out));") % (json.dumps(inp, default=str), json.dumps(refs or {}, default=str), code)
        return json.loads(subprocess.run(["node", "-e", harness], capture_output=True, text=True, check=True, encoding="utf-8").stdout)

    cards = run_js(nodes["Montar card"]["parameters"]["jsCode"], ev["alertas"])
    refs = {"Volume por tema": ev["volume"], "Top 5 criticas": ev["top5"], "Partido mais ativo": ev["partido"]}
    dig = run_js(nodes["Montar HTML"]["parameters"]["jsCode"], [], refs)
    (ROOT / "docs" / "prints_evidencias" / "exemplo_card_telegram_real.txt").write_text(
        "\n\n----------\n\n".join(c["json"]["texto"] for c in cards[:3]), encoding="utf-8")
    (ROOT / "docs" / "prints_evidencias" / "exemplo_digest_real.html").write_text(dig[0]["json"]["html"], encoding="utf-8")
    print(f"JS OK: {len(cards)} cards gerados; digest HTML {len(dig[0]['json']['html'])} chars")
except FileNotFoundError:
    print("node ausente: JS dos nos Code nao executado")
