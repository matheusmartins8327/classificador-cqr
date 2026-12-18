"""Caminhos, leitura e gravação de arquivos, montagem da tela e área de transferência."""
import json
import os
import pathlib
import sys
import tempfile
import time

from . import VERSAO

NOME_EXE_CLASSIFICADOR = "Classificador CQR.exe"
NOME_EXE_EDITOR = "Editor CQR.exe"
# Na pasta da rede aparece só o Classificador CQR.exe; a lista fica ao lado dele, como arquivo oculto.
LISTA = "lista.json"
# deixados pela v2.00 na pasta da rede e apagados pelo editor a partir da v2.01
ANTIGOS = ("app", "versao.json")


def recurso(nome):
    """Tela que acompanha o código (cqr/recursos/): dentro do .exe ou no código atualizado pelo editor."""
    return pathlib.Path(__file__).resolve().parent / "recursos" / nome


def pasta_do_programa():
    """Pasta onde está o .exe (ou a indicada em CQR_PASTA, para testes)."""
    if os.environ.get("CQR_PASTA"):
        return pathlib.Path(os.environ["CQR_PASTA"])
    if getattr(sys, "frozen", False):
        aqui = pathlib.Path(sys.executable).resolve().parent
        try:  # cópia local deste computador (v3.06): a pasta da rede fica anotada ao lado do .exe
            return pathlib.Path((aqui / "pasta-da-rede.txt").read_text(encoding="utf-8").strip())
        except OSError:
            return aqui
    return pathlib.Path.cwd()


def pasta_config():
    base = os.environ.get("CQR_CONFIG") or os.environ.get("APPDATA") or str(pathlib.Path.home() / ".config")
    p = pathlib.Path(base) / "Classificador CQR"
    p.mkdir(parents=True, exist_ok=True)
    return p


def ler_json(caminho, padrao=None):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return padrao


def ocultar(caminho, sim=True):
    """Liga (ou desliga) o atributo "oculto" do Windows. Fora do Windows não faz nada."""
    if sys.platform != "win32" or not os.path.exists(caminho):
        return
    import ctypes
    k32 = ctypes.windll.kernel32
    k32.GetFileAttributesW.restype = ctypes.c_uint32
    atual = k32.GetFileAttributesW(str(caminho))
    if atual == 0xFFFFFFFF:
        return
    novo = (atual | 0x2) if sim else (atual & ~0x2)
    if novo != atual:
        k32.SetFileAttributesW(str(caminho), novo)


def gravar_atomico(caminho, conteudo, oculto=False):
    """Grava num temporário da mesma pasta e troca de uma vez: quem lê nunca pega o arquivo pela metade."""
    caminho = pathlib.Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    dados = conteudo.encode("utf-8") if isinstance(conteudo, str) else conteudo
    fd, tmp = tempfile.mkstemp(dir=caminho.parent, prefix=".tmp-", suffix=caminho.suffix)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(dados)
        if oculto:
            ocultar(tmp)
            ocultar(caminho, False)  # o Windows pode recusar trocar um arquivo oculto
        for tentativa in range(20):  # alguém pode estar lendo naquele instante (rede)
            try:
                os.replace(tmp, caminho)
                if oculto:
                    ocultar(caminho)
                return
            except PermissionError:
                if tentativa == 19:
                    raise
                time.sleep(0.15)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def gravar_json(caminho, obj, oculto=False):
    gravar_atomico(caminho, json.dumps(obj, ensure_ascii=False, indent=1), oculto)


def json_embutido(obj):
    # "<" escapado para nunca fechar a tag <script> em que o JSON fica
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def montar_classificador(pasta, dados=None, app=True):
    """HTML pronto da tela das inspetoras, com a lista embutida."""
    pasta = pathlib.Path(pasta)
    if dados is None:
        dados = ler_json(pasta / LISTA)
    if dados is None:
        return pagina_aviso("A lista de defeitos ainda não foi publicada",
                            f"Não há {LISTA} na pasta {pasta}. Peça ao administrador para publicar a lista pelo Editor CQR.")
    html = recurso("classificador.html").read_text(encoding="utf-8")  # a tela vai dentro do .exe
    config = {"app": app, "versao": VERSAO}
    html = html.replace("/*@APP@*/", "window.CQR = " + json_embutido(config) + ";", 1)
    return html.replace("@DADOS@", json_embutido(dados), 1)


def pagina_aviso(titulo, texto):
    from html import escape
    return ("<!DOCTYPE html><html lang='pt-BR'><meta charset='utf-8'><body style=\"font-family:'Segoe UI',Arial;"
            "padding:40px;color:#1d2733\"><h2>" + escape(titulo) + "</h2><p>" + escape(texto) + "</p></body></html>")


def comparar_versoes(a, b):
    """-1, 0 ou 1 comparando "2.10" com "2.9" etc.; versão ausente vale menos."""
    def chave(v):
        try:
            return tuple(int(x) for x in str(v).lstrip("vV").split("."))
        except ValueError:
            return ()
    ka, kb = chave(a) if a else (), chave(b) if b else ()
    return (ka > kb) - (ka < kb)


def copiar_area_transferencia(texto):
    """Copia o texto no Windows (fora dele, devolve False e a tela usa o modo do navegador)."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes
    k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
    k32.GlobalAlloc.restype = wintypes.HGLOBAL
    k32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    k32.GlobalLock.restype = wintypes.LPVOID
    k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    u32.OpenClipboard.argtypes = [wintypes.HWND]
    u32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    u32.SetClipboardData.restype = wintypes.HANDLE
    dados = texto.encode("utf-16-le") + b"\x00\x00"
    for _ in range(20):
        if u32.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        return False
    try:
        u32.EmptyClipboard()
        h = k32.GlobalAlloc(0x0002, len(dados))  # GMEM_MOVEABLE
        p = k32.GlobalLock(h)
        ctypes.memmove(p, dados, len(dados))
        k32.GlobalUnlock(h)
        if not u32.SetClipboardData(13, h):  # CF_UNICODETEXT
            k32.GlobalFree(h)
            return False
        return True
    finally:
        u32.CloseClipboard()


def reabrir_programa(janela):
    """Abre o mesmo programa de novo (para carregar código novo) e fecha esta janela. Não cria executável."""
    import subprocess
    if getattr(sys, "frozen", False):
        cmd = [sys.executable] + sys.argv[1:]
    else:
        cmd = [sys.executable] + sys.argv
    subprocess.Popen(cmd, close_fds=True, env=ambiente_reabrir(), **_desvincular())
    janela.destroy()


def ambiente_reabrir(base=None):
    """Ambiente da cópia nova: sem as variáveis internas do PyInstaller, senão ela usaria a mesma pasta temporária
    (_MEI...) desta cópia, que então não consegue apagá-la ao fechar ("Failed to remove temporary directory")."""
    env = {k: v for k, v in (os.environ if base is None else base).items()
           if not k.upper().startswith(("_MEI", "_PYI")) and k != "CQR_CODIGO"}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env


def _desvincular():
    if sys.platform != "win32":
        return {"start_new_session": True}
    import subprocess
    return {"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}


def registrar_verificacao(texto):
    """--verificar: o .exe não tem console; o resultado vai para o arquivo de CQR_SAIDA (usado no GitHub)."""
    if os.environ.get("CQR_SAIDA"):
        with open(os.environ["CQR_SAIDA"], "w", encoding="utf-8") as f:
            f.write(texto)
    if sys.stdout:
        print(texto)
