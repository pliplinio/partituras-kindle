# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/);
versões seguem [SemVer](https://semver.org/lang/pt-BR/).

## [0.13.0] - 2027-01-01

### Alterado

- `partituras musescore-casas`: armadura ou fórmula repetida, sem mudança, é retirada com aviso em
  vez de bloquear; opção `--estilo` (MSC-10).

## [0.12.0] - 2026-12-27

### Adicionado

- `partituras substituir` aceita várias músicas de uma vez (um `--imagens` por `--musica`) e gera um
  PDF só (MUS-09).

## [0.11.0] - 2026-12-27

### Adicionado

- Comando `partituras musescore-pdf`: da transcrição de um PDF direto para
  `<nome da música> - ritornello.mscz`, com o estilo Kindle de maior versão (MSC-13).
- Transcrição com quiálteras de três, ritornellos do original, segno, Fine, D.S. al Fine e textos
  (MSC-12).

## [0.10.0] - 2026-12-26

### Adicionado

- Comando `partituras musescore-casas`: versão de uma parte com ritornellos e casas 1 e 2, mantendo articulações,
  andamentos e estilo (MSC-10).
- Sistema de 3 compassos ou menos é completado com um quadro horizontal em todos os comandos do
  MuseScore, em vez de esticar até a largura da página (MSC-11).

## [0.9.0] - 2026-12-25

### Adicionado

- Comandos `partituras musescore-criar` e `partituras musescore-conferir`: criam um `.mscz` de
  uma pauta (tuba, clave de fá) a partir de uma transcrição em texto e comparam o arquivo com ela
  (MSC-06 a MSC-08). Resultado aberto e conferido no MuseScore 4.7.6.
- Comando `partituras musescore-ritornellos`: gera uma versão nova com os trechos seguidos iguais
  escritos uma vez, em ritornello, e confere que ela toca os mesmos compassos (MSC-09).

## [0.8.0] - 2026-12-24

### Adicionado

- Comando `partituras musescore-sistemas`: deixa uma parte ou a grade de um `.mscz` com o mesmo
  número de compassos por sistema, gravando os mesmos bloqueios do MuseScore 4.7 (MSC-01 a
  MSC-05). Conferido com o "Ska paralamas" ajustado pela tela do MuseScore.
- `CLAUDE.md`: pastas das partituras do MuseScore, autorização permanente de acesso e a prática
  de documentar e automatizar cada tarefa concluída com sucesso.
- `docs/tarefas_musescore.md`: registro das tarefas feitas no MuseScore.

## [0.7.1] - 2026-11-29

### Corrigido

- `test_html_reais.py`: as contagens fixas do piloto (músicas, páginas, itens do set list)
  ficaram desatualizadas com o uso e falhavam no Xamego e no Fanfarock. Os testes passam a
  conferir invariantes estruturais (páginas = set list + índice + partituras + auxiliares,
  set list ligado a músicas existentes, versão de template presente, quebras de linha não
  misturadas).

### Adicionado

- `test_html_reais.py`: reaplicar o set list atual de cada HTML real deixa as partituras na
  ordem do set list (SET-10, SET-11) e é idempotente.

## [0.7.0] - 2026-11-29

### Alterado

- SET-10 (novo): aplicar um set list reordena as partituras do HTML canônico na ordem do set
  list. As músicas fora dele vêm depois, na ordem anterior. Música repetida aparece uma vez no
  HTML; as outras ocorrências só existem no PDF. Cada página é movida com os bytes intactos e
  os IDs não mudam. Regenerar o set list atual não reordena.
- SET-11 (novo): depois do set list, o PDF segue a ordem do HTML, exceto as repetições;
  divergência reprova o candidato.
- PDF-05, PDF-08, PRES-02: texto ajustado ao novo fluxo.
- `CLAUDE.md`: o espelho da pasta operacional vai para disco local; `/mnt/user-data/outputs`
  troca o inode a cada gravação e fazia `promover` bloquear por HTML-08.

## [0.6.2] - 2026-11-16

### Corrigido

- KIN-06: a lista de documentos antigos no Kindle reconhece sufixos depois da versão
  (`Xamego_v38_entrega`), que a versão ChatGPT usava. Achado na primeira limpeza real.

## [0.6.1] - 2026-11-16

Correção achada na inspeção visual do piloto.

### Corrigido

- IDX-08 (novo): o índice desenhado no PDF mostrava "?" no lugar do apóstrofo tipográfico
  ("It’s my life" no Fanfarock), porque a fonte do índice só representa Latin-1. O texto
  desenhado passa a trocar a pontuação tipográfica por equivalente simples; o HTML não muda.
- O gate passa a comparar o texto desenhado no índice caractere a caractere, para barrar
  automaticamente esse tipo de troca de glifo.

### Adicionado

- LAY-07: no template overlay, o registro de inspeção inclui os cinco itens extras.
- LAY-05 (esclarecida): o código nunca altera os pixels da imagem recebida; teste garante.
- `CLAUDE.md`: procedimento de operação, como no piloto. Matriz na etapa 7: todas as regras
  com teste.

## [0.6.0] - 2026-11-16

Decisões do usuário antes do piloto.

### Alterado

- PDF-02 e PDF-03: numeração própria da versão Claude, recomeçando em `v01`; a próxima versão
  é o maior PDF existente + 1, e a versão de template não entra na conta. Sai o parâmetro
  `--versao-minima`.
- KIN-06: a limpeza lista todos os outros documentos versionados da fanfarra, porque os da
  versão ChatGPT podem ter número maior que o novo.
- KIN-03 e REL-04 aprovados como estavam propostos.

## [0.5.0] - 2026-11-16

Etapa 5: execução completa, promoção, Kindle, histórico e relatório.

### Adicionado

- `dominio/tempo.py`: cronômetro iniciado antes da primeira leitura do Drive, persistido entre
  passos, total por relógio, etapas e contadores (TMP-01 a TMP-07).
- `dominio/execucao.py`: plano congelado a partir de uma única listagem, com o PDF aprovado
  anterior e o seu manifesto; barra a pasta da versão ChatGPT e HTML sem versão de template.
- `casos_de_uso/promover.py`: grava HTML, PDF e manifesto na ordem de PRO-03, conferindo o
  SHA-256 a cada passo e restaurando o HTML se o PDF falhar (PRO-04).
- `dominio/kindle.py`: caminho de envio pelo tamanho do PDF, registro das tentativas, bloqueio
  só depois de tentar todos os caminhos e lista de versões antigas para limpeza (KIN-01 a KIN-06).
- `adaptadores/pasta_local.py` e `adaptadores/historico.py`: pasta operacional em bytes e
  histórico JSONL só com acréscimos, sem segredos.
- `dominio/relatorio.py`: relatório na ordem de REL-02 e três estados finais.
- `casos_de_uso/executar.py` e CLI com os passos `iniciar`, `preparar`, `gerar`, `substituir`,
  `aprovar`, `promover`, `kindle` e `finalizar`.

### Alterado

- REL-04 (pendente de aprovação): `ENVIO AO KINDLE: NAO_SOLICITADO` no processamento sem envio
  pedido explicitamente.

## [0.4.0] - 2026-11-15

Etapa 4: reaproveitamento de inspeção e troca rápida de música.

### Adicionado


- `pdf/fingerprint.py`: manifesto por página a 110 DPI (pixels, texto e links), compatível com o
  formato `partituras-pdf-page-manifest-v1` da versão anterior. O manifesto do Skaravana v14
  recalculado aqui é idêntico ao gravado pela versão ChatGPT.
- Delta independente da posição da página; inspeção integral obrigatória em mudança de template,
  de renderizador, de tamanho de página, sem PDF anterior verificável ou a pedido (INS-04).
- Links do índice inseridos linha a linha da tabela, como na versão anterior: o candidato do
  Skaravana reaproveita a inspeção das 28 páginas do v14 sem diferença de links.
- `pdf/patch.py`: patch incremental que troca só a imagem da música em todas as ocorrências,
  sobre o PDF anterior com SHA-256 aprovado; qualquer incompatibilidade cai para a geração
  integral com o motivo registrado (PDF-11, PDF-12).
- `html/escopo.py`: gate de escopo da substituição simples (VAL-04).
- `pdf/inspecao.py`: gate nominal (VAL-05), pré-validação visual (VAL-08), renderização seletiva,
  folhas de contato de até 6 páginas e registro de inspeção que recusa páginas não vistas.
- `casos_de_uso/substituir_musica.py`: caminho rápido completo. Trocar uma música do Skaravana
  leva cerca de 2 s e pede inspeção só das páginas dela.
- Cenários golden 05 e 06; `tests/golden/laboratorio.py` com comparação e promoção de golden
  só com aprovação visual explícita (TST-03, TST-04).

## [0.3.0] - 2026-11-15

### Adicionado

- Plano de distribuição das páginas (set list, repetições, preservação, auxiliares, índice) e relatório pré-geração.
- Conversão com o Chromium fixado pelo Playwright 1.63 (Chrome 153.0.8010.12), papel fixo de 880 px × 487,92 pt, uma página por slide.
- Materialização: índice desenhado em 3 colunas, links do set list por ocorrência, do índice pela primeira ocorrência e retornos GoTo de título e `ABC`.
- Gate estrutural independente, com cobertura mínima de 90% dos links sobre o texto.
- Laboratório da Fanfateste (cenários 1 a 4 e 7 a 12) e testes negativos de corrupção.
- Chromium instalado no CI.

### Verificado com repertórios reais

- Skaravana: PDF idêntico ao v14 aprovado em pixels (110 DPI), texto e links nas 28 páginas.
- Xamego e Fanfarock: gate aprovado. O Xamego v38 aprovado tem página de 880×650 pt (outro conversor); o primeiro PDF do Xamego pela versão Claude exige inspeção integral (INS-04).

### Mudado em relação à versão ChatGPT

- NOM-01: inclusão de nome só conta por palavras inteiras ("Lidio" não abrevia "Mixolidio").
- NOM-03: aproximação entre 0,68 e 0,80 é ambiguidade e pede confirmação, em vez de criar o link.

## [0.2.0] - 2026-11-15

### Adicionado

- Domínio: correspondência de nomes (mesma fórmula de score da versão ChatGPT, uma candidata por música), estrutura do repertório, índice, leitura do set list em texto e versões de template e de PDF.
- HTML: leitura que preserva os bytes (CRLF incluído), gravação da versão de template no arquivo, regeneração de índice e set list, inclusão e troca de música com as validações da edição.
- Testes com os HTMLs reais (opcionais, via `PARTITURAS_HTML_REAIS`): regenerar índice e set list dos três repertórios não altera nenhum byte.

### Mudado em relação à versão ChatGPT

- Item do set list que já declara `data-setlist-group` mantém a ligação, sem recalcular pelo nome.
- Títulos que só diferem por parênteses ("Coração Partido" e "Coração Partido (graus)") são desempatados pela grafia completa; antes, a primeira página vencia sem aviso.
- Bloco de música gerado segue a quebra de linha do arquivo.

## [0.1.0] - 2026-11-15

### Adicionado

- Estrutura do pacote `partituras` com as cinco camadas: `dominio`, `html`, `pdf`, `adaptadores` e `casos_de_uso`.
- `REGRAS.md` com 144 regras numeradas, extraídas das instruções da versão ChatGPT, incluindo as mudanças de 15/11/2026: HTML com nome fixo, pastas separadas, conversor único e limpeza da biblioteca Kindle.
- Matriz `tests/matriz_regras.yaml` ligando cada regra à etapa e aos testes, verificada no CI.
- Teste que impede importações entre camadas fora do permitido.
- CI com lint, formatação e testes.
