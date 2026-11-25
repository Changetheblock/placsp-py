"""placsp: lectura de los canales de sindicación ATOM de la Plataforma de Contratación del Sector Público.

Uso rápido::

    from placsp import feeds, export
    lectura = feeds.leer_feed(feeds.FEEDS["perfiles"].url, desde=feeds.parsear_desde("24h"), max_paginas=5)
    export.escribir_jsonl(lectura.licitaciones, "licitaciones.jsonl")
"""
from __future__ import annotations

__version__ = "0.1.0"

from .codice import Adjudicacion, Anuncio, Documento, EntradaEliminada, Licitacion, Lote, Organo, parse_entry  # noqa: E402
from .feeds import FEEDS, Lectura, Pagina, leer_feed, leer_pagina, iter_fichero, mas_recientes, parsear_desde  # noqa: E402

__all__ = [
    "__version__",
    "Adjudicacion", "Anuncio", "Documento", "EntradaEliminada", "Licitacion", "Lote", "Organo", "parse_entry",
    "FEEDS", "Lectura", "Pagina", "leer_feed", "leer_pagina", "iter_fichero", "mas_recientes", "parsear_desde",
]
