# CLAUDE.md

Instruções para o Claude ao trabalhar neste repositório.

## Antes de qualquer alteração

1. Ler `REGRAS.md` inteiro. Ele define o comportamento; o código o implementa.
2. Toda mudança de regra altera, no mesmo PR, `REGRAS.md`, `tests/matriz_regras.yaml` e os testes.
3. Rodar `ruff check .`, `ruff format --check .` e `pytest` antes de abrir PR.

## Pastas e arquivos

- Pasta operacional no computador do usuário: `G:\Meu Drive\Tuba\partituras_claude` (sincronizada com o Google Drive). Acessá-la pelas ferramentas do dispositivo conectado.
- HTMLs canônicos com nome fixo: `Xamego.html`, `Skaravana.html`, `Fanfarock.html`. A origem de cada um está em `ORIGEM_DA_COPIA.json`.
- Entradas dos testes: `partituras_claude/testes/golden_repertorio/`.
- Nunca gravar na pasta `G:\Meu Drive\Tuba\Partituras_kindle` nem no repositório `pliplinio/org_partituras`: pertencem à versão ChatGPT.

## Limites do ambiente que já causaram problemas

- **Gmail conectado:** cada chamada aceita no máximo 4,2 MB (cerca de 3,1 MB de anexo). Os PDFs têm de 4 a 5 MB. Envio direto e rascunho falham pelo mesmo limite. O caminho que funciona é o Gmail no navegador do app, botão "Inserir arquivos do Drive", opção **anexo** (nunca link). Testado em 15/11/2026.
- **Download do Drive pelo conector** devolve o arquivo em base64 no contexto: inviável para HTMLs de 5 a 7 MB. Ler e gravar pela pasta sincronizada.
- **Quebras de linha CRLF:** os HTMLs canônicos usam CRLF. Ler e gravar em bytes; `read_text`/`write_text` convertem as quebras e alteram o arquivo inteiro.
- **Conversão HTML → PDF:** WeasyPrint gerou 106 páginas em vez de 28 no Skaravana. Usar só Chromium headless com o tamanho de página do template.
- **Espelho em `/mnt/user-data/outputs`:** essa pasta é um disco de rede (rclone) que troca o ID
  (inode) do arquivo a cada gravação, mesmo reescrevendo no lugar. A checagem de HTML-08 em
  `promover` bloqueia. Achado em 29/11/2026. Montar o espelho em disco local e usar `outputs`
  só para o `device_commit_files`.
- **Biblioteca Kindle:** a Amazon não sobrescreve documentos de mesmo nome. A limpeza de versões antigas é feita em `amazon.com.br`, página "Gerencie seu conteúdo e dispositivos", no navegador do app, com a lista confirmada pelo usuário antes de excluir.

## Partituras no MuseScore (edição direta)

O usuário autorizou em caráter permanente (24/12/2026), para este projeto, o acesso às pastas
abaixo e ao MuseScore Studio 4 instalado no computador dele, para alterar diretamente os `.mscz`
das fanfarras quando ele pedir uma alteração. Não perguntar no chat se pode acessar.

| Fanfarra | Pasta dos `.mscz` |
| --- | --- |
| Skaravana | `G:\Meu Drive\Tuba\Skaravana\Skaravana Musescore` |
| Xamego | `C:\Users\plipl\OneDrive\Documentos\MuseScore4\Scores\Fanfarras\Xamego\Xamego Musescore` |
| Fanfarock | `C:\Users\plipl\OneDrive\Documentos\MuseScore4\Scores\Fanfarras\Fanfarock_\Musescore Fanfarock` |

- **Arquivo novo vai sempre na pasta da fanfarra da música**, nunca na raiz `Scores` nem em outra
  pasta. Se o pedido não disser a música ou a fanfarra, perguntar antes de gravar; se o nome só vier
  depois, mover na hora e apagar a cópia antiga (cobrado pelo usuário em 25/12/2026).
- O app ainda mostra os próprios avisos de permissão em cada conversa. Acioná-los direto, logo no
  início: `device_request_folder_access` para as pastas e `computer_resolve_access` +
  `computer_request_access` para o "MuseScore Studio 4". Menus, atalhos e digitação exigem também
  `computer_request_full_control`; devolver a tela ao terminar.
- Os botões do mouse estão invertidos no Windows dele: no controle de tela, `right_click` faz o
  clique principal e `left_click` abre o menu de contexto (visto em 24/12/2026). Conferir no
  primeiro clique.
- As pastas em `C:` montam no shell do dispositivo. A da Skaravana, em `G:`, não monta: usar
  `device_stage_files` e `device_commit_files` com `expectedMtimeMs`.
- Há várias versões da mesma música (`original`, `tuba`, `resumo`, `EDIT`, `v2`). Se o pedido não
  deixar claro qual arquivo alterar, perguntar.
- Dois caminhos: pela tela do MuseScore, ou no `.mscx` dentro do `.mscz` (é um ZIP). As partes
  ficam em `Excerpts/` com `.mscx` próprio: uma mudança de notas precisa valer na grade e na parte.
- Antes de gravar no arquivo por fora do MuseScore, conferir que ele não está aberto no programa;
  se estiver, fazer a alteração pela tela, senão o usuário pode sobrescrevê-la ao salvar. Não
  fechar nem salvar outras partituras que ele deixou abertas.
- Um `*` na aba indica alteração dele ainda não salva; salvar a tarefa grava as duas. Comparar o
  arquivo salvo com a cópia em `old/` e dizer o que era dele.
