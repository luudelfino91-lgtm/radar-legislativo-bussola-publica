"""Gera workflows/n8n_radar_legislativo.json (dois fluxos). Credenciais so por referencia (nome), nunca valores."""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "workflows" / "n8n_radar_legislativo.json"

Q_ALERTAS = """SELECT r.id_proposicao, r.proposicao, r.data_apresentacao, r.ementa, r.tema_ia, r.score_similaridade, r.tema_critico,
       r.nivel_criticidade, r.em_urgencia, r.pauta_comissao, r.regime, r.sigla_orgao_status, r.autor, r.sigla_partido_autor,
       d.sigla_uf, r.resumo_executivo_ia, r.impacto_setorial, r.url_inteiro_teor
FROM vw_radar_executivo r
JOIN fact_proposicoes f ON f.id_proposicao = r.id_proposicao
LEFT JOIN dim_deputados d ON d.id_deputado = f.id_deputado_autor
WHERE r.alertado_em IS NULL
  AND r.data_apresentacao >= now() - interval '7 days'
  AND EXISTS (SELECT 1 FROM pipeline_runs WHERE status = 'OK' AND finalizado_em > now() - interval '24 hours')
  AND (r.em_urgencia OR r.pauta_comissao OR r.nivel_criticidade = 'ALTO' OR (r.tema_critico AND r.nivel_criticidade <> 'BAIXO'))
ORDER BY CASE WHEN r.nivel_criticidade = 'ALTO' THEN 1 WHEN r.em_urgencia THEN 2 ELSE 3 END, r.data_apresentacao DESC
LIMIT 100;"""

# uma mensagem pode cobrir varias proposicoes: ids separados por ';' (a virgula separa parametros no n8n)
Q_MARCAR = "UPDATE fact_proposicoes SET alertado_em = now() WHERE id_proposicao = ANY(string_to_array($1, ';')::bigint[]);"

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

# Card individual: criticidade ALTO ou urgencia. O restante vai em um resumo unico, agrupado por tema.
# CONFIANCA_MINIMA so marca "confirmar tema" no texto; nao muda a classificacao nem a selecao.
JS_CARD = r"""const CONFIANCA_MINIMA = 0.35;
const LIMITE = 3800; // o Telegram aceita 4096 caracteres por mensagem
const esc = s => String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
const corta = (s, n) => { const t = String(s ?? '').trim(); return t.length > n ? t.slice(0, n - 1).trim() + '…' : t; };
const NIVEL = { ALTO: 'ALTO', MEDIO: 'MÉDIO', BAIXO: 'BAIXO' };
const dia = d => d ? new Date(d).toLocaleDateString('pt-BR', { timeZone: 'America/Sao_Paulo', day: '2-digit', month: '2-digit' }) : null;
const tramitacao = p => 'https://www.camara.leg.br/proposicoesWeb/fichadetramitacao?idProposicao=' + p.id_proposicao;
const duvidoso = p => Boolean(p.tema_ia) && p.score_similaridade !== null && Number(p.score_similaridade) < CONFIANCA_MINIMA;

const card = p => {
  const motivos = [
    p.nivel_criticidade === 'ALTO' ? 'criticidade alta' : null,
    p.em_urgencia ? 'regime de urgência' + (p.regime ? ' (' + p.regime + ')' : '') : null,
    p.pauta_comissao ? 'em pauta de comissão' : null,
    p.tema_critico ? 'tema crítico' : null,
  ].filter(Boolean).join(' · ');
  const titulo = [p.em_urgencia ? 'URGÊNCIA' : null, NIVEL[p.nivel_criticidade], p.tema_ia || 'Sem tema'].filter(Boolean).join(' · ');
  const uf = p.sigla_uf ? '/' + String(p.sigla_uf).trim() : '';
  const autor = p.autor ? p.autor + (p.sigla_partido_autor ? ' (' + p.sigla_partido_autor + uf + ')' : '') : null;
  const linhas = [
    `🔴 <b>${esc(titulo)}</b>`,
    `<b>${esc(p.proposicao)}</b>${dia(p.data_apresentacao) ? ' · apresentada em ' + dia(p.data_apresentacao) : ''}`,
    '',
    p.resumo_executivo_ia ? `<b>O que muda:</b> ${esc(corta(p.resumo_executivo_ia, 700))}` : `<b>Ementa:</b> ${esc(corta(p.ementa, 900))}`,
    p.impacto_setorial ? `<b>Quem é afetado:</b> ${esc(corta(p.impacto_setorial, 600))}` : null,
    `<b>Por que alertamos:</b> ${esc(motivos)}`,
    '',
    autor ? `Autor: ${esc(autor)}` : null,
    p.sigla_orgao_status ? `Órgão atual: ${esc(p.sigla_orgao_status)}` : null,
    duvidoso(p) ? '❔ <i>Tema com baixa confiança: confirmar.</i>' : null,
  ];
  return { tipo: 'card', ids: String(p.id_proposicao), texto: linhas.filter(l => l !== null).join('\n').trim(),
           url_texto: p.url_inteiro_teor || tramitacao(p), url_tramitacao: tramitacao(p) };
};

const item = p => {
  const marcas = [p.sigla_partido_autor, p.pauta_comissao ? 'pauta em comissão' : null].filter(Boolean).join(' · ');
  return `• <a href="${esc(tramitacao(p))}">${esc(p.proposicao)}</a>${marcas ? ' (' + esc(marcas) + ')' : ''}${duvidoso(p) ? ' ❔' : ''}: ` +
         esc(corta(p.resumo_executivo_ia || p.ementa, 150));
};

const resumo = lista => {
  const temas = new Map();
  for (const p of lista) {
    const t = p.tema_ia || 'Sem tema';
    if (!temas.has(t)) temas.set(t, []);
    temas.get(t).push(p);
  }
  const partes = [];
  let atual = null;
  for (const [tema, itens] of [...temas].sort((a, b) => b[1].length - a[1].length)) {
    const cabecalho = `\n\n<b>${esc(tema)}</b> (${itens.length})`;
    let precisaCabecalho = true;
    for (const p of itens) {
      const linha = '\n' + item(p);
      if (!atual || atual.corpo.length + cabecalho.length + linha.length > LIMITE) {
        atual = { corpo: '', ids: [], duvida: false };
        partes.push(atual);
        precisaCabecalho = true;
      }
      atual.corpo += (precisaCabecalho ? cabecalho : '') + linha;
      atual.ids.push(p.id_proposicao);
      atual.duvida = atual.duvida || duvidoso(p);
      precisaCabecalho = false;
    }
  }
  const total = lista.length === 1 ? '1 proposição' : lista.length + ' proposições';
  return partes.map((m, k) => ({
    tipo: 'resumo', ids: m.ids.join(';'),
    texto: `🟠 <b>Para acompanhar: ${total}</b>${partes.length > 1 ? ' · parte ' + (k + 1) + '/' + partes.length : ''}` +
           m.corpo + (m.duvida ? '\n\n❔ <i>tema com baixa confiança: confirmar</i>' : ''),
  }));
};

const props = $input.all().map(i => i.json);
const urgente = p => p.nivel_criticidade === 'ALTO' || p.em_urgencia;
return [...props.filter(urgente).map(card), ...resumo(props.filter(p => !urgente(p)))].map(json => ({ json }));"""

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


