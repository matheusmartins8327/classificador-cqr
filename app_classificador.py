"""Classificador CQR (programa das inspetoras).

Fica na pasta da rede (só ele aparece lá; a lista fica ao lado, oculta); cada computador abre por um atalho.
A tela vai junto com o código; a lista é lida da pasta ao abrir e conferida a cada 30 s.
Este módulo é carregado por iniciar.py (fixo no .exe), que pode trocá-lo pelo código atualizado pelo editor.
"""
import sys

from cqr import VERSAO
from cqr.atualizacao import versao_na_pasta
from cqr import barra
from cqr.comum import (LISTA, copiar_area_transferencia, gravar_json, ler_json, montar_classificador, pasta_config,
                       pasta_do_programa, reabrir_programa, registrar_verificacao)

PASTA = pasta_do_programa()
HIST = "historico.json"
janela = None


class Api:
    def copiar(self, texto):
        return copiar_area_transferencia(texto)

    def situacao(self):
        """Revisão da lista e versão do código publicadas agora na pasta (para avisar quando mudarem)."""
        dados = ler_json(PASTA / LISTA) or {}
        return {"rev": dados.get("rev"), "versao": versao_na_pasta(PASTA) or VERSAO}

    def recarregar(self):
        janela.load_html(montar_classificador(PASTA))

    def reabrir(self):
        reabrir_programa(janela)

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
        registrar_verificacao(f"ok versao={VERSAO} tela={len(html)}")
        return
    barra.preparar("classificador")
    janela = webview.create_window("Classificador CQR", html=html, js_api=Api(), width=1366, height=768,
                                   min_size=(1000, 600), maximized=True, text_select=True)
    webview.start(barra.identificar_janela, ("classificador",))


if __name__ == "__main__":
    main()
