# Organizador de Partituras para Kindle (versão Claude)

Gera, a partir de um HTML canônico por fanfarra, o PDF navegável que vai para o
Kindle: set list, índice em três colunas e partituras com links de retorno.

Esta é a reescrita feita com o Claude. A versão ChatGPT continua no repositório
`pliplinio/org_partituras` e na pasta `Partituras_kindle`; as duas não
compartilham arquivos.

## Documentos

- [`REGRAS.md`](REGRAS.md): regras de negócio numeradas. É a referência de comportamento.
- [`CLAUDE.md`](CLAUDE.md): o que é específico de operar este projeto pelo Claude.
- [`docs/tarefas_musescore.md`](docs/tarefas_musescore.md): tarefas no MuseScore já executadas e como repeti-las.
- [`tests/matriz_regras.yaml`](tests/matriz_regras.yaml): cada regra, a etapa em que precisa de teste e os testes que a cobrem.
- [`CHANGELOG.md`](CHANGELOG.md): mudanças por versão.

## Estrutura

```
src/partituras/
  dominio/       modelos, nomes, plano de sequência, versionamento (código puro)
  html/          leitura e edição do HTML canônico
  musescore/     edição de arquivos .mscz
  pdf/           conversão, materialização, links, gates, fingerprint
  adaptadores/   armazenamento, Kindle, relógio, histórico
  casos_de_uso/  um módulo por pedido do usuário
tests/
```

O teste `tests/test_projeto.py` impede que uma camada importe outra fora do
permitido.

## Desenvolvimento

```bash
python -m pip install -e ".[dev]"
python -m playwright install chromium
ruff check . && ruff format --check .
pytest
```

Testes com os repertórios reais (fora do CI), apontando para a pasta sincronizada:

```bash
PARTITURAS_HTML_REAIS="G:/Meu Drive/Tuba/partituras_claude" pytest tests/test_html_reais.py
```

## Etapas

| Etapa | Conteúdo | Situação |
| --- | --- | --- |
| 1 | Fundação: estrutura, CI, `REGRAS.md`, matriz regra → teste | concluída |
| 2 | Domínio e HTML | concluída |
| 3 | PDF integral | em revisão |
| 4 | Fingerprint e caminho rápido | — |
| 5 | Comandos `run`/`promote` e adaptadores | — |
| 6 | Piloto com as três fanfarras | — |
| 7 | Operação | — |

`etapa_atual` em `tests/matriz_regras.yaml` acompanha esta tabela: ao avançar,
todas as regras das etapas concluídas precisam ter teste.

## Uma execução, passo a passo

O estado fica num diretório de trabalho local; só `promover` e `finalizar` gravam na pasta
operacional. A inspeção visual e o envio ao Kindle acontecem fora do código e são registrados
pelos passos `aprovar` e `kindle`.

```
partituras iniciar    --trabalho T [--pedido 2026-11-16T01:40:00-03:00] [--sem-envio]
partituras preparar   --trabalho T --pasta P --fanfarra Skaravana
partituras gerar      --trabalho T [--setlist setlist.txt]
partituras substituir --trabalho T --pasta P --musica "Simmer Down" --imagens nova.png
partituras aprovar    --trabalho T --inspecionadas 4-5 [--achado 5:descrição]
partituras promover   --trabalho T --pasta P
partituras kindle     --trabalho T --metodo gmail_navegador_anexo_drive --resultado sucesso
partituras finalizar  --trabalho T --pasta P
```

