"""Inicializador fixo dos dois programas. Vai dentro do .exe e NUNCA é trocado pela atualização.

Ao abrir, procura o código publicado pelo editor (codigo-cqr.zip, arquivo oculto ao lado do Classificador CQR.exe na
pasta da rede). Se for mais novo que o código que veio dentro do .exe, extrai numa pasta deste computador
(%LOCALAPPDATA%\\Classificador CQR\\codigo) e roda por ela. Assim a atualização nunca cria nem apaga executáveis.
Se o código novo falhar ao carregar, roda o que veio no .exe.

Mantenha este arquivo pequeno e estável: o que mudar aqui só chega a quem baixar o .exe de novo.
"""
import hashlib
import importlib
import importlib.machinery
import io
import json
import os
import pathlib
import sys
import tempfile
import zipfile

ARQUIVO = "codigo-cqr.zip"
RAIZES = ("cqr", "app_classificador", "app_editor")


def _versao(v):
    try:
        return tuple(int(x) for x in str(v).lstrip("vV").split("."))
    except ValueError:
        return ()


def _pasta_exe():
    if os.environ.get("CQR_PASTA"):
        return pathlib.Path(os.environ["CQR_PASTA"])
    if getattr(sys, "frozen", False):
        return pathlib.Path(sys.executable).resolve().parent
    return pathlib.Path.cwd()


def _pasta_config():
    base = os.environ.get("CQR_CONFIG") or os.environ.get("APPDATA") or str(pathlib.Path.home() / ".config")
    return pathlib.Path(base) / "Classificador CQR"


def _pasta_local():
    base = os.environ.get("CQR_LOCAL") or os.environ.get("LOCALAPPDATA") or str(_pasta_config())
    return pathlib.Path(base) / "Classificador CQR" / "codigo"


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
