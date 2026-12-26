# Fogo no oeste do Pará, 2026

Página informativa com focos de calor por satélite, municípios com maior área queimada, telefones úteis e cuidados com a fumaça.

**Autora:** Fernanda Carine Soares Mendes, mestranda em Engenharia Aeroespacial (UEMA)

> Projeto independente e educativo. Não é canal oficial de alerta. Incêndio: **193**. Denúncia ao Ibama: **0800 061 8080**.

## O que há aqui

| Arquivo | Conteúdo |
|---|---|
| `index.html`, `app.js`, `estilo.css` | Página principal: antes e depois, situação da semana, mapa de focos, consulta por município, histórico, área queimada na Resex |
| `historia.html` | Linha do tempo do fogo em 2026, com fontes |
| `3d.html` | Mapa 3D dos municípios |
| `imagens/` | Sentinel-2 de antes e depois, geradas por `scripts/imagens.py` (ação *Imagens de antes e depois*) |
| `scripts/` | Rotinas que geram os dados |
| `.github/workflows/` | Atualização diária e semanal automáticas |
| `chat/` | Como ligar uma IA generativa ao assistente (opcional) |
| `notebooks/` | Resex Tapajós-Arapiuns: 01 viabilidade, 02 sorteio dos pontos, 03 mapa e exatidão (resultado preliminar: pontos lidos por IA, sem conferência humana) |
| `classificar.html`, `amostras/` | Classificação visual dos 400 pontos |

## Primeira execução

1. Em **Settings > Pages**, escolha *Deploy from a branch*, `main`, pasta `/ (root)`.
2. Em **Actions**, abra *Atualização semanal* e clique em **Run workflow**. Ela baixa o histórico do INPE desde 2003, os locais, treina a rede e gera os dados.
3. Depois disso, a atualização diária é automática.

## Como os números são feitos

- **Focos em 7 dias e média histórica:** satélite de referência do INPE (AQUA_M-T), mesmos dias do ano desde 2003.
- **Detecções em 3 dias:** VIIRS (NOAA-20, NOAA-21, Suomi NPP). O mesmo fogo pode ser contado várias vezes.
- **Locais próximos:** comunidades, escolas e unidades de saúde do OpenStreetMap a até 5 km de uma detecção. Moradias isoladas não são publicadas.
- **Rede neural:** treino até 2021, validação em 2022 e 2023, teste de 2024 em diante, sem sorteio. A estimativa só é publicada se o erro for menor que o do melhor método simples, com intervalo de 95% acima de zero, e se a soma prevista ficar a até 15% da real. Municípios com 30 focos ou mais na semana não recebem estimativa: no primeiro teste a rede subestimou justamente esses casos. Essa regra foi criada depois de ver o teste, então só os dados de 2026 em diante podem confirmá-la.

## Como publicar os polígonos

Salve o resultado como `dados/area_queimada_resex.geojson` (WGS 84), com as propriedades `mes` (8 a 12) e `area_ha`. A página passa a mostrá-los sozinha.

## Fontes

- Focos e imagem diária: NASA GIBS/FIRMS (VIIRS 375 m)
- Área queimada por município: Monitor do Fogo, MapBiomas, via [Portal Amazônia](https://portalamazonia.com/meio-ambiente/area-queimada-para-novembro-2026/)
- Unidades de conservação: INPE/TerraBrasilis
- Focos por município: INPE, Programa Queimadas (dados abertos)
- Locais: © colaboradores do OpenStreetMap (ODbL). População: Censo 2022, IBGE
- Malha municipal: [municipal-brazilian-geodata](https://github.com/luizpedone/municipal-brazilian-geodata), simplificada
- Imagem de fundo: Esri World Imagery
- Antes e depois: Copernicus Sentinel-2, 2026, via Element 84 Earth Search
- Letra: Archivo (licença SIL OFL)

## Limites

Nuvem, fumaça e copa fechada escondem o fogo. A ausência de ponto no mapa não significa ausência de fogo. Focos não medem área queimada.

Projeto anterior: [Área queimada na Chapada das Mesas (MA), 2024](https://github.com/passagens-alt/area-queimada-chapada-mesas). Desenvolvido com apoio de assistente de IA (Claude, da Anthropic).
