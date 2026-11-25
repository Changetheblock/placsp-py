import json
from datetime import date, datetime, timedelta, timezone

import pytest

from placsp import codice
from tests.conftest import ELIMINADA, envolver


def parsear(entrada_xml: str) -> codice.Licitacion:
    pagina = envolver([entrada_xml])
    import xml.etree.ElementTree as ET
    raiz = ET.fromstring(pagina)
    entry = raiz.find("{http://www.w3.org/2005/Atom}entry")
    return codice.parse_entry(entry)


class TestEntradaPublicada:
    @pytest.fixture(autouse=True)
    def _lic(self, pub_xml):
        self.lic = parsear(pub_xml)

    def test_identificacion_y_estado(self):
        lic = self.lic
        assert lic.id == "https://contrataciondelestado.es/sindicacion/licitacionesPerfilContratante/900000001"
        assert lic.enlace == "https://contrataciondelestado.es/wps/poc?uri=deeplink:detalle_licitacion&idEvl=EJEMPLO001"
        assert lic.titulo.startswith("Servicio de mantenimiento de la sede electrónica")
        assert lic.resumen.startswith("Id licitación: EXP-2026/001")
        assert lic.actualizado == datetime(2026, 11, 20, 10, 15, 30, tzinfo=timezone(timedelta(hours=1)))
        assert lic.expediente == "EXP-2026/001"
        assert lic.estado == "PUB"
        assert lic.estado_nombre == "EN PLAZO"
        assert lic.uuid_ted is None

    def test_organo_de_contratacion(self):
        o = self.lic.organo
        assert o.nombre == "Ayuntamiento de Villaejemplo"
        assert o.nif == "P0000000H"
        assert o.dir3 == "L01000000"
        assert o.id_plataforma == "1000000001"
        assert o.tipo == "3" and o.tipo_nombre == "Autoridad local"
        assert o.actividad == "1" and o.actividad_nombre == "Servicios públicos generales"
        assert o.ciudad == "Villaejemplo"
        assert o.codigo_postal == "28000"
        assert o.direccion == "Plaza Mayor, 1"
        assert o.pais == "ES"
        assert o.perfil_url == "https://contrataciondelestado.es/wps/poc?uri=deeplink:perfilContratante&idBp=EJEMPLO-PERFIL"
        assert o.web == "https://www.villaejemplo.example"
        assert o.email == "contratacion@villaejemplo.example"
        assert o.telefono == "900000000"
        assert o.jerarquia == ["Villaejemplo", "Ayuntamientos", "Comunidad Ejemplo", "ENTIDADES LOCALES", "Sector Público"]

    def test_objeto_tipo_e_importes(self):
        lic = self.lic
        assert lic.objeto == lic.titulo
        assert lic.tipo_contrato == "2" and lic.tipo_contrato_nombre == "Servicios"
        assert lic.subtipo_contrato == "7"
        assert lic.subtipo_contrato_nombre == "Servicios de informática y servicios conexos"
        assert lic.valor_estimado == 240000.0
        assert lic.presupuesto_sin_impuestos == 120000.0
        assert lic.presupuesto_con_impuestos == 145200.0
        assert lic.moneda == "EUR"

    def test_cpv_lugar_y_duracion(self):
        lic = self.lic
        assert lic.cpv == ["72000000", "72260000"]
        assert lic.lugar_ejecucion == "Madrid"
        assert lic.nuts == "ES300"
        assert lic.duracion_valor == 24.0 and lic.duracion_unidad == "MON"
        assert lic.duracion_meses == 24.0
        assert lic.fecha_inicio is None and lic.fecha_fin is None

    def test_plazo_de_presentacion_en_hora_peninsular(self):
        plazo = self.lic.plazo_presentacion
        assert plazo.isoformat() == "2026-12-15T14:00:00+01:00"

    def test_procedimiento_y_tramitacion_con_nombres_oficiales(self):
        lic = self.lic
        assert lic.procedimiento == "1" and lic.procedimiento_nombre == "Abierto"
        assert lic.tramitacion == "1" and lic.tramitacion_nombre == "Ordinaria"
        assert lic.sistema_contratacion == "0" and lic.sistema_contratacion_nombre == "No aplica"
        assert lic.forma_presentacion == "1" and lic.forma_presentacion_nombre == "Electrónica"
        assert lic.sobre_umbral_ue is False
        assert lic.financiacion == ["NO-EU"]

    def test_lotes(self):
        lotes = self.lic.lotes
        assert [l.id for l in lotes] == ["1", "2"]
        assert lotes[0].nombre == "Lote 1: Mantenimiento de la sede electrónica"
        assert lotes[0].presupuesto_sin_impuestos == 60000.0
        assert lotes[0].presupuesto_con_impuestos == 72600.0
        assert lotes[0].cpv == ["72000000"]
        assert lotes[0].lugar_ejecucion == "Madrid" and lotes[0].nuts == "ES300"
        assert lotes[1].cpv == ["72260000"] and lotes[1].nuts is None

    def test_documentos_con_tipo_y_url(self):
        docs = {d.tipo: d for d in self.lic.documentos}
        assert set(docs) == {"pliego_administrativo", "pliego_tecnico", "adicional", "general"}
        assert docs["pliego_administrativo"].nombre == "PCAP EXP-2026-001.pdf"
        assert docs["pliego_administrativo"].url.endswith("DocumentIdParam=EJEMPLO-PCAP")
        assert docs["pliego_administrativo"].hash == "AAAAAAAAAAAAAAAAAAAAAAAAAAA="
        assert docs["pliego_tecnico"].nombre == "PPT EXP-2026-001.pdf"
        assert docs["adicional"].nombre == "Anexo I modelo de oferta.docx" and docs["adicional"].hash is None
        assert docs["general"].nombre == "Memoria justificativa"
        assert docs["general"].codigo_tipo == "9"
        assert docs["general"].codigo_tipo_nombre == "Memoria justificativa"
        assert "&" in docs["general"].url and "&amp;" not in docs["general"].url

    def test_anuncios(self):
        anuncios = self.lic.anuncios
        assert [a.tipo for a in anuncios] == ["DOC_CN", "DOC_CD"]
        assert anuncios[0].tipo_nombre == "Anuncio de Licitación"
        assert anuncios[1].tipo_nombre == "Anuncio de Pliegos"
        assert anuncios[0].medio == "Perfil del contratante"
        assert anuncios[0].fechas == [date(2026, 11, 20)]

    def test_sin_adjudicaciones(self):
        assert self.lic.adjudicaciones == []
        assert self.lic.fuente is None


