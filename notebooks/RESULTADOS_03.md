# Resultado preliminar do notebook 03 (26/12/2026)

**Preliminar.** Os 400 pontos foram lidos por IA (Claude), não por uma pessoa. Falta a conferência humana de 60 pontos (`classificar.html?conferir`). Os polígonos foram publicados no site com esse aviso, por decisão da autora.

Período: 1º de agosto a 23 de dezembro de 2026. Área: Resex Tapajós-Arapiuns.

**Leitura:** 25 pontos queimados, 366 não queimados, 9 sem decisão.

**Escolha do método (só na calibração, F1):** limiares por cobertura 0,45; rede neural 0,76. A regra pedia ganho mínimo de 0,03, então a rede foi escolhida.

**Validação (195 pontos, 12 queimados):** o mapa encontrou 8 dos 12 e não marcou nenhum ponto não queimado.

| Medida | Valor | Intervalo de 95% |
|---|---|---|
| Acerto do que foi marcado como queimado | 1,00 | não informativo: só 8 pontos |
| Parte do queimado que foi encontrada | 0,52 | 0,23 a 0,95 |
| F1 | 0,68 | 0,37 a 0,98 |
| Área queimada estimada | 1.581 ha | 605 a 3.069 ha |

Área desenhada no mapa: cerca de 1.274 ha em 414 polígonos (ago 2, set 9, out 24, nov 556, dez 683 ha).

**Limites**
- Os três pontos de campo natural queimados em agosto caíram na validação e o mapa perdeu todos. A calibração não tinha nenhum campo queimado, então a rede não aprendeu esse caso.
- Em dezembro, parte da reserva não tinha imagem limpa.
- Fogo baixo que não altera a copa pode não aparecer.
- Beira de rio na vazante também perde NBR. Por isso um limiar simples erra muito aqui.
