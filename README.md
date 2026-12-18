# Classificador CQR

Programas do Windows para o CQR (Controle de Qualidade de Recebimento) montar o texto padronizado dos defeitos e a
classificação (A, B, C ou D) que vão para o MEGA. Seguem as mesmas regras de texto da planilha "Padronização de
comentários CQR", sem a tradução.

| Programa | Onde fica | Quem usa |
|---|---|---|
| **Classificador CQR.exe** | Na pasta da rede (é o único arquivo visível lá) | Inspetoras, por um atalho |
| **Editor CQR.exe** | No computador do administrador | Administrador |

A lista de defeitos não fica neste repositório: ela fica na pasta da rede, ao lado do Classificador, como arquivo
oculto (`lista.json`), junto com o código atualizado (`codigo-cqr.zip`, também oculto). As revisões anteriores ficam no computador do administrador
(`%APPDATA%\Classificador CQR\versoes`).

## Instalação (uma vez só)
1. Na [última versão](https://github.com/matheusmartins8327/classificador-cqr/releases/latest), baixe o
   **Editor CQR.exe** e o **Classificador CQR.exe** (o GitHub troca os espaços do nome por pontos; pode renomear).
   O programa não é assinado digitalmente: na primeira vez o Windows pode mostrar "O Windows protegeu o computador";
   clique em **Mais informações → Executar assim mesmo**.
2. Guarde o editor numa pasta sua e copie o **Classificador CQR.exe** para a pasta da rede (com leitura para as
   inspetoras e gravação só para você).
3. Abra o editor, clique em **Escolher pasta…** e aponte a pasta da rede.
4. Clique em **Importar…** e escolha a planilha "Padronização de comentários CQR" (.xlsx) ou o Classificador antigo
   (.html). Confira, escreva a descrição e clique em **Publicar na pasta**.
5. Em cada computador das inspetoras, abra uma vez o `Classificador CQR.exe` da pasta da rede. Ele instala uma cópia
   do programa no computador (`%LOCALAPPDATA%\Classificador CQR\programa`), cria o atalho **Classificador CQR** no
   Menu Iniciar e abre. Daí em diante use esse atalho ou fixe o ícone na barra de tarefas (com o programa aberto,
   botão direito no ícone → Fixar na barra de tarefas): a cópia local abre bem mais rápido. O editor faz o mesmo no
   seu computador. A lista e as atualizações continuam vindo da pasta da rede.

Os programas usam o WebView2 da Microsoft, que já vem no Windows 10 e 11.

## Atualizações
- **Os executáveis nunca são criados, trocados nem apagados pela atualização.** Eles são fixos: ao abrir, procuram o
  código mais novo e rodam com ele.
- **Programa novo**: quando houver uma versão nova no GitHub, o editor mostra "Há uma versão nova para carregar" com o
  que mudou. **Carregar nova atualização** baixa só o código (arquivo oculto `codigo-cqr.zip`, ao lado do
  Classificador na pasta da rede). Depois clique em **Reabrir o editor agora**. Quem estiver com o classificador
  aberto vê o botão amarelo "Nova versão do programa: clique para carregar"; quem abrir depois já pega a versão nova.
- **Lista nova**: ao publicar, quem estiver com o classificador aberto vê o botão amarelo "Nova lista rev. X: clique
  para carregar" (a janela confere a pasta a cada 30 segundos).
- Só uma mudança nos componentes do Windows (rara) exige baixar os .exe de novo; nesse caso as notas da versão avisam.
- A cópia local de cada computador só é refeita quando um .exe novo da pasta da rede é aberto (no mesmo lugar, então
  o atalho e o ícone fixado continuam valendo).

## Uso pelas inspetoras
- Tudo numa tela só, sem rolar: uma coluna por grupo, na cor da categoria, com a quantidade marcada no título.
  Em tela grande a letra cresce; em tela pequena, um grupo comprido se divide em duas colunas.
- Clique nos defeitos (ou digite parte do nome em **Buscar**: os termos achados ficam destacados no lugar; com um só
  resultado, **Enter** marca; **Esc** limpa a busca).
- Cotas: grade de letras A–Z em "Corrigir cota" e "Refugo de cota". Uma letra não fica nos dois ao mesmo tempo.
- **Limpeza** substitui todo o texto por LIMPEZA (classificação A) e desliga o resto.
- **Reclassificado como**: texto livre; vai em maiúsculas no fim do texto.
- O texto aparece no alto, com a classificação ao lado. **Copiar texto** copia para colar no MEGA; **Limpar Seleção** limpa tudo, sem pedir confirmação.
- **Últimos copiados** mostra os 10 últimos textos deste computador, para recuperar um texto colado errado.

## Regras (iguais às da planilha)
- O texto segue a ordem dos grupos (Acabamento, Ponta e ajustes, Retrabalho, Corrigir cota, Defeitos, Refugo de cota,
  reclassificação), separado por " / ", e não a ordem dos cliques.
- Cotas: "CORRIGIR COTA A, C" e "COTA B, D REFUGADA".
- Nada marcado: "OK". Classificação: a maior categoria marcada (D > C > B), senão A.

## Edição da lista
- Inclua, renomeie, reordene, mova de grupo ou inative termos (termos publicados não se excluem, se inativam). Termos
  repetidos, vazios ou com "/" impedem a publicação.
- **Pré-visualizar** abre o classificador com a lista em edição, sem publicar.
- Alterações não publicadas ficam guardadas e voltam ao reabrir o editor.
- O editor recusa publicar se a pasta tiver uma revisão mais nova que a que você editou.

## Desenvolvimento
- `iniciar.py` (+ `iniciar_classificador.py`, `iniciar_editor.py`): inicializador fixo que vai dentro dos .exe e escolhe
  entre o código embutido e o `codigo-cqr.zip` da pasta da rede. Mudanças nele só chegam baixando os .exe de novo.
- `src/`: telas (`classificador.html`, `editor.html`) e regras (`regras.js`); `cqr/`: núcleo em Python (pasta, publicação,
  importação, atualização); `app_classificador.py` e `app_editor.py`: os dois programas (pywebview).
- `python3 ferramentas/build.py` monta as telas em `cqr/recursos/` e o pacote `build/codigo-cqr.zip`. Para rodar pelo
  código: `pip install -r requirements.txt` e `python iniciar_editor.py` (a pasta do classificador é a atual ou `CQR_PASTA`).
- Testes: `python3 testes/test_python.py`, `node testes/telas.js` (Playwright, com a lista fictícia de
  `testes/lista-exemplo.json`) e `python3 testes/comparar_excel.py <planilha.xlsx>` (compara com a planilha original
  recalculada pelo LibreOffice).
- Nova versão: subir `VERSAO` em `cqr/__init__.py` e acrescentar o parágrafo "vX.YY: …" abaixo. Ao chegar no `main`,
  o GitHub Actions (`.github/workflows/versao.yml`) vê que a versão ainda não tem Release, monta os .exe no Windows,
  confere e publica.

## Versões
v1.00: primeira versão — classificador para as inspetoras e editor da lista para o administrador, a partir da planilha rev8.

v1.01: tela do classificador reorganizada para caber inteira sem rolar. Saiu o botão "Copiar classificação".

v2.00: viraram programas do Windows (Classificador CQR.exe e Editor CQR.exe). O classificador fica na pasta da rede e lê
de lá a lista e a tela; avisa quando há lista nova. O editor ganhou o botão "Carregar nova atualização", que baixa a
última versão do GitHub e atualiza a pasta da rede e o próprio editor, e a importação da planilha ou do classificador
antigo. A lista de defeitos saiu do repositório e passou a ficar só na pasta da rede.

v2.01: na pasta da rede fica só o Classificador CQR.exe. A tela passou para dentro do programa, a lista fica num
arquivo oculto ao lado dele e as revisões anteriores vão para o computador do administrador. Ao abrir o editor
atualizado, ele apaga sozinho a pasta app e o versao.json que a v2.00 tinha criado.

v2.02: corrigido o botão "Importar…" do editor, que não abria a janela de escolher o arquivo. Se alguma ação do editor
der erro, agora aparece uma mensagem em vez de não acontecer nada.

v3.00: a atualização não cria, troca nem apaga executáveis. Os dois .exe ficam fixos e, ao abrir, usam o código mais
novo publicado pelo editor na pasta da rede (arquivo oculto). O botão "Carregar nova atualização" baixa só esse código,
e o classificador aberto mostra o botão para carregar a versão nova. Para passar para a v3.00 é preciso baixar os dois
.exe uma última vez.

v3.01: o botão "Nova peça" passou a se chamar "Limpar Seleção" e limpa na hora, sem perguntar se o texto foi copiado.

v3.02: o repositório mudou para a conta matheusmartins8327. O editor passa a buscar as atualizações no endereço novo.

v3.03: corrigido o aviso "Failed to remove temporary directory" que aparecia e travava o programa ao clicar para reabrir depois de uma atualização. A cópia nova agora abre com a sua própria pasta temporária.

v3.04: novas cores das classificações: B em laranja e C em azul, com o texto em preto.

v3.05: os dois programas podem ser fixados na barra de tarefas (botão direito no ícone com o programa aberto → Fixar na barra de tarefas); o ícone fixado abre o .exe certo, mesmo na pasta da rede. O editor abre um pouco mais rápido (a leitura de planilhas só é carregada ao importar).

v3.06: abertura mais rápida. O Classificador CQR.exe da pasta da rede (e o Editor CQR.exe) agora instala na primeira
vez uma cópia do programa neste computador (em %LOCALAPPDATA%\Classificador CQR\programa) e cria o atalho no Menu
Iniciar; essa cópia abre sem descompactar nada. Use o atalho do Menu Iniciar (ou fixe o ícone na barra de tarefas).
A lista e as atualizações continuam vindo da pasta da rede, e nada novo é criado nela. Para passar para a v3.06 é
preciso trocar os dois .exe uma vez.
