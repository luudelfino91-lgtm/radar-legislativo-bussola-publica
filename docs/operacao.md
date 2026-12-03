# Operação: banco, ingestão, n8n e alertas

[← voltar ao README](../README.md)

## Banco (Supabase)

Crie o projeto e copie a connection string (URI) para `DATABASE_URL`. A extensão `vector` é criada pelo DDL. DDL, views e carga de 7 e 30 dias já foram aplicados e verificados no banco do projeto (PostgreSQL 17.11). **Nunca publique a connection string.**

### Acesso somente leitura

| Campo | Valor |
|---|---|
| Host | `aws-0-us-east-1.pooler.supabase.com` |
| Porta | `5432` |
| Banco | `postgres` |
| Usuário | `radar_leitura.njqacqkppllliuqwulgq` |
| SSL | obrigatório |
| Senha | **não está no repositório**; é entregue ao avaliador por canal privado |

O usuário é criado por `scripts/setup_readonly.py` (privilégios em [`sql/readonly_role.sql`](../sql/readonly_role.sql)). Provado: `SELECT` nas tabelas e views funciona; `INSERT`, `DELETE` e `DROP` são negados ([`validacao_acesso_leitura.txt`](prints_evidencias/validacao_acesso_leitura.txt)).

### API REST do Supabase fechada (02/12/2026)

Por padrão o Supabase concede ao papel público `anon` todos os privilégios do schema `public`, e as tabelas não têm RLS: qualquer pessoa com a chave pública poderia ler e alterar os dados pela API REST. O projeto não usa essa API, então os privilégios de `anon` e `authenticated` foram revogados ([`sql/seguranca_revogar_anon.sql`](../sql/seguranca_revogar_anon.sql)), inclusive para tabelas futuras. Conferido depois: zero privilégios restantes, `radar_leitura` continua lendo e sem escrita, e a ingestão (`postgres`) segue normal.

## Ingestão diária (GitHub Actions)

[`ingestao.yml`](../.github/workflows/ingestao.yml) está agendado para as 05h30 (Brasília) e também roda manualmente (*workflow_dispatch*), com os segredos `DATABASE_URL` e `OPENAI_API_KEY` em *Secrets* do GitHub (`scripts/set_github_secrets.py` os cadastra a partir do `.env` local, sem exibir valores). Cada execução grava uma linha em `pipeline_runs` (OK/ERRO).

**O cron do GitHub não garante o horário.** As execuções agendadas de 27 a 29/11 terminaram com sucesso, mas começaram entre cerca de 14h e 15h30 (Brasília). Em 03/12 às 06h09, a execução agendada para 02/12 às 05h30 ainda não havia aparecido: a última ingestão tinha cerca de 27 h e a trava barraria o alerta.

