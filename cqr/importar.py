"""Carga da lista de defeitos: da planilha "Padronização de comentários CQR" ou de um Classificador CQR antigo (.html)."""
import datetime
import json
import pathlib
import re

# coluna da aba Checklist -> grupo do classificador (na ordem em que o texto é montado)
GRUPOS = [
    ("B", "acabamento", "Acabamento", "B", "termos"),
    ("D", "ponta", "Ponta e ajustes", "B", "termos"),
    ("F", "retrabalho", "Retrabalho", "C", "termos"),
    ("H", "corrigir_cota", "Corrigir cota", "C", "cotas"),
    ("J", "defeitos", "Defeitos", "D", "termos"),
    ("L", "refugo_cota", "Refugo de cota", "D", "cotas"),
]
MODELOS = {"corrigir_cota": "CORRIGIR COTA {L}", "refugo_cota": "COTA {L} REFUGADA"}
TEXTOS = {"ok": "OK", "limpeza": "LIMPEZA", "reclass": "RECLASSIFICADO COMO {C}"}


def ler_planilha(arquivo, rev=None):
    import openpyxl
    if rev is None:
        m = re.search(r"rev\s*(\d+)", pathlib.Path(arquivo).stem, re.I)
        rev = int(m.group(1)) if m else 1
    wb = openpyxl.load_workbook(arquivo)
    if "Checklist" not in wb.sheetnames:
        raise ValueError("A planilha não tem a aba Checklist.")
    ws = wb["Checklist"]
    grupos, n = [], 0
    for col, gid, nome, classe, tipo in GRUPOS:
        g = {"id": gid, "nome": nome, "classe": classe, "tipo": tipo}
        if tipo == "cotas":
            g["modelo"] = MODELOS[gid]
        else:
            g["termos"] = []
            for r in range(6, 32):
                v = ws[f"{col}{r}"].value
                if isinstance(v, str) and v.strip():
                    n += 1
                    g["termos"].append({"id": f"t{n}", "texto": " ".join(v.split()).upper(), "ativo": True})
        grupos.append(g)
    if not n:
        raise ValueError("Nenhum termo encontrado na aba Checklist.")
    hoje = datetime.date.today().isoformat()
    return {"formato": 1, "rev": rev, "data": hoje,
            "historico": [{"rev": rev, "data": hoje, "nota": f"Carga inicial a partir da planilha rev{rev}"}],
            "textos": dict(TEXTOS), "grupos": grupos}


def ler_html(arquivo):
    texto = pathlib.Path(arquivo).read_text(encoding="utf-8")
    m = re.search(r'<script id="dados-cqr" type="application/json">([\s\S]*?)</script>', texto)
    if not m:
        raise ValueError("O arquivo não é um Classificador CQR.")
    return json.loads(m.group(1))


def importar(arquivo):
    suf = pathlib.Path(arquivo).suffix.lower()
    if suf in (".xlsx", ".xlsm"):
        dados = ler_planilha(arquivo)
    elif suf in (".html", ".htm"):
        dados = ler_html(arquivo)
    elif suf == ".json":
        dados = json.loads(pathlib.Path(arquivo).read_text(encoding="utf-8"))
    else:
        raise ValueError("Escolha a planilha (.xlsx), um Classificador CQR antigo (.html) ou uma lista (.json).")
    if not isinstance(dados, dict) or "grupos" not in dados or "textos" not in dados:
        raise ValueError("O arquivo não tem uma lista de defeitos.")
    return dados
