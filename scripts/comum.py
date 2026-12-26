"""Funções usadas por todas as rotinas."""
import csv, io, json, os, time, unicodedata, urllib.parse, urllib.request, zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DADOS = Path(os.environ.get("PASTA_DADOS", RAIZ / "dados"))
INPE = os.environ.get("INPE_BASE", "https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv")
REFERENCIA = "AQUA_M-T"                       # satélite de referência do INPE: compara anos
VIIRS = {"NOAA-20", "NOAA-21", "NPP-375", "NPP-375D"}   # mais detalhe: localiza os focos


def norm(s):
    s = unicodedata.normalize("NFD", (s or "").strip().upper())
    return " ".join("".join(c for c in s if unicodedata.category(c) != "Mn").replace("-", " ").replace("'", " ").split())


class RedeIndisponivel(RuntimeError):
    """O servidor não respondeu (diferente de "o arquivo não existe")."""


def baixar(url, tentativas=3, dados=None):
    """Baixa um endereço. Devolve None se o arquivo não existir (404)."""
    for i in range(tentativas):
        try:
            req = urllib.request.Request(url, data=dados, headers={"User-Agent": "fogo-oeste-do-para (projeto educativo)"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            erro = e
        except Exception as e:                # rede instável: tenta de novo
            erro = e
        if i < tentativas - 1:
            time.sleep(10 * (i + 1))
    raise RedeIndisponivel(f"Não consegui baixar {url}: {erro}")


def linhas_csv(conteudo):
    """Lê CSV puro ou dentro de zip, linha a linha."""
    if conteudo[:2] == b"PK":
        z = zipfile.ZipFile(io.BytesIO(conteudo))
        nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        fluxo = z.open(nome)
    else:
        fluxo = io.BytesIO(conteudo)
    yield from csv.DictReader(io.TextIOWrapper(fluxo, encoding="utf-8-sig", errors="replace"))


def campo(linha, *nomes):
    for n in nomes:
        if linha.get(n):
            return linha[n]
    return ""


def focos_para(conteudo, so_referencia=False):
    """Focos do Pará: (data, município normalizado, lat, lon, satélite)."""
    primeira = True
    for l in linhas_csv(conteudo):
        if primeira:
            primeira = False
            if not campo(l, "data_hora_gmt", "data_pas", "datahora") or "municipio" not in l:
                raise ValueError(f"O INPE mudou o formato do arquivo. Colunas: {list(l)}")
        if norm(l.get("estado")) != "PARA":
            continue
        sat = l.get("satelite") or REFERENCIA        # os anuais "ref" só têm o satélite de referência
        if so_referencia and sat != REFERENCIA:
            continue
        data = campo(l, "data_hora_gmt", "data_pas", "datahora")[:10].replace("/", "-")
        yield data, norm(l["municipio"]), float(l["lat"]), float(l["lon"]), sat


def municipios():
    g = json.loads((RAIZ / "dados" / "municipios_para.geojson").read_text(encoding="utf-8"))
    return {norm(f["properties"]["nome"]): f for f in g["features"]}


def gravar(nome, obj):
    DADOS.mkdir(exist_ok=True)
    tmp = DADOS / (nome + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(DADOS / nome)
