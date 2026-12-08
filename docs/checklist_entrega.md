# Checklist do desafio × entrega (conferido em 01/12/2026, revisto em 08/12/2026)

Legenda: ✅ feito e verificado · ⚠️ parcial · ❌ falta. Fontes: enunciado do Projeto Integrador (Fase 1) e o DataCast (cópias locais, fora do git). Os números são os da data da conferência; os atuais estão no [README](../README.md#3-resultados).

## Etapas
| Etapa | Pedido | Situação | Evidência |
|---|---|---|---|
| 1 Exploração | Navegar endpoints, hipóteses, campos mantidos × descartados | ✅ | `notebooks/01_exploracao_api.ipynb` (executado com chamadas reais) |
| 2 Extração | requests, paginação (while), try/except, JSON bruto salvo antes de transformar | ✅ | `src/extract.py`; testes de paginação e cache; começou com 7 dias, depois 30 |
| 3 Transformação/carga | json_normalize, validações (campos obrigatórios, intervalo de datas, valores > 0, dedup), modelo fato/dimensão, SQLAlchemy | ✅ | `src/transform.py`, `src/load.py`, `sql/ddl_schema.sql`. No Supabase em 08/12: 527 proposições, 644 deputados, 8.751 votações, 464.739 votos nominais, 37.714 despesas, 12.185 orientações; upsert idempotente verificado |
| 4 IA | Embeddings + cosseno (A) e resumo executivo (B); custo medido com 10 antes de escalar | ✅ | `src/ai_enrichment.py`; dry-run de 10 = US$ 0,0011; lote de 261 = US$ 0,032 |
| 5 n8n + Git | Workflow exportado e funcionando; commits frequentes; .gitignore; requirements | ✅ | JSON importado em n8n real, alerta no Telegram e digest por e-mail enviados, workflow publicado no n8n Cloud em 01/12 |

## Entregáveis
| Entregável | Situação | Observação |
|---|---|---|
| Repositório GitHub com pipeline, README, instruções | ⚠️ | Completo; **privado**, com acesso por convite. Falta convidar o avaliador |
| Banco populado com ≥ 30 dias | ✅ | Supabase (110 MB); proposições de 16/10 a 07/12 |
| Link do banco em modo leitura no README | ⚠️ | Usuário `radar_leitura` criado e testado (SELECT ok, escrita negada); dados de conexão no README. Falta entregar a senha ao avaliador por canal privado |
| Workflow n8n `.json` + print de execução bem-sucedida | ✅ | JSON em `workflows/`; prints em `docs/prints_evidencias/n8n_cloud_unificado_execucoes.jpg` e `n8n_cloud_unificado_digest.jpg` (n8n Cloud, todas as execuções automáticas do workflow unificado com sucesso de 04 a 08/12, incluindo o digest de 04/12 às 17h00; o print antigo, da instância local, segue em `n8n_execucao_ok.jpg`) |
| Documentação: diagrama, modelo, decisões, prompts | ✅ | README (Mermaid + PNG, ER, ADRs, prompts) |
| Pitch de até 6 slides | ✅ | `docs/pitch_bussola_publica.pptx` |
| README com prints do resultado | ✅ | Banco, n8n, alerta no Telegram (formato atual) e 8 páginas do Power BI |
| Painel (extra) | ✅ | 8 páginas; painel republicado e link público conferido em 08/12, com dados até 07/12 (527 proposições) |

## Avaliação (5 dimensões)
| Dimensão | Situação |
|---|---|
| Funcionamento | ✅ pipeline roda do início ao fim (7 e 30 dias), 2 execuções seguidas não duplicam; 32 testes passando |
| Modelagem | ✅ estrela com PKs/FKs/índices e views analíticas |
| IA aplicada | ✅ tema e criticidade decidem o alerta e entram no digest. ⚠️ criticidade tende a MEDIO (349 de 527) e o limiar de relevância é permissivo |
| Automação | ✅ ingestão diária no GitHub Actions e alerta/digest testados. n8n publicado no n8n Cloud (um workflow unificado desde 03/12), com aviso de falhas no Telegram. ✅ disparo automático confirmado em 02/12 (06h20; o das 06h00 falhou por rede e o retry foi ligado). ✅ plano mensal do n8n Cloud assinado. ✅ disparo da ingestão pelo n8n com sucesso todos os dias de 04 a 08/12 (o cron do GitHub, de reserva, atrasa horas). ✅ todas as execuções automáticas do workflow unificado com sucesso de 04 a 08/12, incluindo o digest de 04/12 às 17h00 |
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
- README com prints e diagrama → ✅.
- O DataCast sugere que o n8n dispare o script Python às 6h; aqui o n8n dispara a ingestão às 05h00 no GitHub Actions (a imagem do n8n não tem Python), alerta às 06h00 e envia o digest. O enunciado aceita "workflow diário **ou** alerta Telegram **ou** e-mail semanal" — entregues os três.

## Pendências para entregar
1. Convidar o avaliador como colaborador do repositório (Settings → Collaborators).
2. Entregar a senha do usuário de leitura ao avaliador por canal privado.


Opcional: amostra rotulada à mão para calibrar tema e criticidade.
