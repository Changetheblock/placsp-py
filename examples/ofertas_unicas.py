#!/usr/bin/env python3
"""Adjudicaciones a oferta única por organismo, a partir de un fichero exportado con placsp.

PLACSP publica en cada adjudicación cuántas ofertas se recibieron (cbc:ReceivedTenderQuantity). Este
ejemplo agrupa por órgano de contratación y cuenta cuántas adjudicaciones tuvieron una sola oferta, y
cuántas de ellas en un procedimiento al que cualquiera pudo presentarse (abierto, abierto simplificado,
negociado con publicidad, diálogo competitivo, concurso de proyectos, asociación para la innovación,
licitación con negociación). Los contratos basados en un acuerdo marco o en un sistema dinámico de
adquisición (ContractingSystemTypeCode 3 y 4) y los procedimientos restringidos o sin publicidad no cuentan
como abiertos: ahí solo licita quien fue invitado.

Entrada: el fichero de adjudicaciones de `placsp fetch --awards adjudicaciones.jsonl` (o .csv), o el de
licitaciones completas de `--out licitaciones.jsonl`. Para un análisis de meses, descarga los ZIP
históricos de PLACSP y pásalos por `placsp parse`.

Uso:
    python examples/ofertas_unicas.py adjudicaciones.jsonl [--min 3] [--top 30] [--csv resumen.csv]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from placsp import codelists

# Códigos de SyndicationTenderingProcessCode 2.07 (iguales en TenderingProcessCode 2.08).
PROCEDIMIENTOS_ABIERTOS = {"1", "4", "5", "8", "9", "10", "13"}
# ContractingSystemTypeCode 2.08: contrato basado en acuerdo marco (3) o en sistema dinámico (4).
SISTEMAS_DERIVADOS = {"3", "4"}


def _plegar(texto) -> str:
    texto = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in texto if not unicodedata.combining(c)).lower().strip()


def _numero(valor):
    if valor in (None, ""):
        return None
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def _entero(valor):
    n = _numero(valor)
    return int(n) if n is not None else None


def filas_de_licitacion(registro: dict) -> list[dict]:
    """Aplana un registro completo de licitación (una fila por adjudicación)."""
    organo = registro.get("organo") or {}
    lotes = {l.get("id"): l for l in registro.get("lotes") or []}
    filas = []
    for a in registro.get("adjudicaciones") or []:
        lote = lotes.get(a.get("lote_id")) if a.get("lote_id") else None
        filas.append({
            "expediente": registro.get("expediente"), "titulo": registro.get("titulo"),
            "organo_nombre": organo.get("nombre"), "organo_nif": organo.get("nif"),
            "organo_dir3": organo.get("dir3"), "organo_id_oc_plataforma": organo.get("id_oc_plataforma"),
            "procedimiento": registro.get("procedimiento"), "sistema_contratacion": registro.get("sistema_contratacion"),
            "presupuesto_sin_impuestos": (lote or registro).get("presupuesto_sin_impuestos"),
            "adjudicatario": a.get("adjudicatario"), "ofertas_recibidas": a.get("ofertas_recibidas"),
            "importe_sin_impuestos": a.get("importe_sin_impuestos"), "fecha": a.get("fecha"),
        })
    return filas


def leer(ruta: Path) -> list[dict]:
    """Lee adjudicaciones de un .jsonl (filas planas o licitaciones completas) o de un .csv de placsp."""
    filas: list[dict] = []
    if ruta.suffix.lower() == ".csv":
        with ruta.open(encoding="utf-8", newline="") as fh:
            filas.extend(csv.DictReader(fh))
        return filas
    with ruta.open(encoding="utf-8") as fh:
        for linea in fh:
            linea = linea.strip()
            if not linea:
                continue
            registro = json.loads(linea)
            if "adjudicaciones" in registro:
                filas.extend(filas_de_licitacion(registro))
            else:
                filas.append(registro)
    return filas


def es_abierta(fila: dict) -> bool:
    if str(fila.get("sistema_contratacion") or "") in SISTEMAS_DERIVADOS:
        return False
    return str(fila.get("procedimiento") or "") in PROCEDIMIENTOS_ABIERTOS


def calcular(filas: list[dict], minimo: int = 1) -> tuple[list[dict], dict]:
    """Devuelve la tabla por organismo y un resumen global. Solo cuentan las adjudicaciones con dato de ofertas."""
    con_dato = [f for f in filas if _entero(f.get("ofertas_recibidas")) is not None]
    grupos: dict[str, list[dict]] = defaultdict(list)
    for f in con_dato:
        # El canal de perfiles identifica al organo por NIF; el agregado, por DIR3 o ID_OC_PLAT. Si no hay
        # ninguno, por el nombre plegado.
        clave = next((str(f.get(k)).strip() for k in ("organo_nif", "organo_dir3", "organo_id_oc_plataforma")
                      if f.get(k)), None) or _plegar(f.get("organo_nombre"))[:80]
        grupos[clave].append(f)

    organismos = []
    for clave, lista in grupos.items():
        unicas = [f for f in lista if _entero(f["ofertas_recibidas"]) == 1]
        abiertas = [f for f in unicas if es_abierta(f)]
        if len(lista) < minimo:
            continue
        nombre = Counter(str(f.get("organo_nombre") or "") for f in lista).most_common(1)[0][0]
        organismos.append({
            "organismo": nombre,
            "nif": str(lista[0].get("organo_nif") or ""),
            "adjudicaciones": len(lista),
            "oferta_unica": len(unicas),
            "oferta_unica_abiertas": len(abiertas),
            "cuota_oferta_unica": round(len(unicas) / len(lista), 3) if lista else None,
            "importe_oferta_unica": round(sum(_numero(f.get("importe_sin_impuestos")) or 0 for f in unicas), 2),
            "adjudicatarios": "; ".join(n for n, _ in Counter(
                str(f.get("adjudicatario") or "") for f in unicas if f.get("adjudicatario")).most_common(3)),
        })
    organismos.sort(key=lambda o: (-o["oferta_unica_abiertas"], -o["oferta_unica"], -o["importe_oferta_unica"]))

    unicas = [f for f in con_dato if _entero(f["ofertas_recibidas"]) == 1]
    procedimientos = codelists.get("SyndicationTenderingProcessCode")
    resumen = {
        "adjudicaciones": len(filas),
        "con_dato_ofertas": len(con_dato),
        "oferta_unica": len(unicas),
        "oferta_unica_abiertas": sum(1 for f in unicas if es_abierta(f)),
        "importe_oferta_unica": round(sum(_numero(f.get("importe_sin_impuestos")) or 0 for f in unicas), 2),
        "por_procedimiento": Counter(
            procedimientos.nombre_de(str(f.get("procedimiento") or "")) or "Sin dato" for f in unicas).most_common(),
    }
    return organismos, resumen


def _eur(valor) -> str:
    return f"{valor:,.0f} EUR".replace(",", ".")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("fichero", type=Path, help="adjudicaciones.jsonl, adjudicaciones.csv o licitaciones.jsonl")
    parser.add_argument("--min", type=int, default=1, help="mínimo de adjudicaciones con dato por organismo")
    parser.add_argument("--top", type=int, default=30, help="organismos a mostrar")
    parser.add_argument("--csv", type=Path, help="guardar la tabla completa en CSV")
    args = parser.parse_args(argv)

    filas = leer(args.fichero)
    organismos, resumen = calcular(filas, minimo=args.min)

    print(f"Adjudicaciones leídas: {resumen['adjudicaciones']}; con dato de ofertas: {resumen['con_dato_ofertas']}; "
          f"con una sola oferta: {resumen['oferta_unica']} ({resumen['oferta_unica_abiertas']} en procedimiento abierto), "
          f"por {_eur(resumen['importe_oferta_unica'])}.")
    if resumen["por_procedimiento"]:
        print("Oferta única por procedimiento: " + ", ".join(f"{n} {c}" for n, c in resumen["por_procedimiento"]))
    print()
    print(f"{'Organismo':60} {'Adj.':>5} {'Única':>6} {'Abierto':>8} {'Cuota':>6}  {'Importe oferta única':>22}")
    for o in organismos[: args.top]:
        cuota = f"{o['cuota_oferta_unica'] * 100:.0f}%" if o["cuota_oferta_unica"] is not None else ""
        print(f"{o['organismo'][:60]:60} {o['adjudicaciones']:>5} {o['oferta_unica']:>6} {o['oferta_unica_abiertas']:>8} "
              f"{cuota:>6}  {_eur(o['importe_oferta_unica']):>22}")
    if args.csv:
        with args.csv.open("w", encoding="utf-8", newline="") as fh:
            escritor = csv.DictWriter(fh, fieldnames=list(organismos[0].keys()) if organismos else ["organismo"],
                                      lineterminator="\n")
            escritor.writeheader()
            escritor.writerows(organismos)
        print(f"\nTabla completa ({len(organismos)} organismos) en {args.csv}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
