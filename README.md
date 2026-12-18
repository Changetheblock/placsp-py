# placsp

Librería Python y herramienta de línea de órdenes para leer los datos abiertos de la **Plataforma de
Contratación del Sector Público** (PLACSP): los canales de sindicación ATOM en formato CODICE con las
licitaciones y adjudicaciones de las administraciones públicas españolas.

`placsp` descarga los feeds, sigue su paginación, convierte cada entrada en un dataclass tipado con los
códigos acompañados de su nombre oficial y exporta a JSONL, CSV o parquet. No filtra nada: devuelve todo
lo publicado y quien la usa decide qué le interesa.

[English version](README.en.md)

## Por qué

PLACSP no ofrece una API de consulta. Publica la información en feeds ATOM paginados, y cada licitación va
descrita en XML CODICE (una extensión española de UBL) de varias decenas de kilobytes. Leerlos bien exige
conocer la paginación, las entradas repetidas, las anuladas, las listas de códigos y sus versiones. Esta
librería resuelve esa parte para que el análisis empiece en una tabla.

## Instalación

El paquete todavía no está en PyPI; de momento se instala desde GitHub:

```bash
pip install "git+https://github.com/Changetheblock/placsp-py"
```

Con soporte de parquet (pandas y pyarrow):

```bash
pip install "placsp[parquet] @ git+https://github.com/Changetheblock/placsp-py"
```

Desde el código fuente:

```bash
git clone https://github.com/changetheblock/placsp-py
cd placsp-py
pip install -e ".[dev,parquet]"
```

Requiere Python 3.10 o superior. La única dependencia obligatoria es `requests`.

## Uso rápido

Lo publicado o actualizado en las últimas 48 horas en los dos canales (perfiles propios de PLACSP y
plataformas agregadas), con las adjudicaciones aparte, una fila por adjudicación:

```bash
placsp fetch --since 48h --out licitaciones.jsonl --awards adjudicaciones.jsonl
```

Un solo canal, salida CSV, tope de páginas bajo para probar:

```bash
placsp fetch --feed perfiles --since 24h --max-pages 3 --out licitaciones.csv
```

Lectura incremental diaria. La marca guarda cuándo empezó la última lectura completa y la siguiente
retrocede hasta ahí (menos un margen de 3 horas), de modo que un lunes cubre el fin de semana entero:

```bash
placsp fetch --state marca.json --out licitaciones.jsonl --awards adjudicaciones.jsonl
```

Ficheros ya descargados, incluidos los ZIP históricos que publica PLACSP (uno por año y uno por mes):

```bash
placsp parse licitacionesPerfilesContratanteCompleto3_202611.zip --out noviembre.jsonl --awards noviembre_adj.jsonl
```

Listas de códigos oficiales empaquetadas:

```bash
placsp codelists
placsp codelists SyndicationTenderingProcessCode
```

### Opciones de `placsp fetch`

| Opción | Qué hace |
|---|---|
| `--feed perfiles\|agregadas\|todos` | Canal a leer. Por defecto, los dos. |
| `--since 48h` | Ventana: `48h`, `7d`, `2w`, una fecha `2026-11-20` o fecha y hora ISO. Sin `--state`, 48 h por defecto. Las entradas anteriores se descartan. |
| `--max-pages 40` | Tope de páginas por canal. Cada página trae unas 400 entradas y pesa entre 5 y 12 MB. |
| `--out fichero` | Salida de licitaciones. El formato lo decide la extensión: `.jsonl`, `.csv` o `.parquet`. |
| `--awards fichero` | Salida de adjudicaciones, una fila por adjudicación con los datos de su licitación y de su lote. |
| `--deleted fichero` | Salida JSONL de las licitaciones retiradas del feed (anuladas). |
| `--state marca.json` | Marca de lectura incremental. Solo avanza si la lectura de todos los canales fue completa. |
| `--no-dedup` | Conserva todas las entradas aunque repitan id. Por defecto se deja la más reciente por id. |
| `--timeout 180` | Segundos de espera por página. El servidor a veces tarda más de un minuto. |

