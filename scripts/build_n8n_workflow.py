"""Gera workflows/n8n_radar_legislativo.json (dois fluxos). Credenciais so por referencia (nome), nunca valores."""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "workflows" / "n8n_radar_legislativo.json"

Q_ALERTAS = """SELECT id_proposicao, proposicao, ementa, tema_ia, score_similaridade, nivel_criticidade,
       em_urgencia, pauta_comissao, regime, sigla_partido_autor, resumo_executivo_ia, impacto_setorial, url_inteiro_teor
FROM vw_radar_executivo
WHERE alertado_em IS NULL
  AND data_apresentacao >= now() - interval '7 days'
  AND (em_urgencia OR pauta_comissao OR nivel_criticidade = 'ALTO' OR (tema_critico AND nivel_criticidade <> 'BAIXO'))
ORDER BY CASE WHEN nivel_criticidade = 'ALTO' THEN 1 WHEN em_urgencia THEN 2 ELSE 3 END, data_apresentacao DESC
LIMIT 20;"""

Q_MARCAR = "UPDATE fact_proposicoes SET alertado_em = now() WHERE id_proposicao = $1;"

Q_VOLUME = """SELECT COALESCE(tema_ia, 'Sem classificação') AS tema, count(*) AS qtd,
       count(*) FILTER (WHERE nivel_criticidade = 'ALTO') AS qtd_alto
FROM vw_radar_executivo
WHERE data_apresentacao >= now() - interval '7 days'
GROUP BY 1 ORDER BY qtd DESC;"""

Q_TOP5 = """SELECT proposicao, tema_ia, nivel_criticidade, em_urgencia, regime, sigla_partido_autor, ementa, resumo_executivo_ia, url_inteiro_teor
FROM vw_radar_executivo
WHERE data_apresentacao >= now() - interval '7 days'
ORDER BY CASE nivel_criticidade WHEN 'ALTO' THEN 1 WHEN 'MEDIO' THEN 2 WHEN 'BAIXO' THEN 3 ELSE 4 END,
         em_urgencia DESC, score_similaridade DESC NULLS LAST, data_apresentacao DESC
LIMIT 5;"""

Q_PARTIDO = """SELECT sigla_partido_autor AS partido, count(*) AS proposicoes
FROM fact_proposicoes
WHERE data_apresentacao >= now() - interval '7 days' AND sigla_partido_autor IS NOT NULL
GROUP BY 1 ORDER BY proposicoes DESC, partido LIMIT 1;"""

JS_CARD = r"""const esc = s => String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
return $input.all().map(i => {
  const p = i.json;
  const flag = (p.nivel_criticidade === 'ALTO' || p.em_urgencia) ? '🔴' : '🟠';
  const extra = [p.em_urgencia ? 'URGÊNCIA (' + esc(p.regime) + ')' : null, p.pauta_comissao ? 'PAUTA EM COMISSÃO' : null].filter(Boolean).join(' · ');
  const tema = p.tema_ia ? `${esc(p.tema_ia)} (score ${Number(p.score_similaridade).toFixed(2)})` : 'não classificado (IA desligada)';
  const crit = p.nivel_criticidade ? ` — criticidade <b>${esc(p.nivel_criticidade)}</b>` : '';
  const resumo = p.resumo_executivo_ia ? `\n\n<b>Resumo:</b> ${esc(p.resumo_executivo_ia)}` : '';
  const texto = `${flag} <b>${esc(p.proposicao)}</b>${crit}\n<b>Tema:</b> ${tema}${extra ? '\n<b>Sinais:</b> ' + extra : ''}` +
    `${p.sigla_partido_autor ? '\n<b>Partido do autor:</b> ' + esc(p.sigla_partido_autor) : ''}\n\n<b>Ementa:</b> ${esc(p.ementa)}${resumo}\n\n` +
    `<a href="${esc(p.url_inteiro_teor)}">Inteiro teor (Câmara)</a>`;
  return { json: { id_proposicao: p.id_proposicao, texto } };
});"""

JS_DIGEST = r"""const esc = s => String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const vol = $('Volume por tema').all().map(i => i.json);
const top = $('Top 5 criticas').all().map(i => i.json);
const part = $('Partido mais ativo').all().map(i => i.json)[0];
const total = vol.reduce((a, r) => a + Number(r.qtd), 0);
const linhas = vol.map(r => `<tr><td>${esc(r.tema)}</td><td align="right">${r.qtd}</td><td align="right">${r.qtd_alto}</td></tr>`).join('');
const cards = top.map((r, k) => `<li><b>${esc(r.proposicao)}</b>${r.nivel_criticidade ? ' [' + esc(r.nivel_criticidade) + ']' : ''}${r.em_urgencia ? ' · URGÊNCIA' : ''}${r.tema_ia ? ' — ' + esc(r.tema_ia) : ''}<br>${esc(r.resumo_executivo_ia ?? r.ementa ?? '')}<br><a href="${esc(r.url_inteiro_teor)}">inteiro teor</a></li>`).join('');
const html = `<div style="font-family:Arial,sans-serif;max-width:680px"><h2>Radar Legislativo — Digest semanal</h2>` +
  `<p>${total} proposições (PL/PLP/PEC/MPV) apresentadas nos últimos 7 dias.</p>` +
  `<h3>Volume por tema</h3><table border="0" cellpadding="4" width="100%"><tr><th align="left">Tema</th><th>Qtd</th><th>Alta criticidade</th></tr>${linhas}</table>` +
  `<h3>Top 5 mais críticas</h3><ol>${cards}</ol>` +
  `<h3>Partido mais ativo</h3><p>${part ? esc(part.partido) + ' — ' + part.proposicoes + ' proposições' : 'n/d'}</p>` +
  `<p style="color:#888;font-size:12px">Bússola Pública · gerado automaticamente a partir do Supabase.</p></div>`;
return [{ json: { html, assunto: `Radar Legislativo — semana com ${total} proposições` } }];"""

