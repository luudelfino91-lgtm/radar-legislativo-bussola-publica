"""Gera workflows/n8n_radar_legislativo.json (um workflow: disparo da ingestao, alerta, digest e aviso de erro). Credenciais so por referencia (nome), nunca valores."""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "workflows" / "n8n_radar_legislativo.json"

Q_ALERTAS = """SELECT r.id_proposicao, r.proposicao, r.data_apresentacao, r.ementa, r.tema_ia, r.score_similaridade, r.tema_critico,
       r.nivel_criticidade, r.em_urgencia, r.pauta_comissao, r.regime, r.sigla_orgao_status, r.autor, r.sigla_partido_autor,
       d.sigla_uf, d.url_foto, r.resumo_executivo_ia, r.impacto_setorial, r.url_inteiro_teor
FROM vw_radar_executivo r
JOIN fact_proposicoes f ON f.id_proposicao = r.id_proposicao
LEFT JOIN dim_deputados d ON d.id_deputado = f.id_deputado_autor
WHERE r.alertado_em IS NULL
  AND (r.data_apresentacao >= now() - interval '7 days' OR r.sinal_detectado_em >= now() - interval '7 days')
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

# Card individual: criticidade ALTO ou urgencia (com foto do autor, quando houver). O restante vai em um resumo por tema.
# CONFIANCA_MINIMA so escreve "tema a confirmar"; nao muda a classificacao nem a selecao.
JS_CARD = r"""const CONFIANCA_MINIMA = 0.35;
const LIMITE = 3800; // mensagem de texto aceita 4096; legenda de foto aceita 1024 (os cortes do card garantem isso)
const esc = s => String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
const corta = (s, n) => {
  const t = String(s ?? '').trim();
  if (t.length <= n) return t;
  const c = t.slice(0, n - 1);
  const espaco = c.lastIndexOf(' ');
  return (espaco > n / 2 ? c.slice(0, espaco) : c).replace(/[\s,;:.]+$/, '') + '…';
};
// tira aberturas repetitivas do resumo da IA ("A proposta visa ...", "O PL 1/2026 ...")
const enxuga = s => {
  let t = String(s ?? '').trim()
    .replace(/^(A proposta|A proposição|A medida|O projeto de lei|O projeto|O (PL|PLP|PEC|MPV) \d+\/\d{4}|A (PEC|MPV) \d+\/\d{4})\s+/i, '')
    .replace(/^(visa|busca|pretende|propõe|tem como objetivo|tem o objetivo de)\s+(?=[a-zà-ú]+(ar|er|ir|or)\b)/i, '');
  return t.charAt(0).toUpperCase() + t.slice(1);
};
const NIVEL = { ALTO: 'Criticidade alta', MEDIO: 'Criticidade média', BAIXO: 'Criticidade baixa' };
const dia = d => new Date(d).toLocaleDateString('pt-BR', { timeZone: 'America/Sao_Paulo', day: '2-digit', month: '2-digit' });
const tramitacao = p => 'https://www.camara.leg.br/proposicoesWeb/fichadetramitacao?idProposicao=' + p.id_proposicao;
const duvidoso = p => Boolean(p.tema_ia) && p.score_similaridade !== null && Number(p.score_similaridade) < CONFIANCA_MINIMA;
const tema = p => p.tema_ia || 'Sem tema';
const bloco = s => `<blockquote>${esc(s)}</blockquote>`;

const card = p => {
  const motivos = [
    p.nivel_criticidade === 'ALTO' ? 'criticidade alta' : null,
    p.em_urgencia ? 'regime de urgência' + (p.regime ? ' (' + corta(p.regime, 60) + ')' : '') : null,
    p.pauta_comissao ? 'em pauta de comissão' : null,
    p.tema_critico ? 'tema crítico' : null,
  ].filter(Boolean).join(', ');
  const partido = [p.sigla_partido_autor, p.sigla_uf ? String(p.sigla_uf).trim() : null].filter(Boolean).join('/');
  const rodape = [p.sigla_orgao_status ? 'Órgão atual: ' + p.sigla_orgao_status : null,
                  p.data_apresentacao ? 'Apresentada em ' + dia(p.data_apresentacao) : null].filter(Boolean).join(' · ');
  const linhas = [
    `<b>${esc(p.proposicao)}</b>`,
    esc([p.em_urgencia ? 'Urgência' : null, NIVEL[p.nivel_criticidade], tema(p) + (duvidoso(p) ? ' (a confirmar)' : '')].filter(Boolean).join(' · ')),
    p.autor ? `\n<b>${esc(corta(p.autor, 60))}</b>${partido ? ' · ' + esc(partido) : ''}` : null,
    '',
    bloco(corta(p.resumo_executivo_ia ? enxuga(p.resumo_executivo_ia) : p.ementa, 320)),
    p.impacto_setorial ? `<b>Quem é afetado</b>\n${bloco(corta(p.impacto_setorial, 260))}` : null,
    `Motivo do alerta: ${esc(motivos)}`,
    rodape ? esc(rodape) : null,
  ];
  return { tipo: 'card', ids: String(p.id_proposicao), texto: linhas.filter(l => l !== null).join('\n'),
           url_foto: p.url_foto || '', url_texto: p.url_inteiro_teor || tramitacao(p), url_tramitacao: tramitacao(p) };
};

