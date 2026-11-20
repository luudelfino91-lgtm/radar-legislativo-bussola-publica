# Relatório de execução (20/11/2026)

Gerado por `scripts/relatorio_execucao.py` a partir do banco real (Supabase). Contagens são do momento da geração.

## Volumes por tabela
| tabela | linhas |
|---|---|
| dim_partidos | 21 |
| dim_deputados | 524 |
| fact_proposicoes | 291 |
| fact_votacoes | 2132 |
| fact_votos_nominais | 2545 |
| fact_despesas | 14819 |
| dim_temas_oficiais | 10 |

Proposições apresentadas de **2026-10-16** a **2026-11-19**. Resumos executivos de IA: **275**. Proposições já alertadas pelo n8n: **2** de 291.

## Distribuição por tema (IA)
| tema | proposicoes |
|---|---|
| Segurança Pública | 81 |
| Tributário & Fiscal | 66 |
| Meio Ambiente & Saneamento | 32 |
| Saúde | 31 |
| Administração Pública | 24 |
| Tecnologia & IA | 17 |
| Trabalhista | 17 |
| Agronegócio | 10 |
| Educação | 7 |
| Energia | 6 |

## Distribuição por criticidade
| criticidade | proposicoes |
|---|---|
| MEDIO | 200 |
| BAIXO | 85 |
| ALTO | 6 |

## Últimas execuções do pipeline (`pipeline_runs`)
| id_run | status | dias | finalizado_em |
|---|---|---|---|
| 2 | OK | 2 | 2026-11-20 17:28:34 |
| 1 | OK | 2 | 2026-11-20 17:00:36 |

## Rejeições e qualidade (Bronze real de CEAP, 14.911 despesas únicas)
- Sinal de `valorLiquido` invertido corrigido: 14.137 (94,8%); já positivas: 684.
- Quarentena (`data/quarantine/`): **90** = 83 estornos (`valorDocumento < 0`) + 7 fora da fórmula. Detalhe: `docs/prints_evidencias/validacao_despesas.txt`.
- Idempotência: reexecuções (7d, 30d, incremental, GitHub Actions) não duplicaram linhas.

## Custo de IA (medido pela API; preços de `.env.example`)
| Execução | Itens | Custo |
|---|---|---|
| Dry-run `--sample 10` (15/11) | 10 | US$ 0,0011 |
| Lote 30 dias (15/11) | 251 | US$ 0,0320 |
| Incremental (20/11) | 30 | US$ 0,0033 |
| **Total** | **291** | **≈ US$ 0,0364** (≈ US$ 0,125 por 1.000) |

## Duração
- GitHub Actions `--days 2` (20/11): ~1 min 13 s (testes + pipeline), conclusão `success`.
- Ingestão local 30 dias com CEAP completa: alguns minutos (depende do cache Bronze).
