# Tarefas no MuseScore

Registro das tarefas que deram certo, para repetir da próxima vez. Uma seção por tipo de tarefa:
pedido, caminho automático, caminho pela tela, conferência e execuções.

## Sistema curto: quadro no fim da linha

Vale para todas as tarefas abaixo (MSC-11). Sistema de 3 compassos ou menos recebe um quadro
horizontal vazio (`HBox`) que ocupa o lugar dos compassos que faltam para 4. Os comandos inserem o
quadro sozinhos. Largura, em espaços de pauta: (largura útil da página − 6 − acidentes da armadura)
× compassos que faltam ÷ 4.

O `endMeasure` do `SystemLocks` aponta para o quadro, para ele ficar no mesmo sistema.

Conferido em 26/12/2026 no compasso 14 de `Man in the Street - ritornello.mscz` (2 compassos, quadro
de 44,9 espaços): termina no meio da linha, junto com o segundo compasso dos sistemas de 4.

## Mesmo número de compassos por sistema

**Pedido típico:** "deixe com 6 sistemas e o mesmo número de compassos por sistema".

**Conta:** compassos visíveis ÷ sistemas. A pausa multicompasso conta como um. Se a divisão não for
exata, perguntar antes (MSC-03).

**Automático** (arquivo fechado no MuseScore):

```
partituras musescore-sistemas --arquivo "Ska paralamas.mscz" --saida novo.mscz --parte Tuba --sistemas 6
```

Sem `--parte`, ajusta a grade. O comando grava os mesmos bloqueios que o MuseScore. Ele não
reposiciona textos: abrir o resultado no MuseScore e conferir.

**Pela tela** (arquivo já aberto no MuseScore):

1. Abrir a aba da parte. Sem nada selecionado, a mudança vale para a parte inteira.
2. Formatar > Compassos por sistema > "Bloquear layout com N compasso(s) por sistema" > OK.
3. Textos presos a um compasso andam junto com ele. Se algum sair da página, selecionar e mover
   com Ctrl+seta (1 espaço por toque) ou seta (ajuste fino).
4. Ctrl+S.

**Conferir:** quantidade de sistemas e compassos, textos dentro da página, e a diferença entre o
`.mscx` salvo e o da cópia em `old/`: só devem mudar `SystemLocks` e a posição de textos movidos.

**Execuções**

| Data | Arquivo | Resultado |
| --- | --- | --- |
| 24/12/2026 | Skaravana, `Ska paralamas.mscz`, parte Tuba | 30 compassos visíveis, 6 sistemas de 5; texto do rodapé movido 13 espaços para a esquerda |

## Imagem ou PDF de partitura para arquivo do MuseScore

**Pedido típico:** "transforme este PDF em um arquivo MuseScore e confira se está fiel".

**Passos**

1. Ampliar a imagem e transcrever as notas para texto (leitura visual, não automatizada). Uma linha
   por sistema, `|` entre compassos: `A2/4` (lá 2, semínima), `B2/4.` (pontuada), `r/8` (pausa),
   `E3/8~` (ligada à próxima; `~v` curva por baixo, `~^` por cima). Alturas de som real, em que a
   linha inferior da clave de fá é `G2`.
   Também: `3[Eb2/4 Eb2/4 G2/4]` (quiáltera), `|: ... :|` (ritornello do original), `{segno}`,
   `{fine}`, `{ds-al-fine}` e `{texto:Final}`.
2. Trazer o estilo `estilo kindle musescore vX.mss` de maior X da pasta
   `C:\Program Files\MuseScore 4\styles`.
3. Criar o arquivo. **O padrão é a versão com ritornellos** (MSC-13), que confere o que gravou e sai
   com o nome `<nome da música> - ritornello.mscz`:

```
partituras musescore-pdf --transcricao T.txt --estilos PASTA_DOS_ESTILOS --pasta SAIDA \
  --titulo "Música" [--compositor "..."] [--formula 4/4] [--armadura 0] [--ocultar-formula]
```

   Só se o usuário pedir a versão sem ritornellos:

```
partituras musescore-criar --transcricao T.txt --estilo estilo.mss --saida Musica.mscz \
  --titulo "Música" [--formula 4/4] [--armadura 0] [--ocultar-formula] [--preencher-ultimo]
```

