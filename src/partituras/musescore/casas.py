"""Versão de uma parte com ritornellos e casas 1 e 2, feita sobre o próprio XML do MuseScore.

Diferente de `transcricao.criar_com_ritornellos`, copia os compassos como estão no arquivo:
articulações, andamentos, instrumento e estilo da parte continuam iguais.
"""

from __future__ import annotations

import copy
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

from partituras.dominio.erros import Bloqueio, Inconsistencia
from partituras.musescore.sistemas import completar_sistemas
from partituras.musescore.transcricao import _PREENCHER, _eid

# Não mudam o que se toca nem o que se lê no compasso.
_IGNORADAS = {"eid", "linkedTo", "velocity", "KeySig", "TimeSig", "Tempo", "location"}
_POR_SISTEMA = 5


@dataclass(frozen=True)
class Bloco:
    """`comum` compassos a partir de `inicio`, tocados `vezes`; com `casas`, o último de cada
    passagem fica em casa: um para as primeiras vezes e outro para a última."""

    inicio: int
    comum: int
    vezes: int
    casas: bool = False

    @property
    def tocados(self) -> int:
        return (self.comum + self.casas) * self.vezes

    @property
    def escritos(self) -> list[int]:
        """Compassos do original copiados para a versão nova."""
        base = list(range(self.inicio, self.inicio + self.comum + self.casas))
        return [*base, self.inicio + self.tocados - 1] if self.casas else base


def _assinatura(e: ET.Element) -> tuple:
    filhos = tuple(_assinatura(f) for f in e if f.tag not in _IGNORADAS or e.tag == "next")
    return e.tag, tuple(sorted(e.attrib.items())), (e.text or "").strip(), filhos


def _ligado_ao_seguinte(m: ET.Element) -> bool:
    return any(
        s.find("next/location/measures") is not None or s.find("prev/location/measures") is not None
        for s in m.iter("Spanner")
    )


