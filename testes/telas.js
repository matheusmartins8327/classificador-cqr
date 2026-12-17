// Teste das telas no Chromium (Playwright), com a lista de exemplo e o programa simulado.
// Uso: python3 ferramentas/build.py && node testes/telas.js [pasta para capturas]
const { chromium } = require("playwright");
const path = require("path");
const fs = require("fs");
const os = require("os");
const { execFileSync } = require("child_process");
const assert = require("assert");

const RAIZ = path.join(__dirname, "..");
const CAPT = process.argv[2];
const EXEMPLO = JSON.parse(fs.readFileSync(path.join(__dirname, "lista-exemplo.json"), "utf8"));
const TMP = fs.mkdtempSync(path.join(os.tmpdir(), "cqr-telas-"));

// monta as telas do jeito que o programa monta (cqr.comum.montar_classificador)
function montar(app) {
  const py = `import json,sys; sys.path.insert(0, ${JSON.stringify(RAIZ)}); from cqr.comum import montar_classificador
d=json.load(open(${JSON.stringify(path.join(__dirname, "lista-exemplo.json"))}, encoding="utf-8"))
sys.stdout.reconfigure(encoding="utf-8"); print(montar_classificador(".", d, app=${app ? "True" : "False"}))`;
  const arq = path.join(TMP, app ? "app.html" : "navegador.html");
  fs.writeFileSync(arq, execFileSync("python3", ["-c", py], { encoding: "utf8" }));
  return "file://" + arq;
}

