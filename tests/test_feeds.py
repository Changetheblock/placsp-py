import io
import json
import zipfile
from datetime import datetime, timedelta, timezone

import pytest

from placsp import feeds
from tests.conftest import URL_FEED, URL_PAGINA_2, envolver

TZ = timezone(timedelta(hours=1))


def descargador(paginas: dict[str, bytes], llamadas: list[str] | None = None):
    def descargar(url: str) -> bytes:
        if llamadas is not None:
            llamadas.append(url)
        return paginas[url]
    return descargar


def test_canales_conocidos():
    assert set(feeds.FEEDS) == {"perfiles", "agregadas"}
    assert feeds.FEEDS["perfiles"].url.endswith("licitacionesPerfilesContratanteCompleto3.atom")
    assert feeds.FEEDS["agregadas"].url.endswith("PlataformasAgregadasSinMenores.atom")
    assert feeds.FEEDS["perfiles"].descripcion


def test_leer_pagina_devuelve_entradas_eliminadas_y_siguiente(pagina_1):
    pagina = feeds.leer_pagina(pagina_1)
    assert len(pagina.licitaciones) == 2
    assert [l.estado for l in pagina.licitaciones] == ["PUB", "ADJ"]
    assert len(pagina.eliminadas) == 1 and pagina.eliminadas[0].motivo == "ANULADA"
    assert pagina.siguiente == URL_PAGINA_2
    assert pagina.mas_antigua == datetime(2026, 11, 19, 9, 0, tzinfo=TZ)
    assert pagina.actualizado == datetime(2026, 11, 21, 20, 10, 54, 112000, tzinfo=TZ)


def test_leer_pagina_sin_siguiente(pagina_2):
    pagina = feeds.leer_pagina(pagina_2)
    assert pagina.siguiente is None
    assert len(pagina.licitaciones) == 1


def test_leer_feed_sigue_la_paginacion_hasta_el_corte(paginas):
    llamadas = []
    desde = datetime(2026, 11, 18, 12, 0, tzinfo=TZ)   # entre la pagina 1 (19 nov) y la 2 (18 nov 08:00)
    lectura = feeds.leer_feed(URL_FEED, desde=desde, max_paginas=10, descargar=descargador(paginas, llamadas),
                              fuente="perfiles")
    assert llamadas == [URL_FEED, URL_PAGINA_2]
    assert lectura.completa is True
    assert lectura.paginas == 2
    # la entrada de la pagina 2 (18 nov 08:00) es anterior a `desde` y se descarta: la ventana recorta
    assert [l.expediente for l in lectura.licitaciones] == ["EXP-2026/001", "EXP-2026/002"]
    assert all(l.fuente == "perfiles" for l in lectura.licitaciones)
    assert len(lectura.eliminadas) == 1
    assert lectura.error is None


def test_leer_feed_no_pide_mas_paginas_si_el_corte_cae_en_la_primera(paginas):
    llamadas = []
    desde = datetime(2026, 11, 19, 12, 0, tzinfo=TZ)   # la pagina 1 ya llega al 19 nov 09:00
    lectura = feeds.leer_feed(URL_FEED, desde=desde, max_paginas=10, descargar=descargador(paginas, llamadas))
    assert llamadas == [URL_FEED]
    assert lectura.completa is True
    # la ADJ (19 nov 09:00) queda fuera de la ventana; solo entra la PUB del 20 nov
    assert [l.expediente for l in lectura.licitaciones] == ["EXP-2026/001"]


def test_leer_feed_respeta_el_tope_de_paginas(paginas):
    desde = datetime(2026, 1, 1, tzinfo=TZ)
    lectura = feeds.leer_feed(URL_FEED, desde=desde, max_paginas=1, descargar=descargador(paginas))
    assert lectura.paginas == 1
    assert lectura.completa is False
    assert len(lectura.licitaciones) == 2


def test_leer_feed_llega_al_final_del_feed_y_lo_marca_completo(paginas):
    desde = datetime(2026, 1, 1, tzinfo=TZ)
    lectura = feeds.leer_feed(URL_FEED, desde=desde, max_paginas=10, descargar=descargador(paginas))
    assert lectura.paginas == 2
    assert lectura.completa is True   # no hay rel="next" en la segunda pagina: no queda nada por leer
    assert len(lectura.licitaciones) == 3


