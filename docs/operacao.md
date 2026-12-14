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

O usuário é criado por `scripts/setup_readonly.py` (privilégios em [`sql/readonly_role.sql`](../sql/readonly_role.sql)). Testamos o acesso: `SELECT` nas tabelas e views funciona; `INSERT`, `DELETE` e `DROP` são negados ([`validacao_acesso_leitura.txt`](prints_evidencias/validacao_acesso_leitura.txt)).

### API REST do Supabase fechada (02/12/2026)

Por padrão o Supabase concede ao papel público `anon` todos os privilégios do schema `public`, e as tabelas não têm RLS: qualquer pessoa com a chave pública poderia ler e alterar os dados pela API REST. O projeto não usa essa API, então os privilégios de `anon` e `authenticated` foram revogados ([`sql/seguranca_revogar_anon.sql`](../sql/seguranca_revogar_anon.sql)), inclusive para tabelas futuras. Conferido depois: zero privilégios restantes, `radar_leitura` continua lendo e sem escrita, e a ingestão (`postgres`) segue normal.

## Ingestão diária (GitHub Actions)

[`ingestao.yml`](../.github/workflows/ingestao.yml) está agendado para as 05h30 (Brasília) e também roda manualmente (*workflow_dispatch*), com os segredos `DATABASE_URL` e `OPENAI_API_KEY` em *Secrets* do GitHub (`scripts/set_github_secrets.py` os cadastra a partir do `.env` local, sem exibir valores). Cada execução grava uma linha em `pipeline_runs` (OK/ERRO).

**O cron do GitHub não garante o horário.** As execuções agendadas de 27 a 29/11 terminaram com sucesso, mas começaram entre cerca de 14h e 15h30 (Brasília). Em 03/12 às 06h09, a execução agendada para 02/12 às 05h30 ainda não havia aparecido: a última ingestão tinha cerca de 27 h e a trava barraria o alerta.

