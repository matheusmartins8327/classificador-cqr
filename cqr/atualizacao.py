"""Atualização do programa a partir da última versão publicada no GitHub (Releases).

A atualização NUNCA cria, troca ou apaga executáveis. Ela baixa só o código (codigo-cqr.zip: cqr/,
app_classificador.py, app_editor.py e versao.json) e grava esse arquivo, oculto, ao lado do Classificador CQR.exe na
pasta da rede. Ao abrir, os dois programas (iniciar.py, fixo dentro do .exe) usam esse código se for mais novo.
"""
import io
import json
import os
import pathlib
import shutil
import urllib.request
import zipfile

from . import REPOSITORIO, VERSAO
from .comum import ANTIGOS, LISTA, comparar_versoes, gravar_atomico, ler_json, ocultar, pasta_config

ASSET = "codigo-cqr.zip"   # o mesmo nome que iniciar.py procura na pasta
API = os.environ.get("CQR_API", "https://api.github.com")
OBRIGATORIOS = ("versao.json", "cqr/__init__.py", "app_classificador.py", "app_editor.py",
                "cqr/recursos/classificador.html", "cqr/recursos/editor.html")


def _abrir(url, accept="application/vnd.github+json"):
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "classificador-cqr"})
    return urllib.request.urlopen(req, timeout=60)


def ultima_versao():
    """{'versao', 'data', 'notas', 'url'} da última versão publicada no GitHub."""
    with _abrir(f"{API}/repos/{REPOSITORIO}/releases/latest") as r:
        rel = json.load(r)
    asset = next((a for a in rel.get("assets", []) if a.get("name") == ASSET), None)
    if not asset:
        raise RuntimeError("A última versão no GitHub não tem o pacote de código.")
    return {"versao": rel.get("tag_name", "").lstrip("vV"), "data": (rel.get("published_at") or "")[:10],
            "notas": rel.get("body") or "", "url": asset["browser_download_url"]}


def versao_na_pasta(pasta):
    """Versão do código publicado na pasta da rede (None se ainda não há)."""
    try:
        with zipfile.ZipFile(pathlib.Path(pasta) / ASSET) as z:
            return json.loads(z.read("versao.json")).get("versao")
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        return None


def limpar_pasta(pasta):
    """Tira da pasta da rede o que a v2.00 criava (pasta app e versao.json) e leva as revisões antigas da lista de
    versoes/ para o computador do administrador. Não mexe em nenhum executável."""
    pasta = pathlib.Path(pasta)
    feito = []
    for nome in ANTIGOS:
        p = pasta / nome
        try:
            if p.is_dir():
                shutil.rmtree(p)
                feito.append(f"Pasta {nome} apagada.")
            elif p.is_file():
                p.unlink()
                feito.append(f"Arquivo {nome} apagado.")
        except OSError:
            pass
    antigas = pasta / "versoes"
    if antigas.is_dir():
        destino = pasta_config() / "versoes"
        destino.mkdir(parents=True, exist_ok=True)
        for f in antigas.glob("lista rev*.json"):
            try:
                shutil.copy2(f, destino / f.name)
                f.unlink()
            except OSError:
                pass
        try:
            antigas.rmdir()  # só se ficou vazia
        except OSError:
            pass
    ocultar(pasta / LISTA)
    ocultar(pasta / ASSET)
    return feito


def situacao(pasta):
    """O que está em uso e o que há de novo (para a tela do editor)."""
    info = {"editor": VERSAO, "pasta": versao_na_pasta(pasta) if pasta else None, "ultima": None, "erro": None}
    try:
        info["ultima"] = ultima_versao()
    except Exception as e:  # sem internet, GitHub fora etc.
        info["erro"] = f"Não foi possível consultar o GitHub: {e}"
    u = info["ultima"]
    info["ha_nova"] = bool(u) and comparar_versoes(u["versao"], info["pasta"]) > 0
    info["reabrir"] = comparar_versoes(info["pasta"], info["editor"]) > 0  # código novo na pasta, editor antigo aberto
    return info


def conferir_pacote(dados):
    """Confere o pacote baixado antes de gravar na pasta. Devolve a versão."""
    try:
        z = zipfile.ZipFile(io.BytesIO(dados))
    except zipfile.BadZipFile:
        raise RuntimeError("O arquivo baixado não é um pacote válido.")
    faltam = [n for n in OBRIGATORIOS if n not in z.namelist()]
    if faltam:
        raise RuntimeError("Pacote incompleto: falta " + ", ".join(faltam))
    if any(n.lower().endswith((".exe", ".dll", ".bat", ".cmd")) for n in z.namelist()):
        raise RuntimeError("O pacote de código não pode ter executáveis.")
    return json.loads(z.read("versao.json"))["versao"]


def instalar(pasta, url=None, dados=None):
    """Baixa o código e grava na pasta da rede (oculto). Não cria nem apaga executáveis."""
    pasta = pathlib.Path(pasta)
    if dados is None:
        with _abrir(url, accept="application/octet-stream") as r:
            dados = r.read()
    versao = conferir_pacote(dados)
    gravar_atomico(pasta / ASSET, dados, oculto=True)
    msgs = [f"Código da versão {versao} publicado na pasta da rede (nenhum executável foi criado ou apagado)."]
    msgs.extend(limpar_pasta(pasta))
    msgs.append("Feche e abra o editor para usar a versão nova. No classificador aparece o botão para carregar.")
    return {"ok": True, "versao": versao, "mensagens": msgs}