def test_leer_feed_acepta_desde_sin_zona_horaria(paginas):
    desde = datetime(2026, 11, 19, 12, 0)   # hora local del sistema
    lectura = feeds.leer_feed(URL_FEED, desde=desde, max_paginas=10, descargar=descargador(paginas))
    assert lectura.completa is True and len(lectura.licitaciones) >= 1


def test_leer_feed_conserva_lo_descargado_si_una_pagina_falla(pagina_1):
    def descargar(url):
        if url == URL_FEED:
            return pagina_1
        raise ConnectionError("timeout simulado")
    desde = datetime(2026, 1, 1, tzinfo=TZ)
    lectura = feeds.leer_feed(URL_FEED, desde=desde, max_paginas=10, descargar=descargar)
    assert len(lectura.licitaciones) == 2
    assert lectura.completa is False
    assert "timeout simulado" in lectura.error


def test_leer_feed_sin_desde_lee_todo_hasta_el_tope(paginas):
    lectura = feeds.leer_feed(URL_FEED, desde=None, max_paginas=5, descargar=descargador(paginas))
    assert len(lectura.licitaciones) == 3


def test_mas_recientes_deja_una_entrada_por_id(pub_xml):
    nueva = pub_xml
    vieja = pub_xml.replace("2026-11-20T10:15:30.000+01:00", "2026-11-01T00:00:00.000+01:00").replace("EXP-2026/001", "VIEJA")
    pagina = feeds.leer_pagina(envolver([vieja, nueva]))
    unicas = feeds.mas_recientes(pagina.licitaciones)
    assert len(unicas) == 1
    assert unicas[0].expediente == "EXP-2026/001"


def test_iter_fichero_lee_atom_y_zip(tmp_path, pagina_1, pagina_2):
    atom = tmp_path / "pagina.atom"
    atom.write_bytes(pagina_1)
    assert len(list(feeds.iter_fichero(atom))) == 2

    zip_path = tmp_path / "historico.zip"
    with zipfile.ZipFile(zip_path, "w") as z:
        z.writestr("licitaciones_1.atom", pagina_1)
        z.writestr("licitaciones_2.atom", pagina_2)
        z.writestr("leeme.txt", "no es xml")
    licitaciones = list(feeds.iter_fichero(zip_path))
    assert len(licitaciones) == 3
    assert all(l.fuente == "historico.zip" for l in licitaciones)


@pytest.mark.parametrize("texto, esperado", [
    ("48h", timedelta(hours=48)),
    ("36H", timedelta(hours=36)),
    ("7d", timedelta(days=7)),
    ("90m", timedelta(minutes=90)),
    ("2w", timedelta(weeks=2)),
])
def test_parsear_desde_con_duracion(texto, esperado):
    ahora = datetime(2026, 11, 22, 12, 0, tzinfo=TZ)
    assert feeds.parsear_desde(texto, ahora=ahora) == ahora - esperado


def test_parsear_desde_con_fecha_o_fecha_y_hora():
    ahora = datetime(2026, 11, 22, 12, 0, tzinfo=TZ)
    d = feeds.parsear_desde("2026-11-20", ahora=ahora)
    assert d.tzinfo is not None and (d.year, d.month, d.day, d.hour) == (2026, 11, 20, 0)
    d2 = feeds.parsear_desde("2026-11-20T15:30:00+01:00", ahora=ahora)
    assert d2 == datetime(2026, 11, 20, 15, 30, tzinfo=TZ)
    with pytest.raises(ValueError):
        feeds.parsear_desde("ayer", ahora=ahora)


def test_marca_incremental_guarda_y_recupera(tmp_path):
    ruta = tmp_path / "marca.json"
    marca = feeds.Marca(ruta)
    assert marca.ultimo_inicio_completo is None
    inicio = datetime(2026, 11, 22, 7, 0, tzinfo=TZ)
    marca.guardar(inicio)
    assert json.loads(ruta.read_text())["ultimo_inicio_completo"] == "2026-11-22T07:00:00+01:00"
    assert feeds.Marca(ruta).ultimo_inicio_completo == inicio
    assert feeds.Marca(ruta).desde(margen=timedelta(hours=3)) == inicio - timedelta(hours=3)


def test_marca_ilegible_se_trata_como_vacia(tmp_path):
    ruta = tmp_path / "marca.json"
    ruta.write_text("{esto no es json")
    assert feeds.Marca(ruta).ultimo_inicio_completo is None
