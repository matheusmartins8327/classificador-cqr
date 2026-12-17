"""Testes do núcleo em Python (sem janela). Uso: python3 testes/test_python.py"""
import http.server
import io
import json
import os
import pathlib
import sys
import tempfile
import threading
import zipfile

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
TMP = pathlib.Path(tempfile.mkdtemp(prefix="cqr-teste-"))
os.environ["CQR_CONFIG"] = str(TMP / "config")

from cqr import VERSAO, atualizacao, comum, importar, publicar  # noqa: E402

EXEMPLO = json.loads((RAIZ / "testes/lista-exemplo.json").read_text(encoding="utf-8"))


def pacote(versao):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("Classificador CQR.exe", b"exe-classificador-" + versao.encode())
        z.writestr("Editor CQR.exe", b"exe-editor-" + versao.encode())
        z.writestr("app/classificador.html", (RAIZ / "build/classificador.html").read_text(encoding="utf-8").replace(
            "<title>Classificador CQR</title>", f"<title>Classificador CQR {versao}</title>"))
        z.writestr("versao.json", json.dumps({"versao": versao}))
    return buf.getvalue()


def teste_publicar():
    pasta = TMP / "rede1"
    pasta.mkdir()
    # tela sem lista avisa
    assert "ainda não foi publicada" in comum.montar_classificador(pasta)
    assert publicar.publicar(pasta, EXEMPLO, None) == 3
    nova = dict(EXEMPLO, rev=4)
    try:
        publicar.publicar(pasta, nova, 2)
        raise AssertionError("deveria recusar: base desatualizada")
    except publicar.Conflito as e:
        assert "rev. 3" in str(e)
    assert publicar.publicar(pasta, nova, 3) == 4
    # a revisão anterior vai para o computador do administrador, não para a pasta da rede
    assert json.loads((publicar.pasta_versoes() / "lista rev3.json").read_text(encoding="utf-8"))["rev"] == 3
    assert sorted(x.name for x in pasta.iterdir()) == ["lista.json"]
    if sys.platform == "win32":  # no Windows a lista fica oculta, inclusive depois de regravada
        import ctypes
        assert ctypes.windll.kernel32.GetFileAttributesW(str(pasta / "lista.json")) & 0x2
    assert comum.ler_json(pasta / "lista.json")["rev"] == 4
    html = comum.montar_classificador(pasta)
    assert '"rev":4' in html and "window.CQR = " in html and "@DADOS@" not in html and "/*@APP@*/" not in html
    assert comum.montar_classificador(pasta, app=False).count('"app":false') == 1
    print("publicar: ok")


def teste_importar():
    html_antigo = TMP / "Classificador CQR antigo.html"
    html_antigo.write_text('<html><script id="dados-cqr" type="application/json">' + comum.json_embutido(EXEMPLO) +
                           "</script></html>", encoding="utf-8")
    assert importar.importar(html_antigo)["rev"] == 3
    j = TMP / "lista.json"
    j.write_text(json.dumps(EXEMPLO), encoding="utf-8")
    assert importar.importar(j)["grupos"][0]["id"] == "acabamento"
    for ruim in ("x.txt",):
        try:
            importar.importar(TMP / ruim)
            raise AssertionError("deveria recusar")
        except ValueError:
            pass
    assert comum.comparar_versoes("2.10", "2.9") == 1 and comum.comparar_versoes("2.00", "2.00") == 0
    assert comum.comparar_versoes("v2.01", None) == 1
    print("importar e versões: ok")


