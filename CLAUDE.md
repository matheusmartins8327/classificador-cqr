# Classificador CQR — guia para o Claude

Programas do Windows (independentes do sistema de invoices) para as inspetoras do CQR montarem o texto dos defeitos e a
classificação A/B/C/D que vão para o MEGA. Tudo em português do Brasil.

- **A atualização nunca cria, troca ou apaga executáveis** (pedido do usuário depois que a troca de .exe sumiu com o
  editor). Os .exe são fixos: `iniciar.py` (dentro deles) usa o `codigo-cqr.zip` oculto da pasta da rede se for mais
  novo, extraído em `%LOCALAPPDATA%\Classificador CQR\codigo`. Mudar `iniciar.py`, dependências ou opções do
  PyInstaller exige o usuário baixar os .exe de novo: evitar e avisar nas notas.
- Na pasta da rede o usuário quer **só o `Classificador CQR.exe` visível**: a lista (`lista.json`) e o código ficam
  ocultos. Revisões anteriores da lista ficam em `%APPDATA%\Classificador CQR\versoes`.
- Telas em `src/` (pywebview: a página fala com o Python por `window.pywebview.api`); `python3 ferramentas/build.py`
  monta `cqr/recursos/` e `build/codigo-cqr.zip`. Regras em `src/regras.js`, iguais às da planilha rev8: não mudar ordem nem formato do texto sem pedido.
- O repositório é **público**: nunca colocar a lista real de defeitos, planilhas, caminhos da rede, senhas ou dados de
  inspeção. Testes usam a lista fictícia `testes/lista-exemplo.json`.
- Testes: `python3 testes/test_python.py`, `node testes/telas.js` (com `NODE_PATH=$(npm root -g)`) e, com a planilha
  original fora do repositório, `python3 testes/comparar_excel.py <planilha.xlsx>`.
- Nova versão: subir `VERSAO` em `cqr/__init__.py`, parágrafo "vX.YY: …" no fim do README (linguagem de usuário), commit
  "vX.YY: resumo" e push no `main`: o Actions vê a versão sem Release, monta os .exe no Windows e publica a Release que
  o botão "Carregar nova atualização" do editor baixa (etiquetas não precisam ser enviadas). Conferir o Actions depois.
- Cópia local (v3.06): o .exe único leva dentro o programa em pasta (`--onedir`, `ferramentas/empacotar_local.py`) e,
  ao abrir, instala em `%LOCALAPPDATA%\Classificador CQR\programa\<classificador|editor>` (caminho fixo), cria o
  atalho no Menu Iniciar (`cqr/barra.py`) e abre a cópia. A do classificador acha a pasta da rede por
  `pasta-da-rede.txt`. Nada é criado na pasta da rede. `CQR_SEM_COPIA_LOCAL=1` desliga (testes).
