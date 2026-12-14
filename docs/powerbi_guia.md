# Painel no Power BI (Desktop + Serviço)

Guia para montar um painel do zero lendo o Supabase. O painel do projeto já está construído e publicado; veja [`powerbi.md`](powerbi.md). O que segue é o roteiro inicial, mais simples, com 4 páginas.

## 0. Estrutura recomendada (modelo)
**Modo:** *Importar* (dados pequenos, mais rápido, funciona sem o banco aberto). **Não importe a coluna `embedding`** (vetor de 1.536 números; pesa e não serve ao painel): na seleção da tabela `fact_proposicoes`, desmarque `embedding`.

**Modelo em estrela dentro do Power BI** (use as tabelas base e crie uma calendário; as views ficam para os totais prontos):
| Tipo | Tabela | Chave | Relaciona com |
|---|---|---|---|
| Fato | `fact_proposicoes` (sem `embedding`) | `id_proposicao` | `dim_temas_oficiais[id_tema]`, `dim_deputados[id_deputado_autor]`, `dim_calendario[data]` (por `data_apresentacao`) |
| Fato | `fact_votos_nominais` | `id_votacao`+`id_deputado` | `dim_deputados`, `fact_votacoes[id_votacao]` |
| Fato | `fact_despesas` | `id_deputado`+`cod_documento`+... | `dim_deputados`, `dim_calendario[data]` (por `data_documento`) |
| Dimensão | `dim_deputados` | `id_deputado` | `dim_partidos[id_partido]` |
| Dimensão | `dim_partidos`, `dim_temas_oficiais` | | |
| Dimensão (nova) | `dim_calendario` | `data` | criada em DAX: `CALENDAR(DATE(2025,1,1), DATE(2026,12,31))` + semana, mês |

Regras: relacionamentos um-para-muitos e filtro em uma direção, da dimensão para a fato. Esconda chaves e colunas técnicas e use a pasta `_Medidas` para as medidas DAX da seção 3.
**Views no painel:** `vw_radar_executivo` (tabela de leitura dos cards: proposição, resumo, link), `vw_volume_semanal_tema` (gráfico semanal) e `vw_auditoria_ceap_deputados` (já traz concentração e `flag_atencao`). Elas dispensam recriar essa lógica em DAX.

**Páginas (4):** 1 Radar executivo · 2 Evolução semanal por tema · 3 Partidos e deputados · 4 Auditoria CEAP. Segmentações (filtros) comuns: período, tema, criticidade, partido. Tema visual: fundo claro, cor de destaque só para criticidade ALTO e urgência.

## 1. Conectar o Power BI Desktop ao Supabase
1. Crie o usuário somente leitura com [`sql/readonly_role.sql`](../sql/readonly_role.sql) (no SQL Editor do Supabase).
2. Power BI Desktop → **Obter dados** → **Banco de dados PostgreSQL**.
3. Servidor: `aws-0-us-east-1.pooler.supabase.com:5432` · Banco: `postgres` · Modo **Importar**.
4. Credenciais (Banco de dados): usuário `radar_leitura.<ref-do-projeto>` · a senha que você definiu. (No pooler do Supabase o usuário leva o sufixo `.<ref>`; o ref está na URL do projeto.)
5. Se pedir certificado: instale/aceite o certificado do Supabase (Database Settings → SSL → Download certificate) ou marque "confiar".
6. Selecione as views: `vw_radar_executivo`, `vw_volume_semanal_tema`, `vw_ranking_partidos_votacoes`, `vw_deputados_atividade`, `vw_auditoria_ceap_deputados`.

## 2. Páginas sugeridas
| Página | Visuais | Fonte |
|---|---|---|
| Radar executivo | Cartões (total, % ALTO, em urgência); barras por tema; tabela Top 10 críticas (proposição, tema, resumo, link) | `vw_radar_executivo` |
| Evolução semanal | Colunas empilhadas semana × tema; linha de criticidade ALTO | `vw_volume_semanal_tema` |
| Partidos e deputados | Barras proposições por partido; ranking de deputados mais ativos | `vw_ranking_partidos_votacoes`, `vw_deputados_atividade` |
| Auditoria CEAP | Barras gasto por deputado; dispersão gasto × concentração em fornecedor; filtro `flag_atencao` | `vw_auditoria_ceap_deputados` |

## 3. Medidas DAX
```DAX
Total proposicoes = COUNTROWS ( vw_radar_executivo )
Proposicoes ALTO  = CALCULATE ( [Total proposicoes], vw_radar_executivo[nivel_criticidade] = "ALTO" )
% ALTO            = DIVIDE ( [Proposicoes ALTO], [Total proposicoes] )
Em urgencia       = CALCULATE ( [Total proposicoes], vw_radar_executivo[em_urgencia] = TRUE () )
Gasto CEAP        = SUM ( vw_auditoria_ceap_deputados[total_liquido] )
Deputados em atencao = CALCULATE ( COUNTROWS ( vw_auditoria_ceap_deputados ), vw_auditoria_ceap_deputados[flag_atencao] = TRUE () )
```
Link clicável: na coluna `url_inteiro_teor`, em Ferramentas de coluna → **Categoria de dados: URL da Web**.

## 4. Publicar
- **Salvar o `.pbix`** no repositório só se não tiver credenciais embutidas (o `.pbix` guarda o servidor, não a senha; confira antes de commitar).
- **Publicar no serviço** (powerbi.com): botão *Publicar* no Desktop; exige login Microsoft. Compartilhar com outras pessoas exige licença Pro/Fabric. Para o portfólio, o mais seguro é usar prints do painel no README e nos slides, com o `.pbix` como opcional.
- Atualização agendada: testada em 02/12/2026, não funcionou sem gateway. O Service recusa o certificado SSL do Supabase ("The remote certificate is invalid according to the validation procedure") ao salvar a credencial, e a janela não oferece a opção de conexão criptografada. A atualização é manual (Refresh no Desktop e republicar). Alternativas: gateway com o certificado do Supabase instalado (a máquina precisa ficar ligada) ou uma fonte de dados que o Service leia sem gateway.
