"""Rotina diária: gera dados/agora.json com focos, comparação histórica e locais próximos."""
import csv, json, math
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
import numpy as np
from comum import DADOS, INPE, REFERENCIA, VIIRS, RedeIndisponivel, baixar, focos_para, gravar, municipios
import historico

RAIO_KM, DIAS = 5, 30


def ler_recente():
    p = DADOS / "recente.csv"
    if not p.exists():
        return {}, set()
    r, dias = {}, set()
    with p.open(encoding="utf-8") as f:
        for l in csv.DictReader(f):
            if l["municipio"] == "#DIA":
                dias.add(l["data"])
            else:
                r[(l["data"], l["municipio"])] = [int(l["ref"]), int(l["viirs"])]
    return r, dias


def km(a, b, c, d):
    p = math.pi / 180
    h = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def main(hoje=None):
    hoje = hoje or datetime.now(timezone.utc).date()
    mun = municipios()
    rec, dias_ok = ler_recente()
    pontos, falhas, falhou_recente = [], 0, False
    # O INPE ainda completa os últimos dias: os 3 mais recentes são sempre baixados de novo.
    for i in range(DIAS, 0, -1):
        d = (hoje - timedelta(days=i)).isoformat()
        if d in dias_ok and i > 3:
            continue
        if falhas >= 2:                       # servidor fora do ar: não insiste nos outros dias
            falhou_recente = True
            break
        try:
            z = baixar(f"{INPE}/diario/Brasil/focos_diario_br_{d.replace('-', '')}.csv")
            falhas = 0
        except RedeIndisponivel as e:
            print("AVISO:", e)
            falhas += 1
            falhou_recente |= i <= 3
            continue
        if z is None:
            print("AVISO: sem arquivo do dia", d)
            continue
        for k in [k for k in rec if k[0] == d]:
            del rec[k]
        for _, m, la, lo, sat in focos_para(z):
            if m not in mun:
                continue
            v = rec.setdefault((d, m), [0, 0])
            if sat == REFERENCIA:
                v[0] += 1
            elif sat in VIIRS:
                v[1] += 1
                if i <= 3:
                    pontos.append((la, lo))
        dias_ok.add(d)
    if falhou_recente:                        # sem os pontos recentes, a lista de locais próximos sairia errada
        raise SystemExit("O INPE não respondeu para os últimos 3 dias. O arquivo anterior foi mantido.")
    if not dias_ok:
        raise SystemExit("Nenhum dia disponível. O arquivo anterior foi mantido.")
    corte = (hoje - timedelta(days=400)).isoformat()
    with (DADOS / "recente.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["data", "municipio", "ref", "viirs"])
        w.writerows([d, "#DIA", 0, 0] for d in sorted(dias_ok) if d >= corte)
        w.writerows([d, m, *v] for (d, m), v in sorted(rec.items()) if d >= corte)

    ate = max(dias_ok)
    fim = date.fromisoformat(ate)
    dias = [(fim - timedelta(days=i)).isoformat() for i in range(DIAS - 1, -1, -1)]
    faltam = [d for d in dias if d not in dias_ok]
    soma = lambda m, ds, j: sum(rec.get((d, m), (0, 0))[j] for d in ds)

    # comparação: mesmos 7 dias do ano, em cada ano do histórico
    hist, meses = historico.ler()
    anos = sorted({int(x[:4]) for x in meses if int(x[:4]) < fim.year})
    por_ano, anos_ok = defaultdict(lambda: defaultdict(int)), []
    for a in anos:
        try:
            f_a = fim.replace(year=a)
        except ValueError:
            f_a = date(a, 2, 28)
        js = [(f_a - timedelta(days=i)).isoformat() for i in range(7)]
        if all(j[:7] in meses for j in js):
            anos_ok.append(a)
            for j in js:
                for m in mun:
                    n = hist.get((j, m), 0)
                    if n:
                        por_ano[m][a] += n

    loc = json.loads((DADOS / "locais.json").read_text(encoding="utf-8")) if (DADOS / "locais.json").exists() else {"locais": [], "populacao": {}}
    grade = defaultdict(list)
    for la, lo in pontos:
        grade[(int(la * 10 // 1), int(lo * 10 // 1))].append((la, lo))
    perto = defaultdict(list)
    for tipo, nome, la, lo, m in loc["locais"]:
        gi, gj = int(la * 10 // 1), int(lo * 10 // 1)
        dmin = min((km(la, lo, *p) for x in (-1, 0, 1) for y in (-1, 0, 1) for p in grade.get((gi + x, gj + y), ())), default=99)
        if dmin <= RAIO_KM:
            perto[m].append([tipo, nome, round(dmin, 1)])

    prev, rede = {}, None
    if (DADOS / "rede.json").exists():
        import rede as R
        r = json.loads((DADOS / "rede.json").read_text(encoding="utf-8"))
        rede = {k: r[k] for k in ("aprovada", "metricas", "ganho_ic95", "teste", "semanas_teste", "treinada_em", "metricas_muito_fogo", "razao_soma", "limite")}
        if r["aprovada"] and not faltam and list(mun) == r["nomes"]:
            X = np.array([[rec.get((d, m), (0, 0))[0] for m in mun] for d in dias], dtype=float)
            v = R.prever(r, R.variaveis(X, date.fromisoformat(dias[0]), np.array(r["clima"]), len(X) - 1))
            prev = dict(zip(mun, np.round(v).astype(int).tolist()))

    saida = {}
    for m, f in mun.items():
        p = loc["populacao"].get(m)
        c = Counter(x[0] for x in perto[m])
        item = {"serie": [rec.get((d, m), (0, 0))[0] for d in dias], "ref7": soma(m, dias[-7:], 0),
                "ref7ant": soma(m, dias[-14:-7], 0), "viirs3": soma(m, dias[-3:], 1),
                "pop": p[1] if p else None, "perto": {k: c.get(k, 0) for k in ("comunidade", "escola", "saude")},
                "lista": sorted((x for x in perto[m] if x[1]), key=lambda x: x[2])[:12]}
        if len(anos_ok) >= 10:
            item["media7"] = round(sum(por_ano[m].values()) / len(anos_ok), 1)
        if m in prev:
            if item["ref7"] < rede["limite"]:
                item["prev7"] = prev[m]
            else:
                item["sem_prev"] = True
        saida[f["properties"]["nome"]] = item
    gravar("agora.json", {
        "atualizado": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "ate": ate, "dias": dias, "faltam": faltam,
        "raio_km": RAIO_KM, "anos_media": [anos_ok[0], anos_ok[-1]] if len(anos_ok) >= 10 else None,
        "tem_locais": bool(loc["locais"]), "rede": rede, "municipios": saida})
    print("agora.json até", ate, "| dias faltando:", len(faltam), "| pontos VIIRS 3 dias:", len(pontos))


if __name__ == "__main__":
    main()