4. Gravar na pasta da fanfarra da música (tabela no `CLAUDE.md`), abrir no MuseScore e comparar com o original: sistemas, hastes,
   barras de colcheia, lado das ligaduras, barra final e largura do último sistema.
5. Conferir as alturas por um segundo meio: medir na imagem a posição das cabeças de nota em relação
   às linhas da pauta e comparar com o arquivo. Pedaços de barra de colcheia aparecem como falsas
   notas agudas. Em PDF exportado do MuseScore, as cabeças de nota e as pausas são texto da fonte
   musical (`U+E0A4`, `U+E0A2`, `U+E4E5`, `U+E4E6`): o PyMuPDF dá a posição exata de cada uma, e a
   conferência nota a nota dispensa medir a imagem.

`partituras musescore-conferir` repete a comparação depois que o arquivo for editado ou salvo.

**Limites:** uma pauta, uma voz, uma nota por vez, um ponto de aumento; quiálteras só de
três figuras iguais; sem casas, dinâmicas nem articulações. Isso precisa ser incluído no MuseScore ou no comando.

**Execuções**

| Data | Arquivo | Resultado |
| --- | --- | --- |
| 25/12/2026 | imagem de Skalloween, `Skalloween Tuba.mscz` | 27 compassos, 6 sistemas (4, 4, 5, 5, 5, 4), 117 notas, 8 ligaduras; igual ao original no MuseScore 4.7.6 |
| 27/12/2026 | PDF de Latin Goes Ska, Skaravana, `Latin Goes Ska - ritornello.mscz` | de 39 para 25 compassos escritos, 7 sistemas, uma página; 163 notas e 43 pausas iguais às do PDF; aberto no MuseScore 4.7.6. O original traz `D.S. al Fine` sem `Fine` marcado: copiado assim |

## Versão com ritornellos

**Pedido típico:** "gere uma versão com o máximo de ritornellos, para eu ver as partes comuns".

```
partituras musescore-ritornellos --arquivo Musica.mscz --saida "Musica Ritornello.mscz" --titulo "..."
```

Cada ritornello começa num sistema próprio. O comando confere que a versão nova toca os mesmos
compassos. Tem os mesmos limites da seção anterior e não cria casas 1 e 2. Depois, abrir no MuseScore e
conferir as barras de repetição e o `Nx`.

**Execuções**

| Data | Arquivo | Resultado |
| --- | --- | --- |
| 25/12/2026 | `Skalloween Tuba Ritornello.mscz` | de 27 para 11 compassos: 3 de introdução, 4 (2x) e 4 (4x) |

## Versão com ritornellos e casas 1 e 2

**Pedido típico:** "gere uma versão resumida, com ritornellos das partes que se repetem", com a
partitura aberta no MuseScore.

```
partituras musescore-casas --arquivo Musica.mscz --parte Tuba --saida "Musica - ritornello.mscz" \
  --titulo "Musica" [--sistemas 4,5,4,2,5,4] [--estilo estilo.mss]
```

1. Ver na tela qual aba está ativa: é a parte pedida.
2. Se a grade tem `*`, a parte pode ainda não estar no `.mscz`. Ler o `.mscz.autosave` da mesma
   pasta e comparar as notas com o arquivo salvo. Não salvar nem fechar a aba do usuário.
3. Gerar, gravar na pasta da fanfarra e abrir com Ctrl+O (abre em outra janela).
4. Conferir casas, `Nx` e se coube na página. `--sistemas` alinha trechos parecidos.

**Limites:** uma pauta, uma voz, sem ligadura entre compassos, sem ritornello no original e sem casa
no último compasso da música.

**Execuções**

| Data | Arquivo | Resultado |
| --- | --- | --- |
| 26/12/2026 | Skaravana, `Man in the Street - ritornello.mscz`, parte Tuba | de 85 para 24 compassos, 6 sistemas, uma página; aberto e conferido no MuseScore 4.7.6 |
| 01/01/2027 | Skaravana, `Jamaica Ska - ritornello.mscz`, parte Tuba | de 39 para 19 compassos, 5 sistemas (4, 4, 4, 4, 3 + quadro), uma página, sem casas: 1-2 (3x), 3 e 4-19 (2x); armadura repetida do compasso 5 retirada; estilo Kindle; aberto e conferido no MuseScore 4.7.6 |