- Antes da primeira alteração, guardar uma cópia do original em `old/`, na mesma pasta. Não mexer
  em `.mscbackup`, que é do próprio MuseScore.
- **Nunca deixar um sistema de 3 compassos ou menos ajustado à largura inteira da página**
  (MSC-11, pedido do usuário em 26/12/2026). Completar com um quadro horizontal, para os compassos
  ficarem proporcionais a um sistema de 4. Os comandos já fazem isso; na edição pela tela, inserir
  um quadro horizontal depois do último compasso do sistema e ajustar a largura.
- **Todo pedido de transformar um PDF em MuseScore** (MSC-13, pedido do usuário em 27/12/2026) já sai:
  com o estilo `C:\Program Files\MuseScore 4\styles\estilo kindle musescore vX.mss` de maior X
  (listar a pasta a cada vez; não usar a subpasta `old`), com ritornellos, com o nome
  `<nome da música> - ritornello.mscz` e na pasta da fanfarra. Comando: `partituras musescore-pdf`.
- Depois de alterar, abrir no MuseScore e conferir o resultado na tela antes de dar por concluído.
- Tarefas já resolvidas, com o comando que as repete: `docs/tarefas_musescore.md`. Consultar antes
  de começar.
- Alterar o `.mscz` não atualiza o HTML nem o PDF do Kindle. Isso é outro pedido e segue
  "Como atender um pedido".

## Depois de cada tarefa bem-sucedida

Pedido do usuário (24/12/2026): toda tarefa concluída com sucesso fica documentada e, se possível,
automatizada, para ser repetida da próxima vez.

1. Registrar a tarefa em `docs/tarefas_musescore.md` (ou no documento da área): pedido, passos que
   funcionaram, conferência e execução.
2. Se der para automatizar, criar o comando em `src/partituras`, com regra, matriz e testes, e
   conferir a saída contra o resultado que o usuário recebeu.
3. Se não der, registrar o motivo e o caminho manual.
4. Tudo por PR, conforme "Convenções".

## Como atender um pedido (operação)

O código exige Python 3.13 e roda neste ambiente (contêiner). A pasta `G:` não monta no
shell do dispositivo; ela é lida e gravada pelas ferramentas de arquivo do dispositivo.

1. `partituras iniciar --trabalho T [--pedido <horário do pedido>] [--sem-envio]`, antes de
   qualquer leitura da pasta (TMP-01).
2. Trazer da pasta, com `device_stage_files`, o HTML da fanfarra, os PDFs dela,
   `automacao/manifestos/<último PDF>.manifest.json` e `automacao/historico_execucoes.jsonl`,
   e montar o espelho em disco local (ex.: `/home/claude/espelho/partituras_claude`) com esses
   mesmos nomes. Uma listagem só (FLX-01). Nunca montar o espelho em `/mnt/user-data/outputs`
   (ver "Limites do ambiente").
3. `partituras preparar --trabalho T --pasta <espelho> --fanfarra <Nome>`.
4. Set list novo ou geração integral: `partituras gerar --trabalho T [--setlist arquivo.txt]`.
   Troca de música: `partituras substituir --trabalho T --pasta <espelho> --musica "<Nome>"
   --imagens <png...>`. Várias músicas no mesmo pedido: repetir `--musica ... --imagens ...` e gerar
   um PDF só (MUS-09).
5. Inspecionar de verdade as páginas em `T/renders` (folhas de até 6 páginas; página com
   alerta aberta sozinha). No template overlay, conferir também os cinco itens de LAY-07.
   Registrar com `partituras aprovar --trabalho T --inspecionadas <páginas>
   [--achado N:descrição]`. Achado reprova; corrigir e gerar de novo.
6. `partituras promover --trabalho T --pasta <espelho>`. Depois, copiar do espelho para
   `/mnt/user-data/outputs/` só os arquivos a gravar e, de lá, gravar na pasta real na
   ordem de PRO-03 com `device_commit_files`: HTML (se mudou, com `expectedMtimeMs`) →
   PDF novo → reler com `device_stage_files` e conferir o SHA-256 com o inspecionado →
   manifesto.
7. Kindle (KIN-03): PDF acima de ~3,1 MB vai pelo Gmail no navegador do app, "Inserir arquivos
   do Drive", como anexo. A pasta da versão ChatGPT tem PDFs com o mesmo nome (ex.: `Skaravana_v10.pdf`
   de outubro): conferir a data e o tamanho do anexo antes de enviar. Registrar cada tentativa com `partituras kindle`. Depois do sucesso,
   propor a lista de KIN-06 (todos os outros documentos versionados da fanfarra) e só apagar
   com confirmação.
8. `partituras finalizar --trabalho T --pasta <espelho>` e gravar na pasta real o relatório e
   o `historico_execucoes.jsonl` do espelho. Responder com o relatório.

Estado após o piloto de 16/11/2026: `Xamego_v01.pdf`, `Skaravana_v01.pdf` e
`Fanfarock_v01.pdf` aprovados na pasta, com manifesto; os HTMLs já declaram a versão de
template (22, 06 e 10). A primeira troca de música em cada fanfarra já reaproveita a inspeção.

## Convenções

- Código, nomes de módulos e mensagens em português.
- Uma branch por etapa ou mudança; PR com CI verde antes do merge em `main`.
- Não versionar PDFs, renders nem HTMLs de repertório real; eles ficam no Drive.
