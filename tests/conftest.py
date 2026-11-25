"""Utilidades comunes: envuelve entradas de ejemplo en un feed ATOM con los namespaces de PLACSP."""
from __future__ import annotations

from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"

NAMESPACES = (
    'xmlns="http://www.w3.org/2005/Atom" '
    'xmlns:cbc="urn:dgpe:names:draft:codice:schema:xsd:CommonBasicComponents-2" '
    'xmlns:cac="urn:dgpe:names:draft:codice:schema:xsd:CommonAggregateComponents-2" '
    'xmlns:cac-place-ext="urn:dgpe:names:draft:codice-place-ext:schema:xsd:CommonAggregateComponents-2" '
    'xmlns:cbc-place-ext="urn:dgpe:names:draft:codice-place-ext:schema:xsd:CommonBasicComponents-2" '
    'xmlns:at="http://purl.org/atompub/tombstones/1.0"'
)

URL_FEED = "https://contrataciondelestado.es/sindicacion/sindicacion_643/licitacionesPerfilesContratanteCompleto3.atom"
URL_PAGINA_2 = "https://contrataciondelestado.es/sindicacion/sindicacion_643/licitacionesPerfilesContratanteCompleto3_20261118_080000.atom"

ELIMINADA = (
    '<at:deleted-entry ref="https://contrataciondelestado.es/sindicacion/licitacionesPerfilContratante/900000009" '
    'when="2026-11-20T14:29:14.117+01:00"><at:comment type="ANULADA"/></at:deleted-entry>'
)


def leer_fixture(nombre: str) -> str:
    return (FIXTURES / nombre).read_text(encoding="utf-8")


def envolver(entradas: list[str], siguiente: str | None = None, eliminadas: list[str] = (),
             self_url: str = URL_FEED, actualizado: str = "2026-11-21T20:10:54.112+01:00") -> bytes:
    """Construye una página de feed como la publica PLACSP: metadatos, tombstones y entradas."""
    enlace_siguiente = f'<link href="{siguiente}" rel="next"/>' if siguiente else ""
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        f"<feed {NAMESPACES}>\n"
        "<author><name>Plataforma de Contratación del Sector Público</name>"
        "<uri>https://contrataciondelestado.es</uri></author>\n"
        f"<id>{self_url}</id>\n"
        f'<link href="{self_url}" rel="self"/>\n'
        f"{enlace_siguiente}\n"
        "<title>Licitaciones de ejemplo</title>\n"
        f"<updated>{actualizado}</updated>\n"
        + "\n".join(eliminadas)
        + "\n"
        + "\n".join(entradas)
        + "\n</feed>\n"
    )
    return xml.encode("utf-8")


def entrada_antigua() -> str:
    """Una tercera entrada, más antigua, derivada de la PUB (para la segunda página)."""
    return (
        leer_fixture("entrada_pub.xml")
        .replace("licitacionesPerfilContratante/900000001", "licitacionesPerfilContratante/900000000")
        .replace("2026-11-20T10:15:30.000+01:00", "2026-11-18T08:00:00.000+01:00")
        .replace("EXP-2026/001", "EXP-2026/000")
    )


@pytest.fixture
def pub_xml() -> str:
    return leer_fixture("entrada_pub.xml")


@pytest.fixture
def adj_xml() -> str:
    return leer_fixture("entrada_adj.xml")


@pytest.fixture
def pagina_1(pub_xml, adj_xml) -> bytes:
    return envolver([pub_xml, adj_xml], siguiente=URL_PAGINA_2, eliminadas=[ELIMINADA])


@pytest.fixture
def pagina_2() -> bytes:
    return envolver([entrada_antigua()], siguiente=None, self_url=URL_PAGINA_2,
                    actualizado="2026-11-18T08:00:00.000+01:00")


@pytest.fixture
def paginas(pagina_1, pagina_2) -> dict[str, bytes]:
    return {URL_FEED: pagina_1, URL_PAGINA_2: pagina_2}