En JSONL cada línea de `--out` es la licitación completa (órgano, lotes, documentos, anuncios y
adjudicaciones anidados). En CSV y parquet es una fila plana con los campos principales.

## Uso como librería

```python
from placsp import feeds, export

desde = feeds.parsear_desde("24h")
lectura = feeds.leer_feed(feeds.FEEDS["perfiles"].url, desde=desde, max_paginas=5, fuente="perfiles")
print(lectura.completa, lectura.paginas, len(lectura.licitaciones))

for lic in lectura.licitaciones:
    if lic.estado == "PUB":
        print(lic.expediente, lic.organo.nombre, lic.procedimiento_nombre, lic.presupuesto_sin_impuestos,
              lic.plazo_presentacion)
    for a in lic.adjudicaciones:
        print("  lote", a.lote_id, a.adjudicatario, a.importe_sin_impuestos, "ofertas:", a.ofertas_recibidas)

licitaciones = feeds.mas_recientes(lectura.licitaciones)   # una entrada por id, la más reciente
export.escribir(licitaciones, "licitaciones.jsonl")
export.escribir(licitaciones, "adjudicaciones.csv", filas=export.filas_adjudicaciones)
```

Otros puntos de entrada:

- `feeds.leer_pagina(bytes)` lee una página ATOM que ya tengas en memoria.
- `feeds.iter_fichero(ruta)` recorre un `.atom` o un ZIP con páginas `.atom`.
- `feeds.leer_canales(["perfiles", "agregadas"], desde=...)` lee varios canales de una vez.
- `feeds.Marca(ruta)` guarda y recupera la marca de lectura incremental.
- `codice.parse_entry(elemento)` convierte un `<entry>` de ElementTree en una `Licitacion`.
- `codelists.get("ContractCode")`, `codelists.por_uri(listURI)` y `codelists.descargar(uri)` para las listas de
  códigos, incluida la CPV (`codelists.CPV_URI`), que no se empaqueta por tamaño.
- `export.a_dict(licitacion)` da un diccionario serializable a JSON.

La función de descarga se puede sustituir (`leer_feed(..., descargar=mi_funcion)`), por ejemplo para
cachear páginas o usar otro cliente HTTP.

## Qué devuelve

`Licitacion` es la foto de un expediente en el momento de su última actualización. Campos principales:

| Campo | Origen CODICE | Notas |
|---|---|---|
| `id`, `enlace`, `titulo`, `resumen`, `actualizado` | `entry` ATOM | `actualizado` lleva zona horaria. |
| `expediente`, `estado`, `estado_nombre` | `ContractFolderID`, `ContractFolderStatusCode` | Estados: PRE, PUB (en plazo), EV (pendiente de adjudicación), ADJ, RES, ANUL. |
| `organo` | `LocatedContractingParty` | Nombre, NIF, DIR3, identificadores de plataforma, tipo y actividad con nombre, ciudad, dirección, contacto, URL del perfil y jerarquía de entidades matriz. |
| `objeto`, `tipo_contrato`, `subtipo_contrato` | `ProcurementProject` | Con nombres oficiales. |
| `valor_estimado`, `presupuesto_sin_impuestos`, `presupuesto_con_impuestos`, `moneda` | `BudgetAmount` | Importes como `float`. |
| `cpv`, `lugar_ejecucion`, `nuts` | `RequiredCommodityClassification`, `RealizedLocation` | |
| `duracion_valor`, `duracion_unidad`, `duracion_meses` | `PlannedPeriod/DurationMeasure` | Unidades MON, ANN, DAY; `duracion_meses` las convierte. |
| `fecha_inicio`, `fecha_fin` | `PlannedPeriod` | |
| `plazo_fecha`, `plazo_hora`, `plazo_presentacion` | `TenderSubmissionDeadlinePeriod` | `plazo_presentacion` es un `datetime` en hora peninsular (Europe/Madrid). |
| `procedimiento`, `tramitacion`, `sistema_contratacion`, `forma_presentacion` | `TenderingProcess` | Cada uno con su `_nombre`. |
| `sobre_umbral_ue`, `financiacion` | `OverThresholdIndicator`, `FundingProgramCode` | |
| `lotes` | `ProcurementProjectLot` | Id, nombre, presupuestos, CPV y lugar por lote. |
| `documentos` | `LegalDocumentReference`, `TechnicalDocumentReference`, `AdditionalDocumentReference`, `GeneralDocument` | `tipo`: pliego_administrativo, pliego_tecnico, adicional o general; nombre, URL y hash. |
| `anuncios` | `ValidNoticeInfo` | Tipo de anuncio con nombre, medio y fechas de publicación. |
| `adjudicaciones` | `TenderResult` | Una por lote adjudicado (o una sola si no hay lotes). |
| `fuente` | | Nombre del canal (`perfiles`, `agregadas`) o del fichero. |