const item = p => {
  const marcas = [p.sigla_partido_autor, p.pauta_comissao ? 'pauta em comissão' : null,
                  duvidoso(p) ? 'tema a confirmar' : null].filter(Boolean).join(' · ');
  return `<a href="${esc(tramitacao(p))}">${esc(p.proposicao)}</a>${marcas ? ' · ' + esc(marcas) : ''}\n` +
         esc(corta(enxuga(p.resumo_executivo_ia || p.ementa), 150));
};

const resumo = lista => {
  const temas = new Map();
  for (const p of lista) {
    if (!temas.has(tema(p))) temas.set(tema(p), []);
    temas.get(tema(p)).push(p);
  }
  // cada parte guarda blocos completos, para nenhum <blockquote> ficar aberto na quebra
  const partes = [];
  const render = b => `\n\n<b>${esc(b.tema)}</b> (${b.total})\n<blockquote expandable>${b.linhas.join('\n\n')}</blockquote>`;
  const tamanho = parte => parte.blocos.reduce((n, b) => n + render(b).length, 0);
  for (const [nome, itens] of [...temas].sort((a, b) => b[1].length - a[1].length)) {
    let atual = null;
    for (const p of itens) {
      const linha = item(p);
      let parte = partes[partes.length - 1];
      if (!parte || tamanho(parte) + linha.length + nome.length + 80 > LIMITE) {
        parte = { blocos: [], ids: [] };
        partes.push(parte);
        atual = null;
      }
      if (!atual) {
        atual = { tema: nome, total: itens.length, linhas: [] };
        parte.blocos.push(atual);
      }
      atual.linhas.push(linha);
      parte.ids.push(p.id_proposicao);
    }
  }
  const total = lista.length === 1 ? '1 proposição' : lista.length + ' proposições';
  return partes.map((parte, k) => ({
    tipo: 'resumo', ids: parte.ids.join(';'),
    texto: `<b>Para acompanhar · ${dia(new Date())}</b>\n${total}` +
           (partes.length > 1 ? ` · parte ${k + 1} de ${partes.length}` : '') + parte.blocos.map(render).join(''),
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

# conferencia das 05h45: a ingestao disparada as 05h00 terminou com sucesso?
Q_ATRASO = """SELECT coalesce(to_char(max(finalizado_em) FILTER (WHERE status = 'OK') AT TIME ZONE 'America/Sao_Paulo', 'DD/MM HH24:MI'), 'nunca') AS ultima_ok,
       count(*) FILTER (WHERE status = 'OK' AND finalizado_em > now() - interval '60 minutes') = 0 AS atrasada
FROM pipeline_runs;"""

URL_DISPARO = "https://api.github.com/repos/luudelfino91-lgtm/radar-legislativo-bussola-publica/actions/workflows/ingestao.yml/dispatches"

TXT_ATRASO = ("=Radar Legislativo: a ingestão desta manhã NÃO terminou até as 05h45. "
              "Última execução com sucesso: {{ $json.ultima_ok }}. Confira o GitHub Actions antes do alerta das 06h00.")

TXT_ERRO = r"""={{ (() => { const esc = s => String(s ?? 'n/d').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); const ex = $json.execution || {}; const erro = ex.error || ($json.trigger || {}).error || {}; return '⚠️ <b>Falha no workflow</b>\n' + esc(($json.workflow || {}).name) + '\n<b>Nó:</b> ' + esc(ex.lastNodeExecuted || (erro.node || {}).name) + '\n<b>Erro:</b> ' + esc(String(erro.message || 'sem mensagem').slice(0, 500)) + (ex.url ? '\n<a href="' + esc(ex.url) + '">Abrir execução</a>' : ''); })() }}"""

PG = {"postgres": {"id": "REPLACE_IN_N8N_UI", "name": "Supabase Postgres (Radar)"}}


def pg(name, pos, query, once=True, replacement=None, node_id=None):
    opts = {"queryReplacement": replacement} if replacement else {}
    n = {"parameters": {"operation": "executeQuery", "query": query, "options": opts},
         "id": node_id, "name": name, "type": "n8n-nodes-base.postgres", "typeVersion": 2.5, "position": pos,
         "credentials": PG, "alwaysOutputData": False}
    if once:
        n["executeOnce"] = True
    return n


def telegram(name, pos, node_id, botoes=False, foto=False):
    extra = {"parse_mode": "HTML", "appendAttribution": False}
    p = {"chatId": "COLOQUE_O_CHAT_ID_DO_TELEGRAM"}
    if foto:
        p.update(operation="sendPhoto", file="={{ $json.url_foto }}")
        extra["caption"] = "={{ $json.texto }}"
    else:
        p["text"] = "={{ $json.texto }}"
        extra["disable_web_page_preview"] = True
    p["additionalFields"] = extra
    if botoes:
        links = (("Inteiro teor", "={{ $json.url_texto }}"), ("Tramitação", "={{ $json.url_tramitacao }}"))
        p["replyMarkup"] = "inlineKeyboard"
        p["inlineKeyboard"] = {"rows": [{"row": {"buttons": [{"text": t, "additionalFields": {"url": u}} for t, u in links]}}]}
    n = {"parameters": p, "id": node_id, "name": name, "type": "n8n-nodes-base.telegram", "typeVersion": 1.2, "position": pos,
         "credentials": {"telegramApi": {"id": "REPLACE_IN_N8N_UI", "name": "Telegram Bot (Radar)"}}}
    if foto:  # se o Telegram recusar a foto, o item segue pela saida de erro e vai como card de texto
        n["onError"] = "continueErrorOutput"
    # falha de rede pontual (ex.: ECONNRESET em 02/12/2026) nao deve derrubar o alerta: ate 3 tentativas, 3 s entre elas
    n.update(retryOnFail=True, maxTries=3, waitBetweenTries=3000)
    return n


def se(name, pos, node_id, esquerda, operador, direita=""):
    return {"parameters": {"conditions": {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 2},
                                          "conditions": [{"id": node_id + "-c", "leftValue": esquerda, "rightValue": direita,
                                                          "operator": operador}],
                                          "combinator": "and"}, "options": {}},
            "id": node_id, "name": name, "type": "n8n-nodes-base.if", "typeVersion": 2.2, "position": pos}


nodes = [
    # ---------- Fluxo 1: alerta diario 06h00 (a ingestao roda fora do n8n: ver README) ----------
    {"parameters": {"rule": {"interval": [{"field": "cronExpression", "expression": "0 6 * * *"}]}},
     "id": "f1-trigger", "name": "Diario 06h00", "type": "n8n-nodes-base.scheduleTrigger", "typeVersion": 1.2, "position": [0, 0]},
    pg("Proposicoes novas criticas", [480, 0], Q_ALERTAS, once=True, node_id="f1-query"),
    {"parameters": {"jsCode": JS_CARD}, "id": "f1-card", "name": "Montar card", "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [720, 0]},
    se("Card individual?", [960, 0], "f1-if", "={{ $json.tipo }}", {"type": "string", "operation": "equals"}, "card"),
    se("Tem foto?", [1200, -100], "f1-if-foto", "={{ $json.url_foto }}",
       {"type": "string", "operation": "notEmpty", "singleValue": True}),
    telegram("Enviar foto Telegram", [1440, -200], "f1-telegram-foto", botoes=True, foto=True),
    telegram("Enviar card Telegram", [1680, -60], "f1-telegram", botoes=True),
    telegram("Enviar resumo Telegram", [1440, 140], "f1-telegram-resumo"),
    pg("Marcar como alertada", [1920, 0], Q_MARCAR, once=False, replacement="={{ $('Montar card').item.json.ids }}", node_id="f1-mark"),
    # ---------- Fluxo 2: digest semanal sexta 17h00 ----------
    {"parameters": {"rule": {"interval": [{"field": "cronExpression", "expression": "0 17 * * 5"}]}},
     "id": "f2-trigger", "name": "Sexta 17h00", "type": "n8n-nodes-base.scheduleTrigger", "typeVersion": 1.2, "position": [0, 650]},
    pg("Volume por tema", [240, 650], Q_VOLUME, node_id="f2-q1"),
    pg("Top 5 criticas", [480, 650], Q_TOP5, node_id="f2-q2"),
    pg("Partido mais ativo", [720, 650], Q_PARTIDO, node_id="f2-q3"),
    {"parameters": {"jsCode": JS_DIGEST}, "id": "f2-html", "name": "Montar HTML", "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [960, 650]},
    {"parameters": {"fromEmail": "radar@seu-dominio.com.br", "toEmail": "diretoria@seu-dominio.com.br", "subject": "={{ $json.assunto }}",
                    "emailFormat": "html", "html": "={{ $json.html }}", "options": {}},
     "id": "f2-email", "name": "Enviar e-mail executivo", "type": "n8n-nodes-base.emailSend", "typeVersion": 2.1, "position": [1200, 650],
     "credentials": {"smtp": {"id": "REPLACE_IN_N8N_UI", "name": "SMTP (Radar)"}}},
]
for n in nodes:
    if n["type"] == "n8n-nodes-base.postgres" and n["name"] in ("Volume por tema", "Top 5 criticas", "Partido mais ativo"):
        n["alwaysOutputData"] = True


# ---------- Notas no canvas: cada nota envolve o(s) seu(s) no(s) e a cor indica o tipo de funcao ----------
VERDE, AZUL, ROXO, LARANJA, MARROM, VERMELHO, CINZA = 4, 5, 6, 1, 2, 3, 7


def nota(etapa, x, y, largura, altura, cor, texto):
    return {"parameters": {"content": texto, "height": altura, "width": largura, "color": cor},
            "id": f"nota-{etapa.lower()}", "name": f"Etapa {etapa}", "type": "n8n-nodes-base.stickyNote", "typeVersion": 1, "position": [x, y]}


def alerta(etapa, x, largura, cor, titulo, texto):
    return nota(etapa, x, -460, largura, 780, cor, f"## {etapa}. {titulo}\n{texto}")


def digest(etapa, x, cor, titulo, texto):
    return nota(etapa, x, 360, 220, 460, cor, f"## {etapa}. {titulo}\n{texto}")


nodes += [
    alerta("1", -60, 220, VERDE, "Gatilho", "Todo dia às **06h00** inicia o alerta."),
    alerta("2", 420, 220, AZUL, "Consulta", "Busca proposições **não alertadas** e relevantes. Exige ingestão OK nas últimas 24 h."),
    alerta("3", 660, 220, ROXO, "Transformação", "Monta o **card** (alta criticidade ou urgência) e o **resumo** por tema."),
    alerta("4", 900, 440, LARANJA, "Decisão", "**Card individual?** separa card de resumo.\n**Tem foto?** usa a foto do autor."),
    alerta("5", 1360, 480, MARROM, "Notificação",
           "Envia no **Telegram**: card com foto, card em texto (também se a foto falhar) ou resumo."),
    alerta("6", 1860, 220, VERMELHO, "Gravação", "Marca `alertado_em` para **não reenviar**."),
    digest("A", -62, VERDE, "Gatilho", "Toda **sexta às 17h00** inicia o relatório."),
    digest("B", 178, AZUL, "Consulta", "**Volume por tema** nos últimos 7 dias e quantas são de criticidade alta."),
    digest("C", 418, AZUL, "Consulta", "As **5 proposições mais críticas** da semana, com resumo da IA."),
    digest("D", 658, AZUL, "Consulta", "**Partido com mais proposições** na semana."),
    digest("E", 898, ROXO, "Transformação", "Junta os resultados no **e-mail em HTML** e define o assunto."),
    digest("F", 1138, MARROM, "Notificação", "Envia o relatório por **e-mail** (SMTP)."),
    nota("L", -62, 850, 900, 190, CINZA, "## Legenda das cores\n🟩 Gatilho   🟦 Consulta ao banco   🟪 Transformação\n\n"
         "🟧 Decisão   🟫 Notificação   🟥 Gravação no banco"),
]


# ---------- Fluxo 3: disparo e conferencia da ingestao | Fluxo 4: aviso de erro ----------
def aviso(name, pos, node_id, texto):
    n = telegram(name, pos, node_id)
    n["parameters"]["text"] = texto
    return n


nodes += [
    {"parameters": {"rule": {"interval": [{"field": "cronExpression", "expression": "0 5 * * *"}]}},
     "id": "f3-trigger", "name": "Diario 05h00", "type": "n8n-nodes-base.scheduleTrigger", "typeVersion": 1.2, "position": [0, -900]},
    {"parameters": {"method": "POST", "url": URL_DISPARO, "authentication": "predefinedCredentialType", "nodeCredentialType": "githubApi",
                    "sendHeaders": True, "headerParameters": {"parameters": [{"name": "Accept", "value": "application/vnd.github+json"}]},
                    "sendBody": True, "specifyBody": "json", "jsonBody": '{ "ref": "main", "inputs": { "days": "3" } }', "options": {}},
     "id": "f3-http", "name": "Disparar ingestao no GitHub", "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2, "position": [480, -900],
     "credentials": {"githubApi": {"id": "REPLACE_IN_N8N_UI", "name": "GitHub Actions (Radar)"}},
     "retryOnFail": True, "maxTries": 3, "waitBetweenTries": 5000},
    {"parameters": {"rule": {"interval": [{"field": "cronExpression", "expression": "45 5 * * *"}]}},
     "id": "f3-trigger-conf", "name": "Diario 05h45", "type": "n8n-nodes-base.scheduleTrigger", "typeVersion": 1.2, "position": [720, -900]},
    pg("Conferir ingestao", [960, -900], Q_ATRASO, node_id="f3-query"),
    se("Ingestao atrasada?", [1200, -900], "f3-if", "={{ $json.atrasada }}", {"type": "boolean", "operation": "true", "singleValue": True}),
    aviso("Avisar atraso Telegram", [1440, -900], "f3-telegram", TXT_ATRASO),
    {"parameters": {}, "id": "f4-trigger", "name": "Quando um fluxo falhar", "type": "n8n-nodes-base.errorTrigger", "typeVersion": 1,
     "position": [0, 1300]},
    aviso("Avisar erro Telegram", [480, 1300], "f4-telegram", TXT_ERRO),
    nota("G", -60, -1120, 220, 420, VERDE, "## G. Gatilho\nTodo dia às **05h00** inicia a ingestão."),
    nota("H", 420, -1120, 220, 420, MARROM, "## H. Disparo\nChama o **GitHub Actions**. Token restrito ao repositório (Actions: leitura e escrita)."),
    nota("I", 660, -1120, 220, 420, VERDE, "## I. Gatilho\nÀs **05h45** confere a ingestão."),
    nota("J", 900, -1120, 440, 420, AZUL, "## J. Conferência\nHouve ingestão com sucesso nos **últimos 60 minutos**?"),
    nota("K", 1380, -1120, 220, 420, MARROM, "## K. Notificação\nSó avisa no Telegram se estiver **atrasada**."),
    nota("M", -62, 1080, 220, 420, VERDE, "## M. Gatilho de erro\nDispara quando uma **execução automática** deste workflow falha."),
    nota("N", 420, 1080, 220, 420, MARROM, "## N. Notificação\nEnvia ao Telegram o nó que falhou e a mensagem de erro."),
]


# ---------- Fluxo 5: grupo do Telegram (boas-vindas com botoes e resumo sob demanda) ----------
# Responde so nos chats de CHATS_PERMITIDOS (o grupo e, opcionalmente, o chat do responsavel para previa).
# O resumo usa o que ja esta no banco (resumo da IA gravado na ingestao): nao chama a OpenAI e nao marca alertado_em.
CHATS_PERMITIDOS = "COLOQUE_O_CHAT_ID_DO_TELEGRAM"  # separados por virgula; o de grupo e negativo
PERMITIDO = "['" + "','".join(CHATS_PERMITIDOS.split(",")) + "'].includes(String({chat}))"

Q_PERIODO = """SELECT r.id_proposicao, r.proposicao, r.data_apresentacao, r.ementa, r.tema_ia, r.score_similaridade, r.tema_critico,
       r.nivel_criticidade, r.em_urgencia, r.pauta_comissao, r.regime, r.sigla_orgao_status, r.autor, r.sigla_partido_autor,
       d.sigla_uf, d.url_foto, r.resumo_executivo_ia, r.impacto_setorial, r.url_inteiro_teor
FROM vw_radar_executivo r
JOIN fact_proposicoes f ON f.id_proposicao = r.id_proposicao
LEFT JOIN dim_deputados d ON d.id_deputado = f.id_deputado_autor
WHERE r.data_apresentacao >= CASE WHEN $1 = 'mes'
        THEN date_trunc('month', now() AT TIME ZONE 'America/Sao_Paulo') AT TIME ZONE 'America/Sao_Paulo'
        ELSE (SELECT date_trunc('day', max(data_apresentacao) AT TIME ZONE 'America/Sao_Paulo') AT TIME ZONE 'America/Sao_Paulo'
              FROM vw_radar_executivo) END
ORDER BY CASE WHEN r.nivel_criticidade = 'ALTO' THEN 1 WHEN r.em_urgencia THEN 2 WHEN r.pauta_comissao THEN 3
              WHEN r.tema_critico AND r.nivel_criticidade <> 'BAIXO' THEN 4 ELSE 5 END,
         r.score_similaridade DESC NULLS LAST, r.data_apresentacao DESC
LIMIT 500;"""

JS_BOAS_VINDAS = r"""const esc = s => String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const msg = $json.message;
const nomes = (msg.new_chat_members || []).filter(m => !m.is_bot).map(m => esc(m.first_name || 'pessoa nova'));
const quem = nomes.length > 1 ? nomes.slice(0, -1).join(', ') + ' e ' + nomes[nomes.length - 1] : nomes[0];
const texto = [
  `<b>Boas-vindas, ${quem}!</b>`,
  '',
  'Aqui chega o <b>Radar Legislativo</b> da Bússola Pública: as proposições da Câmara que podem afetar o negócio, ' +
  'lidas e classificadas por IA todos os dias.',
  '',
  '<b>O que chega neste grupo</b>',
  '· <b>06h00</b>: alerta do dia. Card com foto para o que é urgente ou de criticidade alta, e um resumo por tema para o resto',
  '· <b>Sexta, 17h00</b>: digest executivo por e-mail',
  '· Aviso automático se a coleta atrasar ou algo falhar',
  '',
  'Para começar, quer um panorama?',
].join('\n');
return [{ json: { chat_id: msg.chat.id, texto } }];"""

JS_PERIODO = JS_CARD.split("\nconst resumo = ")[0] + r"""

const ev = $('Eventos do grupo').first().json.callback_query;
const periodo = String(ev.data).endsWith(':mes') ? 'mes' : 'dia';
const quem = esc(ev.from.first_name || 'alguém do grupo');
const chat_id = ev.message.chat.id;
const props = $input.all().map(i => i.json).filter(p => p.id_proposicao);
const MESES = ['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro'];
const agora = new Date();
const mesAtual = MESES[Number(agora.toLocaleDateString('en-US', { timeZone: 'America/Sao_Paulo', month: 'numeric' })) - 1];
const plural = (n, um, varios) => n === 1 ? `1 ${um}` : `${n} ${varios}`;

if (!props.length) {
  const texto = periodo === 'mes'
    ? `<b>Radar Legislativo · ${mesAtual}</b>\nAinda não há proposições apresentadas neste mês. O próximo alerta sai às 06h00.\n<i>Pedido por ${quem}</i>`
    : `<b>Radar Legislativo · último dia</b>\nNenhuma proposição na base ainda.\n<i>Pedido por ${quem}</i>`;
  return [{ json: { chat_id, texto, cards: [] } }];
}

const datas = props.map(p => new Date(p.data_apresentacao).getTime());
const ini = new Date(Math.min(...datas)), fim = new Date(Math.max(...datas));
const semana = fim.toLocaleDateString('pt-BR', { timeZone: 'America/Sao_Paulo', weekday: 'long' });
const titulo = periodo === 'mes' ? `Resumo de ${mesAtual}` : `Resumo do dia · ${semana}, ${dia(fim)}`;
const faixa = periodo === 'mes' ? `${dia(ini)} a ${dia(fim)} · ` : '';

const alto = props.filter(p => p.nivel_criticidade === 'ALTO').length;
const urg = props.filter(p => p.em_urgencia).length;
const pauta = props.filter(p => p.pauta_comissao).length;
const numeros = [alto ? `<b>${alto}</b> de criticidade alta` : null, urg ? `<b>${urg}</b> em urgência` : null,
                 pauta ? `<b>${pauta}</b> em pauta de comissão` : null].filter(Boolean).join(' · ') || 'Nenhuma de criticidade alta ou em urgência';

const contagem = new Map();
for (const p of props) contagem.set(tema(p), (contagem.get(tema(p)) || 0) + 1);
const temas = [...contagem].sort((a, b) => b[1] - a[1]).slice(0, 5)
  .map(([nome, n]) => `${esc(nome)} · <b>${n}</b>`).join('\n');

// destaques: os 3 mais relevantes viram card (foto e botoes, igual ao alerta); os seguintes vao numa lista recolhivel
const relevante = p => p.nivel_criticidade === 'ALTO' || p.em_urgencia || p.pauta_comissao || (p.tema_critico && p.nivel_criticidade !== 'BAIXO');
const fila = props.filter(relevante);
const destaques = fila.slice(0, 3);
const outros = fila.slice(3, 11);

const texto = [
  `<b>Radar Legislativo · ${titulo}</b>`,
  `${faixa}${plural(props.length, 'proposição apresentada', 'proposições apresentadas')} (PL, PLP, PEC e MPV)`,
  '',
  numeros,
  '',
  '<b>Temas com mais movimento</b>',
  temas,
  outros.length ? `\n<b>Também no radar</b> (${outros.length})\n<blockquote expandable>${outros.map(item).join('\n\n')}</blockquote>` : null,
  destaques.length ? `\n${destaques.length === 1 ? 'A seguir, o destaque' : `A seguir, os ${destaques.length} destaques`} do período.` : null,
  `<i>Pedido por ${quem}</i>`,
].filter(l => l !== null).join('\n');

const cards = destaques.map(card).map(c => ({ ...c, chat_id, texto: c.texto.replace('Motivo do alerta:', 'Por que é destaque:') }));
return [{ json: { chat_id, texto, cards } }];"""

DESTINO = "={{ $json.chat_id }}"


def grupo(name, pos, node_id, foto=False, botoes=False):
    n = telegram(name, pos, node_id, botoes=botoes, foto=foto)
    n["parameters"]["chatId"] = DESTINO
    return n


boas_vindas = telegram("Enviar boas-vindas", [1200, 1700], "f5-boas-vindas")
boas_vindas["parameters"].update(chatId=DESTINO, replyMarkup="inlineKeyboard", inlineKeyboard={"rows": [{"row": {"buttons": [
    {"text": "Resumo do mês", "additionalFields": {"callback_data": "resumo:mes"}},
    {"text": "Último dia", "additionalFields": {"callback_data": "resumo:dia"}}]}}]})


def regra(chave, condicao):
    return {"outputKey": chave, "renameOutput": True,
            "conditions": {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2},
                           "conditions": [{"id": f"f5-sw-{chave}", "leftValue": condicao, "rightValue": "",
                                           "operator": {"type": "boolean", "operation": "true", "singleValue": True}}],
                           "combinator": "and"}}


nodes += [
    {"parameters": {"updates": ["message", "callback_query"], "additionalFields": {}},
     "id": "f5-trigger", "name": "Eventos do grupo", "type": "n8n-nodes-base.telegramTrigger", "typeVersion": 1.2, "position": [0, 1800],
     "webhookId": "7d0c2f5e-4b1a-4f7e-9c3d-2a8e6b5f1c90", "credentials": {"telegramApi": {"id": "REPLACE_IN_N8N_UI", "name": "Telegram Bot (Radar)"}}},
    {"parameters": {"rules": {"values": [
        regra("Entrou no grupo", "={{ (($json.message || {}).new_chat_members || []).some(m => !m.is_bot) && "
              + PERMITIDO.format(chat="(($json.message || {}).chat || {}).id") + " }}"),
        regra("Pediu resumo", "={{ String(($json.callback_query || {}).data || '').startsWith('resumo:') && "
              + PERMITIDO.format(chat="((($json.callback_query || {}).message || {}).chat || {}).id") + " }}"),
    ]}, "options": {}},
     "id": "f5-switch", "name": "Tipo de evento", "type": "n8n-nodes-base.switch", "typeVersion": 3.2, "position": [240, 1800]},
    {"parameters": {"jsCode": JS_BOAS_VINDAS}, "id": "f5-montar-bv", "name": "Montar boas-vindas", "type": "n8n-nodes-base.code",
     "typeVersion": 2, "position": [480, 1700]},
    boas_vindas,
    {"parameters": {"resource": "callback", "operation": "answerQuery", "queryId": "={{ $json.callback_query.id }}",
                    "additionalFields": {"text": "={{ $json.callback_query.data.endsWith(':mes') ? 'Montando o resumo do mês…' : 'Montando o resumo do último dia…' }}"}},
     "id": "f5-responder", "name": "Responder botao", "type": "n8n-nodes-base.telegram", "typeVersion": 1.2, "position": [480, 1980],
     "webhookId": "3b9e4d21-8c6f-4a52-b7e0-5d1f2c9a8e64", "credentials": {"telegramApi": {"id": "REPLACE_IN_N8N_UI", "name": "Telegram Bot (Radar)"}}},
    pg("Proposicoes do periodo", [720, 1980], Q_PERIODO, once=True,
       replacement="={{ $('Eventos do grupo').first().json.callback_query.data.endsWith(':mes') ? 'mes' : 'dia' }}", node_id="f5-query")
    | {"alwaysOutputData": True},  # periodo vazio ainda gera a mensagem "ainda nao ha proposicoes"
    {"parameters": {"jsCode": JS_PERIODO}, "id": "f5-montar", "name": "Montar resumo do periodo", "type": "n8n-nodes-base.code",
     "typeVersion": 2, "position": [960, 1980]},
    grupo("Enviar panorama", [1200, 1980], "f5-panorama"),
    {"parameters": {"jsCode": "return $('Montar resumo do periodo').first().json.cards.map(json => ({ json }));"},
     "id": "f5-separar", "name": "Separar destaques", "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [1440, 1980]},
    se("Destaque tem foto?", [1680, 1980], "f5-if-foto", "={{ $json.url_foto }}",
       {"type": "string", "operation": "notEmpty", "singleValue": True}),
    grupo("Enviar destaque com foto", [1920, 1980], "f5-foto", foto=True, botoes=True),
    grupo("Enviar destaque em texto", [2160, 2120], "f5-texto", botoes=True),
    nota("P", -62, 1580, 220, 680, VERDE, "## P. Gatilho\nMensagens do **grupo** no Telegram: alguém entrou ou tocou num botão."),
    nota("Q", 178, 1580, 220, 680, LARANJA, "## Q. Decisão\nSó responde no **grupo** (e no chat do responsável, para prévia). O resto é ignorado."),
    nota("R", 418, 1580, 1000, 260, MARROM, "## R. Boas-vindas\nSaúda **pelo nome** quem entrou e oferece dois botões: resumo do mês e do último dia."),
    nota("S", 418, 1860, 2000, 400, AZUL,
         "## S. Resumo sob demanda\nPanorama (números e temas) e depois os **3 destaques** no formato do alerta, com foto e botões. "
         "Não chama a IA e não marca `alertado_em`."),
]


def link(a, b):
    return {a: {"main": [[{"node": b, "type": "main", "index": 0}]]}}


connections = {}
for a, b in [("Diario 06h00", "Proposicoes novas criticas"),
             ("Proposicoes novas criticas", "Montar card"), ("Montar card", "Card individual?"),
             ("Enviar card Telegram", "Marcar como alertada"), ("Enviar resumo Telegram", "Marcar como alertada"),
             ("Sexta 17h00", "Volume por tema"), ("Volume por tema", "Top 5 criticas"), ("Top 5 criticas", "Partido mais ativo"),
             ("Partido mais ativo", "Montar HTML"), ("Montar HTML", "Enviar e-mail executivo"),
             ("Diario 05h00", "Disparar ingestao no GitHub"), ("Diario 05h45", "Conferir ingestao"),
             ("Conferir ingestao", "Ingestao atrasada?"), ("Ingestao atrasada?", "Avisar atraso Telegram"),
             ("Quando um fluxo falhar", "Avisar erro Telegram"),
             ("Eventos do grupo", "Tipo de evento"), ("Montar boas-vindas", "Enviar boas-vindas"),
             ("Responder botao", "Proposicoes do periodo"), ("Proposicoes do periodo", "Montar resumo do periodo"),
             ("Montar resumo do periodo", "Enviar panorama"), ("Enviar panorama", "Separar destaques"),
             ("Separar destaques", "Destaque tem foto?")]:
    connections.update(link(a, b))


def saidas(origem, *destinos):
    connections[origem] = {"main": [[{"node": n, "type": "main", "index": 0}] for n in destinos]}


saidas("Card individual?", "Tem foto?", "Enviar resumo Telegram")  # verdadeiro, falso
saidas("Tem foto?", "Enviar foto Telegram", "Enviar card Telegram")  # verdadeiro, falso
saidas("Enviar foto Telegram", "Marcar como alertada", "Enviar card Telegram")  # sucesso, erro
saidas("Tipo de evento", "Montar boas-vindas", "Responder botao")  # entrou no grupo, pediu resumo
saidas("Destaque tem foto?", "Enviar destaque com foto", "Enviar destaque em texto")  # verdadeiro, falso
connections["Enviar destaque com foto"] = {"main": [[], [{"node": "Enviar destaque em texto", "type": "main", "index": 0}]]}  # erro -> texto

wf = {"name": "Radar Legislativo - Bussola Publica", "nodes": nodes, "connections": connections,
      "active": False, "settings": {"executionOrder": "v1", "timezone": "America/Sao_Paulo"}, "pinData": {}, "tags": []}

if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(wf, ensure_ascii=False, indent=2), encoding="utf-8")
    print("escrito", OUT, len(nodes), "nos")
