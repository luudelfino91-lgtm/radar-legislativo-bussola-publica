# Evidências de execução

[← voltar ao README](../README.md)

Ambiente: Python 3.12, API real da Câmara a partir de 15/11/2026. Executado primeiro em PostgreSQL 16.2 + pgvector local (`scripts/local_pg.py`) e repetido no Supabase (PostgreSQL 17.11), com contagens idênticas (7d ×2 e 30d + votos 80d ×2, sem duplicar). Fonte bruta: [`evidencias_execucao.txt`](prints_evidencias/evidencias_execucao.txt). Veja também o [relatório de execução](relatorio_execucao.md) de 14/12.

## Carga de validação (novembro/2026)

Fotografia das primeiras cargas. Os números atuais estão no [README](../README.md#3-resultados).

| Tabela | Linhas (`--days 30 --votos-days 80`) | Janela de 7 dias |
|---|---|---|
| dim_partidos | 21 | 21 |
| dim_deputados | 522 (513 + suplentes vistos em votos) | idem |
| fact_proposicoes | 291 (261 em 15/11 + 30 da ingestão incremental de 20/11) | 71 |
| fact_votacoes | 1.595 | idem (janela de votos 80d) |
| fact_votos_nominais | 2.545 | idem |
| fact_despesas | 997 com 40 deputados; 14.819 com os 513 (`--despesas-n 513`, 90 em quarentena de 14.911) | 472 |
| dim_temas_oficiais | 10 (com vetor) | 10 |

## O que foi verificado

- **Idempotência:** 3 execuções seguidas (30d, 30d, 7d) deixaram as contagens idênticas.
- **Quarentena:** 2 despesas `<= 0` (lote de 30 dias) em `data/quarantine/`; 954 de 999 tiveram o sinal corrigido (ADR-008).
- **Views** consultam sem erro. Amostra real: proposições por partido autor PT 60, PL 51, PDT 19; maior gasto CEAP no período (40 deputados): Ana Pimentel (PT), R$ 93.057,04 em 82 documentos.
- **Sinal de urgência**, exemplo real: MPV 1400/2026 ("Auxílio Gás do Povo"), regime *Urgência (Art. 62, CF)*, `em_urgencia = true`.
- **Testes:** `pytest` com 32 passed (campos obrigatórios, intervalo de datas, paginação, idempotência do cache, dedup, quarentena, correção de sinal, upsert idempotente, parsing e validação do JSON da IA, retry, piso de criticidade, custo).
- **IA e n8n com cliente SIMULADO** (`scripts/demo_mock_ai.py`, banco `radar_mock` separado): o `UPDATE` de enriquecimento, as 5 consultas SQL do n8n e o JS dos nós *Code* rodaram com sucesso; amostras em `prints_evidencias/SIMULADO_*`. **Esses temas, criticidades e resumos são fictícios (mock determinístico) e não representam o modelo real.**

## n8n, Telegram e e-mail

- **Importação real** no n8n em Docker: `n8n import:workflow` respondeu "Successfully imported 1 workflow". Estrutura, SQL e JS foram validados com `scripts/validate_n8n.py`.
- **Alerta de ponta a ponta:** Postgres → Montar card → Telegram; card real entregue ([print](prints_evidencias/card_telegram_n8n_real.jpg), formato anterior; PL 5855/2026, ALTO, Tributário & Fiscal).
- **Digest por e-mail** (20/11, n8n local): SMTP aceitou a mensagem (`accepted` com o destinatário e `rejected` vazio; assunto "Radar Legislativo — semana com 37 proposições").
- **Publicado no n8n Cloud** (01/12; gatilhos 06h00 diário e sexta 17h00), com testes manuais: digest aceito pelo SMTP (assunto "semana com 76 proposições") e alerta diário no Telegram (24 proposições marcadas como alertadas).
- **Execução automática** (02/12, 06h20, horário trocado só para o teste; o gatilho voltou para 06h00): consulta (6 itens) → resumo → Telegram → marcar alertado, e o banco confirma as 6 proposições com `alertado_em`.
- **Aviso de falhas:** a execução das 06h00 do mesmo dia falhou com `ECONNRESET` ao chamar o Telegram. Nada se perdeu, porque as proposições ficaram sem marca. O aviso disparou sozinho, e em seguida ligamos o retry de 3 tentativas.
- **Envio para o grupo** (11/12): os cinco nós do Telegram passaram a enviar ao grupo "Radar Legislativo - Alertas", com duas pessoas da equipe e o bot. Um envio de teste do bot foi aceito pelo Telegram (`ok: true`, chat do tipo `group`). O digest por e-mail passou a ir também para a segunda pessoa; o digest de sexta, 11/12, rodou com sucesso no n8n Cloud; o recebimento pela segunda pessoa não foi conferido ([detalhe](operacao.md#destinatários)).
- **Boas-vindas e resumo sob demanda** (11/12): no chat privado de teste, a prévia das boas-vindas chegou com os botões, e o toque em "Resumo do mês" gerou o panorama (213 proposições, 4 de criticidade alta, 4 em urgência), um card com foto e dois em texto ([detalhe](operacao.md#boas-vindas-e-resumo-sob-demanda-desde-11122026)).

O print do banco no README é a saída de consultas SQL reais renderizada em imagem (`scripts/render_banco_print.py`). O print do Telegram é do formato atual (envio de teste de 29/11, que não marca o banco). O print da instância local do n8n continua em [`n8n_execucao_ok.jpg`](prints_evidencias/n8n_execucao_ok.jpg).

## Validação da regra de `valorLiquido` (14.911 despesas únicas, dados brutos)

Detalhe e amostras em [`validacao_despesas.txt`](prints_evidencias/validacao_despesas.txt) (`scripts/validate_despesas.py`).

| Padrão no Bronze | Linhas | Tratamento |
|---|---|---|
| `valorLiquido = −(valorDocumento − valorGlosa)` (sinal invertido pela API) | 14.137 (94,8%) | sinal corrigido (`liquido_corrigido=true`), sem `abs()`, porque a fórmula é exata |
| `valorLiquido = valorDocumento − valorGlosa` (já positivo) | 684 | mantido |
| `valorDocumento < 0` (estornos, ex.: passagem aérea devolvida) | 83 | quarentena, preservados em `data/quarantine/` |
| Fora da fórmula (glosa total, `valorLiquido = 0`; 1 caso de −96.377,54 sobre documento de 99.000) | 7 | quarentena |

Os 90 registros em quarentena são 83 estornos e 7 fora da fórmula. A fato só recebe `valor_liquido > 0` (CHECK no banco).
