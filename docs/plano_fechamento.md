# Plano de fechamento (revisão do Tech Lead, 20/11/2026)

Resumo da revisão feita no ChatGPT (chat "Avaliação técnica do projeto") a partir do estado real do projeto. O parecer do GPT é uma **opinião de apoio sobre o estado relatado**, não uma auditoria de código: ele não viu o repositório, o banco nem os logs. Notas dele são provisórias (média 8,0/10 antes do fechamento).

**Decisão do Tech Lead:** implementação principal aprovada; entrega ainda não encerrada. Não ampliar a arquitetura (sem Kafka/Kubernetes/Airflow/outbox completo/SCD2 agora); fechar entregáveis e evidências.

## P0 – fechar requisitos e evidências
| # | Item | Critério de aceite | Evidência |
|---|---|---|---|
| 1 | Aplicar `vw_volume_semanal_tema` e `vw_deputados_atividade` no Supabase | as 3 views de indicador retornam dados coerentes | SQL aplicado + 3 consultas + prints |
| 2 | Validar a normalização de despesas | fórmula conferida em registros reais; os 90 em quarentena explicados; estornos identificados; sem `abs()` | consulta com valor original × corrigido × glosa × flag (≥ 5 casos por situação) |
| 3 | Executar e registrar o workflow n8n | execução verde, consulta ao Supabase, Telegram recebido, `alertado_em` atualizado | print da execução no n8n + print do Telegram + SQL do registro |
| 4 | Acesso de leitura ao banco | usuário só SELECT, SELECT funciona, INSERT negado, sem segredo publicado | SQL de privilégios + teste de SELECT + teste de INSERT negado |
| 5 | Agendar a ingestão ✅ (feito 20/11) | GitHub Actions roda manual com sucesso, segredos em *Secrets*, cron diário; n8n não alerta sobre ingestão incompleta | YAML + log do Actions + consulta de atualização no Supabase |
| 6 | README e pitch com prints reais | prints do banco, pipeline, IA e n8n; pendências honestas | README renderizado + PPTX final |
| 7 | Acesso do avaliador | repositório acessível; instruções de leitura do banco; sem segredo | teste de acesso com outra conta |

## P1 – melhorias de baixo custo (documentar)
Critérios de criticidade e por que MEDIO domina (181/261) · amostra manual de 20–30 classificações · limiar 0,30 e taxa de encaminhamento ao LLM (249/261 ≈ 95%) · janela de 80 dias dos votos (proposições 30 d, votações/votos 80 d, CEAP: período coletado) · limitação de histórico partidário · semântica de entrega dos alertas (duplicidade residual possível se falhar entre Telegram e PostgreSQL) · resumo de execução (volumes, duração, rejeições, custo).

## P2 – opcional
SMTP e digest semanal · manifesto/hash do Bronze · outbox simplificado · SCD2 (evolução futura). **Power BI: não começar por ele** (opinião do Tech Lead); fica depois do P0.

## Autonomia
- **Posso executar sem perguntar (por decisão do usuário, nesta sessão):** documentação, validações, logs/relatórios, correções técnicas sem mudar contratos, aplicar as views, adicionar evidências.
- **Exige confirmação do Lucas:** tornar o GitHub público ou convidar avaliador · qualquer acesso ao banco publicado · SMTP · conta n8n Cloud · publicar gatilhos fora do PC · mudar regra de criticidade ou estratégia de classificação.

## Defesas de alinhamento (registradas)
- **Ingestão fora do n8n:** defendida (o briefing pede ao menos um workflow funcional; a imagem do n8n não tem Python). Ajuste: n8n só alerta se a ingestão recente foi bem-sucedida.
- **Janela de votos de 80 dias:** defendida, documentando as janelas por entidade.
- **Sinal do `valorLiquido`:** correção defendida, mas com validação por amostras reais.
- **Repositório privado e link do banco:** a corrigir antes da entrega.
