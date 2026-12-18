# placsp

Python library and command line tool for the open data of Spain's **Plataforma de Contratación del Sector
Público** (PLACSP, the national public procurement platform): ATOM syndication feeds in CODICE format with
the tenders and awards of Spanish public bodies.

`placsp` downloads the feeds, follows their pagination, turns each entry into a typed dataclass with every
code resolved to its official name, and exports JSONL, CSV or parquet. It applies no filters: it returns
everything that was published and the user decides what matters.

[Versión en castellano](README.md)

## Why

PLACSP has no query API. It publishes paginated ATOM feeds where each tender is a CODICE XML document (a
Spanish extension of UBL) of several dozen kilobytes. Reading them properly means knowing about pagination,
repeated entries, cancelled tenders, code lists and their versions. This library handles that part so that
analysis can start from a table.

## Installation

The package is not on PyPI yet; for now it installs from GitHub:

```bash
pip install "git+https://github.com/Changetheblock/placsp-py"
pip install "placsp[parquet] @ git+https://github.com/Changetheblock/placsp-py"      # pandas and pyarrow for parquet output
```

From source:

```bash
git clone https://github.com/changetheblock/placsp-py
cd placsp-py
pip install -e ".[dev,parquet]"
```

Python 3.10 or later. The only required dependency is `requests`.

## Quick start

Everything published or updated in the last 48 hours on both channels (PLACSP's own buyer profiles and the
aggregated regional platforms), with awards in a separate file, one row per award:

```bash
placsp fetch --since 48h --out tenders.jsonl --awards awards.jsonl
```

One channel, CSV output, low page cap for a first try:

```bash
placsp fetch --feed perfiles --since 24h --max-pages 3 --out tenders.csv
```

Incremental daily read. The state file stores when the last complete read started; the next run goes back
to that point (minus a 3 hour margin), so a Monday run covers the whole weekend:

```bash
placsp fetch --state state.json --out tenders.jsonl --awards awards.jsonl
```

Files already downloaded, including the yearly and monthly ZIP archives PLACSP publishes:

```bash
placsp parse licitacionesPerfilesContratanteCompleto3_202611.zip --out november.jsonl --awards november_awards.jsonl
```

Bundled official code lists:

```bash
placsp codelists
placsp codelists SyndicationTenderingProcessCode
```

### `placsp fetch` options

| Option | Effect |
|---|---|
| `--feed perfiles\|agregadas\|todos` | Channel to read. Default: both. |
| `--since 48h` | Window: `48h`, `7d`, `2w`, a date `2026-11-20` or an ISO date and time. Default 48 h unless `--state` is used. Older entries are dropped. |
| `--max-pages 40` | Page cap per channel. A page holds about 400 entries and weighs 5 to 12 MB. |
| `--out file` | Tender output. The extension picks the format: `.jsonl`, `.csv` or `.parquet`. |
| `--awards file` | Award output, one row per award with its tender and lot data. |
| `--deleted file` | JSONL output of tenders withdrawn from the feed (cancelled). |
| `--state state.json` | Incremental read marker. Only advances when every channel was read completely. |
| `--no-dedup` | Keep every entry even when ids repeat. By default the most recent entry per id is kept. |
| `--timeout 180` | Seconds to wait per page. The server sometimes takes more than a minute. |

In JSONL each line of `--out` is the full tender (contracting body, lots, documents, notices and awards
nested). CSV and parquet hold one flat row per tender with the main fields.

## Library use

```python
from placsp import feeds, export

since = feeds.parsear_desde("24h")
reading = feeds.leer_feed(feeds.FEEDS["perfiles"].url, desde=since, max_paginas=5, fuente="perfiles")
print(reading.completa, reading.paginas, len(reading.licitaciones))

for tender in reading.licitaciones:
    if tender.estado == "PUB":    # open for bids
        print(tender.expediente, tender.organo.nombre, tender.procedimiento_nombre,
              tender.presupuesto_sin_impuestos, tender.plazo_presentacion)
    for award in tender.adjudicaciones:
        print("  lot", award.lote_id, award.adjudicatario, award.importe_sin_impuestos, "bids:", award.ofertas_recibidas)

tenders = feeds.mas_recientes(reading.licitaciones)   # one entry per id, the most recent
export.escribir(tenders, "tenders.jsonl")
export.escribir(tenders, "awards.csv", filas=export.filas_adjudicaciones)
```

