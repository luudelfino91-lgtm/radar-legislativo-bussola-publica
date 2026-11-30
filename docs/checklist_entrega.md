# Checklist do desafio × entrega (conferido em 30/11/2026)

Legenda: ✅ feito e verificado · ⚠️ parcial · ❌ falta. Fontes: enunciado do Projeto Integrador (Fase 1) e o DataCast (transcrição local, fora do git).

## Etapas
| Etapa | Pedido | Situação | Evidência |
|---|---|---|---|
| 1 Exploração | Navegar endpoints, hipóteses, campos mantidos × descartados | ✅ | `notebooks/01_exploracao_api.ipynb` (executado com chamadas reais) |
| 2 Extração | requests, paginação (while), try/except, JSON bruto salvo antes de transformar | ✅ | `src/extract.py`; testes de paginação e cache; começou com 7 dias, depois 30 |
| 3 Transformação/carga | json_normalize, validações (nulos, datas, valores > 0, dedup), modelo fato/dimensão, SQLAlchemy | ✅ | `src/transform.py`, `src/load.py`, `sql/ddl_schema.sql`. No Supabase em 30/11: 385 proposições, 644 deputados, 8.597 votações, 460.821 votos nominais, 14.819 despesas, 12.050 orientações; upsert idempotente verificado |
| 4 IA | Embeddings + cosseno (A) e resumo executivo (B); custo medido com 10 antes de escalar | ✅ | `src/ai_enrichment.py`; dry-run de 10 = US$ 0,0011; lote de 261 = US$ 0,032 |
| 5 n8n + Git | Workflow exportado e funcionando; commits frequentes; .gitignore; requirements | ✅ | JSON importado em n8n real, alerta no Telegram e digest por e-mail enviados, workflow publicado |

## Entregáveis
| Entregável | Situação | Observação |
|---|---|---|
| Repositório GitHub com pipeline, README, instruções | ⚠️ | Completo, mas **privado**: tornar público ou convidar o avaliador |
| Banco populado com ≥ 30 dias | ✅ | Supabase (92 MB); proposições de 16/10 a 27/11 |
| Link do banco em modo leitura no README | ⚠️ | Usuário `radar_leitura` criado e testado (SELECT ok, escrita negada). Falta entregar a senha ao avaliador por canal privado |
| Workflow n8n `.json` + print de execução bem-sucedida | ✅ | JSON em `workflows/`; print em `docs/prints_evidencias/n8n_execucao_ok.jpg` (fluxo anterior ao novo formato do alerta) |
| Documentação: diagrama, modelo, decisões, prompts | ✅ | README (Mermaid + PNG, ER, ADRs, prompts) |
| Pitch de até 6 slides | ✅ | `docs/pitch_bussola_publica.pptx` |
| README com prints do resultado | ⚠️ | Banco, n8n e 8 páginas do Power BI. O print do card no Telegram mostra o **formato anterior** |
| Painel (extra) | ✅/⚠️ | Publicado na web (link no README); falta conferir se a versão publicada é a última |

## Avaliação (5 dimensões)
| Dimensão | Situação |
|---|---|
| Funcionamento | ✅ pipeline roda do início ao fim (7 e 30 dias), 2 execuções seguidas não duplicam; 27 testes passando |
| Modelagem | ✅ estrela com PKs/FKs/índices e views analíticas |
| IA aplicada | ✅ tema e criticidade decidem o alerta e entram no digest. ⚠️ criticidade tende a MEDIO (265 de 385) e o limiar de relevância é permissivo |
| Automação | ✅ ingestão diária no GitHub Actions e alerta/digest testados. ⚠️ n8n roda no PC (sem PC e Docker ligados, nada é enviado); o cron do GitHub atrasa horas; o disparo do digest de sexta pelo agendamento não foi confirmado |
| Comunicação | ✅ README com prints, limitações e evidências; pitch com prints |

## Indicadores que o enunciado cita
| Pergunta | Situação |
|---|---|
| Quantas proposições por tema entram por semana | ✅ `vw_volume_semanal_tema` |
| Qual partido vota/atua mais | ✅ `vw_ranking_partidos_votacoes` |
| Qual deputado é mais ativo | ✅ `vw_deputados_atividade` |

## Do DataCast (pontos reforçados)
- Salvar o JSON bruto antes de transformar → ✅. Começar com 7 dias → ✅.
- Testar IA com 10 antes de escalar → ✅ (custo medido). Evitar "teatro de IA" → ✅ (tema/criticidade decidem o alerta).
- Nunca subir chave no GitHub → ✅ varredura de 30/11 sem achados (árvore e histórico).
- README com prints e diagrama → ✅ (ressalva do print do card acima).
- O DataCast sugere que o n8n dispare o script Python às 6h; aqui o n8n consulta/notifica e a ingestão roda fora (a imagem do n8n não tem Python). O enunciado aceita "workflow diário **ou** alerta Telegram **ou** e-mail semanal" — entregue: alerta Telegram + digest.

## Pendências para entregar
1. Acesso do avaliador ao repositório (público ou convite).
2. Entregar a senha do usuário de leitura por canal privado.
3. Trocar o print do card do Telegram (README e slide 4) pelo formato novo.
4. Conferir o painel público em janela anônima (8 páginas).

Opcionais: n8n em servidor permanente; amostra rotulada à mão para calibrar tema e criticidade.
