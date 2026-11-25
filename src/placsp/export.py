"""Exportación: JSONL con la licitación completa, y tablas planas (CSV, parquet) de licitaciones o adjudicaciones."""
from __future__ import annotations

import csv
import dataclasses
import json
from datetime import date, datetime, time
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, Optional, Union

from .codice import Licitacion

Filas = Callable[[Iterable[Licitacion]], list[dict]]


def _plano(valor: Any) -> Any:
    if dataclasses.is_dataclass(valor) and not isinstance(valor, type):
        return {f.name: _plano(getattr(valor, f.name)) for f in dataclasses.fields(valor)}
    if isinstance(valor, (datetime, date, time)):
        return valor.isoformat()
    if isinstance(valor, list):
        return [_plano(v) for v in valor]
    if isinstance(valor, dict):
        return {k: _plano(v) for k, v in valor.items()}
    return valor


def a_dict(lic: Licitacion) -> dict:
    """La licitación como diccionario serializable a JSON (fechas en ISO 8601), con los campos
    calculados `plazo_presentacion` y `duracion_meses`."""
    d = _plano(lic)
    d["plazo_presentacion"] = lic.plazo_presentacion.isoformat() if lic.plazo_presentacion else None
    d["duracion_meses"] = lic.duracion_meses
    return d


def _iso(valor: Optional[Union[datetime, date]]) -> Optional[str]:
    return valor.isoformat() if valor else None


def filas_licitaciones(licitaciones: Iterable[Licitacion]) -> list[dict]:
    """Una fila por licitación con los campos principales. Las listas van unidas por '|'."""
    filas = []
    for lic in licitaciones:
        o = lic.organo
        filas.append({
            "id": lic.id,
            "expediente": lic.expediente,
            "estado": lic.estado,
            "estado_nombre": lic.estado_nombre,
            "titulo": lic.titulo,
            "organo_nombre": o.nombre if o else None,
            "organo_nif": o.nif if o else None,
            "organo_dir3": o.dir3 if o else None,
            "organo_id_oc_plataforma": o.id_oc_plataforma if o else None,
            "organo_tipo": o.tipo if o else None,
            "organo_tipo_nombre": o.tipo_nombre if o else None,
            "organo_ciudad": o.ciudad if o else None,
            "organo_jerarquia": "|".join(o.jerarquia) if o else None,
            "tipo_contrato": lic.tipo_contrato,
            "tipo_contrato_nombre": lic.tipo_contrato_nombre,
            "subtipo_contrato_nombre": lic.subtipo_contrato_nombre,
            "procedimiento": lic.procedimiento,
            "procedimiento_nombre": lic.procedimiento_nombre,
            "tramitacion_nombre": lic.tramitacion_nombre,
            "sistema_contratacion": lic.sistema_contratacion,
            "sistema_contratacion_nombre": lic.sistema_contratacion_nombre,
            "forma_presentacion_nombre": lic.forma_presentacion_nombre,
            "sobre_umbral_ue": lic.sobre_umbral_ue,
            "financiacion": "|".join(lic.financiacion),
            "valor_estimado": lic.valor_estimado,
            "presupuesto_sin_impuestos": lic.presupuesto_sin_impuestos,
            "presupuesto_con_impuestos": lic.presupuesto_con_impuestos,
            "moneda": lic.moneda,
            "cpv": "|".join(lic.cpv),
            "lugar_ejecucion": lic.lugar_ejecucion,
            "nuts": lic.nuts,
            "duracion_valor": lic.duracion_valor,
            "duracion_unidad": lic.duracion_unidad,
            "duracion_meses": lic.duracion_meses,
            "fecha_inicio": _iso(lic.fecha_inicio),
            "fecha_fin": _iso(lic.fecha_fin),
            "plazo_presentacion": _iso(lic.plazo_presentacion),
            "actualizado": _iso(lic.actualizado),
            "n_lotes": len(lic.lotes),
            "n_documentos": len(lic.documentos),
            "n_adjudicaciones": len(lic.adjudicaciones),
            "uuid_ted": lic.uuid_ted,
            "enlace": lic.enlace,
            "fuente": lic.fuente,
        })
    return filas


