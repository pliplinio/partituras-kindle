"""Cria um `.mscz` de uma pauta a partir de uma transcrição em texto, e confere o arquivo de volta.

Transcrição: uma linha por sistema e `|` entre compassos. Cada nota é `ALTURA/DURAÇÃO`
(`A2/4`, `B2/4.`, `F#2/8`, `Bb2/16`); pausa é `r/8`; `~` no fim liga à nota seguinte
(`~v` força a curva por baixo e `~^` por cima).
Linha com `#` no começo é comentário.

Quiáltera de três figuras iguais: `3[Eb2/4 Eb2/4 G2/4]`. Ritornello do original: `|: ... :|`.
Marcas entre chaves, dentro do compasso: `{segno}`, `{fine}`, `{ds-al-fine}` e `{texto:Final}`
(espaço do texto vira `_`).
"""

from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass, replace
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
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
_ESTILO = re.compile(r"estilo kindle musescore v(\d+(?:\.\d+)*)\.mss", re.I)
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
    quialtera: str = ""  # "[" primeira de três, "-" do meio, "]" última

    @property
    def valor(self) -> Fraction:
        base = Fraction(1, int(self.duracao))
        if self.quialtera:
            base *= Fraction(2, 3)
        return base * Fraction(3, 2) if self.ponto else base

    @property
    def midi(self) -> int:
        return 12 * (self.oitava + 1) + _SEMITONS[self.altura] + _ACIDENTES[self.acidente]

    @property
    def tpc(self) -> int:
        return _QUINTAS[self.altura] + 7 * _ACIDENTES[self.acidente]

    def __str__(self) -> str:
        nome = f"{self.altura}{self.acidente}{self.oitava}" if self.altura else "r"
        texto = f"{nome}/{self.duracao}{'.' * self.ponto}{'~' * self.ligada}{self.curva}"
        return "3[" * (self.quialtera == "[") + texto + "]" * (self.quialtera == "]")


Sistemas = list[list[list[Figura]]]
Marcas = dict[int, tuple[str, ...]]  # compasso (a partir de 0) → marcas dele, em ordem
_NO_FIM = {"fine", "ds-al-fine"}  # valem no fim do compasso; as outras, no começo


@dataclass(frozen=True)
class Ritornello:
    """Compassos escritos de `inicio` a `fim` (a partir de 0, inclusive), tocados `vezes` vezes."""

    inicio: int
    fim: int
    vezes: int


def _trechos(texto: str) -> list[list[str]]:
    """Texto de cada compasso, por sistema."""
    linhas = [x.strip() for x in texto.splitlines()]
    return [x.strip("|").split("|") for x in linhas if x and not x.startswith("#")]


def _marca(item: str) -> str:
    marca = item[1:-1]
    nome, _, texto = marca.partition(":")
    if marca not in {"segno", *_NO_FIM} and not (nome == "texto" and texto):
        raise Bloqueio(f"Marca desconhecida: {item!r}.")
    return marca.replace("_", " ")


def ler_marcas(texto: str) -> tuple[Marcas, list[Ritornello]]:
    """Marcas e ritornellos escritos na transcrição."""
    marcas: Marcas = {}
    ritornellos, aberto = [], None
    for i, trecho in enumerate(t for s in _trechos(texto) for t in s):
        itens = trecho.split()
        if achadas := tuple(sorted(_marca(x) for x in itens if x.startswith("{"))):
            marcas[i] = achadas
        if itens[:1] == [":"]:
            if aberto is not None:
                raise Bloqueio(f"Compasso {i + 1}: ritornello aberto dentro de outro.")
            aberto = i
        if len(itens) > 1 and itens[-1] == ":":
            if aberto is None:
                raise Bloqueio(f"Compasso {i + 1}: ritornello fecha sem abrir.")
            ritornellos.append(Ritornello(aberto, i, 2))
            aberto = None
    if aberto is not None:
        raise Bloqueio(f"Compasso {aberto + 1}: ritornello não fecha.")
    return marcas, ritornellos


def _tres_iguais(grupo: list[Figura]) -> bool:
    return len(grupo) == 3 and len({(f.duracao, f.ponto) for f in grupo}) == 1


