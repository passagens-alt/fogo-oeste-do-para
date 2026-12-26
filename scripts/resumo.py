"""Gera dados/resumo.json: a série histórica do Pará usada nos gráficos (satélite de referência do INPE)."""
import csv
from collections import Counter
from comum import DADOS, gravar
import historico

ANO = 2026


def main():
    hist, meses = historico.ler()
    dia = Counter()
    for (d, _), n in hist.items():
        dia[d] += n
    rec, dias_rec = Counter(), set()
    with (DADOS / "recente.csv").open(encoding="utf-8") as f:
        for l in csv.DictReader(f):
            if l["municipio"] == "#DIA":
                dias_rec.add(l["data"])
            else:
                rec[l["data"]] += int(l["ref"])
    # meses que o histórico ainda não tem vêm da rotina diária
    for d in dias_rec:
        if d[:4] == str(ANO) and d[:7] not in meses:
            dia[d] = rec[d]
    ate = max(d for d in set(dia) | dias_rec if d[:4] == str(ANO))
    anos = [a for a in range(2003, ANO + 1) if a == ANO or all(f"{a}-{m:02d}" in meses for m in range(1, 13))]
    soma = lambda ini, fim: sum(n for d, n in dia.items() if ini <= d <= fim)
    saida = {"ate": ate, "anos": [[a, soma(f"{a}-01-01", f"{a}-12-31"), soma(f"{a}-11-01", f"{a}-11-30")] for a in anos], "meses": []}
    ant = [a for a in anos if a < ANO]
    for m in range(1, 13):
        ini = f"{m:02d}-01"
        if f"{ANO}-{ini}" > ate:
            break
        fim = min(f"{m:02d}-31", ate[5:])
        saida["meses"].append([m, soma(f"{ANO}-{ini}", f"{ANO}-{fim}"), round(sum(soma(f"{a}-{ini}", f"{a}-{fim}") for a in ant) / len(ant))])
    gravar("resumo.json", saida)


if __name__ == "__main__":
    main()
