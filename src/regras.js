/* Regras do texto e da classificação (as mesmas da planilha "Padronização de comentários CQR").
   Usado pelo classificador, pelo editor (pré-visualização) e pelos testes (node). */
var Regras = (function () {
  var LETRAS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("");
  var ORDEM_CLASSE = { A: 0, B: 1, C: 2, D: 3 };

  function normalizar(s) {
    return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toUpperCase().replace(/\s+/g, " ").trim();
  }

  function selecaoVazia() {
    return { limpeza: false, termos: {}, cotas: {}, reclass: "" };
  }

  /* dados: lista publicada; sel: { limpeza, termos: {id: true}, cotas: {grupoId: {letra: true}}, reclass }
     devolve { texto, classe } */
  function montar(dados, sel) {
    var t = dados.textos;
    if (sel.limpeza) return { texto: t.limpeza, classe: "A" };
    var partes = [], classe = "A";
    dados.grupos.forEach(function (g) {
      var marcou = false;
      if (g.tipo === "cotas") {
        var marcadas = sel.cotas[g.id] || {};
        var letras = LETRAS.filter(function (l) { return marcadas[l]; });
        if (letras.length) {
          partes.push(g.modelo.replace("{L}", letras.join(", ")));
          marcou = true;
        }
      } else {
        g.termos.forEach(function (termo) {
          if (termo.ativo && sel.termos[termo.id]) {
            partes.push(termo.texto);
            marcou = true;
          }
        });
      }
      if (marcou && ORDEM_CLASSE[g.classe] > ORDEM_CLASSE[classe]) classe = g.classe;
    });
    var codigo = String(sel.reclass || "").trim().toUpperCase();
    if (codigo) partes.push(t.reclass.replace("{C}", codigo));
    return { texto: partes.length ? partes.join(" / ") : t.ok, classe: classe };
  }

  /* problemas que impedem publicar uma lista (usado pelo editor) */
  function validar(dados) {
    var erros = [], vistos = {};
    var t = dados.textos || {};
    if (!normalizar(t.ok)) erros.push("O texto para peça sem defeito (OK) está vazio.");
    if (!normalizar(t.limpeza)) erros.push("O texto de Limpeza está vazio.");
    if (String(t.reclass || "").indexOf("{C}") < 0) erros.push("O texto da reclassificação precisa ter {C} no lugar do código.");
    dados.grupos.forEach(function (g) {
      if (!normalizar(g.nome)) erros.push("Há um grupo sem nome.");
      if (g.tipo === "cotas") {
        if (String(g.modelo || "").indexOf("{L}") < 0) erros.push("O modelo do grupo " + g.nome + " precisa ter {L} no lugar das letras.");
        return;
      }
      g.termos.forEach(function (termo) {
        var n = normalizar(termo.texto);
        if (!n) { erros.push("Há um termo vazio no grupo " + g.nome + "."); return; }
        if (termo.texto.indexOf("/") >= 0) erros.push("O termo \"" + termo.texto + "\" tem \"/\", que é o separador do texto.");
        if (vistos[n]) erros.push("O termo \"" + termo.texto + "\" aparece mais de uma vez (" + vistos[n] + " e " + g.nome + ").");
        else vistos[n] = g.nome;
      });
    });
    return erros;
  }

  return { LETRAS: LETRAS, normalizar: normalizar, selecaoVazia: selecaoVazia, montar: montar, validar: validar };
})();
if (typeof module !== "undefined") module.exports = Regras;