`Adjudicacion`: `lote_id`, `resultado` y `resultado_nombre` (adjudicado, formalizado, desierto,
desistimiento...), `fecha`, `adjudicatario`, `adjudicatario_nif`, `importe_sin_impuestos`,
`importe_con_impuestos`, `ofertas_recibidas`, `ofertas_pyme`, `pyme_adjudicataria`, `oferta_mas_baja`,
`oferta_mas_alta`, `ofertas_anormalmente_bajas`, `fecha_formalizacion`, `contrato_id`, `descripcion`.

Lo que el XML no trae queda a `None` o lista vacía. Nada se inventa ni se deduce.

## Listas de códigos

El feed indica en cada elemento qué lista usa (atributo `listURI`), y no todas son de la misma versión.
`placsp` empaqueta exactamente las listas que el feed referencia, descargadas de
`https://contrataciondelestado.es/codice/cl/`, y resuelve cada código con la lista que el propio elemento
declara:

| Dato | Lista | Versión |
|---|---|---|
| Estado del expediente | SyndicationContractFolderStatusCode | 2.04 |
| Procedimiento | SyndicationTenderingProcessCode | 2.07 |
| Procedimiento (lista general) | TenderingProcessCode | 2.08 |
| Sistema de contratación | ContractingSystemTypeCode | 2.08 |
| Tipo de contrato | ContractCode | 2.08 |
| Subtipo de contrato | ServiceContractCode, GoodsContractCode, WorksContractCode (1.04), PatrimonialContractCode (2.02) | |
| Resultado de la adjudicación | TenderResultCode | 2.09 |
| Tipo de anuncio | TenderingNoticeTypeCode | 2.11 |
| Tipo de documento | GeneralContractDocuments (2.08), TenderingDocumentTypeCode (2.11) | |
| Tipo y actividad del órgano | ContractingAuthorityCode, ContractingAuthorityActivityCode | 2.10 |
| Tramitación, forma de presentación, presentación de lotes | DiligenceTypeCode, TenderDeliveryCode, TenderPresentationCode | 1.04 |
| Financiación, legislación | FundingProgramCode, ProcurementNationalLegislationCode | 2.08 |

`scripts/actualizar_codelists.py` las regenera desde la fuente. Cada JSON guarda nombre, versión, URI y
fecha de descarga.

## Origen de los datos y condiciones de reutilización

Los datos los publica la Plataforma de Contratación del Sector Público (Dirección General del Patrimonio
del Estado, Ministerio de Hacienda) como datos abiertos para su reutilización:

- Datos abiertos de PLACSP: <https://contrataciondelestado.es/wps/portal/DatosAbiertos>. Enlaza a los feeds,
  a los ZIP históricos y a la herramienta OpenPLACSP (licencia EUPL 1.2), y cita como marco legal la Ley
  37/2007 sobre reutilización de la información del sector público, el Real Decreto 4/2010 (Esquema Nacional
  de Interoperabilidad) y el Real Decreto 1495/2011, que desarrolla la Ley 37/2007 para el sector público
  estatal.