Other entry points: `feeds.leer_pagina(bytes)` for a page already in memory, `feeds.iter_fichero(path)` for
`.atom` files and ZIP archives, `feeds.leer_canales([...])` for several channels, `feeds.Marca(path)` for the
incremental marker, `codice.parse_entry(element)` for a single ATOM `<entry>`, `codelists.get(name)`,
`codelists.por_uri(listURI)` and `codelists.descargar(uri)` for code lists (including CPV, `codelists.CPV_URI`,
which is not bundled because of its size), and `export.a_dict(tender)` for a JSON serialisable dict. The
download function can be replaced (`leer_feed(..., descargar=my_function)`) to cache pages or use another
HTTP client.

## Data model

Field names are in Spanish, as is the domain. `Licitacion` is the snapshot of a procurement file at its
last update:

| Field | CODICE source | Notes |
|---|---|---|
| `id`, `enlace`, `titulo`, `resumen`, `actualizado` | ATOM `entry` | `actualizado` (updated) is timezone aware. |
| `expediente`, `estado`, `estado_nombre` | `ContractFolderID`, `ContractFolderStatusCode` | Status: PRE (prior notice), PUB (open), EV (under evaluation), ADJ (awarded), RES (closed), ANUL (cancelled). |
| `organo` | `LocatedContractingParty` | Contracting body: name, tax id (NIF), DIR3, platform ids, type and activity with names, city, address, contact, profile URL and parent hierarchy. |
| `objeto`, `tipo_contrato`, `subtipo_contrato` | `ProcurementProject` | Subject and contract type with official names. |
| `valor_estimado`, `presupuesto_sin_impuestos`, `presupuesto_con_impuestos`, `moneda` | `BudgetAmount` | Estimated value, budget net and gross of taxes, currency. Amounts as `float`. |
| `cpv`, `lugar_ejecucion`, `nuts` | `RequiredCommodityClassification`, `RealizedLocation` | |
| `duracion_valor`, `duracion_unidad`, `duracion_meses` | `PlannedPeriod/DurationMeasure` | Units MON, ANN, DAY; `duracion_meses` converts to months. |
| `fecha_inicio`, `fecha_fin` | `PlannedPeriod` | |
| `plazo_fecha`, `plazo_hora`, `plazo_presentacion` | `TenderSubmissionDeadlinePeriod` | Bid deadline; `plazo_presentacion` is a `datetime` in Europe/Madrid time. |
| `procedimiento`, `tramitacion`, `sistema_contratacion`, `forma_presentacion` | `TenderingProcess` | Procedure, urgency, contracting system (framework agreement, dynamic purchasing system), submission method, each with `_nombre`. |
| `sobre_umbral_ue`, `financiacion` | `OverThresholdIndicator`, `FundingProgramCode` | Above EU threshold; funding programmes. |
| `lotes` | `ProcurementProjectLot` | Lots with id, name, budgets, CPV and location. |
| `documentos` | `LegalDocumentReference`, `TechnicalDocumentReference`, `AdditionalDocumentReference`, `GeneralDocument` | `tipo`: pliego_administrativo (administrative specifications), pliego_tecnico (technical specifications), adicional, general; name, URL and hash. |
| `anuncios` | `ValidNoticeInfo` | Published notices with type name, medium and dates. |
| `adjudicaciones` | `TenderResult` | One per awarded lot (or a single one without lots). |
| `fuente` | | Channel name (`perfiles`, `agregadas`) or file name. |