// imita window.pywebview.api do programa (o Python de verdade é testado em test_python.py)
function apiFalsa(estadoInicial) {
  return `(() => {
    const st = ${JSON.stringify(estadoInicial)};
    window.__chamadas = [];
    const api = {
      copiar: async (t) => { window.__chamadas.push(["copiar", t]); return true; },
      historico: async () => st.historico || [],
      guardar_historico: async (h) => { st.historico = h; window.__chamadas.push(["historico", h.length]); return true; },
      situacao: async () => ({ rev: st.revPasta, versao: st.versaoPasta }),
      recarregar: async () => { window.__chamadas.push(["recarregar"]); },
      estado: async () => ({ pasta: st.pasta, pasta_ok: !!st.pasta, versao: "2.00", lista: st.lista }),
      escolher_pasta: async () => { st.pasta = "\\\\\\\\servidor\\\\CQR"; return api.estado(); },
      importar: async () => ({ dados: st.importavel }),
      publicar: async (nova, revBase) => {
        const atual = st.lista ? st.lista.rev : null;
        if (atual !== revBase) return { erro: "A pasta tem a rev. " + atual };
        st.lista = nova; window.__chamadas.push(["publicar", nova.rev]); return { rev: nova.rev };
      },
      ler_rascunho: async () => st.rascunho || null,
      salvar_rascunho: async (r) => { st.rascunho = r; return true; },
      previa: async () => true,
      situacao_atualizacao: async () => ({ editor: "3.00", pasta: st.pasta ? "3.00" : null, erro: null, reabrir: false,
        ultima: { versao: "3.01", data: "2026-12-20", notas: "v3.01: melhorias", url: "x" }, ha_nova: true }),
      instalar_atualizacao: async () => { window.__chamadas.push(["instalar"]);
        return { ok: true, versao: "3.01", mensagens: ["Código da versão 3.01 publicado na pasta da rede."] }; },
      reabrir: async () => { window.__chamadas.push(["reabrir"]); },
    };
    window.__st = st;
    window.pywebview = { api };
    setTimeout(() => window.dispatchEvent(new Event("pywebviewready")), 50);
  })();`;
}

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1366, height: 657 } }); /* 1366x768 menos barras do Windows */
  await ctx.grantPermissions(["clipboard-read", "clipboard-write"]);

  // ---------- classificador no navegador (sem programa) ----------
  const p = await ctx.newPage();
  const erros = [];
  p.on("pageerror", (e) => erros.push(e.message));
  await p.goto(montar(false));
  const texto = () => p.inputValue("#texto");
  const classe = () => p.textContent("#classe");
  assert.equal(await texto(), "OK");
  assert.equal(await classe(), "A");
  assert.match(await p.textContent("#rev"), /rev\. 3/);
  await p.click('button.termo:text-is("ACABAMENTO BRILHANTE")');
  assert.equal(await classe(), "B");
  await p.click('button.termo:text-is("PEÇA QUEBRADA")');
  await p.click('button.termo:text-is("AFIAÇÃO")');
  await p.click('[data-grupo="corrigir_cota"][data-letra="C"]');
  await p.click('[data-grupo="corrigir_cota"][data-letra="A"]');
  await p.fill("#reclass", " xy.123.45 ");
  assert.equal(await texto(), "ACABAMENTO BRILHANTE / AFIAÇÃO / CORRIGIR COTA A, C / PEÇA QUEBRADA / RECLASSIFICADO COMO XY.123.45");
  assert.equal(await classe(), "D");
  await p.click('[data-grupo="refugo_cota"][data-letra="C"]');
  assert.match(await texto(), /CORRIGIR COTA A \/ PEÇA QUEBRADA \/ COTA C REFUGADA/);
  assert.match(await p.textContent("#aviso"), /cota C saiu de/);
  assert.equal(await p.locator("#copiar-classe").count(), 0);
  await p.fill("#busca", "unidades falt");
  await p.press("#busca", "Enter");
  assert.match(await texto(), /UNIDADES FALTANDO/);
  assert.ok(await p.evaluate(() => document.documentElement.scrollHeight <= window.innerHeight), "a página não deveria rolar");
  await p.click("#copiar-texto");
  await p.waitForFunction(() => document.querySelector("#copiar-texto").textContent.includes("✓"));
  assert.equal(await p.evaluate(() => navigator.clipboard.readText()), await texto());
  assert.match(await p.textContent("#lista-historico"), /UNIDADES FALTANDO/);
  p.once("dialog", (d) => d.accept());
  await p.click("#btn-limpeza");
  assert.equal(await texto(), "LIMPEZA");
  assert.equal(await p.isDisabled("#reclass"), true);
  await p.click("#btn-limpeza");
  await p.click('button.termo:text-is("TRINCAS")');
  let perguntou = false;
  p.once("dialog", (d) => { perguntou = true; d.accept(); });
  await p.click("#nova");
  assert.ok(!perguntou);
  p.removeAllListeners("dialog");
  assert.equal(await texto(), "OK");
  assert.equal(await p.isVisible("#btn-atualizar"), false);
  assert.deepEqual(erros, []);
  console.log("classificador (navegador): ok");

  // ---------- classificador no programa (api simulada) ----------
  const a = await ctx.newPage();
  const errosA = [];
  a.on("pageerror", (e) => errosA.push(e.message));
  await a.clock.install();
  await a.addInitScript(apiFalsa({ historico: [{ quando: "2026-12-01T10:00:00Z", texto: "TEXTO ANTIGO", classe: "B" }], revPasta: 3, versaoPasta: "3.00" }));
  await a.goto(montar(true));
  await a.clock.runFor(200);
  await a.click('button.termo:text-is("SINO")');
  await a.click("#copiar-texto");
  await a.waitForFunction(() => document.querySelector("#copiar-texto").textContent.includes("✓"));
  const ch = await a.evaluate(() => window.__chamadas);
  assert.deepEqual(ch[0], ["copiar", "SINO"]);
  assert.deepEqual(ch[1], ["historico", 2]);
  await a.click("#btn-hist");
  assert.match(await a.textContent("#lista-historico"), /SINO[\s\S]*TEXTO ANTIGO/);
  // lista nova publicada na pasta: aparece o botão e recarrega
  assert.equal(await a.isVisible("#btn-atualizar"), false);
  await a.evaluate(() => { window.__st.revPasta = 4; });
  await a.clock.runFor(31000);  // a janela confere a pasta a cada 30 s
  await a.waitForFunction(() => /lista rev\. 4/.test(document.querySelector("#btn-atualizar").textContent));
  assert.equal(await a.isVisible("#btn-atualizar"), true);
  a.once("dialog", (d) => d.accept());  // a peça marcada já foi copiada: não pergunta; se perguntar, aceita
  await a.click("#btn-atualizar");
  await a.waitForFunction(() => window.__chamadas.some((c) => c[0] === "recarregar"));
  // código novo publicado pelo editor: o botão reabre o programa (para o inicializador carregar o código novo)
  await a.evaluate(() => { window.__st.versaoPasta = "9.00"; });
  await a.clock.runFor(31000);
  await a.waitForFunction(() => /versão 9\.00 do programa/.test(document.querySelector("#btn-atualizar").textContent));
  await a.click("#btn-atualizar");
  await a.waitForFunction(() => window.__chamadas.some((c) => c[0] === "reabrir"));
  assert.deepEqual(errosA, []);
  console.log("classificador (programa): ok");

  // ---------- editor (api simulada) ----------
  const e = await ctx.newPage();
  const errosE = [];
  e.on("pageerror", (x) => errosE.push(x.message));
  await e.addInitScript(apiFalsa({ pasta: null, lista: null, importavel: EXEMPLO }));
  await e.goto("file://" + path.join(RAIZ, "cqr/recursos/editor.html"));
  await e.waitForFunction(() => /Escolha a pasta/.test(document.querySelector("#estado-pasta").textContent));
  assert.equal(await e.isDisabled("#atualizar"), true);
  await e.click("#escolher-pasta");
  await e.waitForFunction(() => /sem lista publicada/.test(document.querySelector("#estado-pasta").textContent));
  assert.equal(await e.isVisible("#sem-lista"), true);
  // primeira publicação a partir da importação
  await e.click("#importar");
  await e.waitForFunction(() => /Primeira publicação/.test(document.querySelector("#mudancas").textContent));
  await e.fill("#nota", "Carga inicial");
  await e.click("#publicar");
  await e.waitForFunction(() => /Rev\. 3 publicada/.test(document.querySelector("#resultado-publicar").textContent));
  // edição: inclui, inativa, duplicado bloqueia
  await e.fill('input[data-add="defeitos"]', "falha na pintura");
  await e.press('input[data-add="defeitos"]', "Enter");
  await e.locator("tr", { has: e.locator('input[value="SINO"]') }).locator('input[type="checkbox"]').uncheck();
  assert.match(await e.textContent("#mudancas"), /Novo termo em Defeitos: FALHA NA PINTURA/);
  assert.match(await e.textContent("#mudancas"), /Inativado: SINO/);
  await e.fill('input[data-add="acabamento"]', "Peça quebrada");
  await e.press('input[data-add="acabamento"]', "Enter");
  assert.match(await e.textContent("#erros"), /aparece mais de uma vez/);
  assert.equal(await e.isDisabled("#publicar"), true);
  await e.locator("tr.novo", { has: e.locator('input[value="PEÇA QUEBRADA"]') }).locator('button[title^="Excluir"]').click();
  // rascunho recuperado ao reabrir
  const st = await e.evaluate(() => window.__st);
  await e.close();
  const e2 = await ctx.newPage();
  e2.on("pageerror", (x) => errosE.push(x.message));
  await e2.addInitScript(apiFalsa(st));
  await e2.goto("file://" + path.join(RAIZ, "cqr/recursos/editor.html"));
  await e2.waitForFunction(() => /recuperadas/.test(document.querySelector("#resultado-publicar").textContent));
  assert.match(await e2.textContent("#mudancas"), /FALHA NA PINTURA/);
  await e2.fill("#nota", "Incluído FALHA NA PINTURA, inativado SINO");
  await e2.click("#publicar");
  await e2.waitForFunction(() => /Rev\. 4 publicada/.test(document.querySelector("#resultado-publicar").textContent));
  assert.match(await e2.textContent("#historico"), /rev\. 4 .*FALHA NA PINTURA[\s\S]*rev\. 3 .*Carga inicial/);
  // conflito: outra pessoa publicou antes
  await e2.evaluate(() => { window.__st.lista = Object.assign({}, window.__st.lista, { rev: 9 }); });
  await e2.fill('input[data-add="defeitos"]', "risco");
  await e2.press('input[data-add="defeitos"]', "Enter");
  await e2.fill("#nota", "Incluído RISCO");
  await e2.click("#publicar");
  await e2.waitForFunction(() => /rev\. 9/.test(document.querySelector("#resultado-publicar").textContent));
  // atualização do programa
  assert.match(await e2.textContent("#estado-atualizacao"), /Última no GitHub: v3\.01/);
  assert.equal(await e2.isDisabled("#atualizar"), false);
  e2.once("dialog", (d) => d.accept());
  await e2.click("#atualizar");
  await e2.waitForFunction(() => /Atualização carregada/.test(document.querySelector("#resultado-atualizacao").textContent));
  await e2.click('#resultado-atualizacao button:text-is("Reabrir o editor agora")');
  assert.ok((await e2.evaluate(() => window.__chamadas)).some((c) => c[0] === "reabrir"));
  if (CAPT) await e2.screenshot({ path: path.join(CAPT, "editor.png") });
  assert.deepEqual(errosE, []);
  console.log("editor: ok (importação, publicação, rascunho, conflito, atualização)");

  await browser.close();
})().catch((err) => { console.error(err); process.exit(1); });
