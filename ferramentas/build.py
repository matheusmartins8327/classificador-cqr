"""Monta as telas e o pacote de código.

Uso: python3 ferramentas/build.py
- cqr/recursos/classificador.html e cqr/recursos/editor.html: telas (vão dentro dos .exe e do pacote de código).
- build/codigo-cqr.zip: o código que o botão "Carregar nova atualização" do editor publica na pasta da rede
  (cqr/, app_classificador.py, app_editor.py e versao.json). Não tem executável.
"""
import json
import pathlib
import sys
import zipfile

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from cqr import VERSAO  # noqa: E402


def ler(caminho):
    return (RAIZ / caminho).read_text(encoding="utf-8")


def trocar(texto, marca, valor):
    if texto.count(marca) != 1:
        raise SystemExit(f"marca {marca!r} deveria aparecer uma vez")
    return texto.replace(marca, valor)


def pacote_codigo(destino, versao=VERSAO):
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for arq in sorted((RAIZ / "cqr").rglob("*")):
            if arq.is_file() and "__pycache__" not in arq.parts and arq.suffix in (".py", ".html"):
                texto = arq.read_text(encoding="utf-8")
                if arq.name == "__init__.py" and arq.parent.name == "cqr":
                    texto = texto.replace(f'VERSAO = "{VERSAO}"', f'VERSAO = "{versao}"')
                z.writestr(arq.relative_to(RAIZ).as_posix(), texto)
        for nome in ("app_classificador.py", "app_editor.py"):
            z.write(RAIZ / nome, nome)
        z.writestr("versao.json", json.dumps({"versao": versao}))


def main():
    regras = ler("src/regras.js")
    classificador = trocar(ler("src/classificador.html"), "/*@REGRAS@*/", regras)
    for marca in ("@DADOS@", "/*@APP@*/"):
        if classificador.count(marca) != 1:
            raise SystemExit(f"a tela do classificador precisa de uma marca {marca}")
    editor = trocar(ler("src/editor.html"), "/*@REGRAS@*/", regras)
    recursos = RAIZ / "cqr" / "recursos"
    recursos.mkdir(exist_ok=True)
    (recursos / "classificador.html").write_text(classificador, encoding="utf-8")
    (recursos / "editor.html").write_text(editor, encoding="utf-8")
    build = RAIZ / "build"
    build.mkdir(exist_ok=True)
    pacote_codigo(build / "codigo-cqr.zip")
    if len(sys.argv) > 2 and sys.argv[1] == "--pacote-teste":  # pacote com outra versão, para testar a troca
        pacote_codigo(pathlib.Path(sys.argv[2]), sys.argv[3])
    print(f"telas e build/codigo-cqr.zip gerados: versão {VERSAO}")


if __name__ == "__main__":
    main()