class TestEntradaAdjudicada:
    @pytest.fixture(autouse=True)
    def _lic(self, adj_xml):
        self.lic = parsear(adj_xml)

    def test_estado_y_datos_generales(self):
        lic = self.lic
        assert lic.estado == "ADJ" and lic.estado_nombre == "Adjudicada"
        assert lic.uuid_ted == "00000000-0000-0000-0000-000000000002"
        assert lic.tipo_contrato_nombre == "Suministros"
        assert lic.subtipo_contrato == "2" and lic.subtipo_contrato_nombre == "Adquisición"
        assert lic.organo.tipo_nombre == "Autoridad regional"
        assert lic.organo.actividad_nombre == "Educación"
        assert lic.organo.jerarquia == ["Comunidad Ejemplo", "COMUNIDADES AUTÓNOMAS"]
        assert lic.sobre_umbral_ue is True
        assert lic.financiacion == ["PRTR", "EU"]
        assert lic.fecha_inicio == date(2026, 12, 1) and lic.fecha_fin == date(2027, 2, 28)
        assert lic.duracion_unidad == "DAY" and lic.duracion_valor == 90.0
        assert lic.duracion_meses == pytest.approx(2.96, abs=0.01)
        assert lic.plazo_presentacion.isoformat() == "2026-10-20T23:59:00+02:00"

    def test_una_adjudicacion_por_lote(self):
        adjs = self.lic.adjudicaciones
        assert len(adjs) == 2
        a = adjs[0]
        assert a.lote_id == "1"
        assert a.resultado == "8" and a.resultado_nombre == "Adjudicado"
        assert a.fecha == date(2026, 11, 10)
        assert a.adjudicatario == "Tecnologías Ejemplo, S.L."
        assert a.adjudicatario_nif == "B00000000"
        assert a.importe_sin_impuestos == 285000.0
        assert a.importe_con_impuestos == 344850.0
        assert a.ofertas_recibidas == 1
        assert a.ofertas_pyme == 1
        assert a.pyme_adjudicataria is True
        assert a.oferta_mas_baja is None and a.oferta_mas_alta is None
        assert a.ofertas_anormalmente_bajas is False
        assert a.fecha_formalizacion == date(2026, 11, 18)
        assert a.contrato_id == "1"
        assert a.descripcion.startswith("Única oferta presentada")
        assert a.nacionalidad_adjudicatario == "ES"

    def test_segunda_adjudicacion_con_rango_de_ofertas(self):
        a = self.lic.adjudicaciones[1]
        assert a.lote_id == "2"
        assert a.adjudicatario == "Pantallas Ejemplo, S.A." and a.adjudicatario_nif == "A00000001"
        assert a.ofertas_recibidas == 3 and a.ofertas_pyme == 2
        assert a.pyme_adjudicataria is False
        assert a.oferta_mas_baja == 150000.0 and a.oferta_mas_alta == 190000.0
        assert a.importe_sin_impuestos == 160000.0
        assert a.fecha_formalizacion is None and a.contrato_id is None
        assert a.ofertas_anormalmente_bajas is None

    def test_lote_de_adjudicacion_enlaza_con_el_lote(self):
        lic = self.lic
        por_id = {l.id: l for l in lic.lotes}
        assert por_id[lic.adjudicaciones[0].lote_id].presupuesto_sin_impuestos == 300000.0