- Ministerio de Hacienda, "Licitaciones publicadas en la Plataforma de Contratación del Sector Público":
  <https://www.hacienda.gob.es/es-ES/GobiernoAbierto/Datos%20Abiertos/Paginas/licitaciones_plataforma_contratacion.aspx>.
  Describe los conjuntos como "información pública disponible para su reutilización sobre las licitaciones
  publicadas en la Plataforma de Contratación del Sector Público, desde el 1 de enero de 2012 en adelante".
- Especificación del formato: "Formato de sindicación y reutilización de datos sobre licitaciones publicadas
  en la PLACSP", versión 1.3, 5 de agosto de 2020:
  <https://www.hacienda.gob.es/Documentacion/Publico/D.G.%20PATRIMONIO/Plataforma_Contratacion/especificacion-sindicacion-1-3.pdf>.
- Catálogo nacional datos.gob.es: conjunto "Licitaciones publicadas en los perfiles del contratante ubicados
  en la Plataforma de Contratación del Sector Público, excluyendo los contratos menores" (identificador
  `e05250001-licitaciones-publicadas-en-los-perfiles-del-contratante...`). El 22 de noviembre de 2026 el
  portal devolvía error 503; la ficha con la licencia concreta queda pendiente de comprobar.

Condiciones de reutilización, tal y como las publican los titulares (comprobadas el 22 de noviembre de 2026):

