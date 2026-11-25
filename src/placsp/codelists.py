"""Listas de códigos CODICE que usa el feed de PLACSP, con sus nombres oficiales, versión y URL de origen.

Las listas empaquetadas se descargaron de https://contrataciondelestado.es/codice/cl/ (ficheros genericode
OASIS .gc). El feed indica en cada elemento la lista exacta que usa (atributo listURI), y no siempre es la
misma versión: el estado viene de la 2.04, el procedimiento de la 2.07, el sistema de contratación de la 2.08.
Esta librería empaqueta las listas que el feed referencia, tal cual las publica la Dirección General del
Patrimonio del Estado. `scripts/actualizar_codelists.py` las regenera.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources
from typing import Callable, Iterator, Optional
from xml.etree import ElementTree as ET

BASE_URL = "https://contrataciondelestado.es/codice/cl/"
CPV_URI = "https://contrataciondelestado.es/codice/cl/2.04/CPV2008-2.04.gc"
"""Lista CPV 2008 que usa el feed (9.454 códigos). No se empaqueta por tamaño: `descargar(CPV_URI)`."""

_GC = "{http://docs.oasis-open.org/codelist/ns/genericode/1.0/}"


@dataclass(frozen=True)
class Codigo:
    codigo: str
    nombre: Optional[str]   # castellano
    name: Optional[str]     # inglés, cuando la lista lo trae


class Codelist:
    """Una lista de códigos: `lista["9"].nombre`, `lista.nombre_de("9")`, `"9" in lista`, `for c in lista`."""

    def __init__(self, nombre: str, version: str, uri: str, codigos: list[Codigo], nombre_largo: Optional[str] = None):
        self.nombre = nombre
        self.nombre_largo = nombre_largo
        self.version = version
        self.uri = uri
        self._codigos = {c.codigo: c for c in codigos}

    def __getitem__(self, codigo: str) -> Codigo:
        return self._codigos[str(codigo)]

    def get(self, codigo: Optional[str]) -> Optional[Codigo]:
        if codigo is None:
            return None
        return self._codigos.get(str(codigo))

    def nombre_de(self, codigo: Optional[str]) -> Optional[str]:
        c = self.get(codigo)
        return c.nombre if c else None

    def name_of(self, codigo: Optional[str]) -> Optional[str]:
        c = self.get(codigo)
        return c.name if c else None

    def __contains__(self, codigo: object) -> bool:
        return str(codigo) in self._codigos

    def __iter__(self) -> Iterator[Codigo]:
        return iter(self._codigos.values())

    def __len__(self) -> int:
        return len(self._codigos)

    def __repr__(self) -> str:
        return f"Codelist({self.nombre!r}, version={self.version!r}, codigos={len(self)})"

    def a_dict(self) -> dict:
        return {
            "nombre": self.nombre, "nombre_largo": self.nombre_largo, "version": self.version, "uri": self.uri,
            "codigos": [{"codigo": c.codigo, "nombre": c.nombre, "name": c.name} for c in self],
        }

    @classmethod
    def desde_dict(cls, datos: dict) -> "Codelist":
        return cls(datos["nombre"], datos["version"], datos["uri"],
                   [Codigo(c["codigo"], c.get("nombre"), c.get("name")) for c in datos["codigos"]],
                   datos.get("nombre_largo"))


def leer_genericode(datos: bytes, uri: Optional[str] = None) -> Codelist:
    """Lee un fichero genericode (.gc) de PLACSP. Columnas esperadas: code, nombre (es) y name (en)."""
    raiz = ET.fromstring(datos)
    ident = raiz.find("Identification")
    nombre = (ident.findtext("ShortName") or "").strip() if ident is not None else ""
    nombre_largo = (ident.findtext("LongName") or "").strip() or None if ident is not None else None
    version = (ident.findtext("Version") or "").strip() if ident is not None else ""
    location = (ident.findtext("LocationUri") or "").strip() if ident is not None else ""
    codigos = []
    lista = raiz.find("SimpleCodeList")
    for fila in (lista.findall("Row") if lista is not None else []):
        valores = {}
        for v in fila.findall("Value"):
            simple = v.find("SimpleValue")
            valores[v.get("ColumnRef")] = (simple.text or "").strip() if simple is not None else ""
        codigo = valores.get("code")
        if not codigo:
            continue
        codigos.append(Codigo(codigo, _limpiar(valores.get("nombre")), _limpiar(valores.get("name"))))
    return Codelist(nombre, version, uri or location, codigos, nombre_largo)


def _limpiar(valor: Optional[str]) -> Optional[str]:
    if not valor:
        return None
    return " ".join(valor.split())


def descargar(uri: str, descargar: Optional[Callable[[str], bytes]] = None) -> Codelist:
    """Descarga y lee cualquier lista genericode de PLACSP, por ejemplo la CPV (`CPV_URI`).
    `descargar` permite inyectar la función de descarga; por defecto se usa `requests`."""
    if descargar is None:
        import requests
        from . import __version__

        def descargar(u: str) -> bytes:
            respuesta = requests.get(u, timeout=120, headers={"User-Agent": f"placsp-py/{__version__}"})
            respuesta.raise_for_status()
            return respuesta.content
    return leer_genericode(descargar(uri), uri=uri)


# --- listas empaquetadas -------------------------------------------------------------------------

def _ficheros() -> list:
    carpeta = resources.files("placsp").joinpath("data/codelists")
    return sorted((f for f in carpeta.iterdir() if f.name.endswith(".json")), key=lambda f: f.name)


@lru_cache(maxsize=None)
def disponibles() -> tuple[str, ...]:
    """Nombres (ShortName) de las listas empaquetadas."""
    return tuple(f.name[:-5] for f in _ficheros())


@lru_cache(maxsize=None)
def get(nombre: str) -> Codelist:
    """Lista empaquetada por su ShortName, por ejemplo `get("SyndicationTenderingProcessCode")`."""
    fichero = resources.files("placsp").joinpath(f"data/codelists/{nombre}.json")
    try:
        datos = json.loads(fichero.read_text(encoding="utf-8"))
    except (FileNotFoundError, OSError) as e:
        raise KeyError(f"No hay lista empaquetada llamada {nombre!r}. Disponibles: {', '.join(disponibles())}") from e
    return Codelist.desde_dict(datos)


def _sin_esquema(uri: str) -> str:
    uri = uri.strip()
    for prefijo in ("https://", "http://"):
        if uri.startswith(prefijo):
            return uri[len(prefijo):]
    return uri


@lru_cache(maxsize=None)
def _indice_por_uri() -> dict[str, str]:
    return {_sin_esquema(get(nombre).uri): nombre for nombre in disponibles()}


def por_uri(uri: Optional[str]) -> Optional[Codelist]:
    """Lista empaquetada a partir del atributo listURI del feed (da igual http o https). None si no la hay."""
    if not uri:
        return None
    nombre = _indice_por_uri().get(_sin_esquema(uri))
    return get(nombre) if nombre else None


def nombre(lista: str, codigo: Optional[str]) -> Optional[str]:
    """Atajo: `nombre("ContractCode", "2")` devuelve 'Servicios'."""
    return get(lista).nombre_de(codigo)