def achar_blocos(compassos: list) -> list[Bloco]:
    """Mínimo de compassos escritos; no empate, menos blocos."""
    total = len(compassos)
    melhor: list[tuple[int, int, Bloco | None]] = [(0, 0, None)] * (total + 1)
    for i in range(total - 1, -1, -1):
        opcoes = [Bloco(i, 1, 1)]
        for n in range(1, (total - i) // 2 + 1):
            vezes = 1
            while compassos[i + vezes * n : i + (vezes + 1) * n] == compassos[i : i + n]:
                vezes += 1
                opcoes.append(Bloco(i, n, vezes))
            # Casas: a última passagem é igual, menos no compasso final.
            for v in range(2, vezes + 2) if n > 1 else ():
                a = i + (v - 1) * n
                iguais = compassos[a : a + n - 1] == compassos[i : i + n - 1]
                if a + n <= total and iguais and compassos[a + n - 1] != compassos[i + n - 1]:
                    opcoes.append(Bloco(i, n - 1, v, casas=True))
        melhor[i] = min(
            (
                (melhor[i + b.tocados][0] + len(b.escritos), melhor[i + b.tocados][1] + 1, b)
                for b in opcoes
            ),
            key=lambda o: (o[0], o[1], o[2].casas, -o[2].vezes),
        )
    blocos, i = [], 0
    while i < total:
        blocos.append(melhor[i][2])
        i += blocos[-1].tocados
    return blocos


def _no(xml: str) -> ET.Element:
    return ET.fromstring(xml)


def _volta(texto: str, vezes: range) -> ET.Element:
    finais = ", ".join(map(str, vezes))
    return _no(
        f'<Spanner type="Volta"><Volta><endHookType>1</endHookType><beginText>{texto}</beginText>'
        f"<endings>{finais}</endings><eid>{_eid()}</eid></Volta>"
        "<next><location><measures>1</measures></location></next></Spanner>"
    )


def _fim_volta() -> ET.Element:
    return _no(
        '<Spanner type="Volta"><prev><location><measures>-1</measures></location></prev></Spanner>'
    )


def _marcar(m: ET.Element, *, abre: bool = False, fecha: int = 0) -> None:
    pos = 1 if m[0].tag == "eid" else 0
    if fecha:
        m.insert(pos, _no(f"<endRepeat>{fecha}</endRepeat>"))
    if abre:
        m.insert(pos, _no("<startRepeat/>"))


def _montar(originais: list[ET.Element], blocos: list[Bloco]) -> list[ET.Element]:
    saida: list[ET.Element] = []
    pendente = False
    for b in blocos:
        novos = [copy.deepcopy(originais[i]) for i in b.escritos]
        if pendente:
            novos[0].find("voice").insert(0, _fim_volta())
            pendente = False
        if b.casas:
            primeira, ultima = novos[-2:]
            texto = "1." if b.vezes == 2 else f"1.-{b.vezes - 1}."
            primeira.find("voice").insert(0, _volta(texto, range(1, b.vezes)))
            ultima.find("voice").insert(0, _volta(f"{b.vezes}.", range(b.vezes, b.vezes + 1)))
            ultima.find("voice").insert(0, _fim_volta())
            _marcar(novos[0], abre=True)
            _marcar(primeira, fecha=b.vezes)
            pendente = True
        elif b.vezes > 1:
            if len(novos) == 1:
                _marcar(novos[0], abre=True, fecha=b.vezes)
            else:
                _marcar(novos[0], abre=True)
                _marcar(novos[-1], fecha=b.vezes)
            if b.vezes > 2:
                novos[-1].find("voice").append(
                    _no(
                        "<PlayCountText><playCountCustomText></playCountCustomText>"
                        f"<eid>{_eid()}</eid><style>repeat_play_count</style>"
                        f"<text>{b.vezes}x</text></PlayCountText>"
                    )
                )
        saida += novos
    if pendente:
        # A casa que termina a peça não tem compasso seguinte onde fechar.
        raise Bloqueio("A última casa cai no fim da música; fazer pelo MuseScore.")
    return saida


def tocar(compassos: list[ET.Element]) -> list[int]:
    """Índices escritos na ordem em que são tocados, seguindo ritornellos e casas gravados."""
    casa: dict[int, set[int]] = {}
    for i, m in enumerate(compassos):
        for v in m.iterfind("voice/Spanner[@type='Volta']/Volta"):
            casa[i] = {int(x) for x in v.findtext("endings").split(",")}
    ordem: list[int] = []
    inicio, vez, i = 0, 1, 0
    while i < len(compassos):
        m = compassos[i]
        if m.find("startRepeat") is not None and inicio != i:
            inicio, vez = i, 1
        if i in casa and vez not in casa[i]:
            i += 1
            continue
        ordem.append(i)
        if vez < int(m.findtext("endRepeat") or 1):
            vez, i = vez + 1, inicio
            continue
        i += 1
    return ordem


def _sistemas(blocos: list[Bloco]) -> list[int]:
    """Até 5 compassos por sistema, sem partir um ritornello que caiba num só."""
    linhas = [0]
    for b in blocos:
        n = len(b.escritos)
        if linhas[-1] and linhas[-1] + n > _POR_SISTEMA:
            linhas.append(0)
        while n > _POR_SISTEMA:
            linhas[-1], n = _POR_SISTEMA, n - _POR_SISTEMA
            linhas.append(0)
        linhas[-1] += n
    return linhas


def _ler(z: zipfile.ZipFile, parte: str | None) -> tuple[bytes, bytes]:
    if parte is None:
        nome = next(n for n in z.namelist() if n.endswith(".mscx") and "/" not in n)
        return z.read(nome), z.read("score_style.mss")
    achados = [
        n
        for n in z.namelist()
        if n.startswith("Excerpts/")
        and n.endswith(".mscx")
        and parte.casefold() in n.rsplit("/", 1)[-1].casefold()
    ]
    if len(achados) != 1:
        raise Bloqueio(f"Esperava uma parte {parte!r}; achei {achados}.")
    return z.read(achados[0]), z.read(achados[0].removesuffix("mscx") + "mss")


def criar(
    origem: Path,
    saida: Path,
    *,
    titulo: str,
    parte: str | None = None,
    sistemas: list[int] | None = None,
    estilo: Path | None = None,
) -> dict:
    """Grava a versão resumida e confere que ela toca os mesmos compassos (MSC-10)."""
    if saida.exists():
        raise Bloqueio(f"O arquivo de saída já existe: {saida}")
    with zipfile.ZipFile(origem) as z:
        xml, folha = _ler(z, parte)
    if estilo is not None:
        folha = estilo.read_bytes()
    raiz = ET.fromstring(xml)
    score = raiz.find("Score")
    pautas = score.findall("Staff")
    if len(pautas) != 1:
        raise Bloqueio(f"Só uma pauta por vez; há {len(pautas)}. Indicar a parte.")
    originais = pautas[0].findall("Measure")
    for i, m in enumerate(originais, 1):
        if len(m.findall("voice")) != 1:
            raise Bloqueio(f"Compasso {i}: mais de uma voz.")
        if m.find("startRepeat") is not None or m.find("endRepeat") is not None:
            raise Bloqueio(f"Compasso {i}: o original já tem ritornello.")
        if _ligado_ao_seguinte(m):
            raise Bloqueio(f"Compasso {i}: ligadura ou linha passa de um compasso a outro.")
    # Armadura, fórmula ou andamento igual ao que já vale não acrescenta nada.
    avisos, vigente = [], None
    for tag, descricao in (("KeySig", "armadura"), ("TimeSig", "fórmula")):
        atual = None
        for i, m in enumerate(originais, 1):
            voz = m.find("voice")
            for e in voz.findall(tag):
                if i > 1 and _assinatura(e) != atual:
                    raise Bloqueio(f"Compasso {i}: mudança de armadura ou de fórmula.")
                if i > 1:
                    voz.remove(e)
                    avisos.append(f"{descricao} repetida retirada do compasso {i}")
                atual = _assinatura(e)
    for i, m in enumerate(originais, 1):
        voz = m.find("voice")
        for t in voz.findall("Tempo"):
            if t.findtext("tempo") == vigente:
                k = list(voz).index(t)
                if k and voz[k - 1].tag == "location":
                    voz.remove(voz[k - 1])
                voz.remove(t)
                avisos.append(f"andamento repetido retirado do compasso {i}")
            vigente = t.findtext("tempo")
    # A barra final não é música: não impede o último compasso de entrar num ritornello.
    ultimo = copy.deepcopy(originais[-1])
    for barra in ultimo.findall("voice/BarLine"):
        ultimo.find("voice").remove(barra)
    marcas = [_assinatura(m) for m in [*originais[:-1], ultimo]]
    blocos: list[Bloco] = []
    trechos = [
        i for i, m in enumerate(originais) if i == 0 or m.find("voice/Tempo") is not None
    ] + [len(originais)]
    # Um ritornello nunca atravessa uma mudança de andamento.
    for a, b in zip(trechos, trechos[1:], strict=False):
        blocos += [
            Bloco(x.inicio + a, x.comum, x.vezes, x.casas) for x in achar_blocos(marcas[a:b])
        ]
    if all(b.vezes == 1 for b in blocos):
        raise Bloqueio("Não há trechos seguidos iguais para virar ritornello.")
    novos = _montar(originais, blocos)
    linhas = sistemas or _sistemas(blocos)
    if sum(linhas) != len(novos):
        raise Bloqueio(f"Os sistemas somam {sum(linhas)}, e há {len(novos)} compassos escritos.")

    for m in [*originais, *pautas[0].findall("HBox")]:
        pautas[0].remove(m)
    pautas[0].extend(novos)
    for tag in ("name", "initialPartId", "Style", "SystemLocks"):
        for e in score.findall(tag):
            score.remove(e)
    for e in score.findall("metaTag"):
        score.remove(e)
    titulo_no = ET.Element("metaTag", name="workTitle")
    titulo_no.text = titulo
    score.insert(list(score).index(score.find("Part")), titulo_no)
    for pai in list(raiz.iter()):
        for e in pai.findall("linkedTo"):
            pai.remove(e)
    vistos: set[str] = set()
    for e in raiz.iter("eid"):
        if e.text in vistos:
            e.text = _eid()
        vistos.add(e.text)
    travas, n = ET.SubElement(score, "SystemLocks"), 0
    for tamanho in linhas:
        trava = ET.SubElement(travas, "systemLock")
        ET.SubElement(trava, "startMeasure").text = novos[n].findtext("eid")
        n += tamanho
        ET.SubElement(trava, "endMeasure").text = novos[n - 1].findtext("eid")

    # Os ícones de bloqueio de sistema cobririam o `Nx` na tela.
    for e in score.findall("showUnprintable"):
        e.text = "0"
    folha = _PREENCHER.sub(rb"\g<1>0\g<2>", folha)

    escritos = [i for b in blocos for i in b.escritos]
    tocados = [marcas[escritos[i]] for i in tocar(novos)]
    if tocados != marcas:
        raise Inconsistencia("A versão com ritornellos não toca os mesmos compassos.")
    nome = f"{saida.stem}.mscx"
    indice = ET.Element("container")
    arquivos = ET.SubElement(indice, "rootfiles")
    for n_arq in ("score_style.mss", nome):
        ET.SubElement(arquivos, "rootfile", {"full-path": n_arq})
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("score_style.mss", folha)
        texto = ET.tostring(raiz, encoding="UTF-8", xml_declaration=True).decode("utf-8")
        z.writestr(nome, completar_sistemas(texto, folha.decode("utf-8")))
        z.writestr("META-INF/container.xml", ET.tostring(indice, encoding="UTF-8"))
    return {
        "compassos_tocados": len(marcas),
        "compassos_escritos": len(novos),
        "compassos_por_sistema": linhas,
        "blocos": [
            {
                "original": f"{b.inicio + 1}-{b.inicio + b.tocados}",
                "escritos": len(b.escritos),
                "vezes": b.vezes,
                "casas": b.casas,
            }
            for b in blocos
        ],
        "avisos": avisos,
    }
