"""Substituição simples de uma música (caminho rápido).

Uma edição de HTML, um PDF candidato e um fingerprint (FLX-03):

1. edita o HTML e passa no gate de escopo (VAL-04);
2. tenta o patch incremental sobre o PDF anterior aprovado (PDF-11);
   se não couber, gera o PDF integral e registra o motivo (PDF-12);
3. gate estrutural (VAL-01) e gate nominal da música (VAL-05);
4. fingerprint de 100% das páginas, uma vez, e delta com o manifesto anterior
   (INS-01, INS-09), reaproveitando o mesmo manifesto (FLX-03);
5. renderiza só as páginas que exigem inspeção (INS-05).

Nada é promovido aqui: o candidato aguarda a inspeção.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from partituras.casos_de_uso.gerar_pdf import gerar_candidato, nome_candidato
from partituras.dominio.erros import Inconsistencia
from partituras.dominio.plano import planejar
from partituras.html import escopo
from partituras.html.documento import Documento
from partituras.html.edicao import PedidoMusica, RelatorioMusica, gravar_musica
from partituras.pdf import patch
from partituras.pdf.conversao import Conversor
from partituras.pdf.fingerprint import Delta, carregar_manifesto_aprovado, delta, manifesto
from partituras.pdf.gate import validar
from partituras.pdf.inspecao import Alerta, folhas_de_contato, gate_nominal, pre_validar, renderizar


@dataclass(frozen=True)
class Anterior:
    """PDF aprovado anterior: manifesto (preferido) e/ou arquivo, com o SHA-256 aprovado."""

    sha256: str
    manifesto: Path | None = None
    pdf: Path | None = None


@dataclass
class ResultadoSubstituicao:
    html: bytes
    edicoes: list[RelatorioMusica]
    candidato: Path
    sha256: str
    metodo: str
    motivo_integral: str | None
    nominais: list[dict]
    manifesto: dict
    delta: Delta
    alertas: list[Alerta]
    renders: list[Path]
    folhas: list[Path]
    tempos: dict[str, float] = field(default_factory=dict)

    @property
    def edicao(self) -> RelatorioMusica:
        return self.edicoes[0]

    @property
    def nominal(self) -> dict:
        return self.nominais[0]


def substituir(
    html: bytes,
    pedidos: PedidoMusica | Sequence[PedidoMusica],
    pasta: Path,
    nome_final: str,
    anterior: Anterior | None = None,
    conversor: Conversor | None = None,
) -> ResultadoSubstituicao:
    """Troca uma ou mais músicas num PDF só; cada edição passa no gate de escopo (MUS-09)."""
    if isinstance(pedidos, PedidoMusica):
        pedidos = [pedidos]
    tempos: dict[str, float] = {}
    t = time.perf_counter()

    depois = Documento.de_bytes(html)
    edicoes: list[RelatorioMusica] = []
    for pedido in pedidos:
        antes = depois
        depois, edicao = gravar_musica(antes, pedido, substituir=True)
        escopo.exigir(antes, depois, edicao.grupo)
        if edicao.grupo in [e.grupo for e in edicoes]:
            raise Inconsistencia(f"a mesma música foi pedida duas vezes: {pedido.titulo}")
        edicoes.append(edicao)
    plano = planejar(depois.repertorio())
    tempos["edicao_html"] = round(time.perf_counter() - t, 3)

    candidato = pasta / nome_candidato(nome_final)
    metodo, motivo = patch.METODO, None
    t = time.perf_counter()
    try:
        if anterior is None or anterior.pdf is None:
            raise patch.PatchIncompativel("sem PDF anterior aprovado disponível")
        with tempfile.TemporaryDirectory() as temporaria:
            base, sha = anterior.pdf, anterior.sha256
            for k, (pedido, edicao) in enumerate(zip(pedidos, edicoes, strict=True)):
                ultimo = k == len(edicoes) - 1
                destino = candidato if ultimo else Path(temporaria) / f"{k}.pdf"
                imagens = [p.read_bytes() for p in pedido.imagens]
                patch.aplicar(base, sha, plano, edicao.grupo, imagens, destino)
                base, sha = destino, hashlib.sha256(destino.read_bytes()).hexdigest()
        validar(candidato, plano)
    except patch.PatchIncompativel as exc:
        candidato.unlink(missing_ok=True)
        metodo, motivo = "geracao_integral", str(exc)
        gerar_candidato(depois.para_bytes(), pasta, nome_final, conversor)
    except Exception:
        candidato.unlink(missing_ok=True)
        raise
    tempos["pdf"] = round(time.perf_counter() - t, 3)

    try:
        t = time.perf_counter()
        nominais = [gate_nominal(candidato, plano, e.grupo) for e in edicoes]
        alertas = pre_validar(candidato, plano)
        tempos["gates"] = round(time.perf_counter() - t, 3)

        t = time.perf_counter()
        man = manifesto(candidato)
        anterior_man = _manifesto_anterior(anterior)
        d = delta(man, anterior_man)
        tempos["fingerprint_delta"] = round(time.perf_counter() - t, 3)

        t = time.perf_counter()
        paginas = sorted(d.para_inspecao)
        renders = renderizar(candidato, paginas, pasta / "renders") if paginas else []
        folhas = folhas_de_contato(renders, pasta / "renders") if renders else []
        tempos["renderizacao"] = round(time.perf_counter() - t, 3)
    except Exception:
        candidato.unlink(missing_ok=True)
        raise

    return ResultadoSubstituicao(
        html=depois.para_bytes(),
        edicoes=edicoes,
        candidato=candidato,
        sha256=hashlib.sha256(candidato.read_bytes()).hexdigest(),
        metodo=metodo,
        motivo_integral=motivo,
        nominais=nominais,
        manifesto=man,
        delta=d,
        alertas=alertas,
        renders=renders,
        folhas=folhas,
        tempos=tempos,
    )


def _manifesto_anterior(anterior: Anterior | None) -> dict | None:
    """Manifesto primeiro; o PDF anterior só é renderizado como alternativa (INS-09)."""
    if anterior is None:
        return None
    if anterior.manifesto is not None:
        dados = json.loads(anterior.manifesto.read_text(encoding="utf-8"))
        return carregar_manifesto_aprovado(dados, anterior.sha256)
    if anterior.pdf is not None:
        return carregar_manifesto_aprovado(manifesto(anterior.pdf), anterior.sha256)
    return None
