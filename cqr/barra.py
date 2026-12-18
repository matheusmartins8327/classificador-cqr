"""Barra de tarefas do Windows: identidade fixa do programa, para poder fixar o ícone.

Sem isto, ao fixar o ícone o Windows guarda o processo que está rodando, e o .exe na pasta da rede pode nem oferecer
"Fixar na barra de tarefas". Aqui o programa ganha um identificador próprio e a janela diz ao Windows qual comando
abre o programa de novo (o próprio .exe, na pasta da rede ou no computador), com nome e ícone.
"""
import ctypes
import os
import sys
import threading
import time

IDS = {"classificador": ("Quinelato.ClassificadorCQR", "Classificador CQR"),
       "editor": ("Quinelato.EditorCQR", "Editor CQR")}

_FMTID = "{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}"
PID_ID, PID_COMANDO, PID_ICONE, PID_NOME = 5, 2, 3, 4
VT_LPWSTR = 31


def comando_do_programa():
    """Comando para abrir o programa de novo (o .exe, com o caminho completo)."""
    if getattr(sys, "frozen", False):
        return f'"{os.path.abspath(sys.executable)}"'
    return f'"{sys.executable}" "{os.path.abspath(sys.argv[0])}"'


def preparar(app):
    """Antes de criar a janela: identificador do processo (agrupa as janelas sob o ícone fixado)."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(IDS[app][0])
    except Exception:
        pass


if sys.platform == "win32":
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD), ("d4", ctypes.c_ubyte * 8)]

    class PROPERTYKEY(ctypes.Structure):
        _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]

    class PROPVARIANT(ctypes.Structure):
        _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort),
                    ("r3", ctypes.c_ushort), ("p", ctypes.c_void_p), ("p2", ctypes.c_void_p)]

    def _guid(texto):
        g = GUID()
        ctypes.oledll.ole32.CLSIDFromString(ctypes.c_wchar_p(texto), ctypes.byref(g))
        return g

    def _chave(pid):
        return PROPERTYKEY(_guid(_FMTID), pid)

    def _metodo(obj, indice, *tipos):
        vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *tipos)(vtbl[indice])

    def _loja(hwnd):
        ps = ctypes.c_void_p()
        iid = _guid("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")  # IPropertyStore
        ctypes.oledll.shell32.SHGetPropertyStoreForWindow(wintypes.HWND(hwnd), ctypes.byref(iid), ctypes.byref(ps))
        return ps

    def gravar_propriedades(hwnd, valores):
        """valores: {pid: texto}. Grava na janela (o Windows usa ao fixar o ícone)."""
        ps = _loja(hwnd)
        try:
            set_value = _metodo(ps, 6, ctypes.POINTER(PROPERTYKEY), ctypes.POINTER(PROPVARIANT))
            for pid, texto in valores.items():
                buf = ctypes.create_unicode_buffer(texto)
                pv = PROPVARIANT(vt=VT_LPWSTR, p=ctypes.cast(buf, ctypes.c_void_p).value)
                hr = set_value(ps, ctypes.byref(_chave(pid)), ctypes.byref(pv))
                if hr < 0:
                    raise OSError(f"SetValue {pid}: {hr:#x}")
            _metodo(ps, 7)(ps)  # Commit
        finally:
            _metodo(ps, 2)(ps)  # Release

    def ler_propriedades(hwnd, pids):
        """Para os testes: lê de volta os textos gravados."""
        ps = _loja(hwnd)
        saida = {}
        try:
            get_value = _metodo(ps, 5, ctypes.POINTER(PROPERTYKEY), ctypes.POINTER(PROPVARIANT))
            for pid in pids:
                pv = PROPVARIANT()
                get_value(ps, ctypes.byref(_chave(pid)), ctypes.byref(pv))
                saida[pid] = ctypes.wstring_at(pv.p) if pv.vt == VT_LPWSTR and pv.p else None
                ctypes.oledll.ole32.PropVariantClear(ctypes.byref(pv))
        finally:
            _metodo(ps, 2)(ps)
        return saida

    def _janelas_do_processo():
        u = ctypes.windll.user32
        achadas = []
        meu = os.getpid()

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def cada(hwnd, _):
            pid = wintypes.DWORD()
            u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == meu and u.IsWindowVisible(hwnd) and not u.GetWindow(hwnd, 4):  # 4 = GW_OWNER
                achadas.append(hwnd)
            return True
        u.EnumWindows(cada, 0)
        return achadas


def valores_da_janela(app):
    app_id, nome = IDS[app]
    exe = os.path.abspath(sys.executable)
    return {PID_ID: app_id, PID_COMANDO: comando_do_programa(), PID_NOME: nome, PID_ICONE: f"{exe},0"}


def identificar_janela(app):
    """Depois que a janela aparece: grava o identificador e o comando para reabrir (em segundo plano)."""
    if sys.platform != "win32":
        return

    def trabalho():
        try:
            ctypes.oledll.ole32.CoInitialize(None)
        except OSError:
            pass
        for _ in range(40):  # a janela pode levar um instante para existir
            janelas = _janelas_do_processo()
            if janelas:
                for hwnd in janelas:
                    try:
                        gravar_propriedades(hwnd, valores_da_janela(app))
                    except Exception:
                        pass
                return
            time.sleep(0.25)
    threading.Thread(target=trabalho, daemon=True).start()


def pasta_atalhos():
    if os.environ.get("CQR_ATALHOS"):
        return os.environ["CQR_ATALHOS"]
    return os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs")


def criar_atalho(app, exe):
    """Atalho no Menu Iniciar deste usuário para a cópia local (com o mesmo identificador da janela, para o ícone
    fixado agrupar certo). Recria só se faltar ou apontar para outro lugar."""
    if sys.platform != "win32":
        return None
    app = app.replace("app_", "")
    app_id, nome = IDS[app]
    lnk = os.path.join(pasta_atalhos(), f"{nome}.lnk")
    exe = os.path.abspath(str(exe))
    if os.path.exists(lnk) and mesmo_caminho(ler_atalho(lnk), exe):
        return lnk
    os.makedirs(os.path.dirname(lnk), exist_ok=True)
    try:
        ctypes.oledll.ole32.CoInitialize(None)
    except OSError:
        pass
    link = ctypes.c_void_p()
    ctypes.oledll.ole32.CoCreateInstance(ctypes.byref(_guid("{00021401-0000-0000-C000-000000000046}")), None, 1,
                                         ctypes.byref(_guid("{000214F9-0000-0000-C000-000000000046}")),
                                         ctypes.byref(link))
    try:
        w = ctypes.c_wchar_p
        _metodo(link, 20, w)(link, exe)                                # SetPath
        _metodo(link, 9, w)(link, os.path.dirname(exe))                # SetWorkingDirectory
        _metodo(link, 7, w)(link, nome)                                # SetDescription
        _metodo(link, 17, w, ctypes.c_int)(link, exe, 0)               # SetIconLocation
        ps = ctypes.c_void_p()
        _metodo(link, 0, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))(
            link, ctypes.byref(_guid("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")), ctypes.byref(ps))
        try:
            buf = ctypes.create_unicode_buffer(app_id)
            pv = PROPVARIANT(vt=VT_LPWSTR, p=ctypes.cast(buf, ctypes.c_void_p).value)
            _metodo(ps, 6, ctypes.POINTER(PROPERTYKEY), ctypes.POINTER(PROPVARIANT))(
                ps, ctypes.byref(_chave(PID_ID)), ctypes.byref(pv))
            _metodo(ps, 7)(ps)
        finally:
            _metodo(ps, 2)(ps)
        pf = ctypes.c_void_p()
        _metodo(link, 0, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))(
            link, ctypes.byref(_guid("{0000010B-0000-0000-C000-000000000046}")), ctypes.byref(pf))
        try:
            hr = _metodo(pf, 6, w, wintypes.BOOL)(pf, lnk, True)       # IPersistFile.Save
            if hr < 0:
                raise OSError(f"Save: {hr:#x}")
        finally:
            _metodo(pf, 2)(pf)
    finally:
        _metodo(link, 2)(link)
    return lnk


def mesmo_caminho(a, b):
    """Compara caminhos do Windows (maiúsculas e nomes curtos como RUNNER~1 não contam)."""
    if not a or not b:
        return False
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def ler_atalho(lnk):
    """Caminho para onde o atalho aponta (ou None)."""
    if sys.platform != "win32":
        return None
    try:
        ctypes.oledll.ole32.CoInitialize(None)
    except OSError:
        pass
    link = ctypes.c_void_p()
    try:
        ctypes.oledll.ole32.CoCreateInstance(ctypes.byref(_guid("{00021401-0000-0000-C000-000000000046}")), None, 1,
                                             ctypes.byref(_guid("{000214F9-0000-0000-C000-000000000046}")),
                                             ctypes.byref(link))
        pf = ctypes.c_void_p()
        _metodo(link, 0, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))(
            link, ctypes.byref(_guid("{0000010B-0000-0000-C000-000000000046}")), ctypes.byref(pf))
        try:
            if _metodo(pf, 5, ctypes.c_wchar_p, wintypes.DWORD)(pf, lnk, 0) < 0:  # IPersistFile.Load
                return None
        finally:
            _metodo(pf, 2)(pf)
        buf = ctypes.create_unicode_buffer(1024)
        _metodo(link, 3, ctypes.c_wchar_p, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)(link, buf, 1024, None, 0)
        return os.path.abspath(buf.value) if buf.value else None
    except OSError:
        return None
    finally:
        if link:
            _metodo(link, 2)(link)
