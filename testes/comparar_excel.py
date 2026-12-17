"""Compara o classificador com a planilha original, recalculada pelo LibreOffice.

Uso: python3 testes/comparar_excel.py <planilha.xlsx> [quantidade de casos]
Precisa do LibreOffice (soffice) e do node. A planilha não fica no repositório.
Gera combinações aleatórias de marcações, preenche a aba Checklist, recalcula e compara
"Lista de defeitos" (G1) e "Classificação" (G4) com o resultado do classificador.
"""
import json
import pathlib
import random
import subprocess
import sys
import tempfile

import openpyxl

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from cqr.importar import ler_planilha  # noqa: E402
# grupo -> coluna da caixa de marcar na aba Checklist
COLUNA = {"acabamento": "A", "ponta": "C", "retrabalho": "E", "corrigir_cota": "G", "defeitos": "I", "refugo_cota": "K"}
LETRAS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def sortear(dados, rnd):
    sel = {"limpeza": rnd.random() < 0.08, "termos": {}, "cotas": {}, "reclass": ""}
    densidade = rnd.choice([0.0, 0.03, 0.08, 0.2])
    for g in dados["grupos"]:
        if g["tipo"] == "cotas":
            marc = {l: True for l in LETRAS if rnd.random() < densidade}
            if marc:
                sel["cotas"][g["id"]] = marc
        else:
            for t in g["termos"]:
                if rnd.random() < densidade:
                    sel["termos"][t["id"]] = True
    if rnd.random() < 0.25:
        sel["reclass"] = rnd.choice(["XY.123.45", "xy.123.45", "AB.1.2", "x9"])
    return sel


def main():
    planilha = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    dados = ler_planilha(planilha)
    rnd = random.Random(42)
    casos = [sortear(dados, rnd) for _ in range(n)]
    casos.insert(0, {"limpeza": False, "termos": {}, "cotas": {}, "reclass": ""})  # nada marcado
    casos.insert(1, {"limpeza": False, "termos": {}, "cotas": {}, "reclass": "XY.123.45"})  # só reclassificação
    casos.insert(2, {"limpeza": False, "termos": {}, "cotas": {"corrigir_cota": {"B": True}}, "reclass": ""})  # uma cota
    esperado = json.loads(subprocess.run(["node", str(RAIZ / "testes/montar_casos.js")], input=json.dumps(
        {"dados": dados, "casos": casos}), capture_output=True, text=True, check=True).stdout)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        entradas = []
        for i, sel in enumerate(casos):
            wb = openpyxl.load_workbook(planilha)
            ws = wb["Checklist"]
            ws["E4"] = bool(sel["limpeza"])
            ws["A4"] = sel["reclass"] or None
            for g in dados["grupos"]:
                col = COLUNA[g["id"]]
                if g["tipo"] == "cotas":
                    for k, l in enumerate(LETRAS):
                        ws[f"{col}{6 + k}"] = bool(sel["cotas"].get(g["id"], {}).get(l))
                else:
                    for k, t in enumerate(g["termos"]):
                        ws[f"{col}{6 + k}"] = bool(sel["termos"].get(t["id"]))
            p = tmp / f"caso{i:03d}.xlsx"
            wb.save(p)
            entradas.append(p)
        saida = tmp / "out"
        subprocess.run(["soffice", "--headless", "--calc", "--convert-to", "xlsx", "--outdir", str(saida)]
                       + [str(p) for p in entradas], capture_output=True, check=True, timeout=600)
        falhas = 0
        for i, p in enumerate(entradas):
            ws = openpyxl.load_workbook(saida / p.name, data_only=True)["Checklist"]
            excel = {"texto": ws["G1"].value, "classe": ws["G4"].value}
            if excel != esperado[i]:
                falhas += 1
                print(f"caso {i}: planilha={excel!r}\n        classificador={esperado[i]!r}")
        for i in (0, 1, 2, 5, 9):
            print("exemplo:", esperado[i])
        print(f"{len(casos)} casos comparados, {falhas} diferença(s)")
        sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
