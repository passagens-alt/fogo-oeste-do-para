"""Etapas do mapeamento da Resex Tapajós-Arapiuns que precisam do Google Earth Engine.

Usado pelos notebooks 02 e 03. Os dois geram exatamente os mesmos dados de entrada.
"""
import math, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np

ANO, MESES = 2026, [8, 9, 10, 11, 12]
FIM = "2026-12-24"                            # só imagens até 23/12/2026, para o resultado não mudar a cada rodada
NOMES_MES = {8: "ago", 9: "set", 10: "out", 11: "nov", 12: "dez"}
REF = ("2026-06-01", "2026-08-01")            # antes do fogo: junho e julho
LIMIAR_NUVEM = 0.60
CRS, PASSO = "EPSG:32721", 20                 # UTM 21 Sul, pixels de 20 m
BANDAS = ["dnbr", "dnbr_p25", "nbr_pre", "b4_pre", "b8a_pre", "b12_pre", "b4_pos", "b8a_pos", "b12_pos", "mes", "floresta", "dentro"]
VAZIO = -32768


def periodo(m):
    return f"{ANO}-{m:02d}-01", (f"{ANO}-{m + 1:02d}-01" if m < 12 else FIM)


def _ee():
    import ee
    return ee


def area_resex():
    ee = _ee()
    r = (ee.FeatureCollection("WCMC/WDPA/current/polygons").filter(ee.Filter.eq("ISO3", "BRA"))
         .filter(ee.Filter.stringContains("NAME", "Arapiuns")).filter(ee.Filter.eq("DESIG", "Reserva Extrativista")))
    n = r.size().getInfo()
    if n != 1:
        raise ValueError(f"Esperava 1 polígono da Resex e encontrei {n}.")
    return r


def colecao(area, ini, fim, bandas):
    """Sentinel-2 sem nuvem e sem água, com NBR."""
    ee = _ee()
    terra = ee.Image("JRC/GSW1_4/GlobalSurfaceWater").select("max_extent").unmask(0).eq(0)

    def prep(i):
        limpa = i.updateMask(i.select("cs_cdf").gte(LIMIAR_NUVEM)).updateMask(terra)
        nbr = limpa.normalizedDifference(["B8A", "B12"]).rename("NBR")
        return limpa.select(bandas).toFloat().addBands(nbr).addBands(nbr.multiply(-1).rename("neg"))

    return (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED").filterBounds(area).filterDate(ini, fim)
            .linkCollection(ee.ImageCollection("GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED"), ["cs_cdf"]).map(prep))


def imagem_entrada(resex):
    """Uma imagem com tudo o que a análise usa. dNBR em milésimos, reflectância na escala original."""
    ee = _ee()
    area, B = resex.geometry(), ["B4", "B8A", "B12"]
    ref = colecao(area, *REF, B).median()
    meses = []
    for m in MESES:
        c = colecao(area, *periodo(m), B).qualityMosaic("neg")     # menor NBR do mês
        d = ref.select("NBR").subtract(c.select("NBR")).rename("dnbr")
        meses.append(c.select(B, ["b4_pos", "b8a_pos", "b12_pos"]).addBands(d).addBands(ee.Image.constant(m).rename("mes").toFloat()))
    pico = ee.ImageCollection(meses).qualityMosaic("dnbr")                          # mês de maior perda
    p25 = (colecao(area, f"{ANO}-{MESES[0]:02d}-01", FIM, B).select("NBR")
           .reduce(ee.Reducer.percentile([25])).rename("p25"))                      # perda que dura no tempo
    floresta = ee.ImageCollection("ESA/WorldCover/v200").first().select("Map").eq(10)
    dentro = ee.Image.constant(0).paint(resex, 1)
    img = ee.Image.cat([
        pico.select("dnbr").multiply(1000), ref.select("NBR").subtract(p25).multiply(1000).rename("dnbr_p25"),
        ref.select("NBR").multiply(1000).rename("nbr_pre"), ref.select(B, ["b4_pre", "b8a_pre", "b12_pre"]),
        pico.select(["b4_pos", "b8a_pos", "b12_pos", "mes"]), floresta.rename("floresta"), dentro.rename("dentro")])
    return img.select(BANDAS).round().clamp(-32000, 32000).unmask(VAZIO).toInt16()


