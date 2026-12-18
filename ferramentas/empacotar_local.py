"""Empacota o programa "em pasta" (PyInstaller --onedir) para ir dentro do .exe único como cópia local.

Uso: python ferramentas/empacotar_local.py <classificador|editor> <pasta do --onedir> <destino>
Gera <destino>/programa.zip e <destino>/programa.txt (identificação: app, versão e resumo do conteúdo).
"""
import hashlib
import pathlib
import sys
import zipfile

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from cqr import VERSAO  # noqa: E402


def empacotar(app, origem, destino):
    origem, destino = pathlib.Path(origem), pathlib.Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    resumo = hashlib.sha256()
    with zipfile.ZipFile(destino / "programa.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for arq in sorted(p for p in origem.rglob("*") if p.is_file()):
            nome = arq.relative_to(origem).as_posix()
            dados = arq.read_bytes()
            resumo.update(nome.encode() + b"\0" + hashlib.sha256(dados).digest())
            z.writestr(nome, dados)
    ident = f"{app}-{VERSAO}-{resumo.hexdigest()[:12]}"
    (destino / "programa.txt").write_text(ident, encoding="utf-8")
    return ident


if __name__ == "__main__":
    print(empacotar(*sys.argv[1:4]))
