"""Criação e conferência de `.mscz` a partir de transcrição (MSC-06 a MSC-08)."""

from __future__ import annotations

import json
import zipfile
from fractions import Fraction
from pathlib import Path

import pytest

from partituras.cli import main
from partituras.dominio.erros import Bloqueio, Inconsistencia
from partituras.musescore import transcricao

TEXTO = """# dois sistemas
A2/4 r/4 A2/2 | B2/4. E2/8~ E2/4 G2/8 E2/8
B2/8 r/8 B2/8 E3/8~v E3/4 F#3/8 Bb2/8 | A2/2 A2/2~ | A2/1
"""
ESTILO = "<museScore><Style><lastSystemFillLimit>1</lastSystemFillLimit></Style></museScore>"


def ler(texto: str) -> transcricao.Sistemas:
    return transcricao.ler_transcricao(texto, Fraction(1))


@pytest.fixture
def estilo(tmp_path: Path) -> Path:
    arquivo = tmp_path / "estilo.mss"
    arquivo.write_text(ESTILO, encoding="utf-8")
    return arquivo


@pytest.mark.parametrize(
    "texto",
    ["A2/4 A2/4", "H2/1", "A2/2~ B2/2", "A2/2 A2/2~", "r/2~ A2/2", "", "A2/2~ r/2"],
)
def test_transcricao_invalida_bloqueia(texto: str):
    with pytest.raises(Bloqueio):
        ler(texto)


def test_criar_embute_estilo_e_sistemas(tmp_path: Path, estilo: Path):
    saida = tmp_path / "Nova.mscz"
    transcricao.criar(
        ler(TEXTO), saida, estilo, titulo="A & B", mostrar_formula=False, preencher_ultimo=True
    )
    with zipfile.ZipFile(saida) as z:
        assert z.read("score_style.mss").decode() == ESTILO.replace(">1<", ">0<")
        xml = z.read("Nova.mscx").decode()
    assert xml.count("<systemLock>") == 2
    assert "<visible>0</visible><sigN>4</sigN>" in xml
    assert "<measures>1</measures><fractions>-1/2</fractions>" in xml
    assert "<measures>-1</measures><fractions>1/2</fractions>" in xml
    assert transcricao.extrair(saida) == ler(TEXTO)
    with pytest.raises(Bloqueio):
        transcricao.criar(ler(TEXTO), saida, estilo, titulo="x")


def test_conferir_acusa_diferenca(tmp_path: Path, estilo: Path):
    saida = tmp_path / "Nova.mscz"
    transcricao.criar(ler(TEXTO), saida, estilo, titulo="x")
    with pytest.raises(Inconsistencia, match="compasso 1"):
        transcricao.conferir(ler(TEXTO.replace("A2/4 r/4", "C3/4 r/4")), saida)
    with pytest.raises(Inconsistencia, match="por sistema"):
        transcricao.conferir(ler(TEXTO.replace("E2/8\n", "E2/8 | ")), saida)


def test_comandos(tmp_path: Path, estilo: Path, capsys):
    texto, saida = tmp_path / "t.txt", tmp_path / "Nova.mscz"
    texto.write_text(TEXTO, encoding="utf-8")
    comum = ["--transcricao", str(texto)]
    criar = ["musescore-criar", *comum, "--estilo", str(estilo), "--saida", str(saida)]
    assert main([*criar, "--titulo", "Nova"]) == 0
    assert json.loads(capsys.readouterr().out)["compassos_por_sistema"] == [2, 3]
    assert main(["musescore-conferir", *comum, "--arquivo", str(saida)]) == 0


A, B, C, D = "A2/1", "B2/1", "C3/2 r/2", "D3/2 E3/2"


@pytest.mark.parametrize(
    ("ordem", "sistemas", "ritornellos"),
    [
        ([A, B, C, B, C, B, C, D], [1, 2, 1], [(1, 2, 3)]),
        ([A, A, B, C, D, C, D], [1, 1, 2], [(0, 0, 2), (2, 3, 2)]),
        ([A, B, A, B, A, B, A, B], [2], [(0, 1, 4)]),
    ],
)
def test_ritornellos_tocam_os_mesmos_compassos(
    tmp_path: Path, estilo: Path, ordem, sistemas, ritornellos
):
    origem, saida = tmp_path / "A.mscz", tmp_path / "B.mscz"
    lido = ler("|".join(ordem))
    transcricao.criar(lido, origem, estilo, titulo="x")
    dados = transcricao.criar_com_ritornellos(origem, saida, titulo="y")
    assert dados["compassos_por_sistema"] == sistemas
    achados = transcricao.achar_ritornellos(lido[0])[1]
    assert [(r.inicio, r.fim, r.vezes) for r in achados] == ritornellos
    assert transcricao.desdobrar(saida) == lido[0]


def test_ligadura_nao_atravessa_ritornello():
    compassos = ler("|".join(["A2/1~"] * 3 + ["A2/1"]))[0]
    assert transcricao.achar_ritornellos(compassos)[1] == []


def test_comando_ritornellos(tmp_path: Path, estilo: Path, capsys):
    origem, saida = tmp_path / "A.mscz", tmp_path / "B.mscz"
    transcricao.criar(ler(f"{A}|{B}|{B}|{B}"), origem, estilo, titulo="x")
    comando = ["musescore-ritornellos", "--arquivo", str(origem), "--titulo", "y"]
    assert main([*comando, "--saida", str(saida)]) == 0
    assert json.loads(capsys.readouterr().out)["compassos_escritos"] == 2
    with zipfile.ZipFile(saida) as z:
        assert "<text>3x</text>" in z.read("B.mscx").decode()