def filas_adjudicaciones(licitaciones: Iterable[Licitacion]) -> list[dict]:
    """Una fila por adjudicación (`cac:TenderResult`) con los datos de su licitación y de su lote.
    `presupuesto_sin_impuestos` es el del lote cuando la adjudicación es de un lote; si no, el total."""
    filas = []
    for lic in licitaciones:
        o = lic.organo
        lotes = {l.id: l for l in lic.lotes}
        for a in lic.adjudicaciones:
            lote = lotes.get(a.lote_id) if a.lote_id else None
            filas.append({
                "licitacion_id": lic.id,
                "expediente": lic.expediente,
                "titulo": lic.titulo,
                "estado": lic.estado,
                "organo_nombre": o.nombre if o else None,
                "organo_nif": o.nif if o else None,
                "organo_dir3": o.dir3 if o else None,
                "organo_id_oc_plataforma": o.id_oc_plataforma if o else None,
                "organo_tipo_nombre": o.tipo_nombre if o else None,
                "organo_ciudad": o.ciudad if o else None,
                "tipo_contrato_nombre": lic.tipo_contrato_nombre,
                "procedimiento": lic.procedimiento,
                "procedimiento_nombre": lic.procedimiento_nombre,
                "sistema_contratacion": lic.sistema_contratacion,
                "sistema_contratacion_nombre": lic.sistema_contratacion_nombre,
                "cpv": "|".join(lote.cpv if lote and lote.cpv else lic.cpv),
                "presupuesto_sin_impuestos": lote.presupuesto_sin_impuestos if lote else lic.presupuesto_sin_impuestos,
                "valor_estimado": lic.valor_estimado,
                "duracion_meses": lic.duracion_meses,
                "lote_id": a.lote_id,
                "lote_nombre": lote.nombre if lote else None,
                "resultado": a.resultado,
                "resultado_nombre": a.resultado_nombre,
                "fecha": _iso(a.fecha),
                "adjudicatario": a.adjudicatario,
                "adjudicatario_nif": a.adjudicatario_nif,
                "importe_sin_impuestos": a.importe_sin_impuestos,
                "importe_con_impuestos": a.importe_con_impuestos,
                "ofertas_recibidas": a.ofertas_recibidas,
                "ofertas_pyme": a.ofertas_pyme,
                "pyme_adjudicataria": a.pyme_adjudicataria,
                "oferta_mas_baja": a.oferta_mas_baja,
                "oferta_mas_alta": a.oferta_mas_alta,
                "fecha_formalizacion": _iso(a.fecha_formalizacion),
                "actualizado": _iso(lic.actualizado),
                "enlace": lic.enlace,
                "fuente": lic.fuente,
            })
    return filas


def escribir_jsonl(licitaciones: Iterable[Licitacion], ruta: Union[str, Path], filas: Optional[Filas] = None) -> int:
    """Escribe un JSON por línea. Sin `filas`, cada línea es la licitación completa (`a_dict`);
    con `filas` (por ejemplo `filas_adjudicaciones`), cada línea es una fila plana."""
    licitaciones = list(licitaciones)
    registros = filas(licitaciones) if filas else [a_dict(l) for l in licitaciones]
    with Path(ruta).open("w", encoding="utf-8") as fh:
        for r in registros:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return len(registros)


def escribir_registros_jsonl(registros: Iterable[Any], ruta: Union[str, Path]) -> int:
    """Escribe cualquier secuencia de dataclasses o diccionarios como JSONL (por ejemplo, las entradas eliminadas)."""
    n = 0
    with Path(ruta).open("w", encoding="utf-8") as fh:
        for r in registros:
            fh.write(json.dumps(_plano(r), ensure_ascii=False) + "\n")
            n += 1
    return n


def leer_jsonl(ruta: Union[str, Path]) -> Iterator[dict]:
    with Path(ruta).open(encoding="utf-8") as fh:
        for linea in fh:
            linea = linea.strip()
            if linea:
                yield json.loads(linea)


def escribir_csv(licitaciones: Iterable[Licitacion], ruta: Union[str, Path], filas: Filas = filas_licitaciones) -> int:
    registros = filas(list(licitaciones))
    columnas = list(registros[0].keys()) if registros else []
    with Path(ruta).open("w", encoding="utf-8", newline="") as fh:
        escritor = csv.DictWriter(fh, fieldnames=columnas, lineterminator="\n")
        escritor.writeheader()
        for r in registros:
            escritor.writerow({k: ("" if v is None else v) for k, v in r.items()})
    return len(registros)


def escribir_parquet(licitaciones: Iterable[Licitacion], ruta: Union[str, Path], filas: Filas = filas_licitaciones) -> int:
    """Necesita pandas y pyarrow: `pip install placsp[parquet]`."""
    try:
        import pandas as pd
        import pyarrow  # noqa: F401
    except ImportError as e:
        raise ImportError("Para escribir parquet hacen falta pandas y pyarrow: pip install placsp[parquet]") from e
    registros = filas(list(licitaciones))
    df = pd.DataFrame.from_records(registros)
    df.to_parquet(ruta, index=False)
    return len(registros)


FORMATOS = {".jsonl": escribir_jsonl, ".json": escribir_jsonl, ".csv": escribir_csv, ".parquet": escribir_parquet}


def escribir(licitaciones: Iterable[Licitacion], ruta: Union[str, Path], filas: Optional[Filas] = None) -> int:
    """Elige el formato por la extensión: .jsonl, .csv o .parquet. Devuelve el número de registros."""
    ruta = Path(ruta)
    escritor = FORMATOS.get(ruta.suffix.lower())
    if escritor is None:
        raise ValueError(f"Extensión {ruta.suffix!r} no admitida; usa .jsonl, .csv o .parquet")
    if escritor is escribir_jsonl:
        return escribir_jsonl(licitaciones, ruta, filas=filas)
    return escritor(licitaciones, ruta, filas=filas or filas_licitaciones)