Em 03/12 a base foi atualizada por disparo manual (`--days 3`, cerca de 7 min, 26 itens na IA por US$ 0,003, [execução](https://github.com/luudelfino91-lgtm/radar-legislativo-bussola-publica/actions/runs/47074386135)).

### Disparo pelo n8n (criado em 03/12/2026, ainda não publicado)

[`n8n_disparo_ingestao.json`](../workflows/n8n_disparo_ingestao.json) é um workflow separado do alerta:

- **05h00:** chama o `workflow_dispatch` da ingestão (`--days 3`). O cron do GitHub continua como reserva.
- **05h45:** se nenhuma ingestão terminou com sucesso nos últimos 60 minutos, avisa no Telegram. Falhas do próprio workflow vão para o aviso de erro.

Para ativar:

1. No GitHub, crie um token *fine-grained* restrito a este repositório, com permissão **Actions: Read and write**, e anote a validade.
2. No n8n, crie a credencial *GitHub API* com esse token e selecione-a no nó "Disparar ingestao no GitHub".
3. Preencha o chat ID no nó "Avisar no Telegram" e confira as credenciais de Postgres e Telegram.
4. Em uma importação manual, escolha o aviso de falhas em *Settings → Error Workflow*.
5. Execute o ramo das 05h00 uma vez, confira a execução no GitHub Actions e clique em **Publish**.

**Trava do alerta:** o n8n só dispara se houve ingestão OK nas últimas 24 h (cláusula `EXISTS` na consulta). Eram 12 h, mas os atrasos do cron barravam o alerta.

Verificações reais:

- Local: `python -m src.main --days 2 --despesas-n 0 --votos-days 7` → 30 proposições novas classificadas (US$ 0,0033) e registro `OK` em `pipeline_runs`.
- GitHub Actions (20/11/2026, `workflow_dispatch`, ~1 min 13 s): testes → pipeline `--days 2` → sucesso, com registro `OK` em `pipeline_runs` e 0 proposições sem tema ([execução](https://github.com/luudelfino91-lgtm/radar-legislativo-bussola-publica/actions/runs/44783468170), visível a quem tem acesso ao repositório).

## n8n

O n8n só **consulta e notifica**. A ingestão (`python -m src.main --days 7`) roda fora dele (GitHub Actions, Agendador de Tarefas do Windows ou cron), porque a imagem do n8n não tem Python nem o repositório.

### n8n Cloud (em uso desde 01/12/2026)

1. Importe `workflows/n8n_radar_legislativo.json` (as notas no canvas explicam cada etapa).
2. Crie as credenciais. Na credencial Postgres use SSL *Require* e cole em *CA Certificate* o certificado baixado no painel do Supabase (sem ele a conexão é recusada). No Gmail, use senha de app.
3. Preencha o chat ID nos **três** nós do Telegram e os e-mails.
4. Clique em **Publish**.
5. Desligue qualquer outra instância ativa para não receber em dobro.

O aviso de falhas é um segundo workflow (*Error Trigger* → Telegram), em [`n8n_aviso_de_erro.json`](../workflows/n8n_aviso_de_erro.json). Importe-o, preencha o chat ID, publique e escolha-o no workflow principal em *Settings → Error Workflow*.

O teste gratuito vale 14 dias a partir de 01/12/2026, até 1.000 execuções. Sem plano pago, os alertas param.

### n8n local (alternativa, Docker)

1. `docker compose up -d` e abra http://localhost:5678.
2. *Workflows → Import from File* → `workflows/n8n_radar_legislativo.json`.
3. Crie as credenciais com os nomes esperados: *Supabase Postgres (Radar)*, *Telegram Bot (Radar)* e *SMTP (Radar)*.
4. Troque `COLOQUE_O_CHAT_ID_DO_TELEGRAM` e os e-mails em "Enviar e-mail executivo".
5. Teste com "Execute workflow" em cada fluxo. O fluxo marca `alertado_em` para não repetir alerta.

Agende a ingestão para um pouco antes das 06h00.

## Formato do alerta no Telegram

A seleção do que é alertado não mudou; mudou a forma de entrega.

- **Card individual** (criticidade ALTO ou urgência): foto do autor (`dim_deputados.url_foto`) com nome e partido/UF em texto, resumo, quem é afetado (`impacto_setorial`), motivo do alerta, órgão atual e botões *Inteiro teor* e *Tramitação*. Sem foto, ou se o Telegram recusar a foto, o mesmo card sai só em texto. A legenda de foto aceita 1.024 caracteres, por isso resumo e impacto são cortados em fim de palavra.
- **Resumo por tema** (as demais selecionadas): um bloco recolhível por tema, dividido em partes quando passa do limite do Telegram.
- Sem emojis. O símbolo do partido não é usado: na API, só parte dos partidos tem imagem disponível.
- Tema com similaridade abaixo de 0,35 aparece como *a confirmar* (só no texto; a classificação no banco não muda).
- A consulta leva até 100 itens por execução (antes 20).

O formato foi enviado ao Telegram real em 29/11/2026 com uma amostra (um card com foto e um resumo com 4 itens), e o Telegram aceitou as duas mensagens. O caminho de reserva sem foto só foi testado contra um Telegram falso. Para ativar em outro n8n, siga os passos acima e desative o workflow antigo.

## Entrega do alerta (*at-least-once*)

O n8n envia ao Telegram e só depois grava `alertado_em`. Se o banco falhar entre os dois passos, o card pode ser reenviado (duplicidade possível, perda não). Não há outbox: decisão consciente para a Fase 1.
