"""Edição de `.mscz`: compassos por sistema (MSC-01 a MSC-05)."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from partituras.cli import main
from partituras.dominio.erros import Bloqueio
from partituras.musescore import sistemas


def compasso(eid: str, extra: str = "") -> str:
    return f"      <Measure>\n        <eid>{eid}</eid>\n{extra}        </Measure>\n"


def quebra(tipo: str) -> str:
    return f"        <LayoutBreak>\n          <subtype>{tipo}</subtype>\n          </LayoutBreak>\n"


def partitura(compassos: str) -> str:
    return (
        '<museScore version="4.70">\n  <Score>\n    <Part>\n      <Staff>\n        </Staff>\n'
        f'      </Part>\n    <Staff id="1">\n{compassos}      </Staff>\n'
        f'    <Staff id="2">\n{compassos}      </Staff>\n    </Score>\n  </museScore>\n'
    )


# m1, m2, pausa de 2 (m3 e m4, desenhada por "pausa"), m5, m6 = 5 compassos visíveis + m7.
PAUSA = "        <multiMeasureRest>2</multiMeasureRest>\n"
COM_PAUSA = partitura(
    compasso("m1") + compasso("m2") + compasso("m3") + compasso("pausa", PAUSA)
    + "".join(compasso(f"m{i}") for i in range(4, 8))
)  # fmt: skip


@pytest.fixture
def mscz(tmp_path: Path) -> Path:
    arquivo = tmp_path / "Musica.mscz"
    with zipfile.ZipFile(arquivo, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("Musica.mscx", partitura(compasso("g1") + compasso("g2")))
        z.writestr("Excerpts/0_Tuba/0_Tuba.mscx", COM_PAUSA)
        z.writestr("audiosettings.json", "{}")
    return arquivo


def test_pausa_multicompasso_conta_como_um():
    visiveis = sistemas.compassos_visiveis(COM_PAUSA)
    assert [(c.primeiro, c.ultimo) for c in visiveis] == [
        ("m1", "m1"), ("m2", "m2"), ("m3", "m4"), ("m5", "m5"), ("m6", "m6"), ("m7", "m7"),
    ]  # fmt: skip


def test_bloqueios_iguais_aos_do_musescore():
    xml = sistemas.aplicar(COM_PAUSA, 3)
    esperado = (
        "    <SystemLocks>\n"
        "      <systemLock>\n        <startMeasure>m1</startMeasure>\n"
        "        <endMeasure>m4</endMeasure>\n        </systemLock>\n"
        "      <systemLock>\n        <startMeasure>m5</startMeasure>\n"
        "        <endMeasure>m7</endMeasure>\n        </systemLock>\n"
        "      </SystemLocks>\n    </Score>\n"
    )
    assert esperado in xml
    assert xml.replace(esperado, "    </Score>\n") == COM_PAUSA
    assert sistemas.aplicar(xml, 3) == xml


def test_divisao_desigual_e_bloqueada():
    assert sistemas.por_sistema(30, sistemas=6) == 5
    assert sistemas.por_sistema(31, compassos=5) == 5
    with pytest.raises(Bloqueio):
        sistemas.por_sistema(31, sistemas=6)
    with pytest.raises(Bloqueio):
        sistemas.por_sistema(30)
    with pytest.raises(Bloqueio):
        sistemas.por_sistema(30, compassos=0)


def test_quebra_de_linha_sai_e_de_pagina_bloqueia():
    linha = partitura(compasso("a", quebra("line")) + compasso("b"))
    inicio = sistemas.aplicar(linha, 2).split('<Staff id="2">')[0]
    assert "LayoutBreak" not in inicio
    with pytest.raises(Bloqueio):
        sistemas.aplicar(partitura(compasso("a", quebra("page")) + compasso("b")), 2)


def test_so_a_parte_pedida_muda(mscz: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    original = mscz.read_bytes()
    saida = tmp_path / "novo.mscz"
    args = ["musescore-sistemas", "--arquivo", str(mscz), "--saida", str(saida)]
    assert main([*args, "--parte", "Tuba", "--sistemas", "2"]) == 0
    assert json.loads(capsys.readouterr().out)["compassos_por_sistema"] == 3
    assert mscz.read_bytes() == original
    with zipfile.ZipFile(mscz) as a, zipfile.ZipFile(saida) as b:
        assert a.namelist() == b.namelist()
        mudou = [n for n in a.namelist() if a.read(n) != b.read(n)]
    assert mudou == ["Excerpts/0_Tuba/0_Tuba.mscx"]
    assert main([*args, "--parte", "Tuba", "--sistemas", "2"]) == 2, "não sobrescreve"
    with pytest.raises(Bloqueio):
        sistemas.ajustar_arquivo(mscz, tmp_path / "x.mscz", "Trompete", compassos=3)


def test_sistema_curto_recebe_quadro():
    estilo = "<pagePrintableWidth>10</pagePrintableWidth><spatium>2.54</spatium>"
    base = COM_PAUSA.replace("<Score>", "<Score><concertKey>-2</concertKey>")
    xml = sistemas.completar_sistemas(sistemas.aplicar(base, 4), estilo)
    # 100 espaços - 6 da clave - 2 da armadura = 92; faltam 2 de 4 compassos.
    assert xml.count("<HBox>") == 1
    assert "<width>46.0</width>" in xml
    eid = xml.split("<HBox><eid>")[1].split("<")[0]
    assert xml.index("<eid>m7<") < xml.index("<HBox>") < xml.index('<Staff id="2">')
    assert f"<endMeasure>{eid}</endMeasure>" in xml
    assert "<endMeasure>m5</endMeasure>" in xml
    assert sistemas.completar_sistemas(xml, estilo).count("<HBox>") == 1, "não acumula"
    assert sistemas.completar_sistemas(base, estilo) == base, "sem bloqueios, nada muda"
    completo = sistemas.aplicar(base, 6)
    assert sistemas.completar_sistemas(completo, estilo) == completo


def test_sistemas_ajustados_de_novo_nao_acumulam_quadros(mscz: Path, tmp_path: Path):
    a, b = tmp_path / "a.mscz", tmp_path / "b.mscz"
    sistemas.ajustar_arquivo(mscz, a, "Tuba", compassos=4)
    sistemas.ajustar_arquivo(a, b, "Tuba", compassos=6)
    with zipfile.ZipFile(a) as x, zipfile.ZipFile(b) as y:
        nome = "Excerpts/0_Tuba/0_Tuba.mscx"
        assert x.read(nome).count(b"<HBox>") == 1
        assert y.read(nome).count(b"<HBox>") == 0
