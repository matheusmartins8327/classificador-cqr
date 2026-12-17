"""Monta em build/ as telas que vão dentro dos programas e na pasta da rede.

Uso: python3 ferramentas/build.py
- build/classificador.html: tela das inspetoras (sem lista; o programa junta a lista da pasta da rede).
- build/editor.html: tela do editor.
- build/versao.json: versão do programa.
"""
import json
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from cqr import VERSAO  # noqa: E402


def ler(caminho):
    return (RAIZ / caminho).read_text(encoding="utf-8")


def trocar(texto, marca, valor):
    if texto.count(marca) != 1:
        raise SystemExit(f"marca {marca!r} deveria aparecer uma vez")
    return texto.replace(marca, valor)


def main():
    regras = ler("src/regras.js")
    classificador = trocar(ler("src/classificador.html"), "/*@REGRAS@*/", regras)
    for marca in ("@DADOS@", "/*@APP@*/"):
        if classificador.count(marca) != 1:
            raise SystemExit(f"a tela do classificador precisa de uma marca {marca}")
    editor = trocar(ler("src/editor.html"), "/*@REGRAS@*/", regras)
    build = RAIZ / "build"
    build.mkdir(exist_ok=True)
    (build / "classificador.html").write_text(classificador, encoding="utf-8")
    (build / "editor.html").write_text(editor, encoding="utf-8")
    (build / "versao.json").write_text(json.dumps({"versao": VERSAO}), encoding="utf-8")
    print(f"build/ gerado: versão {VERSAO}")


if __name__ == "__main__":
    main()