`Adjudicacion` (award): `lote_id`, `resultado` and `resultado_nombre` (awarded, formalised, void,
abandoned...), `fecha` (award date), `adjudicatario` (winner), `adjudicatario_nif`, `importe_sin_impuestos`,
`importe_con_impuestos`, `ofertas_recibidas` (bids received), `ofertas_pyme` (bids from SMEs),
`pyme_adjudicataria` (SME winner), `oferta_mas_baja`, `oferta_mas_alta`, `ofertas_anormalmente_bajas`,
`fecha_formalizacion`, `contrato_id`, `descripcion`.

Whatever the XML does not carry stays `None` or an empty list. Nothing is inferred.

## Code lists

Each element in the feed declares which list it uses (`listURI` attribute), and the versions differ:
status comes from SyndicationContractFolderStatusCode 2.04, procedure from SyndicationTenderingProcessCode
2.07, contracting system from ContractingSystemTypeCode 2.08, contract type from ContractCode 2.08, award
result from TenderResultCode 2.09, notice type from TenderingNoticeTypeCode 2.11, contracting body type and
activity from ContractingAuthorityCode 2.10. `placsp` bundles exactly the lists the feed references,
downloaded from `https://contrataciondelestado.es/codice/cl/`, with Spanish and (where provided) English
names, and resolves each code with the list its element declares. `scripts/actualizar_codelists.py`
regenerates them.

## Data source and reuse conditions

The data is published by the Plataforma de Contratación del Sector Público (Dirección General del Patrimonio
del Estado, Ministry of Finance) as open data for reuse:

- PLACSP open data page: <https://contrataciondelestado.es/wps/portal/DatosAbiertos>. It links to the feeds,
  the historical ZIP archives and the OpenPLACSP tool (EUPL 1.2), and cites as legal framework Law 37/2007 on
  the reuse of public sector information, Royal Decree 4/2010 (National Interoperability Framework) and Royal
  Decree 1495/2011, which implements Law 37/2007 for the State public sector.
- Ministry of Finance, "Licitaciones publicadas en la Plataforma de Contratación del Sector Público":
  <https://www.hacienda.gob.es/es-ES/GobiernoAbierto/Datos%20Abiertos/Paginas/licitaciones_plataforma_contratacion.aspx>.
  It describes the datasets as public information available for reuse covering tenders published since
  1 January 2012.
- Format specification: "Formato de sindicación y reutilización de datos sobre licitaciones publicadas en la
  PLACSP", version 1.3, 5 August 2020:
  <https://www.hacienda.gob.es/Documentacion/Publico/D.G.%20PATRIMONIO/Plataforma_Contratacion/especificacion-sindicacion-1-3.pdf>.
- National catalogue datos.gob.es: dataset "Licitaciones publicadas en los perfiles del contratante ubicados
  en la Plataforma de Contratación del Sector Público, excluyendo los contratos menores" (identifier
  `e05250001-licitaciones-publicadas-en-los-perfiles-del-contratante...`). On 22 November 2026 the portal
  returned HTTP 503, so the catalogue record with the specific licence is still to be checked.

Reuse conditions as published by the data owners (checked on 22 November 2026):

