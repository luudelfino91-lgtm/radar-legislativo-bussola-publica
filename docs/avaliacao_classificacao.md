# Avaliação preliminar da classificação temática (amostra de 25)

**Método:** rotulagem automática com um LLM como avaliador, a partir da ementa de cada proposição. **Não é validação de analista humano** e não deve ser citada como métrica oficial. Serve como estimativa inicial e como roteiro para a revisão dos analistas.
**Amostra:** 25 proposições, seleção fixa e reproduzível (`ORDER BY md5(id_proposicao::text) LIMIT 25` na `vw_radar_executivo`), de um total de 291. Data da revisão: 20/11/2026.

## Resultado
| Julgamento | Qtde | % |
|---|---|---|
| Correto | 15 | 60% |
| Discutível (tema aceitável, outro seria melhor) | 5 | 20% |
| Errado (nenhum dos 10 temas serve ou o tema está claramente trocado) | 5 | 20% |

## Casos
| # | Proposição | Tema atribuído | Score | Criticidade | Julgamento | Observação |
|---|---|---|---|---|---|---|
| 1 | PL 5830/2026 | Saúde | 0,46 | MEDIO | Discutível | Jornada de trabalho na saúde: Trabalhista seria melhor |
| 2 | PL 5737/2026 | Segurança Pública | 0,36 | MEDIO | Discutível | Crimes eleitorais: Administração Pública (eleições) é alternativa |
| 3 | PL 5850/2026 | Meio Ambiente & Saneamento | 0,29 | BAIXO | Errado | Rota turística; nenhum tema serve |
| 4 | PLP 272/2026 | Segurança Pública | 0,44 | MEDIO | Errado | Altera a LC 214 (reforma tributária): Tributário & Fiscal |
| 5 | PL 5849/2026 | Saúde | 0,40 | MEDIO | Correto | |
| 6 | PL 5844/2026 | Saúde | 0,38 | MEDIO | Correto | Planos de saúde |
| 7 | PLP 298/2026 | Tributário & Fiscal | 0,47 | MEDIO | Correto | Limite de despesa primária |
| 8 | PL 5793/2026 | Segurança Pública | 0,42 | MEDIO | Correto | Maria da Penha |
| 9 | PL 5601/2026 | Saúde | 0,37 | MEDIO | Discutível | Cuidado de idosos: assistência social |
| 10 | PL 5678/2026 | Tributário & Fiscal | 0,41 | BAIXO | Discutível | Isenção de taxa de concurso: Administração Pública |
| 11 | PL 5621/2026 | Segurança Pública | 0,51 | MEDIO | Correto | |
| 12 | PL 5744/2026 | Saúde | 0,44 | MEDIO | Correto | Saúde mental e trabalho |
| 13 | PL 5801/2026 | Segurança Pública | 0,34 | MEDIO | Correto | Lacração de bagagens |
| 14 | PL 5907/2026 | Segurança Pública | 0,43 | BAIXO | Correto | CPP, mandados de busca |
| 15 | PL 5914/2026 | Tributário & Fiscal | 0,36 | MEDIO | Correto | Fundo Soberano |
| 16 | PL 5826/2026 | Tecnologia & IA | 0,46 | MEDIO | Correto | IA em publicidade |
| 17 | PL 5766/2026 | Meio Ambiente & Saneamento | 0,24 | BAIXO | Errado | Rota turística; nenhum tema serve |
| 18 | PLP 297/2026 | Tributário & Fiscal | 0,41 | MEDIO | Correto | Imposto sobre Grandes Fortunas (criticidade poderia ser ALTO) |
| 19 | PL 5911/2026 | Segurança Pública | 0,34 | BAIXO | Discutível | Trânsito (CTB) |
| 20 | PL 805/2024 | Trabalhista | 0,31 | MEDIO | Errado | Obsolescência programada (consumidor) |
| 21 | PL 5713/2026 | Tecnologia & IA | 0,33 | BAIXO | Errado | Escuta de crianças vítimas; Segurança/Saúde |
| 22 | PL 5695/2026 | Segurança Pública | 0,40 | MEDIO | Correto | |
| 23 | PL 5853/2026 | Tributário & Fiscal | 0,46 | MEDIO | Correto | IRRF |
| 24 | PL 5717/2026 | Segurança Pública | 0,28 | BAIXO | Correto | Atestados falsos (Código Penal) |
| 25 | PL 5710/2026 | Segurança Pública | 0,48 | MEDIO | Correto | |

## O que isso sugere
1. **Os erros se concentram em score baixo:** 4 dos 5 errados têm score ≤ 0,33. São assuntos que nenhum dos 10 temas cobre: turismo, consumo, infância. O embedding sempre devolve um tema, mesmo quando nenhum serve. Um corte de baixa confiança, por exemplo tratar `score < 0,35` como "sem classificação", capturaria 4 dos 5 erros desta amostra ao custo de 1 acerto (PL 5801, 0,34). É uma sugestão a validar com os analistas e ainda não foi aplicada, porque mudar a estratégia de classificação precisa ser decidido pela equipe.
2. **O erro de maior score é o PLP 272 (0,44):** o texto cita "órgãos de segurança pública", mas a lei alterada é a da reforma tributária. Embeddings de ementa curta confundem o assunto pelo vocabulário; o LLM, que recebe o tema, não corrigiu.
3. **Criticidade:** nesta amostra 18 são MEDIO, 7 BAIXO e 0 ALTO. O LLM é conservador: propostas de alto impacto setorial, como o Imposto sobre Grandes Fortunas (PLP 297), ficaram em MEDIO. Os critérios do prompt (amplitude do impacto e tramitação acelerada) explicam a tendência. Calibrar exige a decisão do negócio.
4. **Limite da amostra:** 25 itens dão uma ideia, não uma métrica. O próximo passo é uma amostra de 100 revisada por um analista, com precisão por tema.
