"""Classificador CQR (programa das inspetoras).

Fica na pasta da rede junto com lista.json e app/; cada computador abre por um atalho.
Lê a tela e a lista da pasta ao abrir, então mudanças publicadas pelo editor valem sem instalar nada.
"""
import sys

from cqr import VERSAO
from cqr.comum import (LISTA, copiar_area_transferencia, gravar_json, ler_json, montar_classificador, pasta_config,
                       pasta_do_programa, versao_da_pasta)

PASTA = pasta_do_programa()
HIST = "historico.json"
janela = None


class Api:
    def copiar(self, texto):
        return copiar_area_transferencia(texto)

    def situacao(self):
        """Revisão da lista e versão do programa publicadas agora na pasta (para avisar quando mudarem)."""
        dados = ler_json(PASTA / LISTA) or {}
        return {"rev": dados.get("rev"), "versao": versao_da_pasta(PASTA) or VERSAO}

    def recarregar(self):
        janela.load_html(montar_classificador(PASTA))

    def historico(self):
        return ler_json(pasta_config() / HIST, []) or []

    def guardar_historico(self, lista):
        gravar_json(pasta_config() / HIST, list(lista)[:10])
        return True


def main():
    global janela
    html = montar_classificador(PASTA)
    import webview
    if "--verificar" in sys.argv:  # usado no GitHub para conferir o .exe montado (sai com código 0)
        if sys.stdout:
            print("ok", len(html), webview.__name__)
        return
    janela = webview.create_window("Classificador CQR", html=html, js_api=Api(), width=1366, height=768,
                                   min_size=(1000, 600), maximized=True, text_select=True)
    webview.start()


if __name__ == "__main__":
    main()