def teste_atualizacao():
    # "GitHub" de mentira: releases/latest e o pacote
    zipdados = pacote("9.99")

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            if self.path.endswith("/releases/latest"):
                corpo = json.dumps({"tag_name": "v9.99", "published_at": "2026-12-20T10:00:00Z", "body": "Notas da versão",
                                    "assets": [{"name": "classificador-cqr.zip",
                                                "browser_download_url": f"http://127.0.0.1:{porta}/pacote.zip"}]}).encode()
            elif self.path == "/pacote.zip":
                corpo = zipdados
            else:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.end_headers()
            self.wfile.write(corpo)

    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    porta = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    atualizacao.API = f"http://127.0.0.1:{porta}"
    os.environ.pop("http_proxy", None), os.environ.pop("HTTP_PROXY", None)
    os.environ["no_proxy"] = "127.0.0.1"

    pasta = TMP / "rede2"
    pasta.mkdir()
    s = atualizacao.situacao(pasta)
    assert s["erro"] is None and s["ultima"]["versao"] == "9.99" and s["ha_nova"] and not s["tem_exe"], s
    r = atualizacao.instalar(pasta, url=s["ultima"]["url"], versao="9.99")
    assert r["ok"], r
    assert (pasta / "Classificador CQR.exe").read_bytes() == b"exe-classificador-9.99"
    assert sorted(x.name for x in pasta.iterdir()) == ["Classificador CQR.exe"], list(pasta.iterdir())
    assert atualizacao.versao_instalada(pasta) == "9.99"
    s = atualizacao.situacao(pasta)
    assert s["tem_exe"] and s["ha_nova"]  # este editor (v%s) ainda é mais velho que 9.99
    # pacote só com os .exe (sem app/ e versao.json) também serve
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("Classificador CQR.exe", b"exe-10")
        z.writestr("Editor CQR.exe", b"exe-10")
    assert atualizacao.instalar(pasta, pacote=zipfile.ZipFile(buf), versao="10.00")["ok"]
    assert atualizacao.versao_instalada(pasta) == "10.00"
    # pacote incompleto é recusado sem mexer na pasta
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("versao.json", "{}")
    try:
        atualizacao.instalar(pasta, pacote=zipfile.ZipFile(buf))
        raise AssertionError("deveria recusar pacote incompleto")
    except RuntimeError as e:
        assert "incompleto" in str(e)
    publicar.publicar(pasta, EXEMPLO, None)
    assert '"rev":3' in comum.montar_classificador(pasta)
    srv.shutdown()
    print("atualização: ok (editor v%s)" % VERSAO)


def teste_limpar_v200():
    """Pasta como a v2.00 deixava: app/, versao.json, versoes/ e lista.json visíveis."""
    pasta = TMP / "rede-v200"
    (pasta / "app").mkdir(parents=True)
    (pasta / "app/classificador.html").write_text("x", encoding="utf-8")
    (pasta / "versao.json").write_text('{"versao": "2.00"}', encoding="utf-8")
    (pasta / "versoes").mkdir()
    (pasta / "versoes/lista rev8.json").write_text('{"rev": 8}', encoding="utf-8")
    (pasta / "versoes/Classificador CQR (antigo).exe").write_bytes(b"x")
    (pasta / "Classificador CQR.exe").write_bytes(b"x")
    (pasta / "lista.json").write_text(json.dumps(dict(EXEMPLO, rev=9)), encoding="utf-8")
    feito = atualizacao.limpar_pasta(pasta)
    assert sorted(x.name for x in pasta.iterdir()) == ["Classificador CQR.exe", "lista.json"], feito
    assert (publicar.pasta_versoes() / "lista rev8.json").exists()
    assert atualizacao.versao_instalada(pasta) == "2.00"
    assert atualizacao.limpar_pasta(pasta) == []  # de novo: nada a fazer
    print("limpeza da pasta da v2.00: ok")


def teste_filtros_janela():
    """Os filtros da janela "Abrir" precisam passar na validação do pywebview (senão o botão não faz nada)."""
    from webview.util import parse_file_type
    import app_editor
    for t in app_editor.TIPOS_IMPORTAR:
        parse_file_type(t)
    print("filtros da janela Abrir: ok")


def teste_programas():
    import subprocess
    pasta = TMP / "rede1"
    for prog in ("app_classificador.py", "app_editor.py"):
        r = subprocess.run([sys.executable, str(RAIZ / prog), "--verificar"], capture_output=True, text=True,
                           env=dict(os.environ, CQR_PASTA=str(pasta)), cwd=RAIZ)
        assert r.returncode == 0 and r.stdout.startswith("ok"), (prog, r.stdout, r.stderr)
    print("programas (--verificar): ok")


if __name__ == "__main__":
    teste_publicar()
    teste_importar()
    teste_atualizacao()
    teste_limpar_v200()
    teste_filtros_janela()
    teste_programas()
