"""Canales de sindicación ATOM de PLACSP: descarga paginada, ventana temporal, ficheros locales y ZIP.

PLACSP publica las licitaciones en feeds ATOM paginados (RFC 5005): la página inicial trae las últimas
actualizaciones y enlaza a la anterior con `<link rel="next">`. Cada página pesa varios megabytes y el
servidor puede tardar. Las licitaciones retiradas aparecen como `<at:deleted-entry>` (RFC 6721). Una misma
licitación puede aparecer en varias entradas (una por anuncio): `mas_recientes` deja la última.
"""
from __future__ import annotations

import io
import json
import logging
import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Iterable, Iterator, Optional, Union
from xml.etree import ElementTree as ET

from . import __version__
from ._xml import AT, ATOM, leer_fecha_hora
from .codice import EntradaEliminada, Licitacion, parse_entry, parse_deleted_entry

logger = logging.getLogger("placsp")

Descargador = Callable[[str], bytes]


@dataclass(frozen=True)
class Feed:
    nombre: str
    url: str
    descripcion: str


FEEDS: dict[str, Feed] = {
    "perfiles": Feed(
        "perfiles",
        "https://contrataciondelestado.es/sindicacion/sindicacion_643/licitacionesPerfilesContratanteCompleto3.atom",
        "Licitaciones publicadas en los perfiles de contratante alojados en PLACSP (sin contratos menores).",
    ),
    "agregadas": Feed(
        "agregadas",
        "https://contrataciondelestado.es/sindicacion/sindicacion_1044/PlataformasAgregadasSinMenores.atom",
        "Licitaciones de las plataformas de contratación autonómicas y locales agregadas a PLACSP (sin menores).",
    ),
}

USER_AGENT = f"placsp-py/{__version__} (+https://github.com/changetheblock/placsp-py)"
TIMEOUT_POR_DEFECTO = 180


def descargar_url(url: str, timeout: Optional[float] = None) -> bytes:
    """Descarga una URL con `requests`. Las páginas del feed pesan varios MB y pueden tardar más de un minuto."""
    import requests
    respuesta = requests.get(url, timeout=timeout or TIMEOUT_POR_DEFECTO, headers={"User-Agent": USER_AGENT})
    respuesta.raise_for_status()
    return respuesta.content


@dataclass
class Pagina:
    """Una página del feed ya leída."""
    url: Optional[str]
    licitaciones: list[Licitacion] = field(default_factory=list)
    eliminadas: list[EntradaEliminada] = field(default_factory=list)
    siguiente: Optional[str] = None
    actualizado: Optional[datetime] = None
    mas_antigua: Optional[datetime] = None   # <updated> más antiguo de las entradas de la página


@dataclass
class Lectura:
    """Resultado de recorrer un feed: lo leído, cuántas páginas y si se llegó al corte."""
    url: str
    licitaciones: list[Licitacion] = field(default_factory=list)
    eliminadas: list[EntradaEliminada] = field(default_factory=list)
    paginas: int = 0
    completa: bool = False
    error: Optional[str] = None


def _raiz(datos: bytes) -> ET.Element:
    return ET.fromstring(datos)


def leer_pagina(datos: bytes, url: Optional[str] = None, fuente: Optional[str] = None) -> Pagina:
    """Lee una página ATOM (bytes) y devuelve sus licitaciones, entradas eliminadas y enlace siguiente."""
    raiz = _raiz(datos)
    pagina = Pagina(url=url)
    for enlace in raiz.findall(f"{ATOM}link"):
        if enlace.get("rel") == "next" and enlace.get("href"):
            pagina.siguiente = enlace.get("href")
    pagina.actualizado = leer_fecha_hora(raiz.findtext(f"{ATOM}updated"))
    pagina.eliminadas = [parse_deleted_entry(n) for n in raiz.findall(f"{AT}deleted-entry")]
    for entry in raiz.findall(f"{ATOM}entry"):
        lic = parse_entry(entry, fuente=fuente)
        pagina.licitaciones.append(lic)
        if lic.actualizado and (pagina.mas_antigua is None or lic.actualizado < pagina.mas_antigua):
            pagina.mas_antigua = lic.actualizado
    return pagina


def leer_feed(url: str, desde: Optional[datetime] = None, max_paginas: int = 40,
              descargar: Optional[Descargador] = None, fuente: Optional[str] = None) -> Lectura:
    """Recorre un feed desde su primera página siguiendo `rel="next"` hasta que la entrada más antigua de
    una página sea anterior a `desde`, se acabe el feed o se alcance `max_paginas`.

    Las entradas con `actualizado` anterior a `desde` se descartan, también las de la última página leída,
    así que el resultado es exactamente la ventana pedida. Si `desde` no lleva zona horaria se toma la del
    sistema. Con `desde=None` se lee hasta el tope de páginas y no se descarta nada.
    `descargar(url) -> bytes` permite sustituir la descarga (pruebas, caché, otro cliente HTTP).
    Si una página falla, se devuelve lo acumulado con `completa=False` y el error en `Lectura.error`.
    """
    descargar = descargar or descargar_url
    if desde is not None and desde.tzinfo is None:
        desde = desde.astimezone()
    lectura = Lectura(url=url)
    siguiente: Optional[str] = url
    for numero in range(1, max_paginas + 1):
        if siguiente is None:
            break
        try:
            datos = descargar(siguiente)
            pagina = leer_pagina(datos, url=siguiente, fuente=fuente)
        except Exception as e:  # red, HTTP o XML roto: se conserva lo leído
            lectura.error = f"página {numero} ({siguiente}): {type(e).__name__}: {e}"
            logger.warning("[%s] %s; se continúa con lo acumulado", fuente or url, lectura.error)
            return lectura
        lectura.paginas = numero
        lectura.licitaciones.extend(l for l in pagina.licitaciones
                                    if desde is None or l.actualizado is None or l.actualizado >= desde)
        lectura.eliminadas.extend(pagina.eliminadas)
        logger.info("[%s] página %d: %d entradas, %d eliminadas, más antigua %s", fuente or url, numero,
                    len(pagina.licitaciones), len(pagina.eliminadas),
                    pagina.mas_antigua.isoformat() if pagina.mas_antigua else "?")
        if pagina.siguiente is None:
            lectura.completa = True            # fin del feed
            return lectura
        if desde is not None and pagina.mas_antigua is not None and pagina.mas_antigua < desde:
            lectura.completa = True            # ya cubrimos la ventana pedida
            return lectura
        siguiente = pagina.siguiente
    if siguiente is not None and lectura.paginas >= max_paginas:
        logger.warning("[%s] alcanzado el tope de %d páginas sin llegar al corte; cobertura incompleta",
                       fuente or url, max_paginas)
    return lectura


