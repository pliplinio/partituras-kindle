"""Mesmo número de compassos por sistema numa parte ou na grade de um `.mscz`.

Grava os mesmos `SystemLocks` que o comando Formatar > Compassos por sistema do MuseScore.
O XML é editado como texto, para preservar tudo o que está fora da região alterada.
"""

from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from partituras.dominio.erros import Bloqueio, Inconsistencia

_COMPASSO = re.compile(r"<Measure\b[^>]*>.*?</Measure>", re.S)
_EID = re.compile(r"<eid>([^<]+)</eid>")
_PAUSA = re.compile(r"<multiMeasureRest>(\d+)</multiMeasureRest>")
_QUEBRA = re.compile(r"[ \t]*<LayoutBreak>.*?</LayoutBreak>\r?\n?", re.S)
_SUBTIPO = re.compile(r"<subtype>(\w+)</subtype>")
_BLOQUEIOS = re.compile(r"[ \t]*<SystemLocks>.*?</SystemLocks>\r?\n?", re.S)


@dataclass(frozen=True)
class CompassoVisivel:
    """Um compasso como aparece na página; pausa multicompasso conta como um (MSC-02)."""

    primeiro: str
    ultimo: str


def partes(arquivo: Path) -> dict[str, str]:
    """Nome da parte → caminho do `.mscx` no ZIP. A grade tem o nome vazio."""
    with zipfile.ZipFile(arquivo) as z:
        nomes = [n for n in z.namelist() if n.endswith(".mscx")]
    saida: dict[str, str] = {}
    for nome in nomes:
        caminho = PurePosixPath(nome)
        if len(caminho.parts) == 1:
            saida[""] = nome
        elif caminho.parts[0] == "Excerpts":
            saida[re.sub(r"^\d+_", "", caminho.stem)] = nome
    return saida


def _regiao_da_primeira_pauta(xml: str) -> tuple[int, int]:
    """Trecho da primeira pauta que contém compassos (a outra `Staff` só a descreve)."""
    primeiro = _COMPASSO.search(xml)
    if not primeiro:
        raise Inconsistencia("Nenhum compasso encontrado na partitura.")
    return primeiro.start(), xml.index("</Staff>", primeiro.start())


def compassos_visiveis(xml: str) -> list[CompassoVisivel]:
    """Compassos na ordem da página.

    No arquivo, o compasso que desenha a pausa de N vem logo depois do primeiro dos N compassos
    reais; os outros N-1 vêm em seguida.
    """
    inicio, fim = _regiao_da_primeira_pauta(xml)
    blocos = _COMPASSO.findall(xml, inicio, fim)
    saida: list[CompassoVisivel] = []
    i = 0
    while i < len(blocos):
        ids = _EID.search(blocos[i])
        if not ids:
            raise Bloqueio("Compasso sem identificador: abra e salve o arquivo no MuseScore 4.7.")
        ultimo = ids[1]
        pausa = _PAUSA.search(blocos[i + 1]) if i + 1 < len(blocos) else None
        if pausa:
            i += int(pausa[1])
            final = _EID.search(blocos[i]) if i < len(blocos) else None
            if not final:
                raise Inconsistencia("Pausa multicompasso incompleta no arquivo.")
            ultimo = final[1]
        saida.append(CompassoVisivel(ids[1], ultimo))
        i += 1
    return saida


def por_sistema(total: int, *, compassos: int | None = None, sistemas: int | None = None) -> int:
    """Compassos por sistema; com `sistemas`, a divisão tem de ser exata (MSC-03)."""
    if (compassos is None) == (sistemas is None):
        raise Bloqueio("Informe compassos por sistema ou quantidade de sistemas, um dos dois.")
    pedido = compassos if compassos is not None else sistemas
    if pedido < 1:
        raise Bloqueio("O número pedido precisa ser maior que zero.")
    if compassos is not None:
        return compassos
    if total % sistemas:
        raise Bloqueio(f"{total} compassos visíveis não se dividem igualmente em {sistemas}.")
    return total // sistemas


def aplicar(xml: str, n: int) -> str:
    """XML com um bloqueio de sistema a cada `n` compassos visíveis."""
    visiveis = compassos_visiveis(xml)
    inicio, fim = _regiao_da_primeira_pauta(xml)
    pauta = xml[inicio:fim]
    tipos = {t for q in _QUEBRA.findall(pauta) for t in _SUBTIPO.findall(q)}
    if tipos - {"line"}:
        raise Bloqueio(f"A partitura tem quebras que mudariam o resultado: {sorted(tipos)}.")
    xml = xml[:inicio] + _QUEBRA.sub("", pauta) + xml[fim:]
    xml = _BLOQUEIOS.sub("", xml)
    nl = "\r\n" if "\r\n" in xml else "\n"
    linhas = ["    <SystemLocks>"]
    for i in range(0, len(visiveis), n):
        grupo = visiveis[i : i + n]
        linhas += [
            "      <systemLock>",
            f"        <startMeasure>{grupo[0].primeiro}</startMeasure>",
            f"        <endMeasure>{grupo[-1].ultimo}</endMeasure>",
            "        </systemLock>",
        ]
    linhas.append("      </SystemLocks>")
    ponto = xml.rindex("</Score>")
    ponto = xml.rindex("\n", 0, ponto) + 1
    return xml[:ponto] + nl.join(linhas) + nl + xml[ponto:]


def ajustar_arquivo(
    entrada: Path,
    saida: Path,
    parte: str,
    *,
    compassos: int | None = None,
    sistemas: int | None = None,
) -> dict:
    """Grava em `saida` uma cópia de `entrada` com os sistemas ajustados em uma parte."""
    if saida.exists():
        raise Bloqueio(f"O arquivo de saída já existe: {saida}")
    disponiveis = partes(entrada)
    if parte not in disponiveis:
        nomes = [n or "(grade)" for n in disponiveis]
        raise Bloqueio(f"Parte não encontrada: {parte!r}. Disponíveis: {nomes}")
    alvo = disponiveis[parte]
    with zipfile.ZipFile(entrada) as z:
        xml = z.read(alvo).decode("utf-8")
        total = len(compassos_visiveis(xml))
        n = por_sistema(total, compassos=compassos, sistemas=sistemas)
        novo = aplicar(xml, n).encode("utf-8")
        with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as destino:
            for info in z.infolist():
                destino.writestr(info, novo if info.filename == alvo else z.read(info))
    return {
        "saida": str(saida),
        "parte": parte or "(grade)",
        "compassos_visiveis": total,
        "compassos_por_sistema": n,
        "sistemas": -(-total // n),
        "ultimo_sistema": total % n or n,
    }
