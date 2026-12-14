# Relatório de execução (14/12/2026)

Gerado por `scripts/relatorio_execucao.py` a partir do banco real (Supabase). Contagens são do momento da geração.

## Volumes por tabela
| tabela | linhas |
|---|---|
| dim_partidos | 21 |
| dim_deputados | 645 |
| fact_proposicoes | 626 |
| fact_votacoes | 8835 |
| fact_votos_nominais | 471175 |
| fact_orientacoes | 12395 |
| fact_despesas | 40146 |
| dim_temas_oficiais | 10 |

Proposições apresentadas de **2026-10-16** a **2026-12-11**. Resumos executivos de IA: **591**. Proposições já alertadas pelo n8n: **97** de 626.

## Distribuição por tema (IA)
| tema | proposicoes |
|---|---|
| Segurança Pública | 182 |
| Tributário & Fiscal | 150 |
| Meio Ambiente & Saneamento | 67 |
| Saúde | 62 |
| Tecnologia & IA | 38 |
| Trabalhista | 37 |
| Administração Pública | 32 |
| Educação | 27 |
| Agronegócio | 19 |
| Energia | 12 |

## Distribuição por criticidade
| criticidade | proposicoes |
|---|---|
| MEDIO | 409 |
| BAIXO | 200 |
| ALTO | 17 |

## Últimas execuções do pipeline (`pipeline_runs`)
| id_run | status | dias | finalizado_em |
|---|---|---|---|
| 47 | OK | 3 | 2026-12-14 08:06:27 |
| 46 | OK | 2 | 2026-12-14 00:02:31 |
| 45 | OK | 3 | 2026-12-13 08:06:42 |
| 44 | OK | 2 | 2026-12-13 00:25:11 |
| 43 | OK | 3 | 2026-12-12 08:06:04 |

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