- PLACSP legal notice (<https://contrataciondelestado.es/wps/portal/info/aviso_legal>): total or partial
  reproduction of the portal's contents is authorised provided that the source is expressly cited.
- Ministry of Finance legal notice (<https://www.hacienda.gob.es/es-ES/Paginas/AvisoLegal.aspx>), general
  conditions for the reuse of information, which refer to the permanent ones at
  <https://datos.gob.es/avisolegal>: reuse is allowed for commercial and non-commercial purposes; the meaning
  of the information must not be distorted; the source must be cited, for instance "Origen de los datos:
  Ministerio de Hacienda"; the date of the last update must be stated when the original document includes
  it; no participation, sponsorship or endorsement by the Ministry may be stated or implied; metadata on the
  update date and the applicable reuse conditions must be preserved.

This is not legal advice: check the pages above before publishing a product built on this data. Every record
exported by `placsp` carries `fuente` and `actualizado` so that source and date can be cited.

The data includes the company name and tax id of winning bidders and contact details of public bodies. It is
published under a legal obligation (Law 9/2017 on Public Sector Contracts); the tax ids of sole traders are
personal data and must be handled as such.

## How the feed works and what to keep in mind

- **Two channels.** `perfiles` covers buyer profiles hosted on PLACSP. `agregadas` covers the regional and
  local platforms aggregated into PLACSP (Catalonia, Basque Country, Galicia, Andalusia, Madrid and others).
  Without the second one you lose everything not published directly on PLACSP. Neither includes minor
  contracts.
- **Pagination.** The first page holds the latest updates and links to the previous one with
  `<link rel="next">` (RFC 5005). Entries are ordered by `updated`, newest first, so reading stops once a
  page reaches the requested window.
- **Repeated entries.** Every new notice adds an entry with the same `id`; keep the one with the most recent
  `updated` (`feeds.mas_recientes`, applied by the CLI by default).
- **Cancellations.** Withdrawn tenders appear as `<at:deleted-entry>` (RFC 6721) at the top of the page with
  date and reason (`ANULADA`). `--deleted` exports them.
- **Peninsular time.** Dates and deadlines are in mainland Spain time; `plazo_presentacion` carries the
  Europe/Madrid zone.
- **The aggregated channel is thinner.** On the first page read on 22 November 2026, none of its 421 entries
  carried the contracting body's tax id (they use `ID_OC_PLAT` and sometimes DIR3) and none of its 872
  awards carried `AwardDate` (`fecha` is `None`; 701 carried a formalisation date). On the `perfiles`
  channel all 397 entries carried a tax id and all 255 awards carried a date.
- **Codes outside the list.** Some entries use contract type `999`, absent from ContractCode 2.08:
  `tipo_contrato_nombre` is `None` and the code is kept.
- **Size and time.** A page weighs 5 to 12 MB and holds about 400 entries; the server can take more than a
  minute per page. `--max-pages` bounds the read and `--timeout` the wait.
- **Archives.** The feed's folder also holds yearly (`..._2025.zip`) and monthly (`..._202611.zip`) ZIP files
  with the pages of each period. `placsp parse` reads them.
- **Certificates.** The server presents an FNMT-RCM chain. `requests` with `certifi` validates it; Homebrew's
  `curl` on macOS with the system store did not at the time of writing.

## Example: single bid awards

`examples/ofertas_unicas.py` groups awards by contracting body and counts how many received a single bid,
and how many of those were in procedures open to anyone (open, simplified open, negotiated with publicity,
competitive dialogue, design contest, innovation partnership, tender with negotiation). Contracts based on a
framework agreement or a dynamic purchasing system and procedures without publicity are left out of that
count.

```bash
placsp fetch --since 7d --out tenders.jsonl --awards awards.jsonl
python examples/ofertas_unicas.py awards.jsonl --min 3 --csv summary.csv
```

For a multi-month analysis, download the historical ZIP files and run them through `placsp parse`.

## Related projects

No equivalent library existed on PyPI when this one was written (November 2026). On GitHub there are pieces
with a different focus: [juanfont/codice](https://github.com/juanfont/codice) (CODICE parser in Go that
flattens the ZIP archives to CSV), [pleka-ai/licit](https://github.com/pleka-ai/licit) (hosted API with a
PostgreSQL ETL), [juliogarcia99/placsp-monitor-licitaciones](https://github.com/juliogarcia99/placsp-monitor-licitaciones)
(didactic monitor over the ZIP files with lxml) and several web scrapers. The official OpenPLACSP tool
converts the datasets to spreadsheets.

## Development

```bash
pip install -e ".[dev,parquet]"
pytest
python scripts/actualizar_codelists.py
```

Tests use anonymised sample XML in `tests/fixtures` and never touch the network.

## Licence

MIT. Built by [ChangeTheBlock](https://changetheblock.com) from the PLACSP reader of its internal tender
monitoring agent.