def telegram(name, pos, node_id, botoes=None):
    p = {"chatId": "COLOQUE_O_CHAT_ID_DO_TELEGRAM", "text": "={{ $json.texto }}",
         "additionalFields": {"parse_mode": "HTML", "disable_web_page_preview": True, "appendAttribution": False}}
    if botoes:
        p["replyMarkup"] = "inlineKeyboard"
        p["inlineKeyboard"] = {"rows": [{"row": {"buttons": [{"text": t, "additionalFields": {"url": u}} for t, u in botoes]}}]}
    return {"parameters": p, "id": node_id, "name": name, "type": "n8n-nodes-base.telegram", "typeVersion": 1.2, "position": pos,
            "credentials": {"telegramApi": {"id": "REPLACE_IN_N8N_UI", "name": "Telegram Bot (Radar)"}}}


nodes = [
    # ---------- Fluxo 1: alerta diario 06h00 (a ingestao roda fora do n8n: ver README) ----------
    {"parameters": {"rule": {"interval": [{"field": "cronExpression", "expression": "0 6 * * *"}]}},
     "id": "f1-trigger", "name": "Diario 06h00", "type": "n8n-nodes-base.scheduleTrigger", "typeVersion": 1.2, "position": [0, 0]},
    pg("Proposicoes novas criticas", [480, 0], Q_ALERTAS, once=True, node_id="f1-query"),
    {"parameters": {"jsCode": JS_CARD}, "id": "f1-card", "name": "Montar card", "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [720, 0]},
    {"parameters": {"conditions": {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 2},
                                   "conditions": [{"id": "tipo-card", "leftValue": "={{ $json.tipo }}", "rightValue": "card",
                                                   "operator": {"type": "string", "operation": "equals"}}],
                                   "combinator": "and"}, "options": {}},
     "id": "f1-if", "name": "Card individual?", "type": "n8n-nodes-base.if", "typeVersion": 2.2, "position": [960, 0]},
    telegram("Enviar card Telegram", [1200, -100], "f1-telegram",
             botoes=[("Inteiro teor", "={{ $json.url_texto }}"), ("Tramitação", "={{ $json.url_tramitacao }}")]),
    telegram("Enviar resumo Telegram", [1200, 100], "f1-telegram-resumo"),
    pg("Marcar como alertada", [1440, 0], Q_MARCAR, once=False, replacement="={{ $('Montar card').item.json.ids }}", node_id="f1-mark"),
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
for a, b in [("Diario 06h00", "Proposicoes novas criticas"),
             ("Proposicoes novas criticas", "Montar card"), ("Montar card", "Card individual?"),
             ("Enviar card Telegram", "Marcar como alertada"), ("Enviar resumo Telegram", "Marcar como alertada"),
             ("Sexta 17h00", "Volume por tema"), ("Volume por tema", "Top 5 criticas"), ("Top 5 criticas", "Partido mais ativo"),
             ("Partido mais ativo", "Montar HTML"), ("Montar HTML", "Enviar e-mail executivo")]:
    connections.update(link(a, b))
# saida 0 do IF = verdadeiro (card individual); saida 1 = falso (resumo)
connections["Card individual?"] = {"main": [[{"node": n, "type": "main", "index": 0}]
                                            for n in ("Enviar card Telegram", "Enviar resumo Telegram")]}

wf = {"name": "Radar Legislativo - Bussola Publica", "nodes": nodes, "connections": connections,
      "active": False, "settings": {"executionOrder": "v1", "timezone": "America/Sao_Paulo"}, "pinData": {}, "tags": []}

if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(wf, ensure_ascii=False, indent=2), encoding="utf-8")
    print("escrito", OUT, len(nodes), "nos")
