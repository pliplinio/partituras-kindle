# Tarefas no MuseScore

Registro das tarefas que deram certo, para repetir da próxima vez. Uma seção por tipo de tarefa:
pedido, caminho automático, caminho pela tela, conferência e execuções.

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
2. Trazer o estilo `C:\Program Files\MuseScore 4\styles\estilo kindle musescore v4.mss`.
3. Criar o arquivo (já confere o que gravou):

```
partituras musescore-criar --transcricao T.txt --estilo estilo.mss --saida Musica.mscz \
  --titulo "Música" [--formula 4/4] [--armadura 0] [--ocultar-formula] [--preencher-ultimo]
```

4. Gravar na pasta da fanfarra da música (tabela no `CLAUDE.md`), abrir no MuseScore e comparar com o original: sistemas, hastes,
   barras de colcheia, lado das ligaduras, barra final e largura do último sistema.
5. Conferir as alturas por um segundo meio: medir na imagem a posição das cabeças de nota em relação
   às linhas da pauta e comparar com o arquivo. Pedaços de barra de colcheia aparecem como falsas
   notas agudas.

`partituras musescore-conferir` repete a comparação depois que o arquivo for editado ou salvo.

**Limites:** uma pauta, uma voz, uma nota por vez, um ponto de aumento; sem quiálteras, repetições,
casas, dinâmicas, articulações nem textos. Isso precisa ser incluído no MuseScore ou no comando.

**Execuções**

| Data | Arquivo | Resultado |
| --- | --- | --- |
| 25/12/2026 | imagem de Skalloween, `Skalloween Tuba.mscz` | 27 compassos, 6 sistemas (4, 4, 5, 5, 5, 4), 117 notas, 8 ligaduras; igual ao original no MuseScore 4.7.6 |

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

## Sistema mais curto que a largura da página

**Pedido típico:** "não quero que o primeiro sistema ocupe a largura toda".

**Pela tela** (qualquer sistema, menos o último):

1. Selecionar uma nota do sistema e desbloqueá-lo com Alt+L.
2. Selecionar a primeira nota do sistema seguinte e clicar em "quadro horizontal" na paleta Layout.
   O quadro entra no fim do sistema a encurtar.
3. Com o quadro selecionado, Enter (quebra de sistema no quadro).
4. Ctrl+→ alarga o quadro 1 espaço por toque; → alarga 0,5. Sem medida pedida, alinhar o fim do
   sistema com uma barra de compasso do sistema de baixo.
5. Ctrl+S. O tracejado do quadro é só da tela, não sai na impressão.

**Último sistema:** Formatar > Estilo > Página, limite de preenchimento do último sistema em 100%.

**Execuções**

| Data | Arquivo | Resultado |
| --- | --- | --- |
| 25/12/2026 | Skaravana, `Skalloween Tuba Ritornello.mscz` | primeiro sistema com 80% da largura (quadro de 20 espaços); notas conferidas |
