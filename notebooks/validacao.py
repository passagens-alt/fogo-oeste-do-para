"""Sorteio, comparação de métodos, exatidão e polígonos. Não precisa do Earth Engine."""
import numpy as np
import pandas as pd

VAR_REDE = ["dnbr", "dnbr_p25", "nbr_pre", "b4_pre", "b8a_pre", "b12_pre", "b4_pos", "b8a_pos", "b12_pos", "floresta"]
CORTES_FLORESTA, CORTES_ABERTA = (150, 200, 300), (150, 300)      # dNBR em milésimos; só espalham os pontos
NOMES = {1: "floresta, dNBR até 0,15", 2: "floresta, 0,15 a 0,20", 3: "floresta, 0,20 a 0,30", 4: "floresta, acima de 0,30",
         5: "área aberta, dNBR até 0,15", 6: "área aberta, 0,15 a 0,30", 7: "área aberta, acima de 0,30"}
POR_ESTRATO = {1: 80, 2: 70, 3: 76, 4: 74, 5: 30, 6: 30, 7: 40}   # 400 pontos: metade calibra, metade valida


def estratos(dnbr, floresta, ok):
    e = np.where(floresta == 1, np.digitize(dnbr, CORTES_FLORESTA) + 1, np.digitize(dnbr, CORTES_ABERTA) + 5)
    return np.where(ok, e, 0).astype(np.uint8)


