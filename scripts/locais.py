"""Comunidades, escolas e unidades de saúde do OpenStreetMap, e população do Censo 2022 (IBGE)."""
import re, json, os, urllib.parse
from shapely.geometry import Point, shape
from shapely.strtree import STRtree
from comum import baixar, gravar, municipios, norm

OVERPASS = os.environ.get("OVERPASS", "https://overpass-api.de/api/interpreter")
IBGE = os.environ.get("IBGE", "https://servicodados.ibge.gov.br/api/v3/agregados/4714/periodos/2022/variaveis/93?localidades=N6[N3[15]]&view=flat")
# Moradias isoladas ficam de fora de propósito, para não expor casas de famílias.
CONSULTA = """[out:json][timeout:170];area["ISO3166-2"="BR-PA"]->.p;(
node["place"~"^(city|town|village|hamlet)$"]["name"](area.p);
nwr["amenity"~"^(school|hospital|clinic)$"](area.p););out center tags;"""
TIPO = {"school": "escola", "hospital": "saude", "clinic": "saude"}


def main():
    mun = municipios()
    chaves, formas = list(mun), [shape(f["geometry"]).buffer(0) for f in mun.values()]
    arvore = STRtree(formas)
    bruto = json.loads(baixar(OVERPASS, dados=urllib.parse.urlencode({"data": CONSULTA}).encode()))
    if bruto.get("remark"):
        raise RuntimeError("Consulta incompleta no OpenStreetMap: " + bruto["remark"])
    saida = []
    for e in bruto["elements"]:
        t, c = e.get("tags", {}), e.get("center", e)
        if "lat" not in c:
            continue
        tipo = TIPO.get(t.get("amenity")) or "comunidade"
        p = Point(c["lon"], c["lat"])
        dono = next((chaves[i] for i in arvore.query(p) if formas[i].intersects(p)), None)
        if dono:
            saida.append([tipo, t.get("name", ""), round(c["lat"], 4), round(c["lon"], 4), dono])
    if len(saida) < 100:
        raise RuntimeError(f"Poucos locais ({len(saida)}): resposta suspeita, mantendo os anteriores.")
    pop = {}
    for l in json.loads(baixar(IBGE))[1:]:
        pop[norm(re.sub(r"\s*(-\s*PA|\(PA\))\s*$", "", l["D1N"]))] = [l["D1C"], int(l["V"])]
    gravar("locais.json", {"locais": saida, "populacao": pop})
    print(len(saida), "locais;", len(pop), "municípios com população")


if __name__ == "__main__":
    main()
