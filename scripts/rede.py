"""Rede neural que estima os focos dos próximos 7 dias em cada município.

Regras definidas antes de ver o resultado:
- treino até 2021, validação em 2022 e 2023, teste de 2024 em diante, sem sorteio;
- comparação com métodos simples: repetir os últimos 7 dias, média histórica da época, e a média dos dois;
- a previsão só aparece no site se a rede errar menos que o MELHOR método simples no teste.
"""
from datetime import date, datetime, timedelta, timezone
import json
import numpy as np
from sklearn.neural_network import MLPRegressor
from comum import DADOS, gravar, municipios
from historico import ler

H, MIN_JANELA = 7, 30


def matriz():
    c, meses = ler()
    if not meses:
        raise SystemExit("Rode historico.py antes.")
    nomes = list(municipios())
    idx = {n: i for i, n in enumerate(nomes)}
    ini = date.fromisoformat(min(meses) + "-01")
    ult = ini
    while (prox := (ult.replace(day=28) + timedelta(days=4)).replace(day=1)).strftime("%Y-%m") in meses:
        ult = prox                            # para no primeiro mês que faltar: ausência de dado não é zero foco
    fim = (ult.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    X = np.zeros(((fim - ini).days + 1, len(nomes)), dtype=np.float32)
    for (d, m), n in c.items():
        k = (date.fromisoformat(d) - ini).days
        if m in idx and 0 <= k < len(X):
            X[k, idx[m]] = n
    return X, ini, nomes


def climatologia(X, ini, ate_ano):
    """Média de focos em 7 dias por município e dia do ano, só com anos até `ate_ano`."""
    doy = np.array([min((ini + timedelta(days=i)).timetuple().tm_yday, 365) - 1 for i in range(len(X))])
    usa = np.array([(ini + timedelta(days=i)).year <= ate_ano for i in range(len(X))])
    dia = np.zeros((365, X.shape[1]), dtype=np.float32)
    for d in range(365):
        s = usa & (doy == d)
        if s.any():
            dia[d] = X[s].mean(0)
    ext = np.vstack([dia, dia[:30]])
    ext = np.vstack([dia[-15:], ext])
    suave = np.stack([ext[d:d + 31].mean(0) for d in range(365)])       # janela de 31 dias
    ciclo = np.vstack([suave, suave[:H]])
    return np.stack([ciclo[d:d + H].sum(0) for d in range(365)])


def variaveis(X, ini, clima, t):
    """Entradas disponíveis ao fim do dia t. Nada do futuro entra aqui."""
    s = lambda n: X[t - n + 1:t + 1].sum(0)
    prox = ini + timedelta(days=t + 1)
    d = min(prox.timetuple().tm_yday, 365) - 1
    ang = 2 * np.pi * d / 365
    est7, est30 = s(7).sum(), s(30).sum()
    um = np.ones(X.shape[1])
    return np.stack([np.log1p(s(3)), np.log1p(s(7)), np.log1p(s(14)), np.log1p(s(30)), np.log1p(clima[d]),
                     np.log1p(est7) * um, np.log1p(est30) * um, np.sin(ang) * um, np.cos(ang) * um], 1)


def montar(X, ini, clima, a0, a1, passo):
    F, Y, P, C, T = [], [], [], [], []
    for t in range(MIN_JANELA, len(X) - H, passo):
        ano_ini, ano_fim = (ini + timedelta(days=t + 1)).year, (ini + timedelta(days=t + H)).year
        if ano_ini < a0 or ano_fim > a1:
            continue
        d = min((ini + timedelta(days=t + 1)).timetuple().tm_yday, 365) - 1
        F.append(variaveis(X, ini, clima, t)); Y.append(X[t + 1:t + 1 + H].sum(0))
        P.append(X[t - 6:t + 1].sum(0)); C.append(clima[d]); T.append(t)
    return tuple(np.concatenate(v) for v in (F, Y, P, C)) + (len(T),)


def main():
    X, ini, nomes = matriz()
    ano_fim = (ini + timedelta(days=len(X) - 1)).year
    clima = climatologia(X, ini, 2021)
    Ftr, Ytr, *_ = montar(X, ini, clima, ini.year, 2021, 3)
    Fva, Yva, *_ = montar(X, ini, clima, 2022, 2023, 3)
    Fte, Yte, Pte, Cte, n_datas = montar(X, ini, clima, 2024, ano_fim, H)   # janelas sem sobreposição
    mu, sd = Ftr.mean(0), Ftr.std(0) + 1e-6
    rng = np.random.RandomState(42)
    sel = rng.permutation(len(Ftr))[:300_000]
    mae = lambda y, p: float(np.abs(y - p).mean())
    melhor = None
    for camadas in [(16,), (32, 16)]:
        for alfa in [1e-4, 1e-2]:
            m = MLPRegressor(hidden_layer_sizes=camadas, alpha=alfa, early_stopping=True, max_iter=60, random_state=42)
            m.fit((Ftr[sel] - mu) / sd, np.log1p(Ytr[sel]))
            e = mae(Yva, np.expm1(m.predict((Fva - mu) / sd)).clip(0))
            print(camadas, alfa, "MAE validação", round(e, 3))
            if melhor is None or e < melhor[0]:
                melhor = (e, camadas, alfa, m)
    _, camadas, alfa, m = melhor
    rede = np.expm1(m.predict((Fte - mu) / sd)).clip(0)
    met = {"rede neural": mae(Yte, rede), "repetir os últimos 7 dias": mae(Yte, Pte),
           "média histórica": mae(Yte, Cte), "média dos dois métodos simples": mae(Yte, (Pte + Cte) / 2)}
    simples = min(v for k, v in met.items() if k != "rede neural")
    # diferença por data, com intervalo por reamostragem de blocos de 8 semanas
    nm = len(nomes)
    ref = [Pte, Cte, (Pte + Cte) / 2][int(np.argmin([met["repetir os últimos 7 dias"], met["média histórica"], met["média dos dois métodos simples"]]))]
    dif = (np.abs(Yte - ref) - np.abs(Yte - rede)).reshape(n_datas, nm).mean(1)
    nb = max(1, n_datas // 8)
    bl = np.array_split(dif, nb)
    am = [np.concatenate([bl[i] for i in rng.randint(0, nb, nb)]).mean() for _ in range(2000)]
    ic = [float(np.percentile(am, q)) for q in (2.5, 97.5)]
    aprovada = met["rede neural"] < simples and ic[0] > 0
    gravar("rede.json", {
        "treinada_em": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "aprovada": bool(aprovada),
        "metricas": {k: round(v, 3) for k, v in met.items()}, "ganho_ic95": [round(x, 3) for x in ic],
        "teste": f"2024 a {ano_fim}", "semanas_teste": n_datas, "camadas": list(camadas), "alfa": alfa,
        "nomes": nomes, "mu": mu.tolist(), "sd": sd.tolist(), "clima": np.round(clima, 3).tolist(),
        "pesos": [np.round(w, 6).tolist() for w in m.coefs_], "vieses": [np.round(b, 6).tolist() for b in m.intercepts_]})
    print(json.dumps(met, ensure_ascii=False, indent=1), "aprovada:", aprovada, ic)


def prever(r, F):
    a = (F - np.array(r["mu"])) / np.array(r["sd"])
    for i, (w, b) in enumerate(zip(r["pesos"], r["vieses"])):
        a = a @ np.array(w) + np.array(b)
        if i < len(r["pesos"]) - 1:
            a = np.maximum(a, 0)
    return np.expm1(a[:, 0]).clip(0)


if __name__ == "__main__":
    main()