def _pixels(img, x0, y0, lado, passo, tentativas=5):
    ee = _ee()
    pedido = {"expression": img, "fileFormat": "NUMPY_NDARRAY", "grid": {
        "dimensions": {"width": lado, "height": lado}, "crsCode": CRS,
        "affineTransform": {"scaleX": passo, "shearX": 0, "translateX": x0, "shearY": 0, "scaleY": -passo, "translateY": y0}}}
    for i in range(tentativas):
        try:
            return ee.data.computePixels(pedido)
        except Exception as e:
            if i == tentativas - 1:
                raise
            time.sleep(5 * 2 ** i)


def baixar_entrada(resex, lado=512, paralelos=8):
    """Baixa a imagem de entrada em quadros. Devolve (matriz [banda, linha, coluna], x0, y0)."""
    ee = _ee()
    cx = np.array(resex.geometry().bounds(100, CRS).coordinates().getInfo()[0])
    q = lado * PASSO
    x0, y0 = math.floor(cx[:, 0].min() / PASSO) * PASSO, math.ceil(cx[:, 1].max() / PASSO) * PASSO
    nx, ny = math.ceil((cx[:, 0].max() - x0) / q), math.ceil((y0 - cx[:, 1].min()) / q)
    quadros = [(i, j) for j in range(ny) for i in range(nx)]
    ret = lambda i, j: ee.Feature(ee.Geometry.Rectangle([x0 + i * q, y0 - (j + 1) * q, x0 + (i + 1) * q, y0 - j * q], CRS, False), {"i": i, "j": j})
    toca = ee.FeatureCollection([ret(*k) for k in quadros]).filterBounds(resex.geometry(100))
    uteis = {(int(f["properties"]["i"]), int(f["properties"]["j"])) for f in toca.getInfo()["features"]}
    img = imagem_entrada(resex)
    M = np.full((len(BANDAS), ny * lado, nx * lado), VAZIO, dtype=np.int16)
    feitos, t0 = [0], time.time()

    def um(k):
        i, j = k
        a = _pixels(img, x0 + i * q, y0 - j * q, lado, PASSO)
        for b, n in enumerate(BANDAS):
            M[b, j * lado:(j + 1) * lado, i * lado:(i + 1) * lado] = a[n]
        feitos[0] += 1
        print(f"\rQuadro {feitos[0]} de {len(uteis)} ({time.time() - t0:.0f} s)", end="", flush=True)

    with ThreadPoolExecutor(paralelos) as ex:
        list(ex.map(um, sorted(uteis)))
    print()
    return M, x0, y0


def valido(M):
    return (M[BANDAS.index("dentro")] == 1) & (M[:BANDAS.index("mes") + 1] != VAZIO).all(0)


# ---------- recortes para a classificação visual ----------
PERIODOS = [("antes", *REF)] + [(NOMES_MES[m], *periodo(m)) for m in MESES]


def imagem_recortes(resex):
    """Mediana de cada período. Não usa o dNBR, para a classificação não copiar o mapa."""
    ee = _ee()
    B, area = ["B2", "B3", "B4", "B8A", "B12"], resex.geometry()
    return ee.Image.cat([colecao(area, a, b, B).select(B).median().rename([f"{n}_{x}" for x in B]) for n, a, b in PERIODOS]).unmask(-1).toInt16()


def recorte(img, x, y, lado=96):
    """Imagem com 6 colunas (períodos) e 2 linhas (falsa-cor, cor natural). O ponto fica no centro de cada quadro."""
    from PIL import Image
    a = _pixels(img, x - lado * 5, y + lado * 5, lado, 10)
    linhas = []
    for bandas, mx in ((("B12", "B8A", "B4"), (3500, 4500, 2000)), (("B4", "B3", "B2"), (2000, 1800, 1600))):
        col = []
        for n, *_ in PERIODOS:
            v = np.stack([a[f"{n}_{b}"].astype(float) for b in bandas], -1)
            rgb = (np.clip(v / np.array(mx), 0, 1) ** 0.8 * 255).astype(np.uint8)
            rgb[(v < 0).any(-1)] = 128                      # cinza: sem imagem limpa ou água
            col.append(rgb)
        linhas.append(np.concatenate(col, 1))
    return Image.fromarray(np.concatenate(linhas, 0))
