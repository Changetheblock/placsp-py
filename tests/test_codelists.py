from placsp import codelists


def test_procedimiento_resuelve_nombre_oficial():
    lista = codelists.get("SyndicationTenderingProcessCode")
    assert lista.version == "2.07"
    assert lista.uri.endswith("/codice/cl/2.07/SyndicationTenderingProcessCode-2.07.gc")
    assert lista["9"].nombre == "Abierto simplificado"
    assert lista["9"].name == "Simplified open"
    assert lista.nombre_de("12") == "Basado en un sistema dinámico de adquisición"


def test_codigo_desconocido_devuelve_none():
    lista = codelists.get("ContractingSystemTypeCode")
    assert lista.get("99") is None
    assert lista.nombre_de("99") is None
    assert "3" in lista and "99" not in lista


def test_todas_las_listas_empaquetadas_tienen_version_y_uri():
    nombres = codelists.disponibles()
    assert {"SyndicationContractFolderStatusCode", "ContractCode", "TenderResultCode",
            "TenderingNoticeTypeCode", "ContractingAuthorityCode"} <= set(nombres)
    for nombre in nombres:
        lista = codelists.get(nombre)
        assert lista.version
        assert lista.uri.startswith("http")
        assert len(lista) > 0


def test_lista_por_uri_ignora_esquema_http_o_https():
    lista = codelists.por_uri("http://contrataciondelestado.es/codice/cl/2.08/ContractCode-2.08.gc")
    assert lista is not None and lista["2"].nombre == "Servicios"
    lista2 = codelists.por_uri("https://contrataciondelestado.es/codice/cl/2.08/ContractCode-2.08.gc")
    assert lista2 is lista
    assert codelists.por_uri("https://example.org/no-existe.gc") is None


def test_leer_genericode_desde_bytes():
    xml = b"""<?xml version="1.0" encoding="UTF-8"?>
<gc:CodeList xmlns:gc="http://docs.oasis-open.org/codelist/ns/genericode/1.0/">
  <Identification>
    <ShortName>Ejemplo</ShortName>
    <LongName>Lista de ejemplo</LongName>
    <Version>1.0</Version>
    <LocationUri>http://example.org/Ejemplo-1.0.gc</LocationUri>
  </Identification>
  <ColumnSet>
    <Column Id="code" Use="required"><ShortName>Code</ShortName><Data Type="normalizedString"/></Column>
    <Column Id="nombre" Use="optional"><ShortName>Nombre</ShortName><Data Type="string" Lang="es"/></Column>
    <Column Id="name" Use="optional"><ShortName>Name</ShortName><Data Type="string" Lang="en"/></Column>
  </ColumnSet>
  <SimpleCodeList>
    <Row>
      <Value ColumnRef="code"><SimpleValue>A</SimpleValue></Value>
      <Value ColumnRef="nombre"><SimpleValue>Letra A</SimpleValue></Value>
      <Value ColumnRef="name"><SimpleValue>Letter A</SimpleValue></Value>
    </Row>
    <Row>
      <Value ColumnRef="code"><SimpleValue>B</SimpleValue></Value>
      <Value ColumnRef="nombre"><SimpleValue>Letra B</SimpleValue></Value>
    </Row>
  </SimpleCodeList>
</gc:CodeList>"""
    lista = codelists.leer_genericode(xml)
    assert lista.nombre == "Ejemplo"
    assert lista.nombre_largo == "Lista de ejemplo"
    assert lista.version == "1.0"
    assert lista.uri == "http://example.org/Ejemplo-1.0.gc"
    assert lista["A"].nombre == "Letra A" and lista["A"].name == "Letter A"
    assert lista["B"].name is None
    assert [c.codigo for c in lista] == ["A", "B"]


def test_descargar_usa_la_funcion_inyectada():
    llamadas = []

    def falso_descargar(uri):
        llamadas.append(uri)
        return b"""<gc:CodeList xmlns:gc="http://docs.oasis-open.org/codelist/ns/genericode/1.0/">
  <Identification><ShortName>X</ShortName><Version>9</Version><LocationUri>u</LocationUri></Identification>
  <ColumnSet><Column Id="code"/><Column Id="nombre"/></ColumnSet>
  <SimpleCodeList><Row><Value ColumnRef="code"><SimpleValue>1</SimpleValue></Value>
  <Value ColumnRef="nombre"><SimpleValue>Uno</SimpleValue></Value></Row></SimpleCodeList></gc:CodeList>"""

    lista = codelists.descargar("http://example.org/X-9.gc", descargar=falso_descargar)
    assert llamadas == ["http://example.org/X-9.gc"]
    assert lista.nombre_de("1") == "Uno"
