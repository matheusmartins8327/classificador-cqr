"""Atualização do programa a partir da última versão publicada no GitHub (Releases).

O pacote da versão (classificador-cqr.zip) tem Classificador CQR.exe e Editor CQR.exe (e, para o editor v2.00
conseguir instalar a v2.01, também app/classificador.html e versao.json, que a v2.01 em diante não usa mais).
Na pasta da rede fica só o Classificador CQR.exe (e a lista, oculta). O editor atualiza a si mesmo onde estiver e
anota no computador do administrador a versão instalada em cada pasta.
"""
import io
import json
import os
import pathlib
import shutil
import sys
import urllib.request
import zipfile

from . import REPOSITORIO, VERSAO
from .comum import (ANTIGOS, LISTA, NOME_EXE_CLASSIFICADOR, NOME_EXE_EDITOR, comparar_versoes, gravar_json, ler_json,
                    ocultar, pasta_config)

ASSET = "classificador-cqr.zip"
API = os.environ.get("CQR_API", "https://api.github.com")
INSTALADAS = "instaladas.json"  # {pasta: versão do Classificador instalada nela}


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


def _chave(pasta):
    return os.path.normcase(os.path.abspath(str(pasta)))


def versao_instalada(pasta):
    return (ler_json(pasta_config() / INSTALADAS, {}) or {}).get(_chave(pasta))


def registrar_versao(pasta, versao):
    reg = ler_json(pasta_config() / INSTALADAS, {}) or {}
    reg[_chave(pasta)] = versao
    gravar_json(pasta_config() / INSTALADAS, reg)


def limpar_pasta(pasta):
    """Deixa na pasta da rede só o Classificador CQR.exe (e a lista oculta): apaga o que a v2.00 criava
    (app/ e versao.json), leva as revisões antigas de versoes/ para o computador do administrador e apaga
    .exe antigos que sobraram de uma troca. Devolve o que foi feito."""
    pasta = pathlib.Path(pasta)
    feito = []
    v = ler_json(pasta / "versao.json", {}) or {}
    if v.get("versao") and not versao_instalada(pasta):
        registrar_versao(pasta, v["versao"])
    for nome in ANTIGOS:
        p = pasta / nome
        try:
            if p.is_dir():
                shutil.rmtree(p)
                feito.append(f"Pasta {nome} apagada.")
            elif p.exists():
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
        for f in antigas.glob("* (antigo*).exe"):
            try:
                f.unlink()
            except OSError:
                pass
        try:
            antigas.rmdir()  # só se ficou vazia
            feito.append("Pasta versoes levada para este computador.")
        except OSError:
            pass
    for padrao in ("* (antigo*).exe", "*.exe.novo"):
        for f in pasta.glob(padrao):
            try:
                f.unlink()
            except OSError:
                pass
    ocultar(pasta / LISTA)
    return feito


def situacao(pasta):
    """O que está instalado e o que há de novo (para a tela do editor)."""
    tem_exe = bool(pasta) and (pathlib.Path(pasta) / NOME_EXE_CLASSIFICADOR).exists()
    info = {"editor": VERSAO, "pasta": versao_instalada(pasta) if tem_exe else None, "tem_exe": tem_exe,
            "ultima": None, "erro": None}
    try:
        info["ultima"] = ultima_versao()
    except Exception as e:  # sem internet, GitHub fora etc.
        info["erro"] = f"Não foi possível consultar o GitHub: {e}"
    u = info["ultima"]
    info["ha_nova"] = bool(u) and (comparar_versoes(u["versao"], info["editor"]) > 0
                                   or comparar_versoes(u["versao"], info["pasta"]) > 0 or not tem_exe)
    return info


def baixar_pacote(url):
    with _abrir(url, accept="application/octet-stream") as r:
        return zipfile.ZipFile(io.BytesIO(r.read()))


def _trocar_exe(alvo, conteudo):
    """Troca um .exe que pode estar aberto: grava ao lado, tira o antigo do caminho (renomear costuma funcionar mesmo
    com ele aberto; a cópia antiga fica oculta e é apagada depois) e põe o novo no lugar.
    Devolve None se trocou, ou o motivo se não deu."""
    alvo = pathlib.Path(alvo)
    novo = alvo.with_name(alvo.name + ".novo")
    novo.write_bytes(conteudo)
    ocultar(novo)
    try:
        os.replace(novo, alvo)
        ocultar(alvo, False)
        return None
    except PermissionError:
        pass
    try:
        antigo = alvo.with_name(alvo.stem + " (antigo).exe")
        if antigo.exists():
            try:
                antigo.unlink()
            except OSError:
                antigo = alvo.with_name(alvo.stem + f" (antigo {os.getpid()}).exe")
        os.replace(alvo, antigo)
        ocultar(antigo)
        os.replace(novo, alvo)
        ocultar(alvo, False)
        return None
    except OSError as e:
        try:
            novo.unlink()
        except OSError:
            pass
        return f"{alvo.name} está aberto em algum computador ({e.strerror or e}). Peça para fecharem e clique de novo."


def instalar(pasta, pacote=None, url=None, versao=None):
    """Instala/atualiza o classificador na pasta da rede e o próprio editor. Devolve a lista de mensagens."""
    pasta = pathlib.Path(pasta)
    if pacote is None:
        pacote = baixar_pacote(url)
    faltam = {NOME_EXE_CLASSIFICADOR, NOME_EXE_EDITOR} - set(pacote.namelist())
    if faltam:
        raise RuntimeError("Pacote incompleto: falta " + ", ".join(sorted(faltam)))
    if not versao and "versao.json" in pacote.namelist():
        versao = json.loads(pacote.read("versao.json")).get("versao")
    msgs, pendente = [], False

    erro = _trocar_exe(pasta / NOME_EXE_CLASSIFICADOR, pacote.read(NOME_EXE_CLASSIFICADOR))
    if erro:
        pendente = True
        msgs.append(erro)
    else:
        msgs.append(f"{NOME_EXE_CLASSIFICADOR} atualizado na pasta (vale ao abrir o programa).")
        registrar_versao(pasta, versao)

    if getattr(sys, "frozen", False):
        proprio = pathlib.Path(sys.executable)
        erro = _trocar_exe(proprio, pacote.read(NOME_EXE_EDITOR))
        msgs.append(erro or "Editor atualizado: feche e abra o editor para usar a versão nova.")
    msgs.extend(limpar_pasta(pasta))
    if not pendente:
        msgs.append(f"Pasta na versão {versao}.")
    return {"ok": not pendente, "mensagens": msgs}


def limpar_antigos(pasta):
    """Apaga os .exe antigos deixados pela troca do próprio editor (os que ainda estiverem abertos ficam para a próxima)."""
    for p in pathlib.Path(pasta).glob("* (antigo*).exe"):
        try:
            p.unlink()
        except OSError:
            pass
