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
    """Pacote de código como o do GitHub, com outra versão."""
    destino = TMP / f"codigo-{versao}.zip"
    import subprocess
    subprocess.run([sys.executable, str(RAIZ / "ferramentas/build.py"), "--pacote-teste", str(destino), versao],
                   check=True, capture_output=True)
    return destino.read_bytes()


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
    # "GitHub" de mentira: releases/latest e o pacote de código
    zipdados = pacote("9.99")

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            if self.path.endswith("/releases/latest"):
                corpo = json.dumps({"tag_name": "v9.99", "published_at": "2026-12-20T10:00:00Z", "body": "Notas da versão",
                                    "assets": [{"name": "codigo-cqr.zip",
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
    os.environ["no_proxy"] = "127.0.0.1"

    pasta = TMP / "rede2"
    pasta.mkdir()
    (pasta / "Classificador CQR.exe").write_bytes(b"exe-original")
    s = atualizacao.situacao(pasta)
    assert s["erro"] is None and s["ultima"]["versao"] == "9.99" and s["ha_nova"] and s["pasta"] is None, s
    r = atualizacao.instalar(pasta, url=s["ultima"]["url"])
    assert r["ok"] and r["versao"] == "9.99", r
    # nenhum executável criado, trocado ou apagado: só o pacote de código ao lado
    assert sorted(x.name for x in pasta.iterdir()) == ["Classificador CQR.exe", "codigo-cqr.zip"]
    assert (pasta / "Classificador CQR.exe").read_bytes() == b"exe-original"
    assert atualizacao.versao_na_pasta(pasta) == "9.99"
    s = atualizacao.situacao(pasta)
    assert not s["ha_nova"] and s["reabrir"], s
    # pacotes ruins são recusados sem mexer na pasta
    for ruim, motivo in ((b"nao e zip", "válido"), (_zip({"versao.json": "{}"}), "incompleto"),
                         (_zip(dict({n: "x" for n in atualizacao.OBRIGATORIOS}, **{"versao.json": '{"versao":"1"}',
                                                                                     "a.exe": "x"})), "executáveis")):
        try:
            atualizacao.instalar(pasta, dados=ruim)
            raise AssertionError("deveria recusar")
        except RuntimeError as e:
            assert motivo in str(e), e
    assert atualizacao.versao_na_pasta(pasta) == "9.99"
    srv.shutdown()
    print("atualização: ok (editor v%s)" % VERSAO)


def _zip(arquivos):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, c in arquivos.items():
            z.writestr(n, c)
    return buf.getvalue()


def teste_limpar_v200():
    """Pasta como a v2.00 deixava: app/, versao.json, versoes/ e lista.json visíveis. Executáveis ficam intactos."""
    pasta = TMP / "rede-v200"
    (pasta / "app").mkdir(parents=True)
    (pasta / "app/classificador.html").write_text("x", encoding="utf-8")
    (pasta / "versao.json").write_text('{"versao": "2.00"}', encoding="utf-8")
    (pasta / "versoes").mkdir()
    (pasta / "versoes/lista rev8.json").write_text('{"rev": 8}', encoding="utf-8")
    (pasta / "Classificador CQR.exe").write_bytes(b"x")
    (pasta / "Classificador CQR (antigo).exe").write_bytes(b"x")
    (pasta / "lista.json").write_text(json.dumps(dict(EXEMPLO, rev=9)), encoding="utf-8")
    feito = atualizacao.limpar_pasta(pasta)
    assert sorted(x.name for x in pasta.iterdir()) == ["Classificador CQR (antigo).exe", "Classificador CQR.exe",
                                                       "lista.json"], feito
    assert (publicar.pasta_versoes() / "lista rev8.json").exists()
    assert atualizacao.limpar_pasta(pasta) == []  # de novo: nada a fazer
    print("limpeza da pasta da v2.00 (sem tocar em executáveis): ok")


def teste_inicializador():
    """iniciar.py usa o código mais novo da pasta e volta ao embutido se o código da pasta estiver estragado."""
    import subprocess
    pasta = TMP / "rede-inic"
    pasta.mkdir()
    publicar.publicar(pasta, EXEMPLO, None)
    saida = TMP / "saida.txt"
    env = dict(os.environ, CQR_PASTA=str(pasta), CQR_SAIDA=str(saida), CQR_LOCAL=str(TMP / "local"))

    def rodar():
        saida.unlink(missing_ok=True)
        r = subprocess.run([sys.executable, str(RAIZ / "iniciar_classificador.py"), "--verificar"],
                           capture_output=True, text=True, env=env, cwd=TMP)
        assert r.returncode == 0, r.stderr
        return saida.read_text(encoding="utf-8")

    assert f"versao={VERSAO}" in rodar()  # sem código na pasta: o embutido
    (pasta / "codigo-cqr.zip").write_bytes(pacote("99.00"))
    assert "versao=99.00" in rodar()  # código mais novo na pasta
    (pasta / "codigo-cqr.zip").write_bytes(pacote("1.00"))
    assert f"versao={VERSAO}" in rodar()  # código mais velho: ignora
    estragado = _zip({"versao.json": '{"versao": "98.00"}', "cqr/__init__.py": "raise ImportError('quebrado')",
                      "app_classificador.py": "x"})
    (pasta / "codigo-cqr.zip").write_bytes(estragado)
    assert f"versao={VERSAO}" in rodar()  # estragado: volta ao embutido
    # o editor procura o código na pasta guardada na configuração
    gravar = pathlib.Path(os.environ["CQR_CONFIG"]) / "Classificador CQR"
    gravar.mkdir(parents=True, exist_ok=True)
    (gravar / "config.json").write_text(json.dumps({"pasta": str(pasta)}), encoding="utf-8")
    (pasta / "codigo-cqr.zip").write_bytes(pacote("99.00"))
    r = subprocess.run([sys.executable, str(RAIZ / "iniciar_editor.py"), "--verificar"], capture_output=True, text=True,
                       env=dict(env, CQR_PASTA=""), cwd=TMP)
    assert r.returncode == 0 and "versao=99.00" in saida.read_text(encoding="utf-8"), r.stderr
    print("inicializador (código novo, antigo e estragado): ok")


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
                           env=dict(os.environ, CQR_PASTA=str(pasta), CQR_SAIDA=""), cwd=RAIZ)
        assert r.returncode == 0 and r.stdout.startswith("ok"), (prog, r.stdout, r.stderr)
    print("programas (--verificar): ok")


def teste_reabrir():
    from cqr.comum import ambiente_reabrir
    env = ambiente_reabrir({"PATH": "x", "_MEIPASS2": "a", "_PYI_APPLICATION_HOME_DIR": "b", "CQR_CODIGO": "c",
                            "APPDATA": "d"})
    assert env == {"PATH": "x", "APPDATA": "d", "PYINSTALLER_RESET_ENVIRONMENT": "1"}, env
    print("reabrir (sem herdar a pasta temporária): ok")


def teste_barra():
    from cqr import barra
    v = barra.valores_da_janela("classificador")
    assert v[barra.PID_ID] == "Quinelato.ClassificadorCQR" and v[barra.PID_NOME] == "Classificador CQR", v
    assert v[barra.PID_COMANDO].startswith('"') and v[barra.PID_ICONE].endswith(",0"), v
    if sys.platform != "win32":
        print("barra de tarefas: ok (só os valores; a janela é testada no Windows)")
        return
    import ctypes
    u = ctypes.windll.user32
    u.CreateWindowExW.restype = ctypes.c_void_p
    hwnd = u.CreateWindowExW(0, "STATIC", "teste", 0x10000000 | 0x00C00000, 0, 0, 200, 100, None, None, None, None)
    assert hwnd
    ctypes.oledll.ole32.CoInitialize(None)
    assert hwnd in barra._janelas_do_processo()
    barra.gravar_propriedades(hwnd, v)
    lido = barra.ler_propriedades(hwnd, list(v))
    assert lido == v, (lido, v)
    u.DestroyWindow(ctypes.c_void_p(hwnd))
    pasta = tempfile.mkdtemp()
    os.environ["CQR_ATALHOS"] = pasta
    alvo = os.path.join(pasta, "Classificador CQR.exe")
    open(alvo, "wb").close()
    lnk = barra.criar_atalho("app_classificador", alvo)
    assert lnk.endswith("Classificador CQR.lnk") and barra.mesmo_caminho(barra.ler_atalho(lnk), alvo), (lnk, barra.ler_atalho(lnk), alvo)
    assert barra.criar_atalho("app_classificador", alvo) == lnk  # já existe: não recria
    del os.environ["CQR_ATALHOS"]
    print("barra de tarefas (janela do Windows): ok")


def teste_copia_local():
    import iniciar
    base = pathlib.Path(tempfile.mkdtemp())
    os.environ["CQR_LOCAL"] = str(base / "local")
    rede = base / "rede"
    rede.mkdir()
    nome = "Classificador CQR" + (".exe" if sys.platform == "win32" else "")

    def pacote(ident, conteudo):
        d = base / ident
        d.mkdir()
        with zipfile.ZipFile(d / "programa.zip", "w") as z:
            z.writestr(nome, conteudo)
            z.writestr("_internal/x.txt", ident)
        (d / "programa.txt").write_text(ident, encoding="utf-8")
        return d
    antes = sys.executable
    sys.executable = str(rede / nome)
    try:
        exe = iniciar._instalar_local("app_classificador", pacote("classificador-1", b"um"))
        anotada = (exe.parent / "pasta-da-rede.txt").read_text(encoding="utf-8")
        assert exe.read_bytes() == b"um" and os.path.realpath(anotada) == os.path.realpath(rede), anotada
        assert iniciar._instalar_local("app_classificador", base / "classificador-1") == exe  # já instalada
        exe2 = iniciar._instalar_local("app_classificador", pacote("classificador-2", b"dois"))
        assert exe2 == exe and exe.read_bytes() == b"dois", "o caminho fica o mesmo (atalho e ícone fixado)"
        sobras = [p.name for p in exe.parent.parent.iterdir()]
        assert sobras == ["classificador"], sobras
        assert list(rede.iterdir()) == [], "nada é criado na pasta da rede"
    finally:
        sys.executable = antes
        del os.environ["CQR_LOCAL"]
    print("cópia local (instala, atualiza no mesmo caminho, nada na rede): ok")


if __name__ == "__main__":
    teste_publicar()
    teste_importar()
    teste_atualizacao()
    teste_limpar_v200()
    teste_inicializador()
    teste_filtros_janela()
    teste_reabrir()
    teste_barra()
    teste_copia_local()
    teste_programas()
