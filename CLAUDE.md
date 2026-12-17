# Classificador CQR — guia para o Claude

Programas do Windows (independentes do sistema de invoices) para as inspetoras do CQR montarem o texto dos defeitos e a
classificação A/B/C/D que vão para o MEGA. Tudo em português do Brasil.

- Na pasta da rede o usuário quer **só o `Classificador CQR.exe` visível**: nada de criar outros arquivos ou pastas lá.
  A tela vai dentro do .exe; a lista é `lista.json` **oculto** ao lado dele (`cqr.comum.montar_classificador`).
  `Editor CQR.exe` (computador do administrador) publica a lista (`cqr.publicar`; revisões anteriores e versão
  instalada ficam em `%APPDATA%\Classificador CQR`), instala atualizações do GitHub Releases e limpa a pasta
  (`cqr.atualizacao`). O pacote ainda leva `app/` e `versao.json` só para o editor v2.00 conseguir atualizar.
- Telas em `src/` (pywebview: a página fala com o Python por `window.pywebview.api`); `python3 ferramentas/build.py`
  monta `build/`. Regras em `src/regras.js`, iguais às da planilha rev8: não mudar ordem nem formato do texto sem pedido.
- O repositório é **público**: nunca colocar a lista real de defeitos, planilhas, caminhos da rede, senhas ou dados de
  inspeção. Testes usam a lista fictícia `testes/lista-exemplo.json`.
- Testes: `python3 testes/test_python.py`, `node testes/telas.js` (com `NODE_PATH=$(npm root -g)`) e, com a planilha
  original fora do repositório, `python3 testes/comparar_excel.py <planilha.xlsx>`.
- Nova versão: subir `VERSAO` em `cqr/__init__.py`, parágrafo "vX.YY: …" no fim do README (linguagem de usuário), commit
  "vX.YY: resumo" e push no `main`: o Actions vê a versão sem Release, monta os .exe no Windows e publica a Release que
  o botão "Carregar nova atualização" do editor baixa (etiquetas não precisam ser enviadas). Conferir o Actions depois.
