"""Cria um `.mscz` de uma pauta a partir de uma transcrição em texto, e confere o arquivo de volta.

Transcrição: uma linha por sistema e `|` entre compassos. Cada nota é `ALTURA/DURAÇÃO`
(`A2/4`, `B2/4.`, `F#2/8`, `Bb2/16`); pausa é `r/8`; `~` no fim liga à nota seguinte
(`~v` força a curva por baixo e `~^` por cima).
Linha com `#` no começo é comentário.
"""

from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape

from partituras.dominio.erros import Bloqueio, Inconsistencia
from partituras.musescore.identificador import _eid
from partituras.musescore.sistemas import completar_sistemas

_FIGURA = re.compile(r"(?:(r)|([A-G])(##|bb|#|b)?(-?\d))/(1|2|4|8|16|32)(\.?)(~[v^]?)?")
_DURACOES = {"1": "whole", "2": "half", "4": "quarter", "8": "eighth", "16": "16th", "32": "32nd"}
_NOMES = {v: k for k, v in _DURACOES.items()}
_SEMITONS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_QUINTAS = {"F": 13, "C": 14, "G": 15, "D": 16, "A": 17, "E": 18, "B": 19}
_ACIDENTES = {"": 0, "#": 1, "b": -1, "##": 2, "bb": -2}
_PREENCHER = re.compile(rb"(<lastSystemFillLimit>)[^<]*(</lastSystemFillLimit>)")


@dataclass(frozen=True)
class Figura:
    """Uma nota ou pausa (`altura` vazia)."""

    altura: str
    acidente: str
    oitava: int
    duracao: str
    ponto: bool
    ligada: bool
    curva: str = ""  # "" automática, "v" por baixo, "^" por cima

    @property
    def valor(self) -> Fraction:
        base = Fraction(1, int(self.duracao))
        return base * Fraction(3, 2) if self.ponto else base

    @property
    def midi(self) -> int:
        return 12 * (self.oitava + 1) + _SEMITONS[self.altura] + _ACIDENTES[self.acidente]

    @property
    def tpc(self) -> int:
        return _QUINTAS[self.altura] + 7 * _ACIDENTES[self.acidente]

    def __str__(self) -> str:
        nome = f"{self.altura}{self.acidente}{self.oitava}" if self.altura else "r"
        return f"{nome}/{self.duracao}{'.' * self.ponto}{'~' * self.ligada}{self.curva}"


Sistemas = list[list[list[Figura]]]


@dataclass(frozen=True)
class Ritornello:
    """Compassos escritos de `inicio` a `fim` (a partir de 0, inclusive), tocados `vezes` vezes."""

    inicio: int
    fim: int
    vezes: int


def ler_transcricao(texto: str, compasso: Fraction) -> Sistemas:
    """Lê e valida: todo compasso tem de somar a fórmula, e toda ligadura ter a mesma altura."""
    sistemas: Sistemas = []
    numero = 0
    for linha in texto.splitlines():
        if not linha.strip() or linha.lstrip().startswith("#"):
            continue
        sistema = []
        for trecho in linha.strip().strip("|").split("|"):
            numero += 1
            figuras = []
            for item in trecho.split():
                m = _FIGURA.fullmatch(item)
                if not m or (m[1] and m[7]):
                    raise Bloqueio(f"Compasso {numero}: não entendi {item!r}.")
                nota = (m[2] or "", m[3] or "", int(m[4] or 0), m[5], bool(m[6]))
                figuras.append(Figura(*nota, bool(m[7]), (m[7] or "")[1:]))
            soma = sum((f.valor for f in figuras), Fraction(0))
            if soma != compasso:
                raise Bloqueio(f"Compasso {numero} soma {soma}, e a fórmula pede {compasso}.")
            sistema.append(figuras)
        sistemas.append(sistema)
    todas = [f for s in sistemas for c in s for f in c]
    if not todas:
        raise Bloqueio("Transcrição vazia.")
    for i, f in enumerate(todas):
        seguinte = todas[i + 1] if i + 1 < len(todas) else None
        if f.ligada and (seguinte is None or not seguinte.altura or seguinte.midi != f.midi):
            raise Bloqueio(f"Ligadura de {f} não chega a uma nota de mesma altura.")
    return sistemas