def test_adjudicacion_sin_lote_tiene_lote_none(adj_xml):
    sin_lote = adj_xml.replace("<cbc:ProcurementProjectLotID>1</cbc:ProcurementProjectLotID>", "")
    lic = parsear(sin_lote)
    assert lic.adjudicaciones[0].lote_id is None
    assert lic.adjudicaciones[1].lote_id == "2"


def test_entrada_minima_no_rompe():
    minima = (
        "<entry><id>https://contrataciondelestado.es/sindicacion/licitacionesPerfilContratante/1</id>"
        "<title>Solo título</title><updated>2026-01-01T00:00:00+01:00</updated></entry>"
    )
    lic = parsear(minima)
    assert lic.id.endswith("/1") and lic.titulo == "Solo título"
    assert lic.expediente is None and lic.estado is None and lic.organo is None
    assert lic.lotes == [] and lic.documentos == [] and lic.adjudicaciones == []
    assert lic.plazo_presentacion is None and lic.duracion_meses is None


def test_importe_con_formato_espanol_se_lee():
    assert codice.leer_numero("544.998,88") == 544998.88
    assert codice.leer_numero("606808,10") == 606808.10
    assert codice.leer_numero("1234.56") == 1234.56
    assert codice.leer_numero("12") == 12.0
    assert codice.leer_numero("") is None and codice.leer_numero(None) is None
    assert codice.leer_numero("abc") is None


def test_entrada_eliminada():
    import xml.etree.ElementTree as ET
    raiz = ET.fromstring(envolver([], eliminadas=[ELIMINADA]))
    el = raiz.find("{http://purl.org/atompub/tombstones/1.0}deleted-entry")
    eliminada = codice.parse_deleted_entry(el)
    assert eliminada.ref.endswith("/900000009")
    assert eliminada.cuando == datetime(2026, 11, 20, 14, 29, 14, 117000, tzinfo=timezone(timedelta(hours=1)))
    assert eliminada.motivo == "ANULADA"


def test_a_dict_es_serializable_a_json(adj_xml):
    from placsp.export import a_dict
    d = a_dict(parsear(adj_xml))
    texto = json.dumps(d, ensure_ascii=False)
    assert '"estado": "ADJ"' in texto
    assert d["actualizado"] == "2026-11-19T09:00:00+01:00"
    assert d["adjudicaciones"][0]["fecha"] == "2026-11-10"
    assert d["organo"]["nif"] == "S0000000A"


def test_organo_del_canal_agregado_se_identifica_por_id_oc_plat(pub_xml):
    # Las plataformas agregadas no publican NIF: identifican al organo con el esquema ID_OC_PLAT
    agregada = (pub_xml.replace('schemeName="NIF">P0000000H', 'schemeName="ID_OC_PLAT">2000000001')
                .replace('<cac:PartyIdentification>\n                    <cbc:ID schemeName="ID_PLATAFORMA">1000000001</cbc:ID>\n                </cac:PartyIdentification>', ''))
    lic = parsear(agregada)
    assert lic.organo.nif is None
    assert lic.organo.id_plataforma is None
    assert lic.organo.id_oc_plataforma == "2000000001"
    assert lic.organo.dir3 == "L01000000"
