"""Imprime o parágrafo "vX.YY: …" do README para as notas da versão. Uso: python ferramentas/notas.py v2.00"""
import pathlib
import re
import sys

versao = sys.argv[1].lstrip("vV")
texto = (pathlib.Path(__file__).resolve().parent.parent / "README.md").read_text(encoding="utf-8")
m = re.search(r"^v" + re.escape(versao) + r":.*?(?=^\s*$|^v\d+\.\d+:|\Z)", texto, re.M | re.S)
sys.stdout.reconfigure(encoding="utf-8")  # no Windows a saída padrão não é UTF-8
print(m.group(0).strip() if m else f"Versão {versao}")
