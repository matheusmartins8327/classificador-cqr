"""Inicializador fixo dos dois programas. Vai dentro do .exe e NUNCA é trocado pela atualização.

Ao abrir, procura o código publicado pelo editor (codigo-cqr.zip, arquivo oculto ao lado do Classificador CQR.exe na
pasta da rede). Se for mais novo que o código que veio dentro do .exe, extrai numa pasta deste computador
(%LOCALAPPDATA%\\Classificador CQR\\codigo) e roda por ela. Assim a atualização nunca cria nem apaga executáveis.
Se o código novo falhar ao carregar, roda o que veio no .exe.

Cópia local (v3.06): o .exe único se descompacta inteiro a cada abertura, o que deixa a abertura lenta. Por isso ele
traz dentro o programa já "em pasta" e, ao abrir, instala essa cópia neste computador
(%LOCALAPPDATA%\\Classificador CQR\\programa\\<classificador|editor>), cria o atalho no Menu Iniciar e abre a cópia,
que não precisa descompactar. A cópia do classificador guarda em pasta-da-rede.txt onde está a pasta da rede.
Nada é criado na pasta da rede.

Mantenha este arquivo pequeno e estável: o que mudar aqui só chega a quem baixar o .exe de novo.
"""
import hashlib
import importlib
import importlib.machinery
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

ARQUIVO = "codigo-cqr.zip"
RAIZES = ("cqr", "app_classificador", "app_editor")
NOMES = {"app_classificador": ("classificador", "Classificador CQR"), "app_editor": ("editor", "Editor CQR")}
ARQ_PASTA = "pasta-da-rede.txt"   # na cópia local do classificador: onde está a pasta da rede
PRONTO = ".pronto"                # na cópia local: identificação do pacote instalado


def _versao(v):
    try:
        return tuple(int(x) for x in str(v).lstrip("vV").split("."))
    except ValueError:
        return ()


def _pasta_exe():
    if os.environ.get("CQR_PASTA"):
        return pathlib.Path(os.environ["CQR_PASTA"])
    if getattr(sys, "frozen", False):
        aqui = pathlib.Path(sys.executable).resolve().parent
        try:
            return pathlib.Path((aqui / ARQ_PASTA).read_text(encoding="utf-8").strip())
        except OSError:
            return aqui
    return pathlib.Path.cwd()


def _pasta_config():
    base = os.environ.get("CQR_CONFIG") or os.environ.get("APPDATA") or str(pathlib.Path.home() / ".config")
    return pathlib.Path(base) / "Classificador CQR"


def _base_local():
    base = os.environ.get("CQR_LOCAL") or os.environ.get("LOCALAPPDATA") or str(_pasta_config())
    return pathlib.Path(base) / "Classificador CQR"


def _pasta_local():
    return _base_local() / "codigo"


def _pacote_embutido():
    """Só no .exe único: a pasta com programa.zip (o programa em pasta) e programa.txt (identificação)."""
    d = pathlib.Path(getattr(sys, "_MEIPASS", "") or "-") / "local"
    return d if getattr(sys, "frozen", False) and (d / "programa.zip").is_file() else None


def _instalar_local(app, pacote):
    """Instala (ou atualiza) a cópia local deste programa e devolve o .exe dela. Caminho fixo: o atalho e o ícone
    fixado continuam valendo. Se a cópia antiga estiver aberta, segue com ela (o código novo vem pela pasta da rede)."""
    curto, nome = NOMES[app]
    ident = (pacote / "programa.txt").read_text(encoding="utf-8").strip()
    destino = _base_local() / "programa" / curto
    exe = destino / (nome + (".exe" if sys.platform == "win32" else ""))

    def instalada():
        try:
            return (destino / PRONTO).read_text(encoding="utf-8").strip()
        except OSError:
            return None
    if instalada() != ident:
        destino.parent.mkdir(parents=True, exist_ok=True)
        tmp = pathlib.Path(tempfile.mkdtemp(dir=destino.parent, prefix=f".instalando-{curto}-"))
        try:
            with zipfile.ZipFile(pacote / "programa.zip") as z:
                z.extractall(tmp)
            if sys.platform != "win32":  # o zip não guarda a permissão de execução (só para os testes no Linux)
                (tmp / exe.name).chmod(0o755)
            (tmp / PRONTO).write_text(ident, encoding="utf-8")
            if instalada() == ident:  # outra abertura instalou ao mesmo tempo
                pass
            elif destino.exists():
                antiga = destino.parent / f".antiga-{curto}-{os.getpid()}"
                os.replace(destino, antiga)  # falha se a cópia antiga estiver aberta: fica com ela
                shutil.rmtree(antiga, ignore_errors=True)
                os.replace(tmp, destino)
            else:
                os.replace(tmp, destino)
        except OSError:
            pass
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    if not exe.is_file() or not instalada():
        raise OSError("cópia local indisponível")
    if app == "app_classificador":
        rede = str(pathlib.Path(sys.executable).resolve().parent)
        try:
            atual = (destino / ARQ_PASTA).read_text(encoding="utf-8").strip()
        except OSError:
            atual = None
        if atual != rede:
            (destino / ARQ_PASTA).write_text(rede, encoding="utf-8")
    return exe


