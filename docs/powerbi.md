# Painel no Power BI

[← voltar ao README](../README.md)

**Link público:** [abrir o painel no Power BI](https://app.powerbi.com/view?r=eyJrIjoiYmZlMzdkODQtYTBhMC00OTc5LThmYTktYjFhZDlhYzk2OWUxIiwidCI6Ijc4NzA1NDBkLTMzZTEtNDlhZC04OTFjLTY1ZjY5YzA4ZjNjYiJ9) (8 páginas, identidade Lucas Delfino).

## Páginas

| Página | O que mostra |
|---|---|
| Radar | indicadores, proposições por tema (ALTO em vermelho), 5 críticas mais recentes e distribuição de criticidade |
| Evolução | colunas por semana (4 maiores temas + Outros, semanas parciais marcadas) e total por tema com ALTO e urgência |
| Partidos | proposições e votos nominais dos 8 partidos que mais propõem, e deputados mais ativos |
| CEAP | gasto por tipo, maiores gastos por deputado, concentração em fornecedor e sinal de atenção |
| Ficha | foto, autoria, votos, fidelidade, alinhamento ao Governo, perfil temático, cota e proposições recentes |
| Comparar | dois partidos lado a lado (12 indicadores) e o perfil temático de cada um; abre com PT e PL |
| Mapa | PCA dos votos Sim/Não por partido (centro dos votos de cada bancada), ampliação do centro e coesão (índice de Rice) |
| Sobre | fontes, métodos, o que o painel não diz e a identificação do time |

## Modelo

Projeto em [`powerbi/`](../powerbi) (formato PBIP, arquivos de texto): 24 tabelas (incluindo as auxiliares do layout e as de medidas), 11 relacionamentos e 99 medidas, em estrela, sem a coluna `embedding`. A conexão usa o usuário somente leitura e nenhuma credencial é gravada nos arquivos.

O modelo usa `vw_votos_partido` (35 mil linhas) em vez dos votos brutos (455 mil na medição), porque o refresh completo caía na carga da tabela grande. O detalhe por deputado continua no banco.

![modelo](prints_evidencias/powerbi_modelo.jpg)

*O print é de uma versão anterior do modelo.*

## Como o relatório é construído

Relatório PBIR gerado por `scripts/build_pbip_report.py` (tema `LucasDelfino.json`, páginas 1280×720 com ajuste à tela).

- **Gráficos** são visuais nativos (dica ao passar o mouse e clique para filtrar).
- **Cartões, tabelas e textos** são HTML desenhado por medidas DAX (`scripts/build_pbip_html.py`). Cada medida devolve uma imagem SVG calculada na hora a partir do modelo, sem visual de terceiros. As tabelas mostram um número fixo de linhas.
- **Filtros** ficam numa barra abaixo do cabeçalho: seleção múltipla com "Selecionar tudo", busca por nome, só semanas com proposições e, na Ficha, escolha obrigatória de um parlamentar.
- A fonte é Poppins, que precisa estar instalada no computador que abre o relatório.
- O painel é só para desktop (sem versão para celular, por decisão do responsável).

Para regenerar, com o Power BI Desktop fechado, rode nesta ordem: `build_pbip_extras.py`, `build_pbip_painel.py`, `build_pbip_html.py`, `build_pbip_report.py`.

Para conectar um Power BI do zero ao banco, veja o [guia de conexão](powerbi_guia.md).

## Atualização dos dados

A ingestão grava no Supabase e o Power BI importa os dados. A atualização é **manual**: Refresh no Desktop e republicar, uma vez por semana. O link público pode demorar cerca de 1 hora para refletir uma atualização.

Testamos a atualização agendada no Power BI Service em 02/12/2026, e ela não é possível sem gateway. Ao salvar a credencial, o Service recusa o certificado SSL do Supabase ("The remote certificate is invalid according to the validation procedure"). O motivo é que o certificado é de uma autoridade própria do Supabase, e a janela de credenciais não tem a opção de conexão criptografada. Evoluções possíveis: gateway com o certificado do Supabase instalado (exige máquina ligada) ou publicar os dados numa fonte que o Service leia sem gateway.

Verificado em 30/11: após a carga da tarde, um Refresh levou o Radar de 385 para 395 proposições, com todos os painéis recalculados.

## Limites de leitura

**Fidelidade e governismo** só valem onde houve orientação de bancada.

- As orientações de blocos chegam com rótulo truncado (ex.: `Bl UniPpPsd...`). São decodificados os partidos visíveis no rótulo; no `Bl UniPpPsd...`, os escondidos são completados com a composição publicada pela API (`/blocos/589/partidos`, consulta em 30/11). Rótulos ambíguos são descartados.
- Não há orientação no 1º semestre de 2025: os blocos vêm em branco na fonte ou com PT e PL no mesmo rótulo.
- Cobertura de votos Sim/Não com orientação: PSOL 86%, PT 79%, PL 67%, PP 65%, UNIÃO 64%, PSD 60%, MDB 59%, REPUBLICANOS 57%, PSB 33%, PDT 14%.

**Mapa:** mede semelhança de voto, não ideologia. Cada partido tem uma cor, sem relação com as cores oficiais, e os indicadores aparecem na dica. A ampliação mostra o trecho central, onde as bancadas votam de forma muito parecida.

**CEAP, sinal de atenção** (view `vw_auditoria_ceap_deputados`): gasto acima de 2x a média, ou mais de 70% com um só fornecedor e gasto de ao menos R$ 10 mil (50 de 513 deputados em 30/11, depois que a carga da tarde incluiu agosto).

## Prints das 8 páginas (14/12/2026, Power BI Desktop)

### Radar
![Radar](prints_evidencias/powerbi_1_radar.jpg)

### Evolução
![Evolução](prints_evidencias/powerbi_2_evolucao.jpg)

### Partidos
![Partidos](prints_evidencias/powerbi_3_partidos.jpg)

### CEAP
![CEAP](prints_evidencias/powerbi_4_ceap.jpg)

### Ficha
![Ficha](prints_evidencias/powerbi_5_ficha.jpg)

### Comparar
![Comparar](prints_evidencias/powerbi_6_comparar.jpg)

### Mapa
![Mapa](prints_evidencias/powerbi_7_mapa.jpg)

### Sobre
![Sobre](prints_evidencias/powerbi_8_sobre.jpg)
