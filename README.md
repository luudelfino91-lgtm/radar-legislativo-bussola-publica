# Radar Legislativo · Bússola Pública (Fase 1 · T01)

Pipeline de dados abertos da Câmara dos Deputados → PostgreSQL (estrela + pgvector) → IA (tema, resumo, criticidade) → alertas e digest via n8n.

**SQUAD 22001** · Filomena Bendje e Lucas Eduardo Prado Delfino · Pós Tech em Engenharia de Dados & IA · Xperiun · Prof. Iago Braz · Projeto Integrador da Fase 1.

**Painel publicado:** [Radar Legislativo no Power BI](https://app.powerbi.com/view?r=eyJrIjoiYmZlMzdkODQtYTBhMC00OTc5LThmYTktYjFhZDlhYzk2OWUxIiwidCI6Ijc4NzA1NDBkLTMzZTEtNDlhZC04OTFjLTY1ZjY5YzA4ZjNjYiJ9) (8 páginas, leitura pública).

> **Status honesto (01/12/2026).** Tudo que está marcado ✅ foi **executado de verdade**: API da Câmara, Supabase, OpenAI, n8n (Docker e, desde 01/12, n8n Cloud), Telegram, SMTP e GitHub Actions. O que ainda **não** foi feito está em [Limitações e pendências](#10-limitações-conhecidas-e-próximos-passos). Nenhum número deste documento foi inventado; o resumo de checagem contra o enunciado está em [`docs/checklist_entrega.md`](docs/checklist_entrega.md) e o plano de fechamento em [`docs/plano_fechamento.md`](docs/plano_fechamento.md).

## 1. Problema e visão executiva
A Bússola Pública vende por R$ 15 mil/mês um relatório semanal produzido à mão por 2 analistas lendo o site da Câmara. Dores: planilhas dispersas, perda de histórico, classificação temática inconsistente, alertas manuais, zero métricas.
**Solução:** coleta automática e idempotente, histórico em banco, classificação por IA que **dispara alerta** (Telegram, 06h00) e **alimenta o digest** executivo (sexta 17h00).

## 2. Arquitetura
![arquitetura](docs/architecture_diagram.png)

```mermaid
flowchart LR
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
```

Estrutura do repositório: `src/` (config, extract, transform, load, ai_enrichment, main) · `sql/` (DDL e views) · `workflows/` (n8n) · `notebooks/` · `tests/` · `scripts/` (utilitários) · `docs/`.

## 3. Modelagem relacional (estrela)
```mermaid
erDiagram
  dim_partidos ||--o{ dim_deputados : "id_partido"
  dim_deputados ||--o{ fact_proposicoes : "id_deputado_autor"
  dim_temas_oficiais ||--o{ fact_proposicoes : "id_tema"
  fact_votacoes ||--o{ fact_votos_nominais : "id_votacao"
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
  fact_votos_nominais { text id_votacao PK_FK
    int id_deputado PK_FK
    text tipo_voto
    text sigla_partido }
  fact_despesas { int id_deputado PK_FK
    text cod_documento PK
    int parcela PK
    text num_ressarcimento PK
    numeric valor_liquido
    text cnpj_cpf_fornecedor }
```
DDL completo em [`sql/ddl_schema.sql`](sql/ddl_schema.sql) (PKs, FKs, CHECKs, índices incl. HNSW em `embedding`); views em [`sql/analytical_views.sql`](sql/analytical_views.sql): `vw_radar_executivo`, `vw_ranking_partidos_votacoes`, `vw_auditoria_ceap_deputados`.

## 4. ADRs (decisões e divergências da API)
| # | Decisão | Motivo |
|---|---|---|
| 001 | **Raw antes de transformar**: cada página vai para `data/raw/{endpoint}/{tag}_page_{n}.json` e extração/transformação/carga são módulos separados. | Reprocessar sem rechamar a API, auditoria e idempotência (arquivo existente = chamada não repetida). `tag` = `{data}_d{dias}` para que janelas de 7 e 30 dias não colidam (ajuste ao padrão `{data}_page_{n}`). |
| 002 | **Upsert** (`ON CONFLICT DO UPDATE`) com colunas presentes no DataFrame. | Rodar 2× não duplica; colunas de IA não são sobrescritas pela recarga. |
| 003 | **Híbrido embeddings + LLM.** Embeddings (barato) classificam tema e filtram relevância; LLM só resume/gradua criticidade das relevantes. | Controle de custo (FinOps) com explicabilidade (score de similaridade). |
| 004 | **Filtro `siglaTipo=PL,PLP,PEC,MPV`** na origem. | Sem o filtro, a 1ª página de 100 itens traz sobretudo PAR/PRL/REQ/RIC (ruído). Medido: 71 proposições relevantes em 7 dias. |
| 005 | **pgvector** (vector(1536), HNSW cosseno). | Similaridade/busca semântica no próprio banco; mesmo schema serve a buscas futuras. |
| 006 | **FinOps**: `--sample N` imprime tokens/custo e projeta para 1.000 e para o lote antes do lote completo. | Evita surpresa de custo. |
| 007 | **CEAP**: busca meses `ano/mes` da janela **e o mês anterior**. | CEAP é publicada com defasagem; sem isso a janela vem quase vazia. |
| 008 | **Divergência da API – `valorLiquido` com sinal invertido**: em ~95% das linhas (954 de 999 no lote de 30 dias) vem `= −(valorDocumento − valorGlosa)`. Corrigimos o sinal nesse padrão exato (`liquido_corrigido=true`) **antes** da regra de quarentena (`<= 0`). | Aplicar a regra literal quarentenaria 100% dos dados. Os que continuam `<= 0` (2 no lote de 30 dias) vão para `data/quarantine/` com log. |
| 009 | **Divergência – `/votacoes/{id}/votos` rejeita `itens`** (HTTP 400) e devolve o deputado em **`deputado_`** (com underscore); muitas votações não têm votos nominais (lista vazia/404, cacheado). | Observado em chamadas reais; ver notebook. |
| 010 | Votos só para votações do **PLEN**; janela própria (`--votos-days`). | Votos nominais são esporádicos; na janela de 30 dias havia **0** votos nominais, por isso a carga de evidência usou 80 dias. |
| 011 | `despesas` sem `codDocumento`/`parcela` (ex.: auxílio-moradia) ganham chave estável `sd-<md5>`. | Evita violar a PK e duplicar na recarga. |
| 012 | `pauta_comissao` usa só `descricaoTramitacao` em órgão ≠ MESA/PLEN/CN. | O despacho de MPVs traz "Sobrestar Pauta" (falso positivo). Heurística simples; ver limitações. |
| 014 | **Votações em janelas de 3 meses**: `/votacoes` recusa intervalos maiores que 3 meses (HTTP 400). A extração longa (`--votos-days`) fatia em janelas de até 89 dias e só busca votos/orientações do plenário (`idOrgao=180`). | Permite carregar a legislatura inteira sem estourar a API; comissões quase não têm voto nominal. |
| 015 | **Orientação de bancada** (`/votacoes/{id}/orientacoes`) entra em `fact_orientacoes`: tipo `P` (partido) e `B` (bloco/federação/Governo/Maioria/Oposição/Minoria). Fidelidade ao partido usa a orientação do partido ou da **federação**; blocos com rótulo truncado só entram depois de mapeados e validados. | Sem isso, só ~40% dos votos teriam orientação; 7 partidos grandes ficariam sem fidelidade medida. |
| 013 | Criticidade final = LLM + **piso determinístico**: urgência/pauta nunca ficam BAIXO; urgência + tema crítico ⇒ ALTO. Temas críticos: Tributário & Fiscal, Tecnologia & IA, Trabalhista, Energia. | O enunciado pede que urgência e pauta influenciem a criticidade de forma garantida, não só pelo prompt. |

| 016 | **Status reconsultado a cada execução** (`src/refresh.py`, proposições dos últimos 180 dias, `--status-days`). Se uma já gravada ganha urgência ou pauta, o gatilho do banco marca `sinal_detectado_em`, o piso de criticidade é reaplicado e o alerta vale por 7 dias a partir daí. | O regime costuma ser aprovado depois da apresentação (caso real: PLP 299/2026). Exige reimportar o workflow do n8n. |
| 017 | **CEAP na rotina diária**: 513 deputados em exercício, mês atual e 3 anteriores (`--despesas-meses 4`); o nome do arquivo bruto inclui a data da execução. | A carga estava parada desde a primeira e a publicação atrasa mais de um mês. Quem já deixou o mandato não é reconsultado, e nota removida na fonte não é apagada. |

## 5. Prompts da IA (`src/ai_enrichment.py`)
Modelo de chat: `gpt-4o-mini`, `temperature=0.1`, **saída JSON estruturada** (`json_schema` estrito) e validação local com `jsonschema` (retry até 2×; se falhar, a proposição fica pendente para a próxima execução).

**System:** analista sênior de inteligência legislativa; responder só JSON com `resumo_executivo` (até 3 linhas, sem juridiquês, foco em impacto de negócio), `impacto_setorial`, `nivel_criticidade ∈ {ALTO, MEDIO, BAIXO}`; critérios de criticidade (ALTO = muda custos/tributos/obrigações de forma ampla e/ou tramitação acelerada; MEDIO = nicho/fase inicial; BAIXO = simbólico); considerar urgência e pauta; não inventar fatos.

**User (template):** `Proposição: {sigla número/ano}` · `Ementa` · `Palavras-chave` · `Tema (similaridade) e score` · `Regime` · `Em regime de urgência: sim/não` · `Em pauta de comissão: sim/não` · `Órgão/situação atual`. Texto integral dos prompts: constantes `SYSTEM_PROMPT` e `USER_TEMPLATE`.

Caminho A: `text-embedding-3-small` das ementas; cosseno contra os 10 temas (vetor do tema = nome + descrição, pré-calculado em `dim_temas_oficiais`). Relevante = `score ≥ RELEVANCE_THRESHOLD` (padrão 0,30, **a calibrar**) ou urgência ou pauta.

## 6. FinOps de IA — relatório de custo (medido)
Dry-run real com `--sample 10`, depois lote dos 251 restantes; tokens vêm do `usage` da API.

| Etapa | Itens | Chamadas LLM | Tokens embeddings | Tokens chat in/out | Custo |
|---|---|---|---|---|---|
| Dry-run `--sample 10` | 10 | 9 | 1.039 | 3.915 / 810 | US$ 0,0011 |
| Lote restante (30 dias) | 251 | 240 | 19.846 | 119.148 / 22.918 | US$ 0,0320 |
| **Total** | **261** | 249 | ~20,9 mil | ~123 mil / ~23,7 mil | **≈ US$ 0,033** |

Projeção (custo médio ≈ US$ 0,000128 por proposição): **1.000 proposições ≈ US$ 0,13**. Reexecutar sem novidades custa US$ 0 (0 pendentes). Preços usados: os de `.env.example` (conferir na tabela oficial).

Resultado nos 261 itens: tema (Segurança Pública 73, Tributário & Fiscal 62, Meio Ambiente 30, Saúde 23, Administração 22, Tecnologia & IA 16, Trabalhista 13, Agronegócio 10, Educação 6, Energia 6); criticidade ALTO 6, MEDIO 181, BAIXO 74; 249 resumos executivos.
**Observações:** com `RELEVANCE_THRESHOLD=0,30`, 249 de 261 foram ao LLM (limiar pouco seletivo, mas barato); o LLM tende a MEDIO (181 de 261), então a criticidade ainda precisa de calibração com os analistas.

## 7. Guia de execução
```bash
python -m venv .venv && .venv\Scripts\activate        # Windows (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
cp .env.example .env                                   # preencha DATABASE_URL e OPENAI_API_KEY (nunca commite)
pytest -q                                              # 23 testes, sem rede
python -m src.main --days 7 --no-ai                    # 1) janela de 7 dias, sem IA
python -m src.main --days 7 --sample 10                # 2) dry-run de IA: tokens, custo, projeção
python -m src.main --days 30                           # 3) produção (30 dias) com IA
```
Sem Supabase para testar localmente: `python scripts/local_pg.py` sobe PostgreSQL 16 + pgvector (pacote `pgserver`) e imprime a `DATABASE_URL`.
Flags úteis: `--despesas-n 513` (CEAP de todos os deputados), `--votos-days 80`, `--estimate-only` (custo offline).

**Supabase:** crie o projeto, copie a connection string (URI) para `DATABASE_URL`. A extensão `vector` é criada pelo DDL. **Acesso de leitura ao banco:** host `aws-0-us-east-1.pooler.supabase.com`, porta `5432`, banco `postgres`, usuário `radar_leitura.njqacqkppllliuqwulgq`, SSL obrigatório; a senha é enviada ao avaliador por canal privado (ver 8.3). DDL, views e carga de 7/30 dias **já aplicados e verificados** nesse banco (PostgreSQL 17.11) — nunca publique a connection string.

**n8n Cloud (em uso desde 01/12/2026):** importe `workflows/n8n_radar_legislativo.json` (as notas no canvas explicam cada etapa), crie as credenciais, preencha o chat ID e os e-mails e clique em **Publish**. Na credencial Postgres use SSL *Require* e cole em *CA Certificate* o certificado baixado no painel do Supabase (sem ele a conexão é recusada); no Gmail, use senha de app. O aviso de falhas é um segundo workflow (*Error Trigger* → Telegram), escolhido em *Settings → Error Workflow*; ele foi criado direto no n8n Cloud e não está neste repositório. Desligue qualquer outra instância ativa para não receber em dobro.

**n8n local (alternativa, Docker):** `docker compose up -d` e abra http://localhost:5678. Workflows → Import from File → `workflows/n8n_radar_legislativo.json`. Crie as credenciais (nomes esperados): *Supabase Postgres (Radar)*, *Telegram Bot (Radar)*, *SMTP (Radar)*; troque `COLOQUE_O_CHAT_ID_DO_TELEGRAM` e os e-mails em "Enviar e-mail executivo". O n8n só **consulta e notifica**; a **ingestão diária** (`python -m src.main --days 7`) roda fora dele (Agendador de Tarefas do Windows, cron ou GitHub Actions) um pouco antes das 06h00, porque a imagem do n8n não tem Python nem o repositório. Teste: "Execute workflow" em cada fluxo; o fluxo marca `alertado_em` para não repetir alerta.

## 8. Evidências reais (executadas aqui)
Ambiente: Python 3.12, API real da Câmara em 2026-11-15. Executado primeiro em PostgreSQL 16.2 + pgvector local (`scripts/local_pg.py`) e **repetido no Supabase (PostgreSQL 17.11)** com contagens idênticas (7d ×2 e 30d+votos 80d ×2, sem duplicar). Fonte bruta: [`docs/prints_evidencias/evidencias_execucao.txt`](docs/prints_evidencias/evidencias_execucao.txt).

| Tabela | Linhas (`--days 30 --votos-days 80`) | Janela de 7 dias |
|---|---|---|
| dim_partidos | 21 | 21 |
| dim_deputados | 522 (513 + suplentes vistos em votos) | idem |
| fact_proposicoes | **291** (261 em 15/11 + 30 da ingestão incremental de 20/11) | 71 |
| fact_votacoes | 1.595 | idem (janela de votos 80d) |
| fact_votos_nominais | 2.545 | idem |
| fact_despesas | 997 com 40 deputados; **14.819 com os 513 deputados** (`--despesas-n 513`, 90 em quarentena de 14.911). Em 30/11, com a CEAP na rotina diária (ADR-017): **33.787**, de ago a nov | 472 |
| dim_temas_oficiais | 10 (com vetor) | 10 |

- ✅ **Idempotência:** 3 execuções seguidas (30d, 30d, 7d) deixaram as contagens idênticas.
- ✅ **Quarentena:** 2 despesas `<= 0` (lote de 30 dias) em `data/quarantine/`; 954 de 999 tiveram o sinal corrigido (ADR-008).
- ✅ **Views** consultam sem erro. Amostra real — proposições por partido autor: PT 60, PL 51, PDT 19. Auditoria CEAP (top gasto no período, 40 deputados): Ana Pimentel (PT) R$ 93.057,04, 82 documentos.
- ✅ Exemplo real de sinal de urgência: MPV 1400/2026 ("Auxílio Gás do Povo"), regime *Urgência (Art. 62, CF)*, `em_urgencia = true`.
- ✅ **Testes:** `pytest` → 30 passed (paginação, idempotência do cache, dedup, quarentena, correção de sinal, upsert idempotente, parsing/validação do JSON da IA, retry, piso de criticidade, custo).
- ✅ **Plumbing da IA e do n8n com cliente SIMULADO** (`scripts/demo_mock_ai.py`, banco `radar_mock` separado): o `UPDATE` de enriquecimento, as 5 consultas SQL do n8n e o JS dos nós *Code* rodaram com sucesso; amostras em `docs/prints_evidencias/SIMULADO_*`. **Esses temas/criticidades/resumos são fictícios (mock determinístico) e não representam o modelo real.**

### 8.0 Prints da execução real
| Banco (consultas reais no Supabase) | Execução automática no n8n Cloud (02/12, 06h20) | Alerta no Telegram (ver 8.6) |
|---|---|---|
| ![banco](docs/prints_evidencias/banco_supabase.png) | ![n8n](docs/prints_evidencias/n8n_cloud_execucao_ok.jpg) | ![telegram](docs/prints_evidencias/card_telegram_novo_formato.jpg) |

O print do banco é a saída de consultas SQL reais renderizada em imagem (`scripts/render_banco_print.py`); o do n8n é a execução **automática** de 02/12/2026 às 06h20 no n8n Cloud (horário trocado só para o teste; o gatilho voltou para 06h00): consulta (6 itens) → resumo → Telegram → marcar alertado, e o banco confirma as 6 proposições com `alertado_em`. A execução das 06h00 do mesmo dia, que aparece na lista, falhou com `ECONNRESET` ao chamar o Telegram: nada se perdeu (as proposições ficaram sem marca), o aviso de falhas disparou sozinho e o retry de 3 tentativas foi ligado em seguida. O print anterior, da instância local, continua em `docs/prints_evidencias/n8n_execucao_ok.jpg`. O print do Telegram é do formato atual (envio de teste de 29/11, que não marca o banco).

### 8.0.1 Modelo do Power BI (carregado do Supabase)
Projeto em `powerbi/` (formato PBIP, arquivos de texto): 24 tabelas (incluindo as auxiliares do layout e as de medidas), 11 relacionamentos e 99 medidas, em estrela, sem a coluna `embedding` (o print abaixo é de uma versão anterior do modelo). Conexão pelo usuário somente leitura; nenhuma credencial é gravada nos arquivos. ![modelo](docs/prints_evidencias/powerbi_modelo.jpg)

### 8.0.2 Painel do Power BI (8 páginas, identidade Lucas Delfino)
**Link público:** [abrir o painel no Power BI](https://app.powerbi.com/view?r=eyJrIjoiYmZlMzdkODQtYTBhMC00OTc5LThmYTktYjFhZDlhYzk2OWUxIiwidCI6Ijc4NzA1NDBkLTMzZTEtNDlhZC04OTFjLTY1ZjY5YzA4ZjNjYiJ9).

Relatório PBIR gerado por `scripts/build_pbip_report.py` (tema `LucasDelfino.json`, páginas 1280×720 com ajuste à tela; fonte Poppins, que precisa estar instalada no computador que abre o relatório). **Gráficos são visuais nativos** (dica ao passar o mouse e clique para filtrar). Cartões, tabelas e textos são **HTML desenhado por medidas DAX** (`scripts/build_pbip_html.py`): cada medida devolve uma imagem SVG calculada na hora a partir do modelo, sem visual de terceiros; as tabelas mostram um número fixo de linhas. Ordem para regenerar, com o Desktop fechado: `build_pbip_extras.py`, `build_pbip_painel.py`, `build_pbip_html.py`, `build_pbip_report.py`.

**Como o painel se atualiza:** a ingestão grava no Supabase; o Power BI importa os dados, então é preciso atualizar (botão Refresh no Desktop e republicar, ou atualização agendada no Power BI Service). **Limitação conhecida:** testei a atualização agendada no Service em 02/12/2026 e ela não é possível sem gateway: ao salvar a credencial, o Service recusa o certificado SSL do Supabase ("The remote certificate is invalid according to the validation procedure"), porque o certificado é de uma autoridade própria do Supabase e a janela de credenciais do Service não tem a opção de conexão criptografada. Por isso a atualização do painel é **manual** (Refresh no Desktop e republicar, uma vez por semana). Evoluções possíveis: gateway com o certificado do Supabase instalado (exige máquina ligada) ou publicar os dados numa fonte que o Service leia sem gateway. Verificado em 30/11: após a carga da tarde, um Refresh levou o Radar de 385 para 395 proposições, com todos os painéis recalculados. O link público pode demorar cerca de 1 hora para refletir uma atualização.

| Página | O que mostra |
|---|---|
| Radar | indicadores, proposições por tema (ALTO em vermelho), 5 críticas mais recentes e distribuição de criticidade |
| Evolução | colunas por semana (4 maiores temas + Outros, semanas parciais marcadas) e total por tema com ALTO e urgência |
| Partidos | proposições e votos nominais dos 8 partidos que mais propõem, e deputados mais ativos |
| CEAP | gasto por tipo, maiores gastos por deputado, concentração em fornecedor e sinal de atenção |
| Ficha | foto, autoria, votos, fidelidade, alinhamento ao Governo, perfil temático, cota e proposições recentes |
| Comparar | dois partidos lado a lado (12 indicadores) e o perfil temático de cada um |
| Mapa | PCA dos votos Sim/Não por partido (uma cor por partido, sem relação com as cores oficiais; indicadores na dica), ampliação do centro e coesão (índice de Rice) |
| Sobre | fontes, métodos e o que o painel não diz |

Dados da legislatura (30/11/2026): 8.597 votações, 460.821 votos nominais e 12.050 orientações (`fact_orientacoes`). **Limite da fidelidade:** as orientações de blocos chegam com rótulo truncado (ex.: `Bl UniPpPsd...`); decodifico os partidos visíveis no rótulo e, no `Bl UniPpPsd...`, completo os escondidos com a composição publicada pela API (`/blocos/589/partidos`, consulta em 30/11); descarto rótulos ambíguos. Não há orientação no 1º semestre de 2025: os blocos vêm em branco na fonte ou com PT e PL no mesmo rótulo. Cobertura de votos Sim/Não com orientação: PSOL 86%, PT 79%, PL 67%, PP 65%, UNIÃO 64%, PSD 60%, MDB 59%, REPUBLICANOS 57%, PSB 33%, PDT 14%. Fidelidade e governismo só valem onde houve orientação. O mapa mede semelhança de voto, não ideologia. O painel é só para desktop (sem versão para celular, por decisão do responsável). Os filtros ficam numa barra abaixo do cabeçalho: seleção múltipla com "Selecionar tudo", busca por nome, só semanas com proposições e, na Ficha, escolha obrigatória de um parlamentar. A fonte é Poppins, que precisa estar instalada no computador que abre o relatório. Prints reais das 8 páginas (30/11/2026): ![Radar](docs/prints_evidencias/powerbi_1_radar.jpg) ![Evolução](docs/prints_evidencias/powerbi_2_evolucao.jpg) ![Partidos](docs/prints_evidencias/powerbi_3_partidos.jpg) ![CEAP](docs/prints_evidencias/powerbi_4_ceap.jpg) ![Ficha](docs/prints_evidencias/powerbi_5_ficha.jpg) ![Comparar](docs/prints_evidencias/powerbi_6_comparar.jpg) ![Mapa](docs/prints_evidencias/powerbi_7_mapa.jpg) ![Sobre](docs/prints_evidencias/powerbi_8_sobre.jpg). O modelo usa `vw_votos_partido` (35 mil linhas) em vez dos 455 mil votos brutos, porque o refresh completo caía na carga da tabela grande; o detalhe por deputado continua no banco. O mapa é por partido (centro dos votos de cada bancada), com uma ampliação do trecho central, onde as bancadas votam de forma muito parecida. O Comparar abre com PT e PL. **Sinal de atenção da CEAP** (view): gasto acima de 2x a média, ou mais de 70% com um só fornecedor e gasto de ao menos R$ 10 mil (50 de 513 deputados em 30/11, depois que a carga da tarde incluiu agosto).

### 8.1 Janela de cada entidade
| Entidade | Janela |
|---|---|
| Proposições (PL/PLP/PEC/MPV) | 30 dias (e 7 dias na validação) |
| Votações e votos nominais | legislatura inteira em janelas de 89 dias (`--votos-days 1400`); antes 80 dias |
| Despesas CEAP | rotina diária: mês atual e 3 anteriores (publicação com defasagem), 513 deputados em exercício; ago a nov/2026 em 30/11 |

### 8.2 Validação da regra de `valorLiquido` (dados brutos reais, 14.911 despesas únicas)
Detalhe e amostras em [`docs/prints_evidencias/validacao_despesas.txt`](docs/prints_evidencias/validacao_despesas.txt) (`scripts/validate_despesas.py`).

| Padrão no Bronze | Linhas | Tratamento |
|---|---|---|
| `valorLiquido = −(valorDocumento − valorGlosa)` (sinal invertido pela API) | 14.137 (94,8%) | sinal corrigido (`liquido_corrigido=true`), **sem `abs()`**: a fórmula é exata |
| `valorLiquido = valorDocumento − valorGlosa` (já positivo) | 684 | mantido |
| `valorDocumento < 0` (estornos, ex.: passagem aérea devolvida) | 83 | **quarentena**, preservados em `data/quarantine/` (não são descartados em silêncio) |
| Fora da fórmula (glosa total, `valorLiquido = 0`; 1 caso −96.377,54 sobre doc de 99.000) | 7 | **quarentena** |

Os 90 registros em quarentena = 83 estornos + 7 fora da fórmula. A fato só recebe `valor_liquido > 0` (CHECK no banco).

### 8.3 Acesso de leitura ao banco
Usuário somente leitura `radar_leitura.<ref-do-projeto>` no Supabase (`scripts/setup_readonly.py`; privilégios em [`sql/readonly_role.sql`](sql/readonly_role.sql)). Provado: `SELECT` nas tabelas e views funciona; `INSERT`, `DELETE` e `DROP` são negados ([`validacao_acesso_leitura.txt`](docs/prints_evidencias/validacao_acesso_leitura.txt)). A **senha não está no repositório**: é entregue ao avaliador por canal privado (host: pooler do projeto, porta 5432, banco `postgres`, SSL).

**API REST do Supabase fechada (02/12/2026):** por padrão o Supabase concede ao papel público `anon` todos os privilégios do schema `public`, e as tabelas não têm RLS; qualquer pessoa com a chave pública poderia ler e alterar os dados pela API REST. O projeto não usa essa API, então os privilégios de `anon` e `authenticated` foram revogados ([`sql/seguranca_revogar_anon.sql`](sql/seguranca_revogar_anon.sql)), inclusive para tabelas futuras. Conferido depois: zero privilégios restantes, `radar_leitura` continua lendo e sem escrita, e a ingestão (`postgres`) segue normal.

### 8.4 Indicadores do desafio (consultas reais no Supabase)
Views `vw_volume_semanal_tema` (proposições por tema por semana), `vw_ranking_partidos_votacoes` (em 01/12/2026, partido que mais propôs: PT 89 proposições, PL 75) e `vw_deputados_atividade` (deputado mais ativo: Rubens Pereira Júnior, PT, 40 proposições de autoria e 1.019 votos nominais).

### 8.5 Ingestão diária e trava do alerta
`.github/workflows/ingestao.yml` está agendado para as 05h30 (Brasília) e também roda manualmente (*workflow_dispatch*), com os segredos `DATABASE_URL` e `OPENAI_API_KEY` em *Secrets* do GitHub (`scripts/set_github_secrets.py` os cadastra a partir do `.env` local, sem exibir valores). Cada execução grava uma linha em `pipeline_runs` (OK/ERRO). O alerta do n8n às 06h00 **só dispara se houve ingestão OK nas últimas 24 h** (cláusula `EXISTS` na consulta; eram 12 h, mas o cron do GitHub tem atrasado várias horas e o alerta ficava barrado), evitando alertar sobre dados desatualizados. Execução real verificada: `python -m src.main --days 2 --despesas-n 0 --votos-days 7` → 30 proposições novas classificadas (US$ 0,0033) e registro `OK` em `pipeline_runs`. **Execução real no GitHub Actions verificada** (20/11/2026, `workflow_dispatch`, ~1 min 13 s): testes → pipeline `--days 2` → sucesso, com registro `OK` em `pipeline_runs` no Supabase e 0 proposições sem tema ([execução](https://github.com/luudelfino91-lgtm/radar-legislativo-bussola-publica/actions/runs/44783468170), visível a quem tem acesso ao repositório). Execuções agendadas de 27 a 29/11 terminaram com sucesso, mas começaram entre cerca de 14h e 15h30 (Brasília): o cron do GitHub não garante o horário. Por isso o alerta das 06h usa os dados da ingestão da tarde anterior.

### 8.6 Formato do alerta no Telegram
A seleção do que é alertado não mudou; mudou a forma de entrega:

- **Card individual** (criticidade ALTO ou urgência): foto do autor (`dim_deputados.url_foto`) com nome e partido/UF em texto, resumo, quem é afetado (`impacto_setorial`), motivo do alerta, órgão atual e botões *Inteiro teor* e *Tramitação*. Sem foto, ou se o Telegram recusar a foto, o mesmo card sai só em texto. A legenda de foto aceita 1.024 caracteres, por isso resumo e impacto são cortados em fim de palavra.
- **Resumo por tema** (as demais selecionadas): um bloco recolhível por tema, dividido em partes quando passa do limite do Telegram.
- Sem emojis. O símbolo do partido não é usado: na API, só parte dos partidos tem imagem disponível.
- Tema com similaridade abaixo de 0,35 aparece como *a confirmar* (só no texto; a classificação no banco não muda).
- A consulta leva até 100 itens por execução (antes 20).

O print do n8n e o exemplo de card citado na seção 9 são do **formato anterior**. O novo formato foi enviado ao Telegram real em 29/11/2026 com uma amostra (um card com foto e um resumo com 4 itens), e o Telegram aceitou as duas mensagens. O caminho de reserva sem foto só foi testado contra um Telegram falso. Para ativar em outro n8n: reimporte `workflows/n8n_radar_legislativo.json`, selecione as credenciais, preencha o chat ID nos **três** nós do Telegram e publique (desative o workflow antigo para não duplicar).

## 9. Critérios de aceite — situação
| Critério | Situação |
|---|---|
| Pipeline `--days 7` e `--days 30` sem quebrar; 2 execuções sem duplicar | ✅ no Supabase (com IA); também incremental `--days 2` e no GitHub Actions |
| Modelagem/DDL executa sem erro | ✅ em PostgreSQL 16 + pgvector (local) e Supabase (PostgreSQL 17) |
| IA alimenta alerta e digest | ✅ IA real no Supabase; consultas do alerta/digest rodam sobre os dados classificados (cards e digest reais gerados localmente); alerta real entregue no Telegram e digest enviado por e-mail pelo n8n |
| JSON do n8n importa e fluxo testado | ✅ **importação real verificada** (n8n em Docker: `n8n import:workflow` → "Successfully imported 1 workflow"); estrutura, SQL e JS validados (`scripts/validate_n8n.py`). ✅ **alerta testado de ponta a ponta no n8n**: Postgres → Montar card → Telegram; card real entregue (`docs/prints_evidencias/card_telegram_n8n_real.jpg`, PL 5855/2026, ALTO, Tributário & Fiscal). ✅ **digest por e-mail testado** (20/11/2026, n8n local, SMTP aceitou a mensagem: `accepted` com o destinatário e `rejected` vazio; assunto "Radar Legislativo — semana com 37 proposições"). ✅ **workflow publicado no n8n Cloud** (01/12/2026; gatilhos 06h00 diário e sexta 17h00), com testes manuais: digest aceito pelo SMTP (assunto "semana com 76 proposições") e alerta diário no Telegram (24 proposições marcadas como alertadas). Aviso de falhas publicado: disparou sozinho em 02/12 às 06h00, quando o envio ao Telegram falhou por rede (retry de 3 tentativas ligado depois); execução automática com sucesso às 06h20 (6 proposições alertadas e marcadas). A instância local foi desligada. ⚠️ PENDENTE: o teste gratuito do n8n Cloud vence por volta de 15/12 |
| README + pitch de 6 slides | ✅ (`docs/pitch_bussola_publica.pptx`) |
| Varredura de segredos | ✅ ver seção 11 |

## 10. Limitações conhecidas e próximos passos
**Critérios de aceite do desafio:** ver [`docs/checklist_entrega.md`](docs/checklist_entrega.md). **O que ainda falta:** convite ao avaliador (o repositório é privado, com acesso por convite), entrega da senha do usuário de leitura ao avaliador (canal privado) e plano para depois do teste gratuito (14 dias a partir de 01/12/2026, até 1.000 execuções; sem plano pago os alertas param). O painel do Power BI já está publicado na web (link em 8.0.2).

**Qualidade da IA (decisões e limites)**
- **Critérios de criticidade:** o prompt define ALTO = muda custos/tributos/obrigações de forma ampla e/ou tramitação acelerada; MEDIO = nicho ou fase inicial; BAIXO = simbólico. Regra determinística por cima: urgência/pauta nunca ficam em BAIXO; urgência + tema crítico ⇒ ALTO. Resultado em 01/12/2026: ALTO 6 · MEDIO 272 · BAIXO 123 em 401; o LLM é conservador. **Calibrar exige decisão do negócio.**
- **Limiar de relevância 0,30:** primeira versão permissiva; 249 de 261 propostas foram ao LLM (≈ 95%). Não filtra custo de forma relevante, mas o custo total é baixo (US$ 0,13 por 1.000).
- **Precisão do tema:** revisão preliminar de 25 itens feita por IA (não por analista): 60% corretos, 20% discutíveis, 20% errados; erros concentrados em score ≤ 0,33. O embedding sempre devolve um tema, mesmo quando nenhum serve. Sugestão a validar: corte de baixa confiança. Detalhe em [`docs/avaliacao_classificacao.md`](docs/avaliacao_classificacao.md).

**Operação**
- **Semântica de entrega do alerta (at-least-once):** o n8n envia ao Telegram e só depois grava `alertado_em`. Se o banco falhar entre os dois passos, o card pode ser reenviado (duplicidade possível, perda não). Não há outbox: decisão consciente para a Fase 1. A consulta também tem trava: só alerta se houve ingestão OK nas últimas 24 h.
- **Histórico partidário:** `dim_deputados` guarda o partido atual (sem SCD2); trocas de partido não são versionadas. Os votos guardam o partido no momento do voto (`sigla_partido`).
- **Janelas diferentes por entidade** (proposições 30 d, votos 80 d, CEAP por meses): documentadas na seção 8.1.
- **CEAP:** a regra de quarentena (`valorLiquido <= 0`) manda para `data/quarantine/` os estornos reais; eles não entram nos totais da auditoria.
- `pauta_comissao` é heurística sobre a tramitação atual; não consulta a pauta oficial (`/eventos`).
- Autoria: só o primeiro proponente deputado define o partido; autores do Executivo/Senado ficam sem partido.
- Votos nominais são esporádicos; o ranking combina votos e proposições apresentadas.
- Sem manifesto/hash do Bronze e sem observabilidade além de `pipeline_runs`, logs e o [relatório de execução](docs/relatorio_execucao.md).

**Próximos passos:** amostra de 100 proposições rotulada por analista (precisão por tema e calibração de criticidade); corte de baixa confiança na classificação; plano permanente para o n8n; outbox de alertas e SCD2 como evolução; relatores, tramitação histórica e Senado.

## 11. Segurança
`.env` e `data/raw/` são ignorados pelo git; `.env.example` só tem nomes de variáveis; as chaves vivem no `.env` local e em *Secrets* do GitHub. Usuário de leitura do banco com privilégio só de `SELECT`. **Varredura de segredos** (`bash scripts/scan_secrets.sh`) na árvore de trabalho e em todo o histórico git: nenhum achado na última execução (20/11/2026).
