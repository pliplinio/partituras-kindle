"""Compatibilidade com os HTMLs reais da pasta `partituras_claude`.

Os repertórios reais não ficam no repositório. Para rodar:

    PARTITURAS_HTML_REAIS="/caminho/partituras_claude" pytest tests/test_html_reais.py

Sem a variável, os testes são pulados.
"""

from __future__ import annotations

import pytest
from conftest import html_real

from partituras.dominio.modelos import Papel
from partituras.dominio.plano import planejar
from partituras.html.documento import Documento
from partituras.html.edicao import reconstruir_indice, reconstruir_setlist

# Os repertórios mudam a cada música incluída ou set list novo; por isso os testes
# conferem invariantes estruturais, não contagens fixas (que ficavam desatualizadas).
REAIS = ("Fanfarock.html", "Skaravana.html", "Xamego.html")


@pytest.mark.parametrize("nome", REAIS)
def test_regenerar_sem_mudancas_nao_altera_bytes(nome):
    """Índice e set list regenerados são idênticos aos existentes (HTML-09, IDX, SET)."""
    dados = html_real(nome)
    doc = Documento.de_bytes(dados)
    assert doc.para_bytes() == dados
    regenerado, relatorio = reconstruir_setlist(reconstruir_indice(doc))
    assert regenerado.para_bytes() == dados
    assert relatorio.ausentes == []
    assert not relatorio.reordenado


@pytest.mark.parametrize("nome", REAIS)
def test_estrutura_dos_reais(nome):
    """EST, MULTI, SET-03, HTML-02: estrutura coerente, sem depender de contagens fixas."""
    dados = html_real(nome)
    doc = Documento.de_bytes(dados)
    repertorio = doc.repertorio()  # valida grupos, partes e totais (MULTI-04)
    assert repertorio.musicas
    assert repertorio.setlist
    auxiliares = [p for p in repertorio.paginas if p.papel is Papel.AUXILIAR]
    frente = 2  # set list e índice
    total_partituras = sum(len(m.paginas) for m in repertorio.musicas)
    assert len(repertorio.paginas) == frente + total_partituras + len(auxiliares)
    grupos = {m.grupo for m in repertorio.musicas}
    assert all(item.grupo in grupos for item in repertorio.setlist if item.grupo)
    assert doc.versao_template is not None
    # Quebras de linha não misturadas: ou todas CRLF, ou nenhuma.
    assert dados.count(b"\r\n") in (0, dados.count(b"\n"))


@pytest.mark.parametrize("nome", REAIS)
def test_aplicar_setlist_atual_ordena_o_html(nome):
    """SET-10, SET-11: reaplicar o set list atual deixa o HTML na ordem e é idempotente."""
    doc = Documento.de_bytes(html_real(nome))
    titulos = [i.titulo for i in doc.repertorio().setlist]
    ordenado, _ = reconstruir_setlist(doc, titulos)
    plano = planejar(ordenado.repertorio())
    assert plano.segue_ordem_do_html
    de_novo, relatorio = reconstruir_setlist(ordenado, titulos)
    assert de_novo.texto == ordenado.texto
    assert not relatorio.reordenado
