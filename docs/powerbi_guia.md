# Painel no Power BI (Desktop + Serviço)

Objetivo: o "dashboard se tiver" do desafio, lendo as views do Supabase. **Status: ainda não construído** (guia + consultas prontas).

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
- **Publicar no serviço** (powerbi.com): botão *Publicar* no Desktop; exige login Microsoft. Compartilhar com outras pessoas exige licença Pro/Fabric. Para o portfólio, o mais seguro é **prints do painel** no README e nos slides (e o `.pbix` opcional).
- Atualização agendada exige o *gateway* de dados ou a conexão direta do serviço ao Supabase com as credenciais do usuário de leitura.
