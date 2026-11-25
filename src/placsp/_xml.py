"""Ayudas de lectura de XML CODICE con ElementTree: namespaces, texto, números y fechas."""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional
from xml.etree.ElementTree import Element

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "at": "http://purl.org/atompub/tombstones/1.0",
    "cbc": "urn:dgpe:names:draft:codice:schema:xsd:CommonBasicComponents-2",
    "cac": "urn:dgpe:names:draft:codice:schema:xsd:CommonAggregateComponents-2",
    "cbc-place-ext": "urn:dgpe:names:draft:codice-place-ext:schema:xsd:CommonBasicComponents-2",
    "cac-place-ext": "urn:dgpe:names:draft:codice-place-ext:schema:xsd:CommonAggregateComponents-2",
}

ATOM = "{%s}" % NS["atom"]
AT = "{%s}" % NS["at"]


def buscar(el: Optional[Element], ruta: str) -> Optional[Element]:
    return None if el is None else el.find(ruta, NS)


def buscar_todos(el: Optional[Element], ruta: str) -> list[Element]:
    return [] if el is None else el.findall(ruta, NS)


def texto(el: Optional[Element], ruta: str = ".") -> Optional[str]:
    """Texto de un elemento, sin espacios sobrantes; None si no existe o está vacío."""
    objetivo = el if ruta == "." else buscar(el, ruta)
    if objetivo is None or objetivo.text is None:
        return None
    valor = objetivo.text.strip()
    return valor or None


def textos(el: Optional[Element], ruta: str) -> list[str]:
    return [t for t in (texto(x) for x in buscar_todos(el, ruta)) if t]


def atributo(el: Optional[Element], ruta: str, nombre: str) -> Optional[str]:
    objetivo = el if ruta == "." else buscar(el, ruta)
    if objetivo is None:
        return None
    valor = objetivo.get(nombre)
    return valor.strip() if valor else None


def leer_numero(valor: Optional[str]) -> Optional[float]:
    """Convierte un importe a float. Admite el formato del feed ('367222.9') y los formatos
    españoles que a veces aparecen en documentos derivados ('544.998,88', '606808,10')."""
    if valor is None:
        return None
    valor = valor.strip()
    if not valor:
        return None
    if "." in valor and "," in valor:
        if valor.rfind(",") > valor.rfind("."):
            valor = valor.replace(".", "").replace(",", ".")
        else:
            valor = valor.replace(",", "")
    elif "," in valor:
        valor = valor.replace(",", ".")
    try:
        return float(valor)
    except ValueError:
        return None


def numero(el: Optional[Element], ruta: str) -> Optional[float]:
    return leer_numero(texto(el, ruta))


def entero(el: Optional[Element], ruta: str) -> Optional[int]:
    valor = texto(el, ruta)
    if valor is None:
        return None
    try:
        return int(float(valor))
    except ValueError:
        return None


def booleano(el: Optional[Element], ruta: str) -> Optional[bool]:
    valor = texto(el, ruta)
    if valor is None:
        return None
    bajo = valor.lower()
    if bajo in ("true", "1", "si", "sí"):
        return True
    if bajo in ("false", "0", "no"):
        return False
    return None


def leer_fecha(valor: Optional[str]) -> Optional[date]:
    if not valor:
        return None
    try:
        return date.fromisoformat(valor.strip()[:10])
    except ValueError:
        return None


def fecha(el: Optional[Element], ruta: str) -> Optional[date]:
    return leer_fecha(texto(el, ruta))


def leer_fecha_hora(valor: Optional[str]) -> Optional[datetime]:
    """Fecha y hora RFC 3339 del feed ('2026-11-20T10:15:30.301+01:00'). Conserva la zona horaria."""
    if not valor:
        return None
    valor = valor.strip()
    if valor.endswith("Z"):
        valor = valor[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(valor)
    except ValueError:
        return None
