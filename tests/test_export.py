import csv
import json

import pytest

from placsp import export, feeds
from tests.conftest import envolver


@pytest.fixture
def licitaciones(pub_xml, adj_xml):
    return feeds.leer_pagina(envolver([pub_xml, adj_xml])).licitaciones


def test_escribir_y_leer_jsonl(tmp_path, licitaciones):
    ruta = tmp_path / "licitaciones.jsonl"
    n = export.escribir_jsonl(licitaciones, ruta)
    assert n == 2
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    assert len(lineas) == 2
    registro = json.loads(lineas[1])
    assert registro["expediente"] == "EXP-2026/002"
    assert registro["adjudicaciones"][1]["ofertas_recibidas"] == 3
    assert "ó" in lineas[0]   # ensure_ascii=False: texto legible
    leidas = list(export.leer_jsonl(ruta))
    assert leidas[0]["organo"]["nombre"] == "Ayuntamiento de Villaejemplo"


def test_filas_licitaciones_una_por_licitacion(licitaciones):
    filas = export.filas_licitaciones(licitaciones)
    assert len(filas) == 2
    fila = filas[0]
    assert fila["expediente"] == "EXP-2026/001"
    assert fila["organo_nombre"] == "Ayuntamiento de Villaejemplo"
    assert fila["organo_nif"] == "P0000000H"
    assert fila["procedimiento_nombre"] == "Abierto"
    assert fila["cpv"] == "72000000|72260000"
    assert fila["plazo_presentacion"] == "2026-12-15T14:00:00+01:00"
    assert fila["n_lotes"] == 2 and fila["n_documentos"] == 4 and fila["n_adjudicaciones"] == 0
    assert filas[1]["n_adjudicaciones"] == 2


def test_filas_adjudicaciones_una_por_adjudicacion(licitaciones):
    filas = export.filas_adjudicaciones(licitaciones)
    assert len(filas) == 2
    fila = filas[0]
    assert fila["licitacion_id"].endswith("/900000002")
    assert fila["expediente"] == "EXP-2026/002"
    assert fila["organo_nombre"] == "Consejería de Ejemplo" and fila["organo_nif"] == "S0000000A"
    assert fila["procedimiento"] == "1" and fila["procedimiento_nombre"] == "Abierto"
    assert fila["sistema_contratacion"] == "0"
    assert fila["lote_id"] == "1" and fila["lote_nombre"] == "Lote 1: Ordenadores portátiles"
    assert fila["presupuesto_sin_impuestos"] == 300000.0   # el del lote, no el total
    assert fila["adjudicatario"] == "Tecnologías Ejemplo, S.L."
    assert fila["ofertas_recibidas"] == 1 and fila["ofertas_pyme"] == 1
    assert fila["fecha"] == "2026-11-10"
    assert fila["importe_sin_impuestos"] == 285000.0
    assert filas[1]["lote_id"] == "2" and filas[1]["presupuesto_sin_impuestos"] == 200000.0


def test_filas_adjudicaciones_sin_lote_usa_presupuesto_total(adj_xml):
    sin_lotes = adj_xml.replace("<cbc:ProcurementProjectLotID>1</cbc:ProcurementProjectLotID>", "")
    lic = feeds.leer_pagina(envolver([sin_lotes])).licitaciones[0]
    filas = export.filas_adjudicaciones([lic])
    assert filas[0]["lote_id"] is None
    assert filas[0]["presupuesto_sin_impuestos"] == 500000.0


def test_escribir_csv(tmp_path, licitaciones):
    ruta = tmp_path / "licitaciones.csv"
    export.escribir_csv(licitaciones, ruta)
    with ruta.open(encoding="utf-8", newline="") as fh:
        filas = list(csv.DictReader(fh))
    assert len(filas) == 2
    assert filas[0]["titulo"].startswith("Servicio de mantenimiento")
    assert filas[1]["estado_nombre"] == "Adjudicada"

    ruta_adj = tmp_path / "adjudicaciones.csv"
    export.escribir_csv(licitaciones, ruta_adj, filas=export.filas_adjudicaciones)
    with ruta_adj.open(encoding="utf-8", newline="") as fh:
        filas = list(csv.DictReader(fh))
    assert [f["adjudicatario"] for f in filas] == ["Tecnologías Ejemplo, S.L.", "Pantallas Ejemplo, S.A."]


def test_escribir_parquet(tmp_path, licitaciones):
    pd = pytest.importorskip("pandas")
    pytest.importorskip("pyarrow")
    ruta = tmp_path / "licitaciones.parquet"
    export.escribir_parquet(licitaciones, ruta)
    df = pd.read_parquet(ruta)
    assert len(df) == 2
    assert list(df["expediente"]) == ["EXP-2026/001", "EXP-2026/002"]


def test_escribir_parquet_sin_pandas_da_error_claro(tmp_path, licitaciones, monkeypatch):
    import builtins
    original = builtins.__import__

    def sin_pandas(name, *args, **kwargs):
        if name in ("pandas", "pyarrow"):
            raise ImportError(name)
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", sin_pandas)
    with pytest.raises(ImportError, match="pip install placsp\\[parquet\\]"):
        export.escribir_parquet(licitaciones, tmp_path / "x.parquet")


def test_escribir_elige_formato_por_extension(tmp_path, licitaciones):
    assert export.escribir(licitaciones, tmp_path / "a.jsonl") == 2
    assert export.escribir(licitaciones, tmp_path / "a.csv") == 2
    assert export.escribir(licitaciones, tmp_path / "adj.csv", filas=export.filas_adjudicaciones) == 2
    with pytest.raises(ValueError, match="xlsx"):
        export.escribir(licitaciones, tmp_path / "a.xlsx")


def test_filas_adjudicaciones_llevan_los_identificadores_del_organo(licitaciones):
    fila = export.filas_adjudicaciones(licitaciones)[0]
    assert fila["organo_dir3"] == "A00000000"
    assert fila["organo_id_oc_plataforma"] is None
