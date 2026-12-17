# Classificador CQR — guia para o Claude

Programas do Windows (independentes do sistema de invoices) para as inspetoras do CQR montarem o texto dos defeitos e a
classificação A/B/C/D que vão para o MEGA. Tudo em português do Brasil.

- `Classificador CQR.exe` roda da pasta da rede e monta a tela a cada abertura com `app/classificador.html` + `lista.json`
  dessa pasta (`cqr.comum.montar_classificador`). `Editor CQR.exe` (computador do administrador) publica a lista
  (`cqr.publicar`, revisão anterior em `versoes/`) e instala atualizações baixadas do GitHub Releases (`cqr.atualizacao`).
- Telas em `src/` (pywebview: a página fala com o Python por `window.pywebview.api`); `python3 ferramentas/build.py`
  monta `build/`. Regras em `src/regras.js`, iguais às da planilha rev8: não mudar ordem nem formato do texto sem pedido.
- O repositório é **público**: nunca colocar a lista real de defeitos, planilhas, caminhos da rede, senhas ou dados de
  inspeção. Testes usam a lista fictícia `testes/lista-exemplo.json`.
- Testes: `python3 testes/test_python.py`, `node testes/telas.js` (com `NODE_PATH=$(npm root -g)`) e, com a planilha
  original fora do repositório, `python3 testes/comparar_excel.py <planilha.xlsx>`.
- Nova versão: subir `VERSAO` em `cqr/__init__.py`, parágrafo "vX.YY: …" no fim do README (linguagem de usuário), commit
  "vX.YY: resumo" e push no `main`: o Actions vê a versão sem Release, monta os .exe no Windows e publica a Release que
  o botão "Carregar nova atualização" do editor baixa (etiquetas não precisam ser enviadas). Conferir o Actions depois.
