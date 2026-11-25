"""El ejemplo examples/ofertas_unicas.py debe funcionar sobre un fichero de adjudicaciones exportado por el CLI."""
import json
import subprocess
import sys
from pathlib import Path

from placsp import export, feeds
from tests.conftest import envolver

EJEMPLO = Path(__file__).resolve().parents[1] / "examples" / "ofertas_unicas.py"


def _adjudicaciones_de_prueba(adj_xml: str) -> list:
    # Tres licitaciones adjudicadas de dos organismos: la Consejería con 3 adjudicaciones (2 a oferta única,
    # una en abierto y otra basada en acuerdo marco) y un segundo organismo con una adjudicación competida.
    segunda = (adj_xml.replace("licitacionesPerfilContratante/900000002", "licitacionesPerfilContratante/900000003")
               .replace("EXP-2026/002", "EXP-2026/003")
               .replace('ContractingSystemTypeCode-2.08.gc">0<', 'ContractingSystemTypeCode-2.08.gc">3<')
               .replace("<cbc:ReceivedTenderQuantity>3</cbc:ReceivedTenderQuantity>",
                        "<cbc:ReceivedTenderQuantity>1</cbc:ReceivedTenderQuantity>"))
    tercera = (adj_xml.replace("licitacionesPerfilContratante/900000002", "licitacionesPerfilContratante/900000004")
               .replace("EXP-2026/002", "EXP-2026/004")
               .replace("Consejería de Ejemplo", "Diputación de Ejemplo").replace("S0000000A", "P0000000B")
               .replace("<cbc:ReceivedTenderQuantity>1</cbc:ReceivedTenderQuantity>",
                        "<cbc:ReceivedTenderQuantity>4</cbc:ReceivedTenderQuantity>"))
    return feeds.leer_pagina(envolver([adj_xml, segunda, tercera])).licitaciones


def test_ejemplo_calcula_oferta_unica_por_organismo(tmp_path, adj_xml):
    licitaciones = _adjudicaciones_de_prueba(adj_xml)
    fichero = tmp_path / "adjudicaciones.jsonl"
    export.escribir(licitaciones, fichero, filas=export.filas_adjudicaciones)
    salida_csv = tmp_path / "resumen.csv"

    proceso = subprocess.run([sys.executable, str(EJEMPLO), str(fichero), "--csv", str(salida_csv)],
                             capture_output=True, text=True, check=True)
    out = proceso.stdout
    # Consejería: 4 adjudicaciones con dato (2 licitaciones x 2 lotes), 3 a oferta única, 1 de ellas en abierto
    # (la licitación 003 va con sistema de contratación 3, basado en acuerdo marco, y no cuenta como abierta)
    assert "Consejería de Ejemplo" in out and "Diputación de Ejemplo" in out
    filas = {f["organismo"]: f for f in _leer_csv(salida_csv)}
    c = filas["Consejería de Ejemplo"]
    assert c["nif"] == "S0000000A"
    assert int(c["adjudicaciones"]) == 4
    assert int(c["oferta_unica"]) == 3
    assert int(c["oferta_unica_abiertas"]) == 1
    assert float(c["importe_oferta_unica"]) == 285000.0 + 285000.0 + 160000.0
    d = filas["Diputación de Ejemplo"]
    assert int(d["adjudicaciones"]) == 2 and int(d["oferta_unica"]) == 0


def test_ejemplo_acepta_tambien_el_jsonl_de_licitaciones_completas(tmp_path, adj_xml):
    licitaciones = _adjudicaciones_de_prueba(adj_xml)
    fichero = tmp_path / "licitaciones.jsonl"
    export.escribir(licitaciones, fichero)
    proceso = subprocess.run([sys.executable, str(EJEMPLO), str(fichero), "--min", "1"],
                             capture_output=True, text=True, check=True)
    assert "3" in proceso.stdout and "Consejería de Ejemplo" in proceso.stdout


def _leer_csv(ruta: Path) -> list[dict]:
    import csv
    with ruta.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))
