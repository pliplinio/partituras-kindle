"""Versão com ritornellos e casas 1 e 2 (MSC-10)."""

from __future__ import annotations

import json
import zipfile
from fractions import Fraction
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from partituras.cli import main
from partituras.dominio.erros import Bloqueio
from partituras.musescore import casas, transcricao

ESTILO = "<museScore><Style><lastSystemFillLimit>1</lastSystemFillLimit></Style></museScore>"
NOTAS = {"A": "A2/1", "B": "B2/1", "C": "C3/2 r/2", "D": "D3/2 E3/2"}


def origem(pasta: Path, ordem: str, *, andamentos: dict[int, str] | None = None) -> Path:
    estilo, arquivo = pasta / "e.mss", pasta / "A.mscz"
    estilo.write_text(ESTILO, encoding="utf-8")
    lido = transcricao.ler_transcricao("|".join(NOTAS[c] for c in ordem), Fraction(1))
    transcricao.criar(lido, arquivo, estilo, titulo="x")
    if andamentos:
        with zipfile.ZipFile(arquivo) as z:
            dados = {n: z.read(n) for n in z.namelist()}
        raiz = ET.fromstring(dados["A.mscx"])
        for i, valor in andamentos.items():
            tempo = ET.Element("Tempo")
            ET.SubElement(tempo, "tempo").text = valor
            raiz.findall("Score/Staff/Measure")[i].find("voice").insert(0, tempo)
        dados["A.mscx"] = ET.tostring(raiz)
        with zipfile.ZipFile(arquivo, "w") as z:
            for n, b in dados.items():
                z.writestr(n, b)
    return arquivo


def tocados(arquivo: Path) -> str:
    """Reconstrói a ordem tocada só pelo arquivo gravado."""
    with zipfile.ZipFile(arquivo) as z:
        raiz = ET.fromstring(z.read(f"{arquivo.stem}.mscx"))
    alturas = {"45": "A", "47": "B", "48": "C", "50": "D"}
    ms = raiz.findall("Score/Staff/Measure")
    return "".join(alturas[ms[i].findtext(".//pitch")] for i in casas.tocar(ms))


@pytest.mark.parametrize(
    ("ordem", "escritos", "com_casas"),
    [
        ("DABACD", 5, True),
        ("ABABABACD", 4, True),
        ("ABABABD", 3, False),
        ("DABACABACD", 6, False),
    ],
)
def test_casas_tocam_os_mesmos_compassos(tmp_path: Path, ordem, escritos, com_casas):
    saida = tmp_path / "B.mscz"
    dados = casas.criar(origem(tmp_path, ordem), saida, titulo="y")
    assert tocados(saida) == ordem
    assert dados["compassos_escritos"] <= escritos
    assert any(b["casas"] for b in dados["blocos"]) == com_casas


def test_armadura_repetida_sai_e_mudanca_bloqueia(tmp_path: Path):
    arquivo = origem(tmp_path, "ABAB")
    with zipfile.ZipFile(arquivo) as z:
        dados = {n: z.read(n) for n in z.namelist()}

    def com_armadura(valores: dict[int, str]) -> Path:
        raiz = ET.fromstring(dados["A.mscx"])
        for i, valor in valores.items():
            voz = raiz.findall("Score/Staff/Measure")[i].find("voice")
            for e in voz.findall("KeySig"):
                voz.remove(e)
            e = ET.Element("KeySig")
            ET.SubElement(e, "concertKey").text = valor
            voz.insert(0, e)
        novo = tmp_path / f"K{'_'.join(valores.values())}.mscz"
        with zipfile.ZipFile(novo, "w") as z:
            for n, b in dados.items():
                z.writestr(n, ET.tostring(raiz) if n == "A.mscx" else b)
        return novo

    lido = casas.criar(com_armadura({0: "1", 2: "1"}), tmp_path / "B.mscz", titulo="y")
    assert lido["avisos"] == ["armadura repetida retirada do compasso 3"]
    with pytest.raises(Bloqueio, match="mudança de armadura"):
        casas.criar(com_armadura({0: "1", 2: "2"}), tmp_path / "C.mscz", titulo="y")


def test_andamento_nao_e_atravessado(tmp_path: Path):
    arquivo = origem(tmp_path, "AAAABB", andamentos={0: "2", 2: "3", 5: "3"})
    dados = casas.criar(arquivo, tmp_path / "B.mscz", titulo="y")
    assert [b["original"] for b in dados["blocos"]] == ["1-2", "3-4", "5-6"]
    assert dados["avisos"] == ["andamento repetido retirado do compasso 6"]


def test_bloqueios(tmp_path: Path):
    arquivo = origem(tmp_path, "ABCD")
    with pytest.raises(Bloqueio, match="iguais"):
        casas.criar(arquivo, tmp_path / "B.mscz", titulo="y")
    with pytest.raises(Bloqueio, match="parte"):
        casas.criar(arquivo, tmp_path / "B.mscz", titulo="y", parte="Tuba")
    with pytest.raises(Bloqueio, match="já existe"):
        casas.criar(arquivo, arquivo, titulo="y")


def test_comando_casas(tmp_path: Path, capsys):
    arquivo, saida = origem(tmp_path, "DABACD"), tmp_path / "B.mscz"
    comando = ["musescore-casas", "--arquivo", str(arquivo), "--saida", str(saida)]
    assert main([*comando, "--titulo", "y", "--sistemas", "1,4"]) == 0
    assert json.loads(capsys.readouterr().out)["compassos_por_sistema"] == [1, 4]
