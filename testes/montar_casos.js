// Lê {dados, casos:[sel...]} da entrada padrão e devolve [{texto, classe}] com as regras do classificador.
const Regras = require("../src/regras.js");
let entrada = "";
process.stdin.on("data", (c) => (entrada += c));
process.stdin.on("end", () => {
  const { dados, casos } = JSON.parse(entrada);
  process.stdout.write(JSON.stringify(casos.map((s) => Regras.montar(dados, s))));
});
