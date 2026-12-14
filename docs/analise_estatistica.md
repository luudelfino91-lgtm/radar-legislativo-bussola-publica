# Análise estatística da base: o que não está no HTML e tem impacto

> **Retrato de 30/11/2026**, mantido como registro. Compara a base com uma proposta de painel em HTML anterior ao Power BI, que não está neste repositório. Os números não são os atuais ([README](../README.md#3-resultados)), e os problemas marcados como corrigidos descrevem a situação anterior à correção.

Base copiada do Supabase em 30/11/2026 com o usuário somente leitura. Comparação com a proposta de painel em HTML (números de 20/11). Nada foi alterado no banco.

## O HTML está desatualizado

| Item | HTML (20/11) | Base hoje |
|---|---|---|
| Proposições | 291 | 385 |
| Votações com voto nominal | 6 | 1.134 com voto Sim/Não |
| Votos nominais | 2.545 | 460.821 |
| Deputados em "atenção" na CEAP | 224 | 105 (a regra da view mudou) |

O aviso "mapa em prévia" e o "só 6 votações" não valem mais.

## A. Problemas que afetam o produto

Itens 1 e 2 corrigidos no código em 30/11/2026 (ADR-016 e 017 no README). Os números abaixo são os de antes: a correção só vale no Supabase após a próxima execução do pipeline.

### 1. Urgência aprovada depois da coleta não gera alerta
O status da proposição é gravado na coleta e a rotina diária só revisita os últimos 2 dias. Consulta das 385 proposições na API pública em 30/11:
- O PLP 299/2026 está em Urgência (Art. 155, RICD) desde 25/11. No banco está sem urgência, como MÉDIO, e não foi alertado.
- 110 das 370 gravadas sem regime já têm regime definido; 11 mudaram de órgão.

Correção: reconsultar diariamente o status das proposições abertas e reavaliar o alerta.

### 2. A cota parlamentar (CEAP) está congelada e incompleta
A rotina diária roda com `--despesas-n 0`; a contagem não muda desde a primeira carga. Amostra aleatória de 50 deputados, banco x API hoje:

| Mês | Banco | API | Cobertura |
|---|---|---|---|
| Set | R$ 797 mil | R$ 999 mil | 80% |
| Out | R$ 1.066 mil | R$ 1.966 mil | 54% |
| Nov | R$ 165 mil | R$ 600 mil | 27% |
| Total | R$ 2,03 mi | R$ 3,56 mi | **57%** |

Total, gasto vs. média, concentração e sinal de atenção são provisórios. A soma da API é uma aproximação da regra do pipeline (documentos positivos, sinal corrigido).

### 3. Fidelidade partidária tem um semestre inteiro vazio
**Correção em 30/11/2026:** os partidos escondidos no rótulo `Bl UniPpPsd...` (Republicanos, MDB, Podemos, PSDB, Cidadania) passaram a vir da composição publicada pela API. Cobertura total: Republicanos 40% para 57%, MDB 42% para 59%, Podemos 37% para 59%, PSDB 43% para 63%, Cidadania 50% para 64%. O 1º semestre de 2025 continua vazio por falta de dado na fonte. Os números abaixo são os de antes.

Cobertura de votos Sim/Não com orientação do partido:
- 1º semestre de 2025: 0% para os 9 partidos medidos (PL, PT, União, PP, PSD, MDB, Republicanos, PSB, PDT).
- MDB e Republicanos: 0% desde 2025.

No 1º semestre de 2025 o PL só aparece em blocos com rótulo truncado que também citam o PT, e a view descarta esses rótulos. É a causa provável do vazio nos demais. A fidelidade exibida para MDB e Republicanos descreve apenas 2023-2024.

### 4. Um terço dos temas é pouco confiável
140 de 385 (36%) têm similaridade abaixo de 0,33 ou diferença menor que 0,02 entre o 1º e o 2º tema. Agronegócio: 70%; Tecnologia & IA: 62%; Meio Ambiente: 51%. O corte é um critério desta análise, não uma taxa de erro medida.

### 5. Registro de teste na base
"PL 1/2026, Teste de Comissão" (órgão TESTECOM) vem da própria API e entra nos totais.

## B. Informações novas, que o HTML não traz

### 6. Quando o Governo perde
Critério: a maioria simples dos votos Sim/Não ficou igual à orientação do Governo. Isso não é o mesmo que aprovar, porque PEC exige quórum próprio. São 885 votações com orientação.
- Nas 363 em que PL e Governo orientaram o oposto, a maioria acompanhou o Governo em 76%.
- No 2º semestre de 2025, caiu para 52% (81% nos demais; 62 votações). Em todas as votações: 75% contra 90%. Teste de Fisher p < 0,001; as votações não são independentes, então o p é indicativo.
- Não há disputadas no 1º semestre de 2025 pela lacuna do item 3.

### 7. Quais partidos decidem
Coesão (índice de Rice, 1 = bancada unida) nas votações disputadas: União 0,50, MDB 0,61, PSDB 0,63, PP 0,63; PT 0,98, PCdoB 0,98, PSOL 0,98.
A média do partido esconde a divisão: no União, o apoio individual ao Governo vai de 24% a 97%; no PT, de 96% a 99%.
Apoio do União nas disputadas: 36% no 2º semestre de 2025 e 71% no 2º de 2026 (só 19 votações).

### 8. Troca de partido
165 de 644 deputados mudaram de sigla na legislatura, já descontadas as fusões mais conhecidas (PTB/Patriota, PSC, PROS). 100 mudanças em abril de 2026. Saldo: PSD +8, Podemos +8, PDT -9, União -8. Indicador que usa o partido atual atribui o passado à sigla errada.

### 9. Presença em votações
Entre o primeiro e o último voto de cada um (572 deputados com ao menos 200 votações possíveis), a presença mediana é 80%; 59 ficam abaixo de 50%. Licenças, cargos no Executivo e suplência não são separados: não usar como ranking.

### 10. Autoria concentrada
- Um deputado assina 37 proposições (20 num único dia): quase metade das 81 do PT.
- No PDT, 22 de 23 são de um só autor.
- 10 autores somam 34% do total; 83 de 148 têm uma só.

"Partido que mais propõe" mede, em parte, o ritmo de poucas pessoas.

### 11. CEAP: comparação por estado
O gasto difere entre UFs (Kruskal-Wallis, p = 0,007; efeito moderado). Acima de 2x a média: 45 na comparação nacional e 47 dentro da UF, com apenas 33 em comum. A regra nacional marca 12 que são normais no estado e deixa de marcar 14.

### 12. CEAP: divulgação e eleição
Divulgação da atividade: R$ 318 mil em setembro e R$ 6,0 milhões em outubro. A cota veda esse gasto nos 120 dias antes da eleição para quem é candidato ([Ato da Mesa 40/2012](https://www2.camara.leg.br/legin/int/atomes/2012/atodamesa-40-20-abril-2012-612850-republicacao-135950-cd-mesa.html)), o que explica o salto. Há 17 documentos (8 deputados, R$ 185 mil) datados de 1º/09 a 03/10. A regra permite o gasto se o deputado não for candidato, e a base não informa candidatura. Por isso, esses documentos **não são indício de irregularidade**. Setembro a novembro não é um período "normal" para comparar.

### 13. CEAP: lançamentos a conferir
359 linhas repetem deputado, fornecedor, valor e data (fora passagem, táxi, combustível, alimentação e telefonia); o excedente soma R$ 273 mil. Os códigos e links de documento são diferentes, então podem ser legítimos (dois veículos, parcelas). Requer leitura das notas.

## Reproduzir

```powershell
pip install -r requirements.txt scipy
Get-ChildItem scripts/analise/0*.py | ForEach-Object { python $_.FullName }
```

O primeiro script copia o banco para `data/raw/analise/` (fora do git) e exige `DATABASE_URL` e `RADAR_LEITURA_PASSWORD` no `.env`. Os scripts 05 e 06 consultam a API pública. Os resultados mudam conforme a base e a API se atualizam. Os números de apoio por partido e de voto estão na saída de `02_votos.py`.