def _abrir_local(app, pacote):
    """No .exe único: instala/usa a cópia local, cria o atalho e abre a cópia. Devolve False se não deu."""
    try:
        exe = _instalar_local(app, pacote)
    except Exception:
        return False
    try:
        from cqr import barra
        barra.criar_atalho(app, exe)
    except Exception:
        pass
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("_MEI", "_PYI"))}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    extra = ({"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}
             if sys.platform == "win32" else {"start_new_session": True})
    try:
        p = subprocess.Popen([str(exe)] + sys.argv[1:], env=env, cwd=str(exe.parent), close_fds=True, **extra)
    except OSError:
        return False
    if "--verificar" in sys.argv:  # no GitHub: espera a cópia local e devolve o resultado dela
        sys.exit(p.wait())
    return True


def _candidatas(app):
    """Onde procurar o código: o classificador, ao lado de si; o editor, na pasta da rede escolhida nele."""
    if app == "app_classificador":
        return [_pasta_exe()]
    try:
        with open(_pasta_config() / "config.json", encoding="utf-8") as f:
            p = json.load(f).get("pasta")
        return [pathlib.Path(p)] if p else []
    except (OSError, ValueError):
        return []


def _extrair(arquivo):
    dados = pathlib.Path(arquivo).read_bytes()  # lê de uma vez: o arquivo da rede não fica preso
    with zipfile.ZipFile(io.BytesIO(dados)) as z:
        versao = json.loads(z.read("versao.json"))["versao"]
        destino = _pasta_local() / f"{versao}-{hashlib.sha256(dados).hexdigest()[:12]}"
        if not (destino / "versao.json").exists():
            destino.parent.mkdir(parents=True, exist_ok=True)
            tmp = tempfile.mkdtemp(dir=destino.parent, prefix=".extraindo-")
            z.extractall(tmp)
            try:
                os.replace(tmp, destino)
            except OSError:  # outro processo extraiu ao mesmo tempo
                pass
    return versao, destino


class _Localizador:
    """Faz os módulos do programa virem da pasta extraída, antes dos que estão dentro do .exe."""

    def __init__(self, pasta):
        self.pasta = str(pasta)

    def find_spec(self, nome, caminho=None, alvo=None):
        if nome.split(".")[0] not in RAIZES:
            return None
        return importlib.machinery.PathFinder.find_spec(nome, list(caminho) if caminho else [self.pasta])


def _esquecer():
    for nome in list(sys.modules):
        if nome.split(".")[0] in RAIZES:
            del sys.modules[nome]


def iniciar(app):
    pacote = _pacote_embutido()
    if pacote and not os.environ.get("CQR_SEM_COPIA_LOCAL") and _abrir_local(app, pacote):
        return
    import cqr  # código que veio no .exe
    embutida = cqr.VERSAO
    escolhido = None
    for pasta in _candidatas(app):
        try:
            if (pasta / ARQUIVO).is_file():
                v, d = _extrair(pasta / ARQUIVO)
                if _versao(v) > _versao(embutida) and (not escolhido or _versao(v) > _versao(escolhido[0])):
                    escolhido = (v, d)
        except Exception:  # rede fora, arquivo pela metade etc.: segue com o código do .exe
            pass
    modulo = None
    if escolhido:
        localizador = _Localizador(escolhido[1])
        _esquecer()
        sys.meta_path.insert(0, localizador)
        try:
            modulo = importlib.import_module(app)
            os.environ["CQR_CODIGO"] = escolhido[0]
        except Exception:
            sys.meta_path.remove(localizador)
            _esquecer()
            modulo = None
    if modulo is None:
        modulo = importlib.import_module(app)
    modulo.main()
