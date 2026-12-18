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
