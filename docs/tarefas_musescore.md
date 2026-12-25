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