def leer_canales(nombres: Iterable[str] = ("perfiles", "agregadas"), desde: Optional[datetime] = None,
                 max_paginas: int = 40, descargar: Optional[Descargador] = None) -> dict[str, Lectura]:
    """Lee varios canales conocidos (`FEEDS`) y devuelve una `Lectura` por nombre."""
    resultados = {}
    for nombre in nombres:
        feed = FEEDS[nombre]
        resultados[nombre] = leer_feed(feed.url, desde=desde, max_paginas=max_paginas, descargar=descargar,
                                       fuente=nombre)
    return resultados


def iter_fichero(ruta: Union[str, Path], fuente: Optional[str] = None) -> Iterator[Licitacion]:
    """Licitaciones de un fichero `.atom` o de un ZIP con páginas `.atom` (los históricos anuales y
    mensuales que publica PLACSP). `fuente` por defecto es el nombre del fichero."""
    ruta = Path(ruta)
    fuente = fuente or ruta.name
    if zipfile.is_zipfile(ruta):
        with zipfile.ZipFile(ruta) as z:
            for nombre in sorted(z.namelist()):
                if not nombre.lower().endswith((".atom", ".xml")):
                    continue
                with z.open(nombre) as fh:
                    yield from leer_pagina(fh.read(), url=nombre, fuente=fuente).licitaciones
    else:
        yield from leer_pagina(ruta.read_bytes(), url=str(ruta), fuente=fuente).licitaciones


def mas_recientes(licitaciones: Iterable[Licitacion]) -> list[Licitacion]:
    """Una licitación por `id`, la de `actualizado` más reciente, en el orden de primera aparición."""
    elegidas: dict[str, Licitacion] = {}
    for lic in licitaciones:
        actual = elegidas.get(lic.id)
        if actual is None or _es_mas_nueva(lic, actual):
            elegidas[lic.id] = lic
    return list(elegidas.values())


def _es_mas_nueva(a: Licitacion, b: Licitacion) -> bool:
    if a.actualizado is None or b.actualizado is None:
        return False
    try:
        return a.actualizado > b.actualizado
    except TypeError:   # una con zona horaria y otra sin ella: no se puede comparar, se conserva la primera
        return False


_DURACION = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([mhdw])\s*$", re.IGNORECASE)
_UNIDADES = {"m": "minutes", "h": "hours", "d": "days", "w": "weeks"}


def parsear_desde(texto: str, ahora: Optional[datetime] = None) -> datetime:
    """Convierte '48h', '7d', '90m', '2w', '2026-11-20' o una fecha y hora ISO en un datetime con zona horaria."""
    ahora = ahora or datetime.now().astimezone()
    m = _DURACION.match(texto)
    if m:
        return ahora - timedelta(**{_UNIDADES[m.group(2).lower()]: float(m.group(1))})
    try:
        valor = datetime.fromisoformat(texto.strip())
    except ValueError as e:
        raise ValueError(f"No entiendo la ventana {texto!r}: usa 48h, 7d, 2w, una fecha (2026-11-20) "
                         f"o fecha y hora ISO") from e
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=ahora.tzinfo)
    return valor


class Marca:
    """Marca de lectura incremental: guarda cuándo empezó la última lectura completa para que la siguiente
    retroceda hasta ahí. Así una ejecución diaria cubre también los huecos (fines de semana, fallos)."""

    def __init__(self, ruta: Union[str, Path]):
        self.ruta = Path(ruta)
        self.ultimo_inicio_completo: Optional[datetime] = None
        try:
            datos = json.loads(self.ruta.read_text(encoding="utf-8"))
            self.ultimo_inicio_completo = leer_fecha_hora(datos.get("ultimo_inicio_completo"))
        except (OSError, ValueError, AttributeError):
            self.ultimo_inicio_completo = None

    def desde(self, margen: timedelta = timedelta(hours=3)) -> Optional[datetime]:
        if self.ultimo_inicio_completo is None:
            return None
        return self.ultimo_inicio_completo - margen

    def guardar(self, inicio: datetime) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self.ruta.write_text(json.dumps({"ultimo_inicio_completo": inicio.isoformat()}, indent=1) + "\n",
                             encoding="utf-8")