Em 03/12 a base foi atualizada por disparo manual (`--days 3`, cerca de 7 min, 26 itens na IA por US$ 0,003, [execução](https://github.com/luudelfino91-lgtm/radar-legislativo-bussola-publica/actions/runs/47074386135)).

### Disparo pelo n8n (ativo desde 03/12/2026)

O workflow do n8n tem um ramo próprio para isso:

- **05h00:** chama o `workflow_dispatch` da ingestão (`--days 3`). O cron do GitHub continua como reserva.
- **05h45:** se nenhuma ingestão terminou com sucesso nos últimos 60 minutos, avisa no Telegram.

Testado em 03/12 pelo próprio nó do n8n: o disparo criou a [execução 47100558297](https://github.com/luudelfino91-lgtm/radar-legislativo-bussola-publica/actions/runs/47100558297), concluída com sucesso em cerca de 6 minutos. O token *fine-grained* vale só para este repositório e **vence em 03/03/2027**; depois disso o disparo falha até ser renovado.

## n8n

O n8n dispara a ingestão, consulta o banco e envia as notificações. A ingestão em si roda fora dele, porque a imagem do n8n não tem Python nem o repositório.

Tudo está em um único workflow, [`n8n_radar_legislativo.json`](../workflows/n8n_radar_legislativo.json), gerado por `scripts/build_n8n_workflow.py`:

| Gatilho | O que faz |
|---|---|
| 05h00 | dispara a ingestão no GitHub Actions |
| 05h45 | avisa no Telegram se a ingestão não terminou |
| 06h00 | envia o alerta e marca as proposições |
| sexta, 17h00 | envia o digest por e-mail |
| erro em execução automática | avisa no Telegram o nó e a mensagem (*Error Trigger*) |
| alguém entra no grupo ou toca num botão | boas-vindas pelo nome e resumo do mês ou do último dia (*Telegram Trigger*) |

> **Situação em 03/12/2026:** esta versão unificada está publicada no n8n Cloud; os workflows separados anteriores foram desativados (não apagados). Em 14/12/2026, estavam confirmadas todas as execuções automáticas do workflow unificado com sucesso de 04 a 14/12, incluindo os digests de 04/12 e 11/12 às 17h00.

### n8n Cloud (em uso desde 01/12/2026)

1. No GitHub, crie um token *fine-grained* restrito a este repositório, com **Actions: Read and write**, e anote a validade.
2. Importe o `.json` em um workflow novo (as notas no canvas explicam cada etapa).
3. Crie ou selecione as credenciais: Postgres, Telegram, SMTP e *GitHub API* (com o token). No Postgres use SSL *Require* e cole em *CA Certificate* o certificado baixado no painel do Supabase (sem ele a conexão é recusada). No Gmail, use senha de app.
4. Preencha o chat ID nos cinco nós do Telegram (o ID do grupo, ver [Destinatários](#destinatários)) e os e-mails.
5. Em *Settings → Error Workflow*, não escolha outro workflow: o aviso de erro já está dentro deste.
6. Teste o ramo das 05h00 e confira a execução no GitHub Actions (é uma ingestão de verdade).
7. **Desative os workflows antigos** e só então clique em **Publish**, para não receber em dobro.

A conta está em plano mensal pago. Se a assinatura for encerrada, os gatilhos param; o cron do GitHub continua.

### Destinatários

Desde 11/12/2026, o Telegram usa um grupo, "Radar Legislativo - Alertas", no lugar da conversa direta com o bot. Estão no grupo o responsável pelo projeto, duas pessoas da equipe (uma delas o Bernardo Castro, que entrou em 14/12) e o bot (@radar_legislativo_bp_bot). Os cinco nós do Telegram enviam só para o grupo: card com foto, card em texto, resumo, aviso de atraso e aviso de erro. Com isso, quem entra no grupo passa a receber tudo, sem mudar o workflow.

- O chat ID de um grupo é negativo. Ele aparece no endereço do grupo em web.telegram.org/k, depois do `#`.
- O bot precisa estar no grupo. Se for removido, os envios falham e o retry não resolve.
- Para incluir ou tirar alguém, basta mexer nos membros do grupo. Não é preciso editar o n8n.
- Em 11/12/2026, um envio de teste do bot para o grupo foi aceito pelo Telegram.

O digest de sexta vai por e-mail para as mesmas duas pessoas. O campo "Para" do nó "Enviar e-mail executivo" aceita vários endereços separados por vírgula. Os endereços reais ficam só no n8n Cloud; no repositório ficam marcadores.

### Boas-vindas e resumo sob demanda (desde 11/12/2026)

Quando alguém entra no grupo, o bot cumprimenta a pessoa pelo nome, explica o que chega ali e oferece dois botões: **Resumo do mês** e **Último dia**. Os botões continuam valendo depois: qualquer pessoa do grupo pode tocar de novo quando quiser.

O resumo chega em até quatro mensagens:

1. **Panorama:** período, total de proposições, quantas são de criticidade alta, em urgência ou em pauta de comissão, os 5 temas com mais movimento e uma lista recolhível "Também no radar" (até 8 itens com link). No fim aparece quem pediu.
2. **Até 3 destaques** no mesmo formato do alerta das 06h00: foto do autor, resumo, quem é afetado, por que é destaque e os botões *Inteiro teor* e *Tramitação*.

Detalhes:

- "Último dia" é o dia mais recente com proposições na base. A Câmara publica com atraso, por isso nem sempre é hoje.
- Sem foto do autor (MPV do Executivo, PEC de autoria coletiva), o card sai em texto, como no alerta. Os cards em texto chegam depois dos que têm foto.
- O resumo usa o que já está no banco: não chama a OpenAI e não marca `alertado_em`. O alerta das 06h00 não muda.
- Só responde no grupo e no chat do responsável com o bot (para prévia). Em qualquer outro chat, o evento é ignorado.
- O gatilho do Telegram usa o *webhook* do bot. Outro sistema que use o mesmo bot com *webhook* ou *getUpdates* deixa de funcionar ou derruba este.

**Custo:** nenhum custo extra. A API do Telegram é gratuita, o banco é o mesmo e não há chamada de IA. Cada entrada no grupo ou toque num botão conta como uma execução do n8n, dentro da cota do plano. Como o bot está com o modo de privacidade padrão, mensagens comuns do grupo não chegam a ele.

Em 11/12/2026, o fluxo foi testado de ponta a ponta no chat do responsável: a prévia das boas-vindas chegou com os botões, e o toque em "Resumo do mês" gerou o panorama, um card com foto e dois cards em texto.

### n8n local (alternativa, Docker)

1. `docker compose up -d` e abra http://localhost:5678.
2. *Workflows → Import from File* → `workflows/n8n_radar_legislativo.json`.
3. Crie as credenciais com os nomes esperados: *Supabase Postgres (Radar)*, *Telegram Bot (Radar)*, *SMTP (Radar)* e *GitHub Actions (Radar)*.
4. Troque `COLOQUE_O_CHAT_ID_DO_TELEGRAM` e os e-mails em "Enviar e-mail executivo".
5. Teste cada ramo com "Execute workflow". O fluxo marca `alertado_em` para não repetir alerta.

## Formato do alerta no Telegram

A seleção do que é alertado não mudou; mudou a forma de entrega.

- **Card individual** (criticidade ALTO ou urgência): foto do autor (`dim_deputados.url_foto`) com nome e partido/UF em texto, resumo, quem é afetado (`impacto_setorial`), motivo do alerta, órgão atual e botões *Inteiro teor* e *Tramitação*. Sem foto, ou se o Telegram recusar a foto, o mesmo card sai só em texto. A legenda de foto aceita 1.024 caracteres, por isso resumo e impacto são cortados em fim de palavra.
- **Resumo por tema** (as demais selecionadas): um bloco recolhível por tema, dividido em partes quando passa do limite do Telegram.
- Sem emojis. O símbolo do partido não é usado: na API, só parte dos partidos tem imagem disponível.
- Tema com similaridade abaixo de 0,35 aparece como *a confirmar* (só no texto; a classificação no banco não muda).
- A consulta leva até 100 itens por execução (antes 20).

O formato foi enviado ao Telegram real em 29/11/2026 com uma amostra (um card com foto e um resumo com 4 itens), e o Telegram aceitou as duas mensagens. O caminho de reserva sem foto só foi testado contra um Telegram falso. Para ativar em outro n8n, siga os passos acima e desative o workflow antigo.

## Entrega do alerta (*at-least-once*)

O n8n envia ao Telegram e só depois grava `alertado_em`. Se o banco falhar entre os dois passos, o card pode ser reenviado. Ou seja, pode haver duplicidade, mas não perda. Não há outbox; foi uma decisão consciente para a Fase 1.