PG = {"postgres": {"id": "REPLACE_IN_N8N_UI", "name": "Supabase Postgres (Radar)"}}


def pg(name, pos, query, once=True, replacement=None, node_id=None):
    opts = {"queryReplacement": replacement} if replacement else {}
    n = {"parameters": {"operation": "executeQuery", "query": query, "options": opts},
         "id": node_id, "name": name, "type": "n8n-nodes-base.postgres", "typeVersion": 2.5, "position": pos,
         "credentials": PG, "alwaysOutputData": False}
    if once:
        n["executeOnce"] = True
    return n


nodes = [
    # ---------- Fluxo 1: ingestao diaria 06h00 + alerta ----------
    {"parameters": {"rule": {"interval": [{"field": "cronExpression", "expression": "0 6 * * *"}]}},
     "id": "f1-trigger", "name": "Diario 06h00", "type": "n8n-nodes-base.scheduleTrigger", "typeVersion": 1.2, "position": [0, 0]},
    {"parameters": {"command": "cd /opt/radar-legislativo-bussola-publica && python -m src.main --days 7"},
     "id": "f1-pipeline", "name": "Executar pipeline incremental", "type": "n8n-nodes-base.executeCommand", "typeVersion": 1,
     "position": [240, 0], "notes": "Requer repo + .env no host do n8n. Pipeline e idempotente (upsert + cache raw)."},
    pg("Proposicoes novas criticas", [480, 0], Q_ALERTAS, once=True, node_id="f1-query"),
    {"parameters": {"jsCode": JS_CARD}, "id": "f1-card", "name": "Montar card", "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [720, 0]},
    {"parameters": {"chatId": "COLOQUE_O_CHAT_ID_DO_TELEGRAM", "text": "={{ $json.texto }}",
                    "additionalFields": {"parse_mode": "HTML", "disable_web_page_preview": True}},
     "id": "f1-telegram", "name": "Enviar card Telegram", "type": "n8n-nodes-base.telegram", "typeVersion": 1.2, "position": [960, 0],
     "credentials": {"telegramApi": {"id": "REPLACE_IN_N8N_UI", "name": "Telegram Bot (Radar)"}}},
    pg("Marcar como alertada", [1200, 0], Q_MARCAR, once=False, replacement="={{ $('Montar card').item.json.id_proposicao }}", node_id="f1-mark"),
    # ---------- Fluxo 2: digest semanal sexta 17h00 ----------
    {"parameters": {"rule": {"interval": [{"field": "cronExpression", "expression": "0 17 * * 5"}]}},
     "id": "f2-trigger", "name": "Sexta 17h00", "type": "n8n-nodes-base.scheduleTrigger", "typeVersion": 1.2, "position": [0, 400]},
    pg("Volume por tema", [240, 400], Q_VOLUME, node_id="f2-q1"),
    pg("Top 5 criticas", [480, 400], Q_TOP5, node_id="f2-q2"),
    pg("Partido mais ativo", [720, 400], Q_PARTIDO, node_id="f2-q3"),
    {"parameters": {"jsCode": JS_DIGEST}, "id": "f2-html", "name": "Montar HTML", "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [960, 400]},
    {"parameters": {"fromEmail": "radar@seu-dominio.com.br", "toEmail": "diretoria@seu-dominio.com.br", "subject": "={{ $json.assunto }}",
                    "emailFormat": "html", "html": "={{ $json.html }}", "options": {}},
     "id": "f2-email", "name": "Enviar e-mail executivo", "type": "n8n-nodes-base.emailSend", "typeVersion": 2.1, "position": [1200, 400],
     "credentials": {"smtp": {"id": "REPLACE_IN_N8N_UI", "name": "SMTP (Radar)"}}},
]
for n in nodes:
    if n["type"] == "n8n-nodes-base.postgres" and n["name"] in ("Volume por tema", "Top 5 criticas", "Partido mais ativo"):
        n["alwaysOutputData"] = True


def link(a, b):
    return {a: {"main": [[{"node": b, "type": "main", "index": 0}]]}}


connections = {}
for a, b in [("Diario 06h00", "Executar pipeline incremental"), ("Executar pipeline incremental", "Proposicoes novas criticas"),
             ("Proposicoes novas criticas", "Montar card"), ("Montar card", "Enviar card Telegram"),
             ("Enviar card Telegram", "Marcar como alertada"),
             ("Sexta 17h00", "Volume por tema"), ("Volume por tema", "Top 5 criticas"), ("Top 5 criticas", "Partido mais ativo"),
             ("Partido mais ativo", "Montar HTML"), ("Montar HTML", "Enviar e-mail executivo")]:
    connections.update(link(a, b))

wf = {"name": "Radar Legislativo - Bussola Publica", "nodes": nodes, "connections": connections,
      "active": False, "settings": {"executionOrder": "v1", "timezone": "America/Sao_Paulo"}, "pinData": {}, "tags": []}

if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(wf, ensure_ascii=False, indent=2), encoding="utf-8")
    print("escrito", OUT, len(nodes), "nos")