def sortear(E, por_estrato=POR_ESTRATO, semente=2026):
    """Sorteio aleatório estratificado, sem repetição. A ordem final também é sorteada."""
    rng, linhas = np.random.default_rng(semente), []
    for e, n in por_estrato.items():
        pos = np.flatnonzero(E == e)
        n = min(n, len(pos) // 2 * 2)
        for k, p in enumerate(rng.choice(pos, n, replace=False)):
            linhas.append((e, "calibracao" if k % 2 == 0 else "validacao", *np.unravel_index(p, E.shape)))
    d = pd.DataFrame(linhas, columns=["estrato", "conjunto", "linha", "coluna"]).sample(frac=1, random_state=semente).reset_index(drop=True)
    d.insert(0, "id", np.arange(1, len(d) + 1))
    return d


def pesos(d, pixels):
    """Quantos pixels da Resex cada ponto representa."""
    n = d.groupby("estrato").size()
    return d["estrato"].map(lambda e: pixels[e] / n[e]).to_numpy(float)


def f1(y, p, w):
    vp, fp, fn = (w * (p & y)).sum(), (w * (p & ~y)).sum(), (w * (~p & y)).sum()
    return 2 * vp / (2 * vp + fp + fn) if vp else 0.0


class Limiar:
    """Um limiar de dNBR para floresta e outro para área aberta."""
    nome = "limiares por cobertura"

    def ajustar(self, d, y, w):
        self.t = {}
        for c in (0, 1):
            s = (d["floresta"] == c).to_numpy()
            x = d["dnbr"].to_numpy()[s]
            cand = np.arange(60, 700, 10)
            nota = [f1(y[s], x >= t, w[s]) for t in cand]
            self.t[c] = int(np.median(cand[np.isclose(nota, max(nota))])) if y[s].any() else 32767
        return self

    def prever(self, d):
        return np.asarray(d["dnbr"]) >= np.where(np.asarray(d["floresta"]) == 1, self.t[1], self.t[0])


class Rede:
    """Rede neural pequena. Média de 7 redes, para o resultado não depender de um sorteio."""
    nome = "rede neural"

    def ajustar(self, d, y, w):
        from sklearn.neural_network import MLPClassifier
        X = d[VAR_REDE].to_numpy(float)
        self.mu, self.sd = X.mean(0), X.std(0) + 1e-6
        self.redes = [MLPClassifier((6,), alpha=3.0, solver="lbfgs", max_iter=800, random_state=i).fit((X - self.mu) / self.sd, y) for i in range(7)]
        p = self.prob(X)
        cand = np.arange(0.1, 0.96, 0.05)
        nota = [f1(y, p >= t, w) for t in cand]
        self.corte = float(np.median(cand[np.isclose(nota, max(nota))]))
        return self

    def prob(self, X):
        Z = (np.asarray(X, float) - self.mu) / self.sd
        return np.mean([r.predict_proba(Z)[:, 1] for r in self.redes], 0)

    def prever(self, d):
        return self.prob(np.stack([np.asarray(d[v], float) for v in VAR_REDE], -1)) >= self.corte


GANHO_MINIMO = 0.03     # regra fixada antes de ver as respostas: a rede só é escolhida se ganhar por esta margem


def comparar(d, y, w, repeticoes=10):
    """Validação cruzada só na calibração. O conjunto de validação não participa da escolha."""
    from sklearn.model_selection import StratifiedKFold
    notas = {M: [] for M in (Limiar, Rede)}
    chave = d["estrato"].astype(str) + y.astype(str)
    chave = chave.where(chave.map(chave.value_counts()) >= 5, "raro")
    for r in range(repeticoes):
        P = {M: np.zeros(len(d), bool) for M in notas}
        for tr, te in StratifiedKFold(5, shuffle=True, random_state=r).split(d, chave):
            for M in notas:
                P[M][te] = M().ajustar(d.iloc[tr], y[tr], w[tr]).prever(d.iloc[te])
        for M in notas:
            notas[M].append(f1(y, P[M], w))
    m = {M: float(np.mean(v)) for M, v in notas.items()}
    return (Rede if m[Rede] - m[Limiar] >= GANHO_MINIMO else Limiar), {M.nome: round(v, 3) for M, v in m.items()}


def exatidao(d, y, p, pixels, ha_pixel=0.04, n_boot=4000, semente=1):
    """Exatidão e área queimada corrigida, com intervalo de 95% (reamostragem dentro de cada estrato)."""
    def conta(i):
        e = d["estrato"].to_numpy()[i]
        w = np.array([pixels[k] for k in e], float) / pd.Series(e).map(pd.Series(e).value_counts()).to_numpy()
        Y, P = y[i], p[i]
        vp = (w * (P & Y)).sum()
        div = lambda a, b: a / b if b > 0 else np.nan
        return [div((w * (P == Y)).sum(), w.sum()), div(vp, (w * P).sum()), div(vp, (w * Y).sum()), f1(Y, P, w), (w * Y).sum() * ha_pixel]
    rng = np.random.default_rng(semente)
    grupos = [np.flatnonzero(d["estrato"].to_numpy() == e) for e in sorted(d["estrato"].unique())]
    b = np.array([conta(np.concatenate([rng.choice(g, len(g)) for g in grupos])) for _ in range(n_boot)])
    lo, hi = np.nanpercentile(b, [2.5, 97.5], axis=0)
    nomes = ["exatidão global", "acerto do que foi marcado como queimado", "parte do queimado que foi encontrada", "F1", "área queimada estimada (ha)"]
    return pd.DataFrame({"medida": nomes, "valor": conta(np.arange(len(d))), "mínimo (95%)": lo, "máximo (95%)": hi})


def juntar_meses(limpo, mes, px):
    """Tira o ruído de mês dentro de cada mancha: vale o mês mais comum em volta (100 m), e pedaços pequenos são absorvidos."""
    from rasterio.features import sieve
    from scipy.ndimage import label, uniform_filter
    valores = [m for m in np.unique(mes[limpo]) if m > 0]
    if not valores:
        return np.zeros(mes.shape, np.int16)
    votos = np.stack([uniform_filter(((mes == m) & limpo).astype(np.float32), 5) for m in valores])
    r = np.where(limpo, np.array(valores)[votos.argmax(0)], 0).astype(np.int16)
    r = np.where(limpo, sieve(r, px, mask=limpo.astype(np.uint8), connectivity=8), 0).astype(np.int16)
    # pedaço que continua pequeno: recebe o mês mais comum da mancha inteira
    mancha, n = label(limpo, np.ones((3, 3)))
    conta = np.stack([np.bincount(mancha[r == m], minlength=n + 1) for m in valores])
    comum = np.array(valores)[conta.argmax(0)]
    for m in valores:
        ped, k = label(r == m, np.ones((3, 3)))
        peq = np.bincount(ped.ravel(), minlength=k + 1) < px
        peq[0] = False
        r = np.where(peq[ped], comum[mancha], r)
    return r.astype(np.int16)


def poligonos(mapa, mes, x0, y0, crs="EPSG:32721", passo=20, min_ha=0.5):
    """Transforma o mapa em polígonos por mês. Manchas menores que min_ha saem."""
    from rasterio.features import shapes, sieve
    from rasterio.transform import from_origin
    from rasterio.warp import transform_geom
    from shapely import make_valid
    from shapely.geometry import mapping, shape
    px = int(np.ceil(min_ha * 1e4 / passo ** 2))
    limpo = sieve(mapa.astype(np.uint8), px, connectivity=8).astype(bool) & mapa
    r = juntar_meses(limpo, mes, px)
    tr, saida = from_origin(x0, y0, passo, passo), []
    for g, v in shapes(r, mask=limpo, connectivity=8, transform=tr):
        s = shape(g)
        geo = mapping(make_valid(s.simplify(10, preserve_topology=True)))      # manchas que se tocam no canto
        saida.append({"type": "Feature", "properties": {"mes": int(v), "area_ha": round(s.area / 1e4, 2)},
                      "geometry": transform_geom(crs, "EPSG:4326", geo, precision=5)})
    return {"type": "FeatureCollection", "features": saida}, limpo


def ler_respostas(arq, pontos):
    """Une as respostas aos pontos. O mês é o primeiro em que a cicatriz aparece."""
    r = pd.read_csv(arq).drop_duplicates("id", keep="last")
    d = pontos.merge(r[["id", "resposta"]], on="id", how="inner")
    ruins = set(d["resposta"]) - {"nao", "ago", "set", "out", "nov", "dez", "nao_sei"}
    if ruins:
        raise ValueError(f"Respostas desconhecidas: {ruins}")
    return d