def _local(compassos: int, fracao: Fraction) -> str:
    dentro = f"<measures>{compassos}</measures>" if compassos else ""
    if fracao:
        dentro += f"<fractions>{fracao.numerator}/{fracao.denominator}</fractions>"
    return f"<location>{dentro}</location>"


def _pauta(
    sistemas: Sistemas,
    formula: tuple[int, int],
    armadura: int,
    mostrar: bool,
    ritornellos: list[Ritornello],
) -> str:
    abre = {r.inicio for r in ritornellos}
    fecha = {r.fim: r.vezes for r in ritornellos}
    compassos = [c for s in sistemas for c in s]
    todas = [(i, f) for i, c in enumerate(compassos) for f in c]
    inicios, bloqueios, ids = [], [], [_eid() for _ in compassos]
    for c in compassos:
        pos = Fraction(0)
        for f in c:
            inicios.append(pos)
            pos += f.valor
    saida, k = ['<Staff id="1">'], 0
    for i, c in enumerate(compassos):
        marcas = "<startRepeat/>" if i in abre else ""
        marcas += f"<endRepeat>{fecha[i]}</endRepeat>" if i in fecha else ""
        saida.append(f"<Measure><eid>{ids[i]}</eid>{marcas}<voice>")
        if i == 0:
            oculta = "" if mostrar else "<visible>0</visible>"
            saida.append(
                f"<KeySig><eid>{_eid()}</eid><concertKey>{armadura}</concertKey></KeySig>"
                f"<TimeSig><eid>{_eid()}</eid>{oculta}<sigN>{formula[0]}</sigN>"
                f"<sigD>{formula[1]}</sigD></TimeSig>"
            )
        for f in c:
            comum = "<dots>1</dots>" if f.ponto else ""
            comum += f"<durationType>{_DURACOES[f.duracao]}</durationType>"
            if not f.altura:
                saida.append(f"<Rest><eid>{_eid()}</eid>{comum}</Rest>")
            else:
                ligas = ""
                if k and todas[k - 1][1].ligada:
                    d = _local(todas[k - 1][0] - i, inicios[k - 1] - inicios[k])
                    ligas += f'<Spanner type="Tie"><prev>{d}</prev></Spanner>'
                if f.ligada:
                    d = _local(todas[k + 1][0] - i, inicios[k + 1] - inicios[k])
                    lado = {"v": "<up>down</up>", "^": "<up>up</up>"}.get(f.curva, "")
                    ligas += (
                        f'<Spanner type="Tie"><Tie>{lado}<eid>{_eid()}</eid></Tie>'
                        f"<next>{d}</next></Spanner>"
                    )
                saida.append(
                    f"<Chord><eid>{_eid()}</eid>{comum}<Note><eid>{_eid()}</eid>{ligas}"
                    f"<pitch>{f.midi}</pitch><tpc>{f.tpc}</tpc></Note></Chord>"
                )
            k += 1
        if fecha.get(i, 0) > 2:
            saida.append(
                f"<PlayCountText><playCountCustomText></playCountCustomText><eid>{_eid()}</eid>"
                f"<style>repeat_play_count</style><text>{fecha[i]}x</text></PlayCountText>"
            )
        if i == len(compassos) - 1 and i not in fecha:
            saida.append(f"<BarLine><subtype>end</subtype><eid>{_eid()}</eid></BarLine>")
        saida.append("</voice></Measure>")
    saida.append("</Staff>")
    n = 0
    for s in sistemas:
        bloqueios.append(
            f"<systemLock><startMeasure>{ids[n]}</startMeasure>"
            f"<endMeasure>{ids[n + len(s) - 1]}</endMeasure></systemLock>"
        )
        n += len(s)
    return "\n".join(saida) + f"\n<SystemLocks>{''.join(bloqueios)}</SystemLocks>"