def ler_transcricao(texto: str, compasso: Fraction) -> Sistemas:
    """Lê e valida: todo compasso tem de somar a fórmula, e toda ligadura ter a mesma altura."""
    sistemas: Sistemas = []
    numero = 0
    for linha in _trechos(texto):
        sistema = []
        for trecho in linha:
            numero += 1
            figuras: list[Figura] = []
            grupo: int | None = None
            itens = trecho.split()
            itens = itens[itens[:1] == [":"] : len(itens) - (itens[-1:] == [":"])]
            for item in itens:
                if item.startswith("{") and item.endswith("}"):
                    continue
                abre, fecha = item.startswith("3["), item.endswith("]")
                if abre and grupo is None:
                    grupo = len(figuras)
                elif abre or (fecha and grupo is None):
                    raise Bloqueio(f"Compasso {numero}: quiáltera malformada em {item!r}.")
                item = item[2 * abre : len(item) - fecha]
                m = _FIGURA.fullmatch(item)
                if not m or (m[1] and m[7]):
                    raise Bloqueio(f"Compasso {numero}: não entendi {item!r}.")
                nota = (m[2] or "", m[3] or "", int(m[4] or 0), m[5], bool(m[6]))
                tres = "[" if abre else "]" if fecha else "" if grupo is None else "-"
                figuras.append(Figura(*nota, bool(m[7]), (m[7] or "")[1:], tres))
                if fecha:
                    if not _tres_iguais(figuras[grupo:]):
                        raise Bloqueio(f"Compasso {numero}: quiáltera pede três figuras iguais.")
                    grupo = None
            if grupo is not None:
                raise Bloqueio(f"Compasso {numero}: quiáltera não fecha.")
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


def _marcas_do_compasso(marcas: tuple[str, ...]) -> tuple[str, str]:
    """XML antes da voz (segno, Fine, D.S.) e dentro dela (textos)."""
    antes = dentro = ""
    for marca in marcas:
        if marca == "ds-al-fine":
            # Depois do D.S. os ritornellos também tocam: eles substituem compassos escritos.
            antes += (
                f"<Jump><eid>{_eid()}</eid><style>repeat_right</style><text>D.S. al Fine</text>"
                "<jumpTo>segno</jumpTo><playUntil>fine</playUntil><continueAt></continueAt>"
                "<playRepeats>1</playRepeats></Jump>"
            )
        elif marca in ("segno", "fine"):
            estilo, texto = {
                "segno": ("repeat_left", "<sym>segno</sym>"),
                "fine": ("repeat_right", "Fine"),
            }[marca]
            antes += (
                f"<Marker><eid>{_eid()}</eid><style>{estilo}</style><text>{texto}</text>"
                f"<label>{marca}</label><markerType>{marca}</markerType></Marker>"
            )
        else:
            texto = escape(marca.partition(":")[2])
            dentro += f"<StaffText><eid>{_eid()}</eid><text>{texto}</text></StaffText>"
    return antes, dentro


