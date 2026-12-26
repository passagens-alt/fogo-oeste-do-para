"""Gera as imagens de antes e depois da maior cicatriz da Resex, com Sentinel-2 aberto (AWS / Element 84).

Rode à mão, pela ação "Imagens de antes e depois". Fonte: Copernicus Sentinel-2.
"""
import json, sys, urllib.request
from pathlib import Path
import numpy as np
import rasterio
from PIL import Image
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT
from rasterio.transform import from_origin
from shapely.geometry import shape

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "imagens"
CRS, L, A = "EPSG:32721", 1440, 810
PERIODOS = {"antes": ("2026-06-01", "2026-07-31"), "outubro": ("2026-10-10", "2026-11-05"),
            "novembro": ("2026-11-05", "2026-12-01"), "dezembro": ("2026-12-01", "2026-12-24")}


def buscar(lon, lat, ini, fim):
    corpo = {"collections": ["sentinel-2-l2a"], "limit": 60, "datetime": f"{ini}T00:00:00Z/{fim}T23:59:59Z",
             "intersects": {"type": "Point", "coordinates": [lon, lat]}, "query": {"eo:cloud_cover": {"lt": 85}}}
    req = urllib.request.Request("https://earth-search.aws.element84.com/v1/search", json.dumps(corpo).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=90))["features"]


def ler(href, tr, metodo=Resampling.bilinear):
    with rasterio.open(href) as f, WarpedVRT(f, crs=CRS, transform=tr, width=L, height=A, resampling=metodo) as v:
        return v.read(1)


def main():
    g = json.loads((RAIZ / "dados/area_queimada_resex.geojson").read_text(encoding="utf-8"))["features"]
    maior = max(g, key=lambda f: f["properties"]["area_ha"])
    c = shape(maior["geometry"]).centroid
    print("maior mancha:", maior["properties"], c)
    x, y = Transformer.from_crs(4326, CRS, always_xy=True).transform(c.x, c.y)
    tr = from_origin(x - L * 5, y + A * 5, 10, 10)
    SAIDA.mkdir(exist_ok=True)
    info = {"centro": [round(c.x, 5), round(c.y, 5)], "metros_por_pixel": 10, "cenas": {}}
    for nome, (ini, fim) in PERIODOS.items():
        cand = []
        for it in buscar(c.x, c.y, ini, fim):
            try:
                scl = ler(it["assets"]["scl"]["href"], tr, Resampling.nearest)
            except Exception as e:
                print("sem scl", it["id"], e); continue
            cand.append((float(np.isin(scl, (4, 5, 6, 7, 11)).mean()), it, scl))
        cand.sort(key=lambda t: -t[0])
        print(nome, [(t[1]["id"], round(t[0], 2)) for t in cand[:5]])
        if not cand:
            continue
        pilha = {b: [] for b in ("red", "green", "blue", "nir08", "swir22")}
        for limpo, it, scl in cand[:3]:
            ruim = ~np.isin(scl, (4, 5, 6, 7, 11))
            for b in pilha:
                v = ler(it["assets"][b]["href"], tr).astype(np.float32)
                r = v * 1e-4   # o Element 84 já aplicou o deslocamento de -1000 nos arquivos
                if not it["properties"].get("earthsearch:boa_offset_applied", True):
                    r -= .1
                r[(v == 0) | ruim] = np.nan
                pilha[b].append(r)
        m = {}
        for b, vs in pilha.items():
            med = np.nanmedian(np.stack(vs), 0)
            m[b] = np.where(np.isnan(med), np.nanmedian(med), med)
        for tipo, bandas, mx in (("natural", ("red", "green", "blue"), (.17, .155, .13)), ("fogo", ("swir22", "nir08", "red"), (.35, .45, .20))):
            q = np.stack([np.clip(m[b] / k, 0, 1) ** .75 for b, k in zip(bandas, mx)], -1)
            Image.fromarray((q * 255).astype(np.uint8)).save(SAIDA / f"resex_{nome}_{tipo}.webp", quality=84, method=6)
        info["cenas"][nome] = [t[1]["properties"]["datetime"][:10] for t in cand[:3]]
        print(nome, info["cenas"][nome], {b: round(float(np.median(v)), 4) for b, v in m.items()})
    (SAIDA / "info.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
