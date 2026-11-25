"""Línea de órdenes: `placsp fetch`, `placsp parse` y `placsp codelists`."""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from . import __version__, codelists, export, feeds

VENTANA_POR_DEFECTO = "48h"


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="placsp", description="Lee los feeds ATOM de la Plataforma de Contratación "
                                "del Sector Público (PLACSP) y exporta licitaciones y adjudicaciones.")
    p.add_argument("--version", action="version", version=f"placsp {__version__}")
    sub = p.add_subparsers(dest="orden", required=True)

    f = sub.add_parser("fetch", help="descarga los feeds vivos y exporta lo publicado en una ventana temporal")
    f.add_argument("--feed", choices=[*feeds.FEEDS, "todos"], default="todos",
                   help="canal a leer (por defecto todos: perfiles y agregadas)")
    f.add_argument("--since", help="ventana: 48h, 7d, 2w, una fecha (2026-11-20) o fecha y hora ISO. "
                   f"Sin --state, por defecto {VENTANA_POR_DEFECTO}")
    f.add_argument("--max-pages", type=int, default=40, help="tope de páginas por canal (por defecto 40)")
    f.add_argument("--out", required=True, type=Path, help="salida de licitaciones (.jsonl, .csv o .parquet)")
    f.add_argument("--awards", type=Path, help="salida de adjudicaciones, una fila por adjudicación")
    f.add_argument("--deleted", type=Path, help="salida JSONL de las entradas eliminadas (anuladas)")
    f.add_argument("--state", type=Path, help="fichero de marca incremental: la siguiente ejecución retrocede "
                   "hasta el inicio de la última lectura completa")
    f.add_argument("--margin-hours", type=float, default=3.0, help="margen que se resta a la marca (3 h)")
    f.add_argument("--timeout", type=float, default=feeds.TIMEOUT_POR_DEFECTO, help="segundos por página")
    f.add_argument("--no-dedup", action="store_true", help="no quedarse solo con la entrada más reciente por id")
    _verbosidad(f)

    r = sub.add_parser("parse", help="lee ficheros .atom o ZIP históricos de PLACSP ya descargados")
    r.add_argument("ficheros", nargs="+", type=Path)
    r.add_argument("--out", required=True, type=Path, help="salida de licitaciones (.jsonl, .csv o .parquet)")
    r.add_argument("--awards", type=Path, help="salida de adjudicaciones")
    r.add_argument("--no-dedup", action="store_true")
    _verbosidad(r)

    c = sub.add_parser("codelists", help="listas de códigos oficiales empaquetadas")
    c.add_argument("nombre", nargs="?", help="ShortName de la lista, por ejemplo ContractCode")
    return p


def _verbosidad(p: argparse.ArgumentParser) -> None:
    g = p.add_mutually_exclusive_group()
    g.add_argument("-v", "--verbose", action="store_true")
    g.add_argument("-q", "--quiet", action="store_true")


def _configurar_log(args: argparse.Namespace) -> None:
    nivel = logging.DEBUG if getattr(args, "verbose", False) else logging.WARNING if getattr(args, "quiet", False) else logging.INFO
    logging.basicConfig(level=nivel, format="%(levelname)s %(message)s", stream=sys.stderr)


def _exportar(licitaciones, args: argparse.Namespace) -> None:
    n = export.escribir(licitaciones, args.out)
    print(f"{n} licitaciones -> {args.out}", file=sys.stderr)
    if args.awards:
        con_adj = [l for l in licitaciones if l.adjudicaciones]
        n = export.escribir(con_adj, args.awards, filas=export.filas_adjudicaciones)
        print(f"{n} adjudicaciones -> {args.awards}", file=sys.stderr)


def _fetch(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    ahora = datetime.now().astimezone()
    marca = feeds.Marca(args.state) if args.state else None
    if args.since:
        try:
            desde = feeds.parsear_desde(args.since, ahora=ahora)
        except ValueError as e:
            parser.error(str(e))
    elif marca and marca.ultimo_inicio_completo:
        desde = marca.desde(timedelta(hours=args.margin_hours))
    else:
        desde = feeds.parsear_desde(VENTANA_POR_DEFECTO, ahora=ahora)
    nombres = list(feeds.FEEDS) if args.feed == "todos" else [args.feed]
    print(f"Leyendo {', '.join(nombres)} desde {desde.isoformat(timespec='minutes')} "
          f"(tope {args.max_pages} páginas por canal)", file=sys.stderr)

    def descargar(url: str) -> bytes:
        return feeds.descargar_url(url, timeout=args.timeout)

    lecturas = feeds.leer_canales(nombres, desde=desde, max_paginas=args.max_pages, descargar=descargar)
    licitaciones, eliminadas = [], []
    for nombre, lectura in lecturas.items():
        estado = "completa" if lectura.completa else "INCOMPLETA"
        detalle = f"; error: {lectura.error}" if lectura.error else ""
        print(f"[{nombre}] {len(lectura.licitaciones)} entradas, {len(lectura.eliminadas)} eliminadas, "
              f"{lectura.paginas} páginas, lectura {estado}{detalle}", file=sys.stderr)
        licitaciones.extend(lectura.licitaciones)
        eliminadas.extend(lectura.eliminadas)
    if not args.no_dedup:
        licitaciones = feeds.mas_recientes(licitaciones)
    _exportar(licitaciones, args)
    if args.deleted:
        n = export.escribir_registros_jsonl(eliminadas, args.deleted)
        print(f"{n} eliminadas -> {args.deleted}", file=sys.stderr)
    if marca:
        if all(l.completa for l in lecturas.values()):
            marca.guardar(ahora)
            print(f"Marca guardada en {args.state}: próxima lectura desde "
                  f"{(ahora - timedelta(hours=args.margin_hours)).isoformat(timespec='minutes')}", file=sys.stderr)
        else:
            print(f"Lectura incompleta: no se avanza la marca {args.state}", file=sys.stderr)
    if not licitaciones and all(l.error for l in lecturas.values()):
        return 1
    return 0


def _parse(args: argparse.Namespace) -> int:
    licitaciones = []
    for fichero in args.ficheros:
        antes = len(licitaciones)
        licitaciones.extend(feeds.iter_fichero(fichero))
        print(f"[{fichero.name}] {len(licitaciones) - antes} entradas", file=sys.stderr)
    if not args.no_dedup:
        licitaciones = feeds.mas_recientes(licitaciones)
    _exportar(licitaciones, args)
    return 0


def _codelists(args: argparse.Namespace) -> int:
    if not args.nombre:
        print(f"{'lista':42} {'versión':8} {'códigos':>7}  uri")
        for nombre in codelists.disponibles():
            lista = codelists.get(nombre)
            print(f"{lista.nombre:42} {lista.version:8} {len(lista):7}  {lista.uri}")
        return 0
    try:
        lista = codelists.get(args.nombre)
    except KeyError as e:
        print(e.args[0], file=sys.stderr)
        return 2
    print(f"# {lista.nombre} {lista.version} ({lista.nombre_largo or ''}) {lista.uri}")
    for c in lista:
        print(f"{c.codigo}\t{c.nombre or ''}\t{c.name or ''}")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.orden == "codelists":
        return _codelists(args)
    _configurar_log(args)
    if args.orden == "fetch":
        return _fetch(args, parser)
    if args.orden == "parse":
        return _parse(args)
    parser.error("orden desconocida")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