def _pauta(
    sistemas: Sistemas,
    formula: tuple[int, int],
    armadura: int,
    mostrar: bool,
    ritornellos: list[Ritornello],
    marcadas: Marcas,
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
        antes, textos = _marcas_do_compasso(marcadas.get(i, ()))
        saida.append(f"<Measure><eid>{ids[i]}</eid>{marcas}{antes}<voice>")
        if i == 0:
            oculta = "" if mostrar else "<visible>0</visible>"
            saida.append(
                f"<KeySig><eid>{_eid()}</eid><concertKey>{armadura}</concertKey></KeySig>"
                f"<TimeSig><eid>{_eid()}</eid>{oculta}<sigN>{formula[0]}</sigN>"
                f"<sigD>{formula[1]}</sigD></TimeSig>"
            )
        saida.append(textos)
        for f in c:
            if f.quialtera == "[":
                saida.append(
                    f"<Tuplet><eid>{_eid()}</eid><normalNotes>2</normalNotes>"
                    f"<actualNotes>3</actualNotes><baseNote>{_DURACOES[f.duracao]}</baseNote>"
                    f"{'<baseDots>1</baseDots>' if f.ponto else ''}"
                    "<Number><style>tuplet</style><text>3</text></Number></Tuplet>"
                )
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
            if f.quialtera == "]":
                saida.append("<endTuplet/>")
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
    marcas: Marcas | None = None,
    compositor: str = "",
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
<metaTag name="composer">{escape(compositor)}</metaTag>
<metaTag name="workTitle">{escape(titulo)}</metaTag>
<Part id="1">
<Staff><eid>{_eid()}</eid><StaffType group="pitched"><name>stdNormal</name></StaffType>
<defaultClef>F</defaultClef></Staff>
<trackName>Tuba</trackName>
<Instrument id="tuba"><longName>Tuba</longName><shortName>Tba.</shortName>
<trackName>Tuba</trackName><instrumentId>brass.tuba</instrumentId><clef>F</clef>
<Channel><program value="58"/><synti>Fluid</synti></Channel></Instrument>
</Part>
{_pauta(sistemas, formula, armadura, mostrar_formula, ritornellos or [], marcas or {})}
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
        if len(m.findall("voice")) != 1:
            raise Bloqueio("A conferência não lê duas vozes.")
        ids.append(m.findtext("eid"))
        figuras: list[Figura] = []
        grupo: int | None = None
        for e in m.find("voice"):
            if e.tag == "Tuplet":
                razao = (e.findtext("actualNotes"), e.findtext("normalNotes"))
                if razao != ("3", "2") or grupo is not None:
                    raise Bloqueio(f"Compasso {len(ids)}: a conferência só lê quiálteras 3:2.")
                grupo = len(figuras)
            if e.tag == "endTuplet":
                if not _tres_iguais(figuras[grupo:]):
                    raise Bloqueio(f"Compasso {len(ids)}: quiáltera sem três figuras iguais.")
                for j, lado in enumerate("[-]", grupo):
                    figuras[j] = replace(figuras[j], quialtera=lado)
                grupo = None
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


def _raiz(arquivo: Path) -> ElementTree.Element:
    with zipfile.ZipFile(arquivo) as z:
        nome = next(n for n in z.namelist() if n.endswith(".mscx") and "/" not in n)
        return ElementTree.fromstring(z.read(nome))


def extrair_marcas(arquivo: Path) -> tuple[Marcas, list[Ritornello]]:
    """Marcas e ritornellos gravados, no mesmo formato de `ler_marcas`."""
    marcas: Marcas = {}
    ritornellos, inicio = [], 0
    for i, m in enumerate(_raiz(arquivo).find("Score/Staff").findall("Measure")):
        achadas = [x.findtext("markerType") or x.findtext("label") for x in m.findall("Marker")]
        for salto in m.findall("Jump"):
            destino = (salto.findtext("jumpTo"), salto.findtext("playUntil"))
            if destino != ("segno", "fine"):
                raise Bloqueio(f"Compasso {i + 1}: a conferência só lê D.S. al Fine.")
            achadas.append("ds-al-fine")
        achadas += [
            "texto:" + "".join(x.find("text").itertext()) for x in m.findall("voice/StaffText")
        ]
        if achadas:
            marcas[i] = tuple(sorted(achadas))
        if m.find("startRepeat") is not None:
            inicio = i
        if vezes := int(m.findtext("endRepeat") or 0):
            ritornellos.append(Ritornello(inicio, i, vezes))
    return marcas, ritornellos


def conferir(
    esperado: Sistemas, arquivo: Path, marcas: tuple[Marcas, list[Ritornello]] | None = None
) -> dict:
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
    if marcas is not None and (lidas := extrair_marcas(arquivo)) != marcas:
        diferencas.append(f"marcas e ritornellos: esperado {marcas}; gravado {lidas}")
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


def achar_ritornellos(
    compassos: list[list[Figura]], marcas: Marcas | None = None
) -> tuple[Sistemas, list[Ritornello]]:
    """Escrita com o mínimo de compassos, só com repetições exatas e seguidas (MSC-09).

    Cada ritornello, e cada trecho sem repetição, começa num sistema próprio (até 5 compassos).
    Uma ligadura nunca atravessa o começo nem o fim de um ritornello. Compasso com marca de começo
    (segno, texto) abre um trecho, e com marca de fim (Fine, D.S.) fecha um (MSC-12).
    """
    # Pontos em que um trecho tem de começar.
    pontos = {
        i + (m in _NO_FIM) for i, varias in (marcas or {}).items() for m in varias
    }  # fmt: skip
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
                if any(i < p < i + vezes * n for p in pontos):
                    break
                seguinte = melhor[i + vezes * n]
                opcoes.append((seguinte[0] + n, seguinte[1] + 1, n, vezes))
        melhor[i] = min(opcoes, key=lambda o: (o[0], o[1], -o[3]))
    grupos: list[tuple[list[list[Figura]], int]] = []
    i = 0
    while i < total:
        _, _, n, vezes = melhor[i]
        if vezes == 1 and grupos and grupos[-1][1] == 1 and i not in pontos:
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


def _ordem(arquivo: Path) -> list[int]:
    """Índices dos compassos escritos, na ordem tocada até o fim, sem o salto do D.S."""
    raiz = _raiz(arquivo)
    if any(e.get("type") == "Volta" for e in raiz.iter("Spanner")):
        raise Bloqueio("A conferência não lê casas de repetição.")
    ordem: list[int] = []
    inicio = 0
    for i, m in enumerate(raiz.find("Score/Staff").findall("Measure")):
        if m.find("startRepeat") is not None:
            inicio = i
        ordem.append(i)
        vezes = int(m.findtext("endRepeat") or 1)
        if vezes > 1:
            ordem += list(range(inicio, i + 1)) * (vezes - 1)
            inicio = i + 1
    return ordem


def desdobrar(arquivo: Path) -> list[list[Figura]]:
    """Compassos na ordem em que são tocados, seguindo os ritornellos gravados."""
    escritos = [c for s in extrair(arquivo) for c in s]
    return [escritos[i] for i in _ordem(arquivo)]


def _marcas_tocadas(arquivo: Path) -> Marcas:
    """Marcas na posição tocada: as de começo na primeira passagem; as de fim, na última."""
    ordem, saida = _ordem(arquivo), {}
    for i, varias in extrair_marcas(arquivo)[0].items():
        primeira = ordem.index(i)
        ultima = len(ordem) - 1 - ordem[::-1].index(i)
        for m in varias:
            saida.setdefault(ultima if m in _NO_FIM else primeira, []).append(m)
    return {i: tuple(sorted(v)) for i, v in saida.items()}


def estilo_mais_recente(pasta: Path) -> Path:
    """`estilo kindle musescore vX.mss` de maior X na pasta, sem olhar subpastas (MSC-13)."""
    achados = {
        tuple(int(n) for n in m[1].split(".")): p
        for p in pasta.iterdir()
        if (m := _ESTILO.fullmatch(p.name))
    }
    if not achados:
        raise Bloqueio(f"Nenhum 'estilo kindle musescore vX.mss' em {pasta}.")
    return achados[max(achados)]


def criar_de_pdf(
    texto: str,
    estilos: Path,
    pasta: Path,
    *,
    titulo: str,
    formula: tuple[int, int] = (4, 4),
    armadura: int = 0,
    mostrar_formula: bool = True,
    compositor: str = "",
) -> dict:
    """`<titulo> - ritornello.mscz`, com o estilo Kindle mais recente (MSC-13)."""
    if re.search(r'[<>:"/\\|?*]', titulo):
        raise Bloqueio(f"O título não serve para nome de arquivo: {titulo!r}.")
    esperado = ler_transcricao(texto, Fraction(*formula))
    marcas, ritornellos = ler_marcas(texto)
    estilo = estilo_mais_recente(estilos)
    saida = pasta / f"{titulo} - ritornello.mscz"
    if saida.exists():
        raise Bloqueio(f"O arquivo de saída já existe: {saida}")
    with TemporaryDirectory() as temporaria:
        fiel = Path(temporaria) / "fiel.mscz"
        criar(
            esperado,
            fiel,
            estilo,
            titulo=titulo,
            formula=formula,
            armadura=armadura,
            mostrar_formula=mostrar_formula,
            preencher_ultimo=True,
            ritornellos=ritornellos,
            marcas=marcas,
            compositor=compositor,
        )
        original = conferir(esperado, fiel, (marcas, ritornellos))
        dados = criar_com_ritornellos(fiel, saida, titulo=titulo)
    return {"saida": str(saida), "estilo": estilo.name, "original": original} | dados


def criar_com_ritornellos(origem: Path, saida: Path, *, titulo: str) -> dict:
    """Versão de `origem` com ritornellos, conferida tocada compasso a compasso (MSC-09)."""
    compassos = desdobrar(origem)
    tocadas = _marcas_tocadas(origem)
    sistemas, ritornellos = achar_ritornellos(compassos, tocadas)
    ordem = [i for i in range(sum(len(s) for s in sistemas))]
    for r in reversed(ritornellos):
        ordem[r.fim + 1 : r.fim + 1] = list(range(r.inicio, r.fim + 1)) * (r.vezes - 1)
    marcas = {ordem[i]: () for i in tocadas}
    for i, varias in tocadas.items():
        marcas[ordem[i]] = tuple(sorted({*marcas[ordem[i]], *varias}))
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
            marcas=marcas,
            compositor=raiz.findtext("Score/metaTag[@name='composer']") or "",
        )
    finally:
        estilo.unlink()
    if desdobrar(saida) != compassos or _marcas_tocadas(saida) != tocadas:
        raise Inconsistencia("A versão com ritornellos não toca os mesmos compassos.")
    return {
        "compassos_tocados": len(compassos),
        "compassos_escritos": sum(len(s) for s in sistemas),
        "compassos_por_sistema": [len(s) for s in sistemas],
        "ritornellos": [
            {"compassos": f"{r.inicio + 1}-{r.fim + 1}", "vezes": r.vezes} for r in ritornellos
        ],
    }
