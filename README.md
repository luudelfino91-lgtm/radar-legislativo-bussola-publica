# Radar Legislativo · Bússola Pública (Fase 1 · T01)

Pipeline que coleta os dados abertos da Câmara dos Deputados, grava em PostgreSQL (estrela + pgvector), classifica com IA (tema, resumo, criticidade) e gera alertas e digest via n8n, além de um painel no Power BI.

**SQUAD 22001** · Bernardo Castro, Filomena Bendje e Lucas Eduardo Prado Delfino · Pós Tech em Engenharia de Dados & IA · Xperiun · Prof. Iago Braz · Projeto Integrador da Fase 1.

**Painel publicado:** [Radar Legislativo no Power BI](https://app.powerbi.com/view?r=eyJrIjoiYmZlMzdkODQtYTBhMC00OTc5LThmYTktYjFhZDlhYzk2OWUxIiwidCI6Ijc4NzA1NDBkLTMzZTEtNDlhZC04OTFjLTY1ZjY5YzA4ZjNjYiJ9) (8 páginas, leitura pública).

> **Situação em 14/12/2026.** Os itens marcados com ✅ foram executados com API da Câmara, Supabase, OpenAI, n8n (Docker e n8n Cloud), Telegram, SMTP e GitHub Actions. As limitações conhecidas estão em [Limitações e pendências](#9-limitações-e-pendências). Os números deste documento vêm das execuções reais.

## Sumário

1. [Problema e solução](#1-problema-e-solução)
2. [Arquitetura](#2-arquitetura)
3. [Resultados](#3-resultados)
4. [Como executar](#4-como-executar)
5. [Modelagem](#5-modelagem)
6. [IA: classificação, prompts e custo](#6-ia-classificação-prompts-e-custo)
7. [Decisões (ADRs)](#7-decisões-adrs)
8. [Critérios de aceite](#8-critérios-de-aceite)
9. [Limitações e pendências](#9-limitações-e-pendências)
10. [Segurança](#10-segurança)

**Documentação complementar:** [operação](docs/operacao.md) (banco, ingestão, n8n, Telegram) · [painel Power BI](docs/powerbi.md) · [evidências](docs/evidencias.md) · [qualidade da classificação](docs/avaliacao_classificacao.md) · [análise estatística](docs/analise_estatistica.md) · [checklist da entrega](docs/checklist_entrega.md) · [pitch em PDF](docs/pitch_bussola_publica.pdf) ([.pptx](docs/pitch_bussola_publica.pptx))

## 1. Problema e solução

**Problema:** a Bússola Pública vende por R$ 15 mil/mês um relatório semanal produzido à mão por 2 analistas lendo o site da Câmara. Dores: planilhas dispersas, perda de histórico, classificação temática inconsistente, alertas manuais e zero métricas.

**Solução:** coleta automática e idempotente, histórico em banco e classificação por IA. A classificação dispara o alerta no Telegram (06h00) e alimenta o digest executivo (sexta, 17h00).

## 2. Arquitetura

```mermaid
flowchart LR
  N8N -.05h00 dispara.-> GHA[GitHub Actions<br/>reserva: cron 05h30]
  GHA -.executa.-> E
  API[API Dados Abertos<br/>Câmara] --> E[extract.py<br/>retry · cache]
  E --> RAW[(data/raw<br/>JSON bronze)]
  RAW --> T[transform.py<br/>limpeza · dedup · quarentena]
  T --> Q[(data/quarantine)]
  T --> L[load.py<br/>upsert]
  L --> DB[(PostgreSQL / Supabase<br/>pgvector)]
  DB --> AI[ai_enrichment.py<br/>embeddings + LLM]
  AI --> DB
  DB --> N8N[n8n]
  N8N -->|06h00 criticidade ALTO / tema crítico| TG[Telegram]
  N8N -->|sexta 17h00| MAIL[E-mail HTML]
  DB -->|importação manual| PBI[Power BI]
```

Versão em imagem: [`docs/architecture_diagram.png`](docs/architecture_diagram.png) (só o fluxo principal).

| Pasta | Conteúdo |
|---|---|
| `src/` | pipeline: `config`, `extract`, `transform`, `load`, `ai_enrichment`, `refresh`, `main` |
| `sql/` | DDL, views e permissões |
| `workflows/` | fluxo do n8n |
| `powerbi/` | painel em formato PBIP |
| `notebooks/` | exploração da API |
| `scripts/` | utilitários, geração do painel e análises |
| `tests/` | testes automatizados |
| `docs/` | documentação complementar e prints |

## 3. Resultados

### Números do banco (Supabase, 14/12/2026)

| Item | Total |
|---|---|
| Proposições (PL/PLP/PEC/MPV), de 16/10 a 11/12 | 626 |
| Criticidade: ALTO · MEDIO · BAIXO | 17 · 409 · 200 |
| Deputados | 645 |
| Votações | 8.835 |
| Votos nominais | 471.175 |
| Orientações de bancada | 12.395 |
| Despesas CEAP (ago a dez/2026) | 40.146 |

### Indicadores do desafio

| Pergunta | View | Resposta em 14/12 |
|---|---|---|
| Quantas proposições por tema entram por semana? | `vw_volume_semanal_tema` | série semanal por tema |
| Qual partido mais atua? | `vw_ranking_partidos_votacoes` | quem mais propôs: PL (130), depois PT (109) |
| Qual deputado é mais ativo? | `vw_deputados_atividade` | Rubens Pereira Júnior (PT): 49 proposições de autoria e 1.041 votos nominais |

### Prints da execução real

| Banco (consultas reais no Supabase) | Execuções automáticas no n8n Cloud (até 14/12) |
|---|---|
| ![banco](docs/prints_evidencias/banco_supabase.png) | ![n8n](docs/prints_evidencias/n8n_cloud_unificado_execucoes.jpg) |

### Alerta no Telegram

<img src="docs/prints_evidencias/telegram_grupo_card_foto.jpg" alt="Card de alerta no grupo do Telegram, com a foto do deputado autor" width="420"> <img src="docs/prints_evidencias/telegram_grupo_boas_vindas.jpg" alt="Boas-vindas do bot no grupo, com os botões Resumo do mês e Último dia" width="420">

Prints do grupo "Radar Legislativo - Alertas", de 14/12/2026. À esquerda, o card de uma proposição de criticidade alta e em urgência: foto do deputado autor, tema, resumo, quem é afetado, motivo do alerta e botões para o inteiro teor e a tramitação. À direita, as boas-vindas de quem entra no grupo, com os botões *Resumo do mês* e *Último dia*, e o resumo gerado logo em seguida ([detalhes](docs/operacao.md#boas-vindas-e-resumo-sob-demanda-desde-11122026)).

O alerta das 06h00 usa o mesmo card para o que é urgente ou de criticidade alta e manda o resto num resumo por tema.

### Painel no Power BI

Oito páginas: Radar, Evolução, Partidos, CEAP, Ficha, Comparar, Mapa e Sobre. A atualização dos dados é manual. Descrição, modelo e limites de leitura em [`docs/powerbi.md`](docs/powerbi.md).

![Radar](docs/prints_evidencias/powerbi_1_radar.jpg)

<details>
<summary>Ver as outras 7 páginas (14/12/2026)</summary>

![Evolução](docs/prints_evidencias/powerbi_2_evolucao.jpg)
![Partidos](docs/prints_evidencias/powerbi_3_partidos.jpg)
![CEAP](docs/prints_evidencias/powerbi_4_ceap.jpg)
![Ficha](docs/prints_evidencias/powerbi_5_ficha.jpg)
![Comparar](docs/prints_evidencias/powerbi_6_comparar.jpg)
![Mapa](docs/prints_evidencias/powerbi_7_mapa.jpg)
![Sobre](docs/prints_evidencias/powerbi_8_sobre.jpg)

</details>

## 4. Como executar

### Pipeline

Requisitos: Python 3.12, git e uma chave da OpenAI.

```bash
git clone https://github.com/luudelfino91-lgtm/radar-legislativo-bussola-publica.git
cd radar-legislativo-bussola-publica
python -m venv .venv && .venv\Scripts\activate        # Windows (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
cp .env.example .env                                   # preencha DATABASE_URL e OPENAI_API_KEY (nunca commite)
pytest -q                                              # 32 testes, sem rede
python -m src.main --days 7 --no-ai                    # 1) janela de 7 dias, sem IA
python -m src.main --days 7 --sample 10                # 2) dry-run de IA: tokens, custo, projeção
python -m src.main --days 30                           # 3) produção (30 dias) com IA
```

Sem Supabase para testar localmente: `python scripts/local_pg.py` sobe PostgreSQL 16 + pgvector (pacote `pgserver`) e imprime a `DATABASE_URL`.

Flags úteis: `--despesas-n 513` (CEAP de todos os deputados), `--votos-days 1400` (legislatura inteira), `--estimate-only` (custo offline).

### Automação

| Peça | O que faz | Como configurar |
|---|---|---|
| GitHub Actions | ingestão diária (cron às 05h30, que pode atrasar mais de um dia) | [ingestão](docs/operacao.md#ingestão-diária-github-actions) |
| n8n Cloud ou Docker (um workflow) | disparo da ingestão 05h00, conferência 05h45, alerta 06h00, digest sexta 17h00 e aviso de erro. Publicado no n8n Cloud em 03/12 | [n8n](docs/operacao.md#n8n) |

O alerta só dispara se houve ingestão com sucesso nas últimas 24 h.

### Janelas de dados

| Entidade | Janela |
|---|---|
| Proposições (PL/PLP/PEC/MPV) | 30 dias na carga inicial (7 na validação), depois incremental diário |
| Votações, votos nominais e orientações | legislatura inteira, em janelas de até 89 dias (`--votos-days 1400`); incremental de 7 dias |
| Despesas CEAP | mês atual e 3 anteriores (publicação com defasagem), 513 deputados em exercício |

### Banco em modo leitura

Host `aws-0-us-east-1.pooler.supabase.com` · porta `5432` · banco `postgres` · usuário `radar_leitura.njqacqkppllliuqwulgq` · SSL obrigatório. A **senha não está no repositório**: é enviada ao avaliador por canal privado. O usuário só tem `SELECT` ([detalhes](docs/operacao.md#acesso-somente-leitura)).

## 5. Modelagem

### Exploração da API (etapa 1)

O notebook [`01_exploracao_api.ipynb`](notebooks/01_exploracao_api.ipynb) navega os endpoints com chamadas reais, registra as divergências da API e lista os campos mantidos e descartados por endpoint. Levantamos estas hipóteses:

1. Regime de urgência e MPV são o melhor sinal público de que algo vai andar rápido; entram na criticidade.
2. A ementa basta para classificar o tema por embeddings; o LLM só é necessário para o resumo das proposições relevantes.
3. Volume por tema e partido de origem, semana a semana, é o núcleo do relatório hoje feito à mão.
4. Votos nominais são esporádicos; o ranking de partidos precisa combinar votos e autoria.
5. A CEAP exige correção de sinal e quarentena antes de qualquer auditoria.

### Esquema

Esquema em estrela:

```mermaid
erDiagram
  dim_partidos ||--o{ dim_deputados : "id_partido"
  dim_deputados ||--o{ fact_proposicoes : "id_deputado_autor"
  dim_temas_oficiais ||--o{ fact_proposicoes : "id_tema"
  fact_votacoes ||--o{ fact_votos_nominais : "id_votacao"
  fact_votacoes ||--o{ fact_orientacoes : "id_votacao"
  dim_deputados ||--o{ fact_votos_nominais : "id_deputado"
  dim_deputados ||--o{ fact_despesas : "id_deputado"
  dim_partidos { int id_partido PK
    text sigla UK
    text nome }
  dim_deputados { int id_deputado PK
    text nome
    text sigla_partido
    int id_partido FK
    char sigla_uf }
  dim_temas_oficiais { smallint id_tema PK
    text nome UK
    bool critico
    vector1536 embedding }
  fact_proposicoes { bigint id_proposicao PK
    text sigla_tipo
    text ementa
    timestamptz data_apresentacao
    text regime
    bool em_urgencia
    bool pauta_comissao
    int id_deputado_autor FK
    smallint id_tema FK
    text tema_ia
    real score_similaridade
    text resumo_executivo_ia
    text impacto_setorial
    text nivel_criticidade
    vector1536 embedding
    timestamptz alertado_em }
  fact_votacoes { text id_votacao PK
    date data
    text sigla_orgao
    bigint id_proposicao_objeto
    smallint aprovacao }
  fact_votos_nominais { text id_votacao PK, FK
    int id_deputado PK, FK
    text tipo_voto
    text sigla_partido }
  fact_orientacoes { text id_votacao PK, FK
    text sigla_partido_bloco PK
    text tipo_lideranca PK
    text orientacao }
  fact_despesas { int id_deputado PK, FK
    text cod_documento PK
    int parcela PK
    text num_ressarcimento PK
    numeric valor_liquido
    text cnpj_cpf_fornecedor }
```

DDL completo em [`sql/ddl_schema.sql`](sql/ddl_schema.sql) (PKs, FKs, CHECKs, índices incluindo HNSW em `embedding`, e a tabela de controle `pipeline_runs`).

| View ([`sql/analytical_views.sql`](sql/analytical_views.sql)) | Para quê |
|---|---|
| `vw_radar_executivo` | proposições classificadas, por criticidade |
| `vw_volume_semanal_tema` | proposições por tema por semana |
| `vw_ranking_partidos_votacoes` | votos e proposições por partido |
| `vw_deputados_atividade` | deputados mais ativos |
| `vw_auditoria_ceap_deputados` | gasto, concentração em fornecedor e sinal de atenção |
| `vw_votos_orientados` | cada voto com a orientação do partido e do Governo |
| `vw_fidelidade_deputado` | fidelidade ao partido e alinhamento ao Governo |
| `vw_coesao_partido` | coesão (índice de Rice) e governismo |
| `vw_votos_partido` | votos agregados, base leve para o Power BI |

## 6. IA: classificação, prompts e custo

### Como funciona

1. **Tema por embeddings:** `text-embedding-3-small` das ementas; cosseno contra os 10 temas (vetor do tema = nome + descrição, pré-calculado em `dim_temas_oficiais`).
2. **Relevância:** `score ≥ RELEVANCE_THRESHOLD` (padrão 0,30, ainda a calibrar) ou urgência ou pauta.
3. **Resumo e criticidade por LLM**, só nas relevantes: `gpt-4o-mini`, `temperature=0.1`, saída JSON estruturada (`json_schema` estrito) e validação local com `jsonschema`. Se a validação falha, há retry até 2×. Se ainda assim falhar, a proposição fica pendente para a próxima execução.
4. **Piso determinístico:** urgência ou pauta nunca ficam em BAIXO; urgência + tema crítico vira ALTO (ADR-013).

### Prompts (`src/ai_enrichment.py`)

Textos integrais, como estão no código (a quebra de linhas do *system* é só para leitura):

<details>
<summary>Prompt de sistema e template do usuário</summary>

```text
Você é analista sênior de inteligência legislativa de uma consultoria que atende empresas.
Leia a proposição e responda SOMENTE com JSON válido, sem texto fora do JSON, com as chaves: resumo_executivo (até 3 linhas, português claro, SEM juridiquês, foco em impacto de negócio), impacto_setorial (quais setores/tipos de empresa são afetados e como, em 1-2 frases) e nivel_criticidade (exatamente ALTO, MEDIO ou BAIXO).
Critérios de criticidade: ALTO = muda custos, tributos, obrigações ou regras de mercado de forma ampla e/ou tem tramitação acelerada; MEDIO = impacto relevante mas restrito a nichos ou ainda em fase inicial; BAIXO = simbólico, pontual ou sem efeito econômico direto.
Considere o regime de urgência e a pauta em comissão: urgência e pauta aumentam a criticidade.
Use apenas as informações fornecidas; não invente fatos nem números.
```

```text
Proposição: {proposicao}
Ementa: {ementa}
Palavras-chave: {keywords}
Tema (classificação por similaridade): {tema} (score {score:.2f})
Regime de tramitação: {regime}
Em regime de urgência: {urgencia}
Em pauta de comissão: {pauta}
Órgão/situação atual: {orgao} - {tramitacao}
Responda no JSON especificado.
```

A resposta é validada por um `json_schema` estrito (`OUTPUT_SCHEMA`).

</details>

<details>
<summary>Os 10 temas e as descrições usadas nos embeddings (os temas críticos estão marcados)</summary>

| Tema | Descrição |
|---|---|
| Tributário & Fiscal (crítico) | Impostos, tributos, reforma tributária, isenções fiscais, contribuições, orçamento público, responsabilidade fiscal, dívida e arrecadação. |
| Tecnologia & IA (crítico) | Inteligência artificial, tecnologia da informação, internet, proteção de dados, plataformas digitais, telecomunicações, cibersegurança e inovação. |
| Trabalhista (crítico) | Relações de trabalho, CLT, emprego, salário, previdência, aposentadoria, sindicatos, jornada de trabalho e direitos do trabalhador. |
| Saúde | Saúde pública, SUS, medicamentos, planos de saúde, hospitais, vigilância sanitária, doenças e profissionais de saúde. |
| Meio Ambiente & Saneamento | Meio ambiente, clima, licenciamento ambiental, resíduos sólidos, saneamento básico, recursos hídricos, desmatamento e biodiversidade. |
| Energia (crítico) | Energia elétrica, petróleo e gás, combustíveis, energias renováveis, tarifas de energia, biocombustíveis, mineração e hidrelétricas. |
| Agronegócio | Agricultura, pecuária, agrotóxicos, crédito rural, terras rurais, exportações do agro, defesa agropecuária e produtores rurais. |
| Segurança Pública | Crimes, penas, código penal, polícia, armas, sistema prisional, violência, segurança pública e processo penal. |
| Educação | Educação básica e superior, escolas, universidades, professores, ensino, financiamento educacional e currículo. |
| Administração Pública | Servidores públicos, concursos, organização do Estado, licitações e contratos, eleições, partidos políticos e gestão pública. |

</details>

### Custo medido (carga inicial, 15/11/2026)

Dry-run real com `--sample 10`, depois lote dos 251 restantes; tokens vêm do `usage` da API.

| Etapa | Itens | Chamadas LLM | Tokens embeddings | Tokens chat in/out | Custo |
|---|---|---|---|---|---|
| Dry-run `--sample 10` | 10 | 9 | 1.039 | 3.915 / 810 | US$ 0,0011 |
| Lote restante (30 dias) | 251 | 240 | 19.846 | 119.148 / 22.918 | US$ 0,0320 |
| **Total** | **261** | 249 | ~20,9 mil | ~123 mil / ~23,7 mil | **≈ US$ 0,033** |

Custo médio ≈ US$ 0,000128 por proposição: **1.000 proposições ≈ US$ 0,13**. Reexecutar sem novidades custa US$ 0 (0 pendentes). Preços usados: os de `.env.example` (conferir na tabela oficial).

Nesse lote de 261: tema Segurança Pública 73, Tributário & Fiscal 62, Meio Ambiente 30, Saúde 23, Administração 22, Tecnologia & IA 16, Trabalhista 13, Agronegócio 10, Educação 6, Energia 6; criticidade ALTO 6, MEDIO 181, BAIXO 74; 249 resumos executivos. Temas críticos: Tributário & Fiscal, Tecnologia & IA, Trabalhista e Energia.

### Qualidade e limites

- **O LLM é conservador:** em 14/12, MEDIO são 409 de 626. Calibrar a criticidade exige decisão do negócio.
- **Limiar 0,30 pouco seletivo:** 249 de 261 foram ao LLM (≈ 95%). Quase não filtra custo, mas o custo total é baixo.
- **Precisão do tema:** fizemos uma revisão preliminar de 25 itens, feita com um LLM como avaliador, sem analista humano. O resultado foi 60% corretos, 20% discutíveis e 20% errados, com os erros concentrados em score ≤ 0,33. O embedding sempre devolve um tema, mesmo quando nenhum serve. Detalhe em [`docs/avaliacao_classificacao.md`](docs/avaliacao_classificacao.md).

## 7. Decisões (ADRs)

| # | Decisão | Motivo |
|---|---|---|
| 001 | Raw antes de transformar: cada página vai para `data/raw/{endpoint}/{tag}_page_{n}.json`; extração, transformação e carga são módulos separados. | Reprocessar sem rechamar a API, auditoria e idempotência (arquivo existente = chamada não repetida). `tag` = `{data}_d{dias}` para que janelas de 7 e 30 dias não colidam. |
| 002 | Upsert (`ON CONFLICT DO UPDATE`) com as colunas presentes no DataFrame. | Rodar 2× não duplica; colunas de IA não são sobrescritas pela recarga. |
| 003 | Híbrido embeddings + LLM: embeddings classificam tema e filtram relevância; o LLM só resume e gradua as relevantes. | Controle de custo (FinOps) com explicabilidade (score de similaridade). |
| 004 | Filtro `siglaTipo=PL,PLP,PEC,MPV` na origem. | Sem o filtro, a 1ª página de 100 itens traz sobretudo PAR/PRL/REQ/RIC (ruído). Medido: 71 proposições relevantes em 7 dias. |
| 005 | pgvector (`vector(1536)`, HNSW cosseno). | Busca semântica no próprio banco; o mesmo schema serve a buscas futuras. |
| 006 | FinOps: `--sample N` imprime tokens e custo e projeta para 1.000 e para o lote antes do lote completo. | Evita surpresa de custo. |
| 007 | CEAP: busca os meses da janela e o anterior. | A CEAP é publicada com defasagem; sem isso a janela vem quase vazia. |
| 008 | Divergência da API: `valorLiquido` vem com sinal invertido. Em ~95% das linhas (954 de 999 no lote de 30 dias) vem `= −(valorDocumento − valorGlosa)`. O sinal é corrigido só nesse padrão exato (`liquido_corrigido=true`) e antes da quarentena (`<= 0`). | A regra literal quarentenaria quase tudo. O que continua `<= 0` vai para `data/quarantine/` com log ([validação](docs/evidencias.md#validação-da-regra-de-valorliquido-14911-despesas-únicas-dados-brutos)). |
| 009 | Divergência: `/votacoes/{id}/votos` rejeita `itens` (HTTP 400) e devolve o deputado em `deputado_`; muitas votações não têm votos nominais (lista vazia ou 404, cacheado). | Observado em chamadas reais; ver notebook. |
| 010 | Votos só de votações do PLEN, com janela própria (`--votos-days`). | Votos nominais são esporádicos: na janela de 30 dias havia 0. |
| 011 | Despesas sem `codDocumento`/`parcela` (ex.: auxílio-moradia) ganham chave estável `sd-<md5>`. | Evita violar a PK e duplicar na recarga. |
| 012 | `pauta_comissao` usa só `descricaoTramitacao` em órgão ≠ MESA/PLEN/CN. | O despacho de MPVs traz "Sobrestar Pauta" (falso positivo). Heurística simples. |
| 013 | Criticidade final = LLM + piso determinístico (urgência/pauta nunca BAIXO; urgência + tema crítico vira ALTO). | O enunciado pede que urgência e pauta influenciem a criticidade de forma garantida, não só pelo prompt. |
| 014 | Votações em janelas de 3 meses: `/votacoes` recusa intervalos maiores (HTTP 400). A extração longa fatia em janelas de até 89 dias e só busca votos e orientações do plenário (`idOrgao=180`). | Permite carregar a legislatura inteira sem estourar a API; comissões quase não têm voto nominal. |
| 015 | Orientação de bancada (`/votacoes/{id}/orientacoes`) em `fact_orientacoes`: tipo `P` (partido) e `B` (bloco, federação, Governo etc.). A fidelidade usa a orientação do partido ou da federação; blocos com rótulo truncado só entram depois de mapeados e validados. | Sem isso, só ~40% dos votos teriam orientação e 7 partidos grandes ficariam sem fidelidade medida. |
| 016 | Status reconsultado a cada execução (`src/refresh.py`, últimos 180 dias, `--status-days`). Se uma proposição ganha urgência ou pauta, o banco marca `sinal_detectado_em`, o piso é reaplicado e o alerta vale por 7 dias. | O regime costuma ser aprovado depois da apresentação (caso real: PLP 299/2026). |
| 017 | CEAP na rotina diária: 513 deputados em exercício, mês atual e 3 anteriores (`--despesas-meses 4`); o arquivo bruto leva a data da execução. | A carga estava parada desde a primeira. Quem deixou o mandato não é reconsultado, e nota removida na fonte não é apagada. |

## 8. Critérios de aceite

| Critério | Situação | Evidência |
|---|---|---|
| Pipeline `--days 7` e `--days 30` sem quebrar; 2 execuções sem duplicar | ✅ no Supabase, com IA; também incremental `--days 2` e no GitHub Actions | [evidências](docs/evidencias.md) |
| Modelagem/DDL executa sem erro | ✅ PostgreSQL 16 local e 17 no Supabase | [`sql/ddl_schema.sql`](sql/ddl_schema.sql) |
| IA alimenta alerta e digest | ✅ alerta real entregue no Telegram e digest enviado por e-mail | [n8n, Telegram e e-mail](docs/evidencias.md#n8n-telegram-e-e-mail) |
| JSON do n8n importa e fluxo testado | ✅ importado, testado e publicado no n8n Cloud; execução automática confirmada em 02/12 | [`workflows/`](workflows/n8n_radar_legislativo.json) |
| README + pitch de 6 slides | ✅ | [pitch em PDF](docs/pitch_bussola_publica.pdf) ([.pptx](docs/pitch_bussola_publica.pptx)) |
| Varredura de segredos | ✅ | [Segurança](#10-segurança) |

Conferência item a item com o enunciado em [`docs/checklist_entrega.md`](docs/checklist_entrega.md).

## 9. Limitações e pendências

### Pendências

Nenhuma pendência de entrega em 14/12/2026. O repositório é público e a senha do usuário de leitura foi entregue ao avaliador por canal privado.

### Limitações conhecidas

- Alerta *at-least-once*: se o banco falhar entre o envio ao Telegram e a gravação de `alertado_em`, o card pode ser reenviado ([detalhe](docs/operacao.md#entrega-do-alerta-at-least-once)).
- Histórico partidário: `dim_deputados` guarda o partido atual (sem SCD2). Os votos guardam o partido no momento do voto.
- CEAP: os estornos vão para quarentena e não entram nos totais da auditoria.
- `pauta_comissao` é heurística sobre a tramitação atual; não consulta a pauta oficial (`/eventos`).
- Autoria: só o primeiro proponente deputado define o partido; autores do Executivo e do Senado ficam sem partido.
- Votos nominais são esporádicos; o ranking combina votos e proposições apresentadas.
- Power BI: atualização manual ([motivo](docs/powerbi.md#atualização-dos-dados)); fidelidade e governismo só valem onde houve orientação.
- Sem manifesto ou hash do Bronze e sem observabilidade além de `pipeline_runs`, logs e o [relatório de execução](docs/relatorio_execucao.md).
- Qualidade da classificação: ver [IA](#qualidade-e-limites).

### Próximos passos

Amostra de 100 proposições rotulada por analista (precisão por tema e calibração de criticidade); corte de baixa confiança na classificação; outbox de alertas e SCD2; relatores, tramitação histórica e Senado.

## 10. Segurança

- `.env` e `data/raw/` são ignorados pelo git; `.env.example` só tem nomes de variáveis; as chaves vivem no `.env` local e em *Secrets* do GitHub.
- O usuário de leitura do banco só tem `SELECT`.
- A API REST do Supabase foi fechada para os papéis públicos em 02/12/2026 ([detalhes](docs/operacao.md#api-rest-do-supabase-fechada-02122026)).
- Varredura de segredos (`bash scripts/scan_secrets.sh`) na árvore de trabalho e em todo o histórico git: sem achados nas execuções de 20/11, 30/11, 08/12 e 14/12/2026.
