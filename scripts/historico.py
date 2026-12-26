"""Monta dados/historico.csv: focos do satélite de referência por dia e município, desde 2003.

Roda uma vez por semana. Só baixa o que ainda falta.
"""
import csv
from collections import Counter
from datetime import date, timedelta
from comum import DADOS, INPE, RedeIndisponivel, baixar, focos_para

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


def salvar(c, feitos):
    DADOS.mkdir(exist_ok=True)
    tmp = ARQ.with_suffix(".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["data", "municipio", "focos"])
        w.writerows([m, "#MES", 0] for m in sorted(feitos))
        w.writerows([d, m, n] for (d, m), n in sorted(c.items()))
    tmp.replace(ARQ)


def main(ano_inicial=2003):
    c, feitos = ler()
    try:
        completar(c, feitos, ano_inicial)
    except RedeIndisponivel as e:             # guarda o que já veio; o resto fica para a próxima rodada
        print("AVISO:", e)
    if not feitos:
        raise SystemExit("O INPE não respondeu e não há histórico salvo.")
    salvar(c, feitos)
    print("Histórico:", min(feitos), "a", max(feitos), "|", len(feitos), "meses |", sum(c.values()), "focos")


def completar(c, feitos, ano_inicial):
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


if __name__ == "__main__":
    main()
