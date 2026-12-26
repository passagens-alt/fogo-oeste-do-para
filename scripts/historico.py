"""Monta dados/historico.csv: focos do satélite de referência por dia e município, desde 2003.

Roda uma vez por semana. Só baixa o que ainda falta.
"""
import csv
from collections import Counter
from datetime import date, timedelta
from comum import DADOS, INPE, baixar, focos_para

ARQ = DADOS / "historico.csv"


def ler():
    if not ARQ.exists():
        return Counter(), set()
    c, meses = Counter(), set()
    with ARQ.open(encoding="utf-8") as f:
        for l in csv.DictReader(f):
            if l["municipio"] == "#MES":          # marca de mês já processado
                meses.add(l["data"])
            else:
                c[(l["data"], l["municipio"])] = int(l["focos"])
    return c, meses


def main(ano_inicial=2003):
    c, feitos = ler()
    hoje = date.today()
    limite = (hoje.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")   # último mês completo
    for ano in range(ano_inicial, hoje.year + 1):
        falta = [f"{ano}-{m:02d}" for m in range(1, 13) if f"{ano}-{m:02d}" <= limite and f"{ano}-{m:02d}" not in feitos]
        if not falta:
            continue
        if len(falta) == 12:
            z = baixar(f"{INPE}/anual/EstadosBr_sat_ref/PA/focos_br_pa_ref_{ano}.zip")
            if z:
                for d, m, *_ in focos_para(z, so_referencia=True):
                    c[(d, m)] += 1
                feitos.update(falta)
                print(ano, "anual ok")
                continue
        for mes in falta:
            nome = f"{INPE}/mensal/Brasil/focos_mensal_br_{mes.replace('-', '')}"
            z = baixar(nome + ".zip") or baixar(nome + ".csv")
            if not z:
                print("AVISO: mês sem arquivo no INPE:", mes)
                continue
            for d, m, *_ in focos_para(z, so_referencia=True):
                if d.startswith(mes):
                    c[(d, m)] += 1
            feitos.add(mes)
            print(mes, "mensal ok")
    DADOS.mkdir(exist_ok=True)
    with ARQ.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["data", "municipio", "focos"])
        w.writerows([m, "#MES", 0] for m in sorted(feitos))
        w.writerows([d, m, n] for (d, m), n in sorted(c.items()))


if __name__ == "__main__":
    main()