- Aviso legal de PLACSP (<https://contrataciondelestado.es/wps/portal/info/aviso_legal>): "Se autoriza la
  reproducción total o parcial de los contenidos del Portal de la Plataforma de Contratación del Sector
  Público, siempre que se cite expresamente su origen."
- Aviso legal del Ministerio de Hacienda (<https://www.hacienda.gob.es/es-ES/Paginas/AvisoLegal.aspx>),
  condiciones generales para la reutilización de información, que remiten a las permanentes de
  <https://datos.gob.es/avisolegal>: se permite la reutilización con fines comerciales y no comerciales;
  está prohibido desnaturalizar el sentido de la información; debe citarse la fuente, por ejemplo "Origen de
  los datos: Ministerio de Hacienda"; debe mencionarse la fecha de la última actualización cuando el documento
  original la incluya; no se puede indicar ni sugerir que el Ministerio participa, patrocina o apoya la
  reutilización; deben conservarse los metadatos sobre fecha de actualización y condiciones de reutilización.

Esta lectura no es asesoramiento jurídico: comprueba las condiciones en las páginas anteriores antes de
publicar un producto con estos datos. Cada registro que exporta `placsp` lleva `fuente` y `actualizado` para
poder cumplir la cita y la fecha.

Los datos incluyen razón social y NIF de los adjudicatarios y datos de contacto de los órganos. Son datos
publicados por obligación legal (Ley 9/2017, de Contratos del Sector Público); los NIF de empresarios
individuales son datos personales y hay que tratarlos como tales.

## Cómo funciona el feed y qué conviene saber

- **Dos canales.** `perfiles` (`licitacionesPerfilesContratanteCompleto3.atom`) recoge los perfiles de
  contratante alojados en PLACSP. `agregadas` (`PlataformasAgregadasSinMenores.atom`) recoge lo que publican
  las plataformas autonómicas y locales agregadas (Cataluña, Euskadi, Galicia, Andalucía, Madrid y otras).
  Sin el segundo se pierde todo lo que no se publica directamente en PLACSP. Ninguno incluye contratos menores.
- **Paginación.** La primera página trae las últimas actualizaciones y enlaza a la anterior con
  `<link rel="next">` (RFC 5005). Las entradas van ordenadas por `updated`, de la más reciente a la más
  antigua, así que la lectura se detiene cuando la página alcanza la ventana pedida.
- **Entradas repetidas.** Cada anuncio nuevo añade una entrada con el mismo `id`; hay que quedarse con la de
  `updated` más reciente (`feeds.mas_recientes`, que el CLI aplica por defecto).
- **Anuladas.** Las licitaciones retiradas aparecen como `<at:deleted-entry>` (RFC 6721) al principio de la
  página, con la fecha y el motivo (`ANULADA`). `--deleted` las exporta.
- **Hora peninsular.** Fechas y plazos vienen en hora de la península; `plazo_presentacion` lleva la zona
  Europe/Madrid.
- **El canal agregado es más pobre.** En la primera página leída el 22 de noviembre de 2026, ninguna de sus
  421 entradas traía el NIF del órgano (lo identifican por `ID_OC_PLAT` y a veces DIR3) y ninguna de sus 872
  adjudicaciones traía `AwardDate` (`fecha` queda a `None`; 701 traían fecha de formalización). En el canal
  de perfiles las 397 entradas traían NIF y las 255 adjudicaciones traían fecha.
- **Códigos fuera de lista.** Algunas entradas usan el tipo de contrato `999`, que no está en
  ContractCode 2.08: `tipo_contrato_nombre` queda a `None` y el código se conserva.
- **Tamaño y tiempo.** Una página pesa entre 5 y 12 MB y trae unas 400 entradas; el servidor puede tardar
  más de un minuto por página. `--max-pages` acota la lectura y `--timeout` la espera.
- **Históricos.** En la misma ruta del feed hay ZIP anuales (`..._2025.zip`) y mensuales (`..._202611.zip`)
  con las páginas de cada periodo. `placsp parse` los lee.
- **Certificados.** El servidor presenta una cadena de la FNMT-RCM. `requests` con `certifi` la valida; el
  `curl` de Homebrew en macOS con el almacén del sistema no lo hacía al escribir esto.

## Ejemplo: adjudicaciones a oferta única

`examples/ofertas_unicas.py` agrupa las adjudicaciones por órgano de contratación y cuenta cuántas tuvieron
una sola oferta y cuántas de ellas en procedimientos a los que cualquiera pudo presentarse (abierto, abierto
simplificado, negociado con publicidad, diálogo competitivo, concurso de proyectos, asociación para la
innovación, licitación con negociación). Los contratos basados en acuerdo marco o en sistema dinámico y los
procedimientos sin publicidad quedan fuera de esa cuenta.

```bash
placsp fetch --since 7d --out licitaciones.jsonl --awards adjudicaciones.jsonl
python examples/ofertas_unicas.py adjudicaciones.jsonl --min 3 --csv resumen.csv
```

Para un análisis de meses, descarga los ZIP históricos y pásalos por `placsp parse`.

## Proyectos relacionados

No había en PyPI ninguna librería equivalente al escribir esta (noviembre de 2026). En GitHub hay piezas
con otro enfoque: [juanfont/codice](https://github.com/juanfont/codice) (parser CODICE en Go que aplana los
ZIP a CSV), [pleka-ai/licit](https://github.com/pleka-ai/licit) (API alojada con ETL en PostgreSQL),
[juliogarcia99/placsp-monitor-licitaciones](https://github.com/juliogarcia99/placsp-monitor-licitaciones)
(monitor didáctico sobre los ZIP con lxml) y varios scrapers del portal web. La herramienta oficial
OpenPLACSP convierte los conjuntos de datos a hojas de cálculo.

## Desarrollo

```bash
pip install -e ".[dev,parquet]"
pytest
python scripts/actualizar_codelists.py
```

Las pruebas usan XML de ejemplo anonimizado en `tests/fixtures` y no tocan la red.

## Licencia

MIT. Desarrollada por [ChangeTheBlock](https://changetheblock.com) a partir de la lectura de PLACSP de su
agente interno de licitaciones.
