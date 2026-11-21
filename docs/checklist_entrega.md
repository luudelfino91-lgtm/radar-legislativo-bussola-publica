# Checklist do desafio × entrega (conferido em 20/11/2026)

Legenda: ✅ feito e verificado · ⚠️ parcial · ❌ falta. Fontes: enunciado do Projeto Integrador (Fase 1) e o DataCast (transcrição local, fora do git).

## Etapas
| Etapa | Pedido | Situação | Evidência |
|---|---|---|---|
| 1 Exploração | Navegar endpoints, hipóteses, campos mantidos × descartados | ✅ | `notebooks/01_exploracao_api.ipynb` (executado com chamadas reais) |
| 2 Extração | requests, paginação (while), try/except, JSON bruto salvo antes de transformar | ✅ | `src/extract.py`; testes de paginação e cache; começou com 7 dias, depois 30 |
| 3 Transformação/carga | json_normalize, validações (nulos, datas, valores > 0, dedup), modelo fato/dimensão, SQLAlchemy | ✅ | `src/transform.py`, `src/load.py`, `sql/ddl_schema.sql`; 261 proposições, 14.819 despesas, 2.545 votos no Supabase; upsert idempotente verificado |
| 4 IA | Embeddings + cosseno (A) e resumo executivo (B); custo medido com 10 antes de escalar | ✅ | `src/ai_enrichment.py`; dry-run de 10 = US$ 0,0011; lote 261 = US$ 0,032 |
| 5 n8n + Git | Workflow exportado e funcionando; commits frequentes; .gitignore; requirements | ⚠️ | JSON importado em n8n real e **alerta Telegram entregue**; falta print da execução no n8n, publicar gatilhos e e-mail (SMTP) |

## Entregáveis
| Entregável | Situação | Observação |
|---|---|---|
| Repositório GitHub com pipeline, README, instruções | ✅ | Repositório **privado**: para avaliação, torne público ou convide o avaliador |
| Banco populado com ≥ 30 dias | ✅ | Supabase, janela de 30 dias (votos: 80 dias) |
| Link do banco em modo leitura no README | ✅/⚠️ | Usuário `radar_leitura` criado e testado (SELECT ok, escrita negada). A senha é entregue ao avaliador por canal privado; falta só você decidir como compartilhar |
| Workflow n8n `.json` + print de execução bem-sucedida | ✅ | JSON em `workflows/`; print da execução verde em `docs/prints_evidencias/n8n_execucao_ok.jpg` e card real no Telegram |
| Documentação: diagrama, modelo, decisões, prompts | ✅ | README (Mermaid + PNG, ER, 13 ADRs, prompts) |
| Pitch de até 6 slides | ✅ | `docs/pitch_bussola_publica.pptx`: 6 slides renderizados e conferidos no PowerPoint; a demo (slide 4) tem prints do banco, da execução do n8n e do card no Telegram. O slide 6 mostra prints reais do painel (Radar e Mapa); a demo usa números da legislatura inteira (8.563 votações, 455.297 votos) |
| README com prints do resultado | ✅ | Seção 8.0: banco (consultas reais), execução verde no n8n e card do Telegram. Falta o print do painel do Supabase (exige login) e do Power BI |

## Avaliação (5 dimensões)
| Dimensão | Situação |
|---|---|
| Funcionamento | ✅ pipeline roda do início ao fim (7 e 30 dias) e 2 execuções seguidas não duplicam. ⚠️ O `.env` local está com a senha antiga do banco (precisa atualizar) |
| Modelagem | ✅ estrela com PKs/FKs/índices; 5 views analíticas |
| IA aplicada | ✅ tema e criticidade aparecem no alerta e no digest ("não é teatro"). ⚠️ criticidade tende a MEDIO (181 de 261) e o limiar de relevância é permissivo |
| Automação | ✅ alerta e digest testados, workflow publicado, ingestão agendada (GitHub Actions) com trava. ⚠️ roda no n8n do PC (não permanente) |
| Comunicação | ✅ README com prints, limitações e evidências; pitch com prints |

## Indicadores que o enunciado cita (nenhum era medido)
| Pergunta | Situação |
|---|---|
| Quantas proposições por tema entram por semana | ✅ `vw_volume_semanal_tema` (aplicada e consultada no Supabase) |
| Qual partido vota/atua mais | ✅ `vw_ranking_partidos_votacoes` |
| Qual deputado é mais ativo | ✅ `vw_deputados_atividade` (aplicada e consultada no Supabase) |

## Do DataCast (pontos reforçados)
- Salvar o JSON bruto antes de transformar → ✅. Começar com 7 dias → ✅.
- Testar IA com 10 antes de escalar → ✅ (custo medido). Evitar "teatro de IA" → ✅ (tema/criticidade vão para o alerta).
- Nunca subir chave no GitHub → ✅ varredura limpa. README com prints e diagrama → ⚠️ prints pendentes.
- O DataCast sugere que o n8n dispare o script Python às 6h; aqui o n8n consulta/notifica e a ingestão roda fora (a imagem do n8n não tem Python). O enunciado aceita "workflow diário **ou** alerta Telegram **ou** e-mail semanal" — entregue: alerta Telegram + digest.

## Pendências priorizadas
1. ~~Atualizar `DATABASE_URL` e aplicar as views~~ (feito em 20/11/2026).
2. Prints: tabelas no Supabase, execução verde no n8n, card no Telegram → README e slides.
3. ~~Usuário de leitura~~ (feito); falta decidir o compartilhamento da senha.
4. ~~Digest por e-mail (SMTP)~~ (testado em 20/11), ~~agendar a ingestão~~ (feito); gatilhos do n8n publicados (20/11).
5. Painel no Power BI (guia em `docs/powerbi_guia.md`).
6. Decidir visibilidade do repositório (privado × público).