def criar(
    sistemas: Sistemas,
    saida: Path,
    estilo: Path,
    *,
    titulo: str,
    formula: tuple[int, int] = (4, 4),
    armadura: int = 0,
    mostrar_formula: bool = True,
    preencher_ultimo: bool = False,
    ritornellos: list[Ritornello] | None = None,
) -> None:
    """Grava uma partitura nova de tuba, em clave de fá, com o estilo dado (MSC-06, MSC-07)."""
    if saida.exists():
        raise Bloqueio(f"O arquivo de saída já existe: {saida}")
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<museScore version="4.70">
<programVersion>4.7.6</programVersion>
<programRevision>96480d5</programRevision>
<Score>
<eid>{_eid()}</eid>
<Division>480</Division>
<showInvisible>0</showInvisible>
<showUnprintable>0</showUnprintable>
<showFrames>1</showFrames>
<showMargins>0</showMargins>
<open>1</open>
<metaTag name="workTitle">{escape(titulo)}</metaTag>
<Part id="1">
<Staff><eid>{_eid()}</eid><StaffType group="pitched"><name>stdNormal</name></StaffType>
<defaultClef>F</defaultClef></Staff>
<trackName>Tuba</trackName>
<Instrument id="tuba"><longName>Tuba</longName><shortName>Tba.</shortName>
<trackName>Tuba</trackName><instrumentId>brass.tuba</instrumentId><clef>F</clef>
<Channel><program value="58"/><synti>Fluid</synti></Channel></Instrument>
</Part>
{_pauta(sistemas, formula, armadura, mostrar_formula, ritornellos or [])}
</Score>
</museScore>
"""
    ElementTree.fromstring(xml.encode())
    folha = estilo.read_bytes()
    if preencher_ultimo:
        folha, n = _PREENCHER.subn(rb"\g<1>0\g<2>", folha)
        if n != 1:
            raise Inconsistencia("O estilo não declara lastSystemFillLimit uma única vez.")
    nome = f"{saida.stem}.mscx"
    indice = (
        '<?xml version="1.0" encoding="UTF-8"?>\n<container>\n  <rootfiles>\n'
        f'    <rootfile full-path="score_style.mss"/>\n'
        f'    <rootfile full-path="{escape(nome)}"/>\n    </rootfiles>\n  </container>\n'
    )
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("score_style.mss", folha)
        z.writestr(nome, completar_sistemas(xml, folha.decode("utf-8")))
        z.writestr("META-INF/container.xml", indice)


def extrair(arquivo: Path) -> Sistemas:
    """Lê as notas e os sistemas de um `.mscz` de uma pauta, também depois de salvo no MuseScore."""
    with zipfile.ZipFile(arquivo) as z:
        nome = next(n for n in z.namelist() if n.endswith(".mscx") and "/" not in n)
        raiz = ElementTree.fromstring(z.read(nome))
    pautas = raiz.findall("Score/Staff")
    if len(pautas) != 1:
        raise Bloqueio(f"A conferência lê uma pauta só; o arquivo tem {len(pautas)}.")
    letras = {v: (n, a) for n, q in _QUINTAS.items() for a, d in _ACIDENTES.items()
              for v in [q + 7 * d]}  # fmt: skip
    ids, compassos, quadros = [], [], {}
    for m in pautas[0]:
        if m.tag == "HBox" and ids:
            quadros[m.findtext("eid")] = ids[-1]
        if m.tag != "Measure":
            continue
        if len(m.findall("voice")) != 1 or m.find(".//Tuplet") is not None:
            raise Bloqueio("A conferência não lê duas vozes nem quiálteras.")
        ids.append(m.findtext("eid"))
        figuras = []
        for e in m.find("voice"):
            if e.tag not in ("Chord", "Rest"):
                continue
            tipo, ponto = e.findtext("durationType"), e.findtext("dots")
            if tipo not in _NOMES or ponto not in (None, "1") or len(e.findall("Note")) > 1:
                raise Bloqueio(f"Compasso {len(ids)}: figura fora do que a conferência lê.")
            nota = e.find("Note")
            if nota is None:
                figuras.append(Figura("", "", 0, _NOMES[tipo], bool(ponto), False))
                continue
            letra, acidente = letras[int(nota.findtext("tpc"))]
            midi = int(nota.findtext("pitch"))
            oitava = (midi - _SEMITONS[letra] - _ACIDENTES[acidente]) // 12 - 1
            ligada = nota.find("Spanner[@type='Tie']/next") is not None
            curva = {"down": "v", "up": "^"}.get(nota.findtext("Spanner/Tie/up") or "", "")
            figuras.append(
                Figura(letra, acidente, oitava, _NOMES[tipo], bool(ponto), ligada, curva)
            )
        compassos.append(figuras)
    fins = {b.findtext("endMeasure") for b in raiz.findall("Score/SystemLocks/systemLock")}
    fins = {quadros.get(f, f) for f in fins}  # o sistema curto termina no quadro (MSC-11)
    sistemas: Sistemas = [[]]
    for i, c in zip(ids, compassos, strict=True):
        sistemas[-1].append(c)
        if i in fins:
            sistemas.append([])
    return [s for s in sistemas if s]


def conferir(esperado: Sistemas, arquivo: Path) -> dict:
    """Compara, compasso a compasso, a transcrição com o que está gravado (MSC-08)."""
    lido = extrair(arquivo)
    a, b = ([c for s in x for c in s] for x in (esperado, lido))
    diferencas = [
        f"compasso {i + 1}: esperado {' '.join(map(str, x))}; gravado {' '.join(map(str, y))}"
        for i, (x, y) in enumerate(zip(a, b, strict=False))
        if x != y
    ]
    if len(a) != len(b):
        diferencas.append(f"esperados {len(a)} compassos; gravados {len(b)}")
    if [len(s) for s in esperado] != [len(s) for s in lido]:
        diferencas.append(f"compassos por sistema: gravado {[len(s) for s in lido]}")
    if diferencas:
        raise Inconsistencia("Arquivo diferente da transcrição: " + "; ".join(diferencas))
    figuras = [f for c in b for f in c]
    return {
        "compassos": len(b),
        "compassos_por_sistema": [len(s) for s in lido],
        "notas": sum(1 for f in figuras if f.altura),
        "pausas": sum(1 for f in figuras if not f.altura),
        "ligaduras": sum(1 for f in figuras if f.ligada),
    }


def achar_ritornellos(compassos: list[list[Figura]]) -> tuple[Sistemas, list[Ritornello]]:
    """Escrita com o mínimo de compassos, só com repetições exatas e seguidas (MSC-09).

    Cada ritornello, e cada trecho sem repetição, começa num sistema próprio (até 5 compassos).
    Uma ligadura nunca atravessa o começo nem o fim de um ritornello.
    """
    total = len(compassos)
    cortado = [False] + [c[-1].ligada for c in compassos]
    melhor: list[tuple[int, int, int, int]] = [(0, 0, 0, 0)] * (total + 1)
    for i in range(total - 1, -1, -1):
        opcoes = [(melhor[i + 1][0] + 1, melhor[i + 1][1], 1, 1)]
        for n in range(1, (total - i) // 2 + 1):
            if cortado[i] or cortado[i + n]:
                continue
            vezes = 1
            while compassos[i + vezes * n : i + (vezes + 1) * n] == compassos[i : i + n]:
                vezes += 1
                seguinte = melhor[i + vezes * n]
                opcoes.append((seguinte[0] + n, seguinte[1] + 1, n, vezes))
        melhor[i] = min(opcoes, key=lambda o: (o[0], o[1], -o[3]))
    grupos: list[tuple[list[list[Figura]], int]] = []
    i = 0
    while i < total:
        _, _, n, vezes = melhor[i]
        if vezes == 1 and grupos and grupos[-1][1] == 1:
            grupos[-1][0].extend(compassos[i : i + n])
        else:
            grupos.append((compassos[i : i + n], vezes))
        i += n * vezes
    sistemas, ritornellos, escrito = [], [], 0
    for grupo, vezes in grupos:
        linhas = -(-len(grupo) // 5)
        base, sobra = divmod(len(grupo), linhas)
        k = 0
        for linha in range(linhas):
            n = base + (linha < sobra)
            sistemas.append(grupo[k : k + n])
            k += n
        if vezes > 1:
            ritornellos.append(Ritornello(escrito, escrito + len(grupo) - 1, vezes))
        escrito += len(grupo)
    return sistemas, ritornellos


def desdobrar(arquivo: Path) -> list[list[Figura]]:
    """Compassos na ordem em que são tocados, seguindo os ritornellos gravados."""
    escritos = [c for s in extrair(arquivo) for c in s]
    with zipfile.ZipFile(arquivo) as z:
        nome = next(n for n in z.namelist() if n.endswith(".mscx") and "/" not in n)
        raiz = ElementTree.fromstring(z.read(nome))
    if any(e.get("type") == "Volta" for e in raiz.iter("Spanner")):
        raise Bloqueio("A conferência não lê casas de repetição.")
    tocados: list[list[Figura]] = []
    inicio = 0
    for i, m in enumerate(raiz.find("Score/Staff").findall("Measure")):
        if m.find("startRepeat") is not None:
            inicio = i
        tocados.append(escritos[i])
        vezes = int(m.findtext("endRepeat") or 1)
        if vezes > 1:
            tocados += escritos[inicio : i + 1] * (vezes - 1)
            inicio = i + 1
    return tocados


def criar_com_ritornellos(origem: Path, saida: Path, *, titulo: str) -> dict:
    """Versão de `origem` com ritornellos, conferida tocada compasso a compasso (MSC-09)."""
    compassos = desdobrar(origem)
    sistemas, ritornellos = achar_ritornellos(compassos)
    if not ritornellos:
        raise Bloqueio("Não há trechos seguidos iguais para virar ritornello.")
    with zipfile.ZipFile(origem) as z:
        nome = next(n for n in z.namelist() if n.endswith(".mscx") and "/" not in n)
        raiz = ElementTree.fromstring(z.read(nome))
        folha = z.read("score_style.mss")
    formulas = raiz.findall("Score/Staff/Measure/voice/TimeSig")
    armaduras = raiz.findall("Score/Staff/Measure/voice/KeySig")
    if len(formulas) != 1 or len(armaduras) > 1:
        raise Bloqueio("Mudança de fórmula ou de armadura no meio da música.")
    estilo = saida.with_suffix(".mss.tmp")
    estilo.write_bytes(folha)
    try:
        criar(
            sistemas,
            saida,
            estilo,
            titulo=titulo,
            formula=(int(formulas[0].findtext("sigN")), int(formulas[0].findtext("sigD"))),
            armadura=int(armaduras[0].findtext("concertKey") or 0) if armaduras else 0,
            mostrar_formula=formulas[0].findtext("visible") != "0",
            ritornellos=ritornellos,
        )
    finally:
        estilo.unlink()
    if desdobrar(saida) != compassos:
        raise Inconsistencia("A versão com ritornellos não toca os mesmos compassos.")
    return {
        "compassos_tocados": len(compassos),
        "compassos_escritos": sum(len(s) for s in sistemas),
        "compassos_por_sistema": [len(s) for s in sistemas],
        "ritornellos": [
            {"compassos": f"{r.inicio + 1}-{r.fim + 1}", "vezes": r.vezes} for r in ritornellos
        ],
    }
