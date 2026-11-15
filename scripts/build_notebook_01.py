"""Gera e EXECUTA notebooks/01_exploracao_api.ipynb (chamadas reais a API; saidas gravadas no .ipynb)."""
from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parent.parent
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
    md("# 01 · Exploração da API de Dados Abertos da Câmara\n"
       "Etapa 1 do Radar Legislativo (Bússola Pública). **Todas as saídas abaixo vêm de chamadas reais** executadas na geração do notebook.\n\n"
       "Objetivo: confirmar endpoints/parâmetros, inspecionar o JSON, decidir o que manter/descartar e levantar hipóteses de negócio."),
    code("import json, requests, pandas as pd\nB = 'https://dadosabertos.camara.leg.br/api/v2'\n"
         "def get(path, **p):\n    r = requests.get(B + path, params=p, timeout=15)\n    return r.status_code, r.json()\n"
         "pd.set_option('display.max_colwidth', 80); pd.set_option('display.width', 200)"),
    md("## 1. Paginação: `links` com `rel = next`\nA API devolve `dados` + `links`. Seguimos `next` até acabar. `itens` aceita até 100 nos endpoints de lista."),
    code("s, d = get('/partidos', itens=5)\nprint(s, [l['rel'] for l in d['links']])\nprint(json.dumps(d['dados'][0], ensure_ascii=False, indent=1))\n"
         "s, d = get('/partidos', itens=100); print('partidos:', len(d['dados']), '| tem next?', any(l['rel']=='next' for l in d['links']))"),
    md("## 2. `/deputados`"),
    code("s, d = get('/deputados', itens=100)\ndf = pd.json_normalize(d['dados'])\nprint(len(df), 'deputados na 1a pagina; next:', any(l['rel']=='next' for l in d['links']))\n"
         "display(df.head(3))\ndf.siglaPartido.value_counts().head(8)"),
    md("## 3. `/proposicoes` — filtro por `siglaTipo` (sinal x ruído)\nSem filtro, a lista mistura requerimentos, indicações etc. Comparamos o volume dos últimos 7 dias."),
    code("import datetime as dt\nfim = dt.date.today(); ini = fim - dt.timedelta(days=7)\n"
         "base = dict(dataApresentacaoInicio=ini, dataApresentacaoFim=fim, itens=100)\n"
         "_, sem = get('/proposicoes', **base)\n_, com = get('/proposicoes', siglaTipo='PL,PLP,PEC,MPV', **base)\n"
         "print('sem filtro (1a pagina):', len(sem['dados']), '| tipos:', pd.Series([x['siglaTipo'] for x in sem['dados']]).value_counts().head(6).to_dict())\n"
         "print('com siglaTipo=PL,PLP,PEC,MPV:', len(com['dados']), '| next?', any(l['rel']=='next' for l in com['links']))\n"
         "pd.json_normalize(com['dados']).head(3)"),
    md("## 4. `/proposicoes/{id}` — tramitação atual (`statusProposicao`) e inteiro teor\n"
       "A lista traz só 7 campos; o detalhe traz `statusProposicao` (órgão, **regime**, **apreciação**, despacho), `keywords` e `urlInteiroTeor`."),
    code("pid = com['dados'][0]['id']\n_, det = get(f'/proposicoes/{pid}')\nx = det['dados']\nprint(json.dumps({k: x[k] for k in ['id','siglaTipo','numero','ano','ementa','keywords','urlInteiroTeor']}, ensure_ascii=False, indent=1))\n"
         "print(json.dumps(x['statusProposicao'], ensure_ascii=False, indent=1)[:900])"),
    code("# regimes/apreciacoes presentes na janela (sinal de urgência)\nimport collections\nc = collections.Counter()\nfor p in com['dados'][:40]:\n    st = get(f\"/proposicoes/{p['id']}\")[1]['dados']['statusProposicao']\n    c[(st['regime'], st['siglaOrgao'])] += 1\nc.most_common(8)"),
    md("## 5. `/proposicoes/{id}/autores` — para ligar proposição a partido"),
    code("_, a = get(f'/proposicoes/{pid}/autores'); print(a['dados'])"),
    md("## 6. `/votacoes` e `/votacoes/{id}/votos`\n"
       "Achados que **divergem do esperado** (registrados como ADR):\n"
       "1. `/votos` **rejeita** o parâmetro `itens` (HTTP 400);\n2. muitas votações não têm votos nominais (lista vazia ou 404);\n"
       "3. o deputado vem na chave **`deputado_`** (com underscore)."),
    code("_, v = get('/votacoes', dataInicio=ini, dataFim=fim, itens=100)\nprint('votações na janela (1a pagina):', len(v['dados']), pd.Series([x['siglaOrgao'] for x in v['dados']]).value_counts().head(5).to_dict())\n"
         "print('votos com itens=2 ->', get('/votacoes/2611313-31/votos', itens=2)[0])"),
    code("s, vt = get('/votacoes/2611313-31/votos')\nprint(s, len(vt['dados']), 'votos | chaves:', list(vt['dados'][0].keys()))\n"
         "print(pd.Series([x['tipoVoto'] for x in vt['dados']]).value_counts().to_dict())\n"
         "# votação da janela atual:\nplen = [x for x in v['dados'] if x['siglaOrgao']=='PLEN'][:5]\nprint([ (x['id'], len(get(f\"/votacoes/{x['id']}/votos\")[1].get('dados', []))) for x in plen])"),
    md("## 7. `/deputados/{id}/despesas` (CEAP)\nPonto crítico de qualidade: `valorLiquido` vem **negativo** na maior parte das linhas (= −(valorDocumento − valorGlosa))."),
    code("_, dp = get('/deputados/204379/despesas', ano=2026, itens=100)\ndf = pd.DataFrame(dp['dados'])\n"
         "print(len(df), 'linhas | valorLiquido<=0:', (df.valorLiquido<=0).sum())\n"
         "print('padrao valorLiquido == -(valorDocumento-valorGlosa):', ((df.valorLiquido.round(2) == -(df.valorDocumento-df.valorGlosa).round(2)) & (df.valorDocumento>0)).mean().round(3))\n"
         "df[['mes','tipoDespesa','valorDocumento','valorGlosa','valorLiquido','codDocumento','parcela']].head(6)"),
    md("## 8. Atributos mantidos × descartados\n"
       "| Endpoint | Mantidos | Descartados (motivo) |\n|---|---|---|\n"
       "| partidos | id, sigla, nome, uri | — |\n"
       "| deputados | id, nome, siglaPartido, uriPartido→id_partido, siglaUf, idLegislatura, urlFoto, email | uri (redundante) |\n"
       "| proposicoes/{id} | id, siglaTipo, numero, ano, ementa, keywords, dataApresentacao, statusProposicao.{regime, apreciacao, siglaOrgao, descricaoTramitacao, despacho, dataHora}, urlInteiroTeor, uri | texto, justificativa, ementaDetalhada (sempre nulos na amostra), uriPropPrincipal/Anterior/Posterior, codTipo |\n"
       "| proposicoes/{id}/autores | uri→id do deputado, ordemAssinatura | nome, tipo (derivável) |\n"
       "| votacoes | id, data, dataHoraRegistro, siglaOrgao, uriProposicaoObjeto→id, descricao, aprovacao | uriOrgao, uriEvento, proposicaoObjeto (resumo) |\n"
       "| votos | tipoVoto, dataRegistroVoto, deputado_.{id, siglaPartido,...} | urlFoto/email do voto (já na dim) |\n"
       "| despesas | cod/num documento, tipoDespesa, fornecedor, CNPJ/CPF, valorDocumento/Glosa/Liquido, datas, url | codTipoDocumento, numRessarcimento mantido só como parte da chave |\n"),
    md("## 9. Hipóteses de negócio\n"
       "1. **Regime de urgência / MPV** (`statusProposicao.regime`) é o melhor sinal público de que algo vai andar rápido → entra na criticidade.\n"
       "2. A ementa sozinha (curta, técnica) basta para classificar tema por embeddings; o LLM só é necessário para o resumo executivo de proposições relevantes → controla custo.\n"
       "3. Volume por tema e partido de origem, semana a semana, é o núcleo do relatório que hoje é feito à mão.\n"
       "4. Votos nominais são esporádicos (nem toda votação é nominal) → o ranking de partidos precisa combinar votos **e** autoria.\n"
       "5. CEAP exige correção de sinal e quarentena antes de qualquer auditoria; concentração em um único fornecedor é um indicador simples e explicável."),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})
NotebookClient(nb, timeout=300, kernel_name="python3", resources={"metadata": {"path": str(ROOT / "notebooks")}}).execute()
(ROOT / "notebooks").mkdir(exist_ok=True)
nbf.write(nb, ROOT / "notebooks" / "01_exploracao_api.ipynb")
print("notebook executado e salvo")
