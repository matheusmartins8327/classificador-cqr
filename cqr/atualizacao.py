"""Atualização do programa a partir da última versão publicada no GitHub (Releases).

O pacote da versão (classificador-cqr.zip) tem:
  Classificador CQR.exe, Editor CQR.exe, app/classificador.html e versao.json.
Na pasta da rede ficam o classificador (exe + app/ + versao.json); o editor atualiza a si mesmo onde estiver.
"""
import io
import json
import os
import pathlib
import sys
import urllib.request
import zipfile

from . import REPOSITORIO, VERSAO
from .comum import (MODELO, NOME_EXE_CLASSIFICADOR, NOME_EXE_EDITOR, VERSAO_PASTA, comparar_versoes,
                    gravar_atomico, gravar_json, versao_da_pasta)

ASSET = "classificador-cqr.zip"
API = os.environ.get("CQR_API", "https://api.github.com")


def _abrir(url, accept="application/vnd.github+json"):
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "classificador-cqr"})
    return urllib.request.urlopen(req, timeout=60)


def ultima_versao():
    """{'versao', 'data', 'notas', 'url'} da última versão publicada no GitHub."""
    with _abrir(f"{API}/repos/{REPOSITORIO}/releases/latest") as r:
        rel = json.load(r)
    asset = next((a for a in rel.get("assets", []) if a.get("name") == ASSET), None)
    if not asset:
        raise RuntimeError("A última versão no GitHub não tem o pacote do programa.")
    return {"versao": rel.get("tag_name", "").lstrip("vV"), "data": (rel.get("published_at") or "")[:10],
            "notas": rel.get("body") or "", "url": asset["browser_download_url"]}


def situacao(pasta):
    """O que está instalado e o que há de novo (para a tela do editor)."""
    info = {"editor": VERSAO, "pasta": versao_da_pasta(pasta) if pasta else None,
            "tem_exe": bool(pasta) and (pathlib.Path(pasta) / NOME_EXE_CLASSIFICADOR).exists(),
            "ultima": None, "erro": None}
    try:
        info["ultima"] = ultima_versao()
    except Exception as e:  # sem internet, GitHub fora etc.
        info["erro"] = f"Não foi possível consultar o GitHub: {e}"
    u = info["ultima"]
    info["ha_nova"] = bool(u) and (comparar_versoes(u["versao"], info["editor"]) > 0
                                   or comparar_versoes(u["versao"], info["pasta"]) > 0 or not info["tem_exe"])
    return info


def baixar_pacote(url):
    with _abrir(url, accept="application/octet-stream") as r:
        return zipfile.ZipFile(io.BytesIO(r.read()))


def _trocar_exe(alvo, conteudo, guardar_em):
    """Troca um .exe que pode estar aberto: grava ao lado, tira o antigo do caminho (renomear funciona mesmo com ele
    aberto, em geral) e põe o novo no lugar. Devolve None se trocou, ou o motivo se não deu."""
    alvo = pathlib.Path(alvo)
    novo = alvo.with_name(alvo.name + ".novo")
    novo.write_bytes(conteudo)
    try:
        os.replace(novo, alvo)
        return None
    except PermissionError:
        pass
    try:
        guardar_em.mkdir(parents=True, exist_ok=True)
        antigo = guardar_em / (alvo.stem + " (antigo).exe")
        if antigo.exists():
            try:
                antigo.unlink()
            except OSError:
                antigo = guardar_em / (alvo.stem + f" (antigo {os.getpid()}).exe")
        os.replace(alvo, antigo)
        os.replace(novo, alvo)
        return None
    except OSError as e:
        return f"{alvo.name} está aberto em algum computador ({e.strerror or e}). Peça para fecharem e clique de novo."


def instalar(pasta, pacote=None, url=None, versao=None):
    """Instala/atualiza o classificador na pasta da rede e o próprio editor. Devolve a lista de mensagens."""
    pasta = pathlib.Path(pasta)
    if pacote is None:
        pacote = baixar_pacote(url)
    nomes = set(pacote.namelist())
    faltam = {NOME_EXE_CLASSIFICADOR, NOME_EXE_EDITOR, MODELO, VERSAO_PASTA} - nomes
    if faltam:
        raise RuntimeError("Pacote incompleto: falta " + ", ".join(sorted(faltam)))
    versao = versao or json.loads(pacote.read(VERSAO_PASTA)).get("versao")
    msgs, pendente = [], False

    gravar_atomico(pasta / MODELO, pacote.read(MODELO))
    msgs.append("Tela do classificador atualizada (vale ao abrir o programa).")
    erro = _trocar_exe(pasta / NOME_EXE_CLASSIFICADOR, pacote.read(NOME_EXE_CLASSIFICADOR), pasta / "versoes")
    if erro:
        pendente = True
        msgs.append(erro)
    else:
        msgs.append(f"{NOME_EXE_CLASSIFICADOR} atualizado na pasta.")

    if getattr(sys, "frozen", False):
        proprio = pathlib.Path(sys.executable)
        erro = _trocar_exe(proprio, pacote.read(NOME_EXE_EDITOR), proprio.parent)  # mesmo disco: renomear funciona
        msgs.append(erro or "Editor atualizado: feche e abra o editor para usar a versão nova.")
    if not pendente:
        gravar_json(pasta / VERSAO_PASTA, {"versao": versao})
        msgs.append(f"Pasta na versão {versao}.")
    return {"ok": not pendente, "mensagens": msgs}


def limpar_antigos(pasta):
    """Apaga os .exe antigos deixados pela troca (os que ainda estiverem abertos ficam para a próxima)."""
    for p in pathlib.Path(pasta).glob("* (antigo*).exe"):
        try:
            p.unlink()
        except OSError:
            pass
