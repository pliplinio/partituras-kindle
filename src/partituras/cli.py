"""Ponto de entrada da linha de comando `partituras`.

Fluxo de uma execução (o diretório de trabalho guarda o estado entre passos):

    partituras iniciar   --trabalho T [--pedido ISO] [--sem-envio]
    partituras preparar  --trabalho T --pasta P --fanfarra F
    partituras gerar     --trabalho T [--setlist arquivo.txt]
    partituras substituir --trabalho T --pasta P --musica M --imagens a.png [b.png ...]
    partituras aprovar   --trabalho T --inspecionadas 1-5,9 [--achado 3:texto]
    partituras promover  --trabalho T --pasta P
    partituras kindle    --trabalho T --metodo M --resultado sucesso|erro [--mensagem X]
    partituras finalizar --trabalho T [--pasta P]

Edição de partituras do MuseScore (não usa diretório de trabalho):

    partituras musescore-sistemas --arquivo A.mscz --saida B.mscz [--parte Tuba]
                                  (--sistemas 6 | --compassos 5)
    partituras musescore-criar --transcricao T.txt --estilo E.mss --saida B.mscz --titulo "..."
                               [--formula 4/4] [--armadura 0] [--ocultar-formula]
                               [--preencher-ultimo]
    partituras musescore-pdf --transcricao T.txt --estilos PASTA --pasta SAIDA --titulo "..."
                             [--formula 4/4] [--armadura 0] [--ocultar-formula] [--compositor "..."]
    partituras musescore-conferir --transcricao T.txt --arquivo B.mscz [--formula 4/4]
    partituras musescore-ritornellos --arquivo A.mscz --saida B.mscz --titulo "..."
    partituras musescore-casas --arquivo A.mscz --saida B.mscz --titulo "..." [--parte Tuba]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from fractions import Fraction
from pathlib import Path

from partituras.adaptadores.pasta_local import PastaLocal
from partituras.casos_de_uso import executar
from partituras.dominio.erros import Bloqueio, ErroPartituras
from partituras.dominio.kindle import Metodo
from partituras.musescore import casas, sistemas, transcricao
from partituras.version import __version__


def paginas(texto: str) -> list[int]:
    """`1-3,7` → [1, 2, 3, 7]."""
    saida: list[int] = []
    for parte in filter(None, (p.strip() for p in texto.split(","))):
        inicio, _, fim = parte.partition("-")
        saida += range(int(inicio), int(fim or inicio) + 1)
    return saida


def formula_de_compasso(texto: str) -> tuple[int, int]:
    """`4/4` → (4, 4)."""
    cima, baixo = (int(n) for n in texto.split("/"))
    if cima < 1 or baixo not in (1, 2, 4, 8, 16, 32):
        raise ValueError(texto)
    return cima, baixo


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="partituras",
        description="Organizador de Partituras para Kindle (versão Claude).",
    )
    parser.add_argument("--version", action="version", version=f"partituras {__version__}")
    sub = parser.add_subparsers(dest="comando")

    def comando(nome: str, ajuda: str, pasta: bool = False) -> argparse.ArgumentParser:
        p = sub.add_parser(nome, help=ajuda)
        p.add_argument("--trabalho", type=Path, required=True)
        if pasta:
            p.add_argument("--pasta", type=Path, required=True)
        return p

    p = comando("iniciar", "inicia o cronômetro, antes de qualquer leitura do Drive")
    p.add_argument("--pedido", help="horário do pedido (ISO 8601 com timezone)")
    p.add_argument("--sem-envio", action="store_true", help="processar sem enviar ao Kindle")

    p = comando("preparar", "lista a pasta uma vez e congela o plano", pasta=True)
    p.add_argument("--fanfarra", required=True)
    p.add_argument(
        "--sem-kindle-disponivel",
        action="store_true",
        help="declara que não há como enviar ao Kindle nesta execução",
    )

    p = comando("gerar", "gera o PDF integral, com set list novo opcional")
    p.add_argument("--setlist", type=Path, help="arquivo de texto com o set list")

    p = comando(
        "substituir", "troca músicas pelo caminho rápido (um --imagens por --musica)", pasta=True
    )
    p.add_argument("--musica", required=True, action="append")
    p.add_argument("--imagens", type=Path, nargs="+", required=True, action="append")

    p = comando("aprovar", "registra a inspeção visual feita")
    p.add_argument("--inspecionadas", required=True, type=paginas)
    p.add_argument("--achado", action="append", default=[], help="PAGINA:descrição")

    comando("promover", "grava HTML, PDF e manifesto na pasta operacional", pasta=True)

    p = comando("kindle", "registra uma tentativa de envio ao Kindle")
    p.add_argument("--metodo", required=True, choices=[m.value for m in Metodo])
    p.add_argument("--resultado", required=True, choices=["sucesso", "erro"])
    p.add_argument("--mensagem", default="")

    p = sub.add_parser("finalizar", help="grava histórico e relatório e encerra o cronômetro")
    p.add_argument("--trabalho", type=Path, required=True)
    p.add_argument("--pasta", type=Path)

    p = sub.add_parser("musescore-sistemas", help="mesmo número de compassos por sistema num .mscz")
    p.add_argument("--arquivo", type=Path, required=True)
    p.add_argument("--saida", type=Path, required=True, help="arquivo novo; nunca sobrescreve")
    p.add_argument("--parte", default="", help="nome da parte (ex.: Tuba); sem isso, a grade")
    grupo = p.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--sistemas", type=int, help="quantidade de sistemas (divisão exata)")
    grupo.add_argument("--compassos", type=int, help="compassos por sistema")

    p = sub.add_parser("musescore-criar", help="cria um .mscz de tuba a partir de uma transcrição")
    p.add_argument("--transcricao", type=Path, required=True)
    p.add_argument("--estilo", type=Path, required=True, help="arquivo .mss a embutir")
    p.add_argument("--saida", type=Path, required=True, help="arquivo novo; nunca sobrescreve")
    p.add_argument("--titulo", required=True)
    p.add_argument("--formula", type=formula_de_compasso, default=(4, 4))
    p.add_argument("--armadura", type=int, default=0, help="sustenidos (+) ou bemóis (-)")
    p.add_argument("--ocultar-formula", action="store_true", help="fórmula invisível na página")
    p.add_argument("--preencher-ultimo", action="store_true", help="último sistema até a margem")
    p = sub.add_parser("musescore-pdf", help="PDF transcrito → '<título> - ritornello.mscz'")
    p.add_argument("--transcricao", type=Path, required=True)
    p.add_argument("--estilos", type=Path, required=True, help="pasta dos estilos do MuseScore")
    p.add_argument("--pasta", type=Path, required=True, help="onde gravar o arquivo novo")
    p.add_argument("--titulo", required=True)
    p.add_argument("--compositor", default="")
    p.add_argument("--formula", type=formula_de_compasso, default=(4, 4))
    p.add_argument("--armadura", type=int, default=0, help="sustenidos (+) ou bemóis (-)")
    p.add_argument("--ocultar-formula", action="store_true", help="fórmula invisível na página")
    p = sub.add_parser("musescore-ritornellos", help="versão nova com trechos iguais em ritornello")
    p.add_argument("--arquivo", type=Path, required=True)
    p.add_argument("--saida", type=Path, required=True, help="arquivo novo; nunca sobrescreve")
    p.add_argument("--titulo", required=True)
    p = sub.add_parser("musescore-casas", help="ritornellos e casas 1 e 2, a partir da parte")
    p.add_argument("--arquivo", type=Path, required=True)
    p.add_argument("--saida", type=Path, required=True, help="arquivo novo; nunca sobrescreve")
    p.add_argument("--titulo", required=True)
    p.add_argument("--parte", help="nome da parte, se o arquivo for a grade")
    p.add_argument("--sistemas", help="compassos por sistema, ex.: 4,5,4,2,5,4")
    p.add_argument("--estilo", type=Path, help="arquivo .mss; sem ele, vale o estilo da parte")
    p = sub.add_parser("musescore-conferir", help="compara um .mscz com a transcrição")
    p.add_argument("--transcricao", type=Path, required=True)
    p.add_argument("--arquivo", type=Path, required=True)
    p.add_argument("--formula", type=formula_de_compasso, default=(4, 4))
    return parser


def executar_comando(args: argparse.Namespace) -> object:
    if args.comando == "iniciar":
        executar.iniciar(args.trabalho, args.pedido, args.sem_envio)
        return {"iniciado": str(args.trabalho)}
    if args.comando == "musescore-sistemas":
        return sistemas.ajustar_arquivo(
            args.arquivo,
            args.saida,
            args.parte,
            compassos=args.compassos,
            sistemas=args.sistemas,
        )
    if args.comando == "musescore-ritornellos":
        return transcricao.criar_com_ritornellos(args.arquivo, args.saida, titulo=args.titulo)
    if args.comando == "musescore-casas":
        linhas = [int(n) for n in args.sistemas.split(",")] if args.sistemas else None
        return casas.criar(
            args.arquivo,
            args.saida,
            titulo=args.titulo,
            parte=args.parte,
            sistemas=linhas,
            estilo=args.estilo,
        )
    if args.comando == "musescore-pdf":
        return transcricao.criar_de_pdf(
            args.transcricao.read_text(encoding="utf-8"),
            args.estilos,
            args.pasta,
            titulo=args.titulo,
            formula=args.formula,
            armadura=args.armadura,
            mostrar_formula=not args.ocultar_formula,
            compositor=args.compositor,
        )
    if args.comando in ("musescore-criar", "musescore-conferir"):
        texto = args.transcricao.read_text(encoding="utf-8")
        esperado = transcricao.ler_transcricao(texto, Fraction(*args.formula))
        marcas, ritornellos = transcricao.ler_marcas(texto)
        if args.comando == "musescore-conferir":
            return transcricao.conferir(esperado, args.arquivo, (marcas, ritornellos))
        transcricao.criar(
            esperado,
            args.saida,
            args.estilo,
            titulo=args.titulo,
            formula=args.formula,
            armadura=args.armadura,
            mostrar_formula=not args.ocultar_formula,
            preencher_ultimo=args.preencher_ultimo,
            ritornellos=ritornellos,
            marcas=marcas,
        )
        return transcricao.conferir(esperado, args.saida, (marcas, ritornellos))
    estado = executar.Estado.abrir(args.trabalho)
    if args.comando == "preparar":
        acoes = {"gravar_html", "criar_pdf", "ler_confirmar"}
        if not args.sem_kindle_disponivel:
            acoes.add("enviar_kindle")
        plano = executar.preparar(estado, PastaLocal(args.pasta), args.fanfarra, acoes)
        return plano.como_dict()
    if args.comando == "gerar":
        texto = args.setlist.read_text(encoding="utf-8") if args.setlist else None
        return _resumo(executar.gerar(estado, texto))
    if args.comando == "substituir":
        if len(args.musica) != len(args.imagens):
            raise Bloqueio("informe um --imagens para cada --musica")
        trocas = list(zip(args.musica, args.imagens, strict=True))
        dados = executar.substituir_musica(estado, trocas, PastaLocal(args.pasta))
        return _resumo(dados)
    if args.comando == "aprovar":
        achados = dict((int(a.split(":", 1)[0]), a.split(":", 1)[1]) for a in args.achado)
        return _resumo(executar.aprovar(estado, args.inspecionadas, achados))
    if args.comando == "promover":
        return executar.promover_resultado(estado, PastaLocal(args.pasta))["promocao"]
    if args.comando == "kindle":
        dados = executar.registrar_kindle(
            estado, args.metodo, args.resultado == "sucesso", args.mensagem
        )
        return dados["kindle"]
    if args.comando == "finalizar":
        return executar.finalizar(estado, PastaLocal(args.pasta) if args.pasta else None)
    raise ValueError(args.comando)


def _resumo(dados: dict) -> dict:
    chaves = (
        "operacao", "candidato", "candidato_sha256", "metodo_pdf", "motivo_integral",
        "paginas_para_inspecao", "alertas", "inspecao", "setlist", "erro",
    )  # fmt: skip
    return {k: dados[k] for k in chaves if k in dados}


def main(argv: Sequence[str] | None = None) -> int:
    parser = construir_parser()
    args = parser.parse_args(argv)
    if not args.comando:
        parser.print_help()
        return 0
    try:
        saida = executar_comando(args)
    except ErroPartituras as exc:
        print(f"ERRO ({type(exc).__name__}): {exc}", file=sys.stderr)
        return 2
    print(saida if isinstance(saida, str) else json.dumps(saida, ensure_ascii=False, indent=1))
    return 0
