"""Editor CQR (programa do administrador): edita e publica a lista e atualiza o programa na pasta da rede."""
import pathlib
import sys

from cqr import VERSAO, atualizacao
from cqr import barra
from cqr.comum import (LISTA, gravar_json, ler_json, montar_classificador, pasta_config, reabrir_programa, recurso,
                       registrar_verificacao)
from cqr.importar import importar
from cqr.publicar import Conflito, publicar

CONFIG = "config.json"
# filtro da janela "Abrir": o nome só pode ter letras e espaços (vírgula faz o pywebview recusar o filtro)
TIPOS_IMPORTAR = ("Planilha ou classificador antigo (*.xlsx;*.xlsm;*.html;*.htm;*.json)", "Todos os arquivos (*.*)")
RASCUNHO = "rascunho.json"
janela = None


def config():
    return ler_json(pasta_config() / CONFIG, {}) or {}


def pasta():
    p = config().get("pasta")
    return pathlib.Path(p) if p else None


class Api:
    def estado(self):
        p = pasta()
        ok = bool(p) and p.is_dir()
        if ok:
            atualizacao.limpar_pasta(p)  # na pasta da rede fica só o Classificador CQR.exe
        return {"pasta": str(p) if p else None, "pasta_ok": ok, "versao": VERSAO,
                "lista": ler_json(p / LISTA) if ok else None}

    def escolher_pasta(self):
        import webview
        r = janela.create_file_dialog(webview.FileDialog.FOLDER)
        if r:
            c = config()
            c["pasta"] = r[0] if isinstance(r, (list, tuple)) else r
            gravar_json(pasta_config() / CONFIG, c)
        return self.estado()

    def importar(self):
        import webview
        r = janela.create_file_dialog(webview.FileDialog.OPEN, file_types=TIPOS_IMPORTAR)
        if not r:
            return None
        try:
            return {"dados": importar(r[0])}
        except Exception as e:
            return {"erro": str(e)}

    def publicar(self, nova, rev_base):
        p = pasta()
        if not p or not p.is_dir():
            return {"erro": "Escolha a pasta da rede primeiro."}
        try:
            return {"rev": publicar(p, nova, rev_base)}
        except Conflito as e:
            return {"erro": str(e)}
        except OSError as e:
            return {"erro": f"Não foi possível gravar na pasta: {e}"}

    def ler_rascunho(self):
        return ler_json(pasta_config() / RASCUNHO)

    def salvar_rascunho(self, r):
        gravar_json(pasta_config() / RASCUNHO, r)
        return True

    def previa(self, dados):
        import webview
        p = pasta() or pathlib.Path(".")
        webview.create_window("Pré-visualização — Classificador CQR", html=montar_classificador(p, dados, app=False),
                              width=1366, height=768, maximized=True, text_select=True)
        return True

    def situacao_atualizacao(self):
        return atualizacao.situacao(pasta())

    def instalar_atualizacao(self):
        p = pasta()
        if not p or not p.is_dir():
            return {"ok": False, "mensagens": ["Escolha a pasta da rede primeiro."]}
        try:
            u = atualizacao.ultima_versao()
            return atualizacao.instalar(p, url=u["url"])
        except Exception as e:
            return {"ok": False, "mensagens": [f"A atualização não terminou: {e}"]}

    def reabrir(self):
        reabrir_programa(janela)


def main():
    global janela
    html = recurso("editor.html").read_text(encoding="utf-8")
    import webview
    if "--verificar" in sys.argv:
        import openpyxl  # noqa: F401  (confere que a leitura da planilha está no .exe; no uso normal só ao importar)
        if "@REGRAS@" in html or not recurso("classificador.html").exists():
            sys.exit(1)
        registrar_verificacao(f"ok versao={VERSAO} tela={len(html)}")
        return
    barra.preparar("editor")
    janela = webview.create_window(f"Editor CQR v{VERSAO}", html=html, js_api=Api(), width=1300, height=850,
                                   min_size=(900, 600), text_select=True)
    webview.start(barra.identificar_janela, ("editor",))


if __name__ == "__main__":
    main()
