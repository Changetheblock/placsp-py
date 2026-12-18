import json
import zipfile

import pytest

from placsp import cli, feeds
from tests.conftest import URL_FEED, URL_PAGINA_2, envolver

# Las entradas de ejemplo llevan fechas fijas de noviembre de 2026. La ventana de las pruebas también
# debe ser fija: con una relativa ("30d") las entradas quedan fuera al pasar el tiempo y la prueba
# falla sin que haya cambiado el código. Las duraciones relativas se prueban en test_feeds.py.
DESDE = "2026-11-01"
DESDE_LEJANO = "2025-11-01"   # ventana enorme: un año antes que las entradas de ejemplo


@pytest.fixture
def feed_falso(monkeypatch, paginas):
    """Sustituye la descarga por las dos páginas de ejemplo para los dos canales."""
    url_agregadas = feeds.FEEDS["agregadas"].url
    todas = dict(paginas)
    todas[url_agregadas] = paginas[URL_PAGINA_2]   # el canal agregado tiene una sola pagina
    llamadas = []

    def descargar(url, timeout=None):
        llamadas.append(url)
        return todas[url]

    monkeypatch.setattr(feeds, "descargar_url", descargar)
    return llamadas


def test_fetch_escribe_licitaciones_y_adjudicaciones(tmp_path, feed_falso, capsys):
    salida = tmp_path / "licitaciones.jsonl"
    adjudicaciones = tmp_path / "adjudicaciones.jsonl"
    codigo = cli.main(["fetch", "--since", DESDE, "--out", str(salida), "--awards", str(adjudicaciones),
                       "--max-pages", "5"])
    assert codigo == 0
    registros = [json.loads(l) for l in salida.read_text(encoding="utf-8").splitlines()]
    # 3 del canal de perfiles + 1 del agregado, que repite id con la pagina 2: dedup deja 3
    assert len(registros) == 3
    assert {r["estado"] for r in registros} == {"PUB", "ADJ"}
    adjs = [json.loads(l) for l in adjudicaciones.read_text(encoding="utf-8").splitlines()]
    assert len(adjs) == 2
    assert adjs[0]["adjudicatario"] == "Tecnologías Ejemplo, S.L."
    resumen = capsys.readouterr().err
    assert "perfiles" in resumen and "agregadas" in resumen


def test_fetch_de_un_solo_canal_sin_dedup(tmp_path, feed_falso):
    salida = tmp_path / "l.jsonl"
    codigo = cli.main(["fetch", "--feed", "perfiles", "--since", DESDE, "--out", str(salida), "--no-dedup"])
    assert codigo == 0
    assert len(salida.read_text(encoding="utf-8").splitlines()) == 3
    assert all(u.startswith(URL_FEED.rsplit("/", 1)[0]) for u in feed_falso)


def test_fetch_con_marca_incremental(tmp_path, feed_falso):
    marca = tmp_path / "marca.json"
    salida = tmp_path / "l.jsonl"
    assert cli.main(["fetch", "--since", DESDE, "--out", str(salida), "--state", str(marca)]) == 0
    datos = json.loads(marca.read_text())
    assert "ultimo_inicio_completo" in datos


def test_fetch_no_avanza_la_marca_si_la_lectura_es_incompleta(tmp_path, feed_falso):
    marca = tmp_path / "marca.json"
    salida = tmp_path / "l.jsonl"
    # tope de 1 pagina y ventana enorme: el canal de perfiles no llega al corte
    assert cli.main(["fetch", "--since", DESDE_LEJANO, "--out", str(salida), "--state", str(marca), "--max-pages", "1"]) == 0
    assert not marca.exists()


def test_fetch_a_csv(tmp_path, feed_falso):
    salida = tmp_path / "l.csv"
    adj = tmp_path / "a.csv"
    assert cli.main(["fetch", "--since", DESDE, "--out", str(salida), "--awards", str(adj)]) == 0
    assert salida.read_text(encoding="utf-8").count("\n") == 4   # cabecera + 3
    assert adj.read_text(encoding="utf-8").count("\n") == 3      # cabecera + 2


def test_parse_fichero_local(tmp_path, pagina_1, pagina_2):
    zip_path = tmp_path / "historico.zip"
    with zipfile.ZipFile(zip_path, "w") as z:
        z.writestr("p1.atom", pagina_1)
        z.writestr("p2.atom", pagina_2)
    salida = tmp_path / "salida.jsonl"
    adj = tmp_path / "adj.jsonl"
    assert cli.main(["parse", str(zip_path), "--out", str(salida), "--awards", str(adj)]) == 0
    assert len(salida.read_text(encoding="utf-8").splitlines()) == 3
    assert len(adj.read_text(encoding="utf-8").splitlines()) == 2


def test_codelists_lista_y_detalle(capsys):
    assert cli.main(["codelists"]) == 0
    out = capsys.readouterr().out
    assert "SyndicationTenderingProcessCode" in out and "2.07" in out
    assert cli.main(["codelists", "ContractCode"]) == 0
    out = capsys.readouterr().out
    assert "2\tServicios" in out


def test_codelists_desconocida_devuelve_error(capsys):
    assert cli.main(["codelists", "NoExiste"]) == 2
    assert "NoExiste" in capsys.readouterr().err


def test_since_invalido(tmp_path):
    with pytest.raises(SystemExit):
        cli.main(["fetch", "--since", "ayer", "--out", str(tmp_path / "x.jsonl")])


def test_fetch_escribe_las_entradas_eliminadas(tmp_path, feed_falso):
    salida = tmp_path / "l.jsonl"
    eliminadas = tmp_path / "eliminadas.jsonl"
    assert cli.main(["fetch", "--feed", "perfiles", "--since", DESDE, "--out", str(salida), "--deleted", str(eliminadas)]) == 0
    registros = [json.loads(l) for l in eliminadas.read_text(encoding="utf-8").splitlines()]
    assert len(registros) == 1
    assert registros[0]["motivo"] == "ANULADA"
    assert registros[0]["ref"].endswith("/900000009")
    assert registros[0]["cuando"] == "2026-11-20T14:29:14.117000+01:00"
