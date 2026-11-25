"""Regenera src/placsp/data/codelists/*.json a partir de las listas genericode oficiales de PLACSP.

Uso:
    python scripts/actualizar_codelists.py            # descarga de contrataciondelestado.es
    python scripts/actualizar_codelists.py --local DIR  # lee los .gc ya descargados en DIR

Las URIs son las que el feed de sindicación referencia en sus atributos listURI (noviembre de 2026),
más TenderingProcessCode-2.08, la versión general de la lista de procedimientos.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from placsp import codelists  # noqa: E402

URIS = [
    "https://contrataciondelestado.es/codice/cl/2.04/SyndicationContractFolderStatusCode-2.04.gc",
    "https://contrataciondelestado.es/codice/cl/2.07/SyndicationTenderingProcessCode-2.07.gc",
    "https://contrataciondelestado.es/codice/cl/2.08/TenderingProcessCode-2.08.gc",
    "https://contrataciondelestado.es/codice/cl/2.08/ContractingSystemTypeCode-2.08.gc",
    "https://contrataciondelestado.es/codice/cl/2.08/ContractCode-2.08.gc",
    "https://contrataciondelestado.es/codice/cl/1.04/ServiceContractCode-1.04.gc",
    "https://contrataciondelestado.es/codice/cl/1.04/GoodsContractCode-1.04.gc",
    "https://contrataciondelestado.es/codice/cl/1.04/WorksContractCode-1.04.gc",
    "https://contrataciondelestado.es/codice/cl/2.02/PatrimonialContractCode-2.02.gc",
    "https://contrataciondelestado.es/codice/cl/2.09/TenderResultCode-2.09.gc",
    "https://contrataciondelestado.es/codice/cl/2.11/TenderingNoticeTypeCode-2.11.gc",
    "https://contrataciondelestado.es/codice/cl/2.08/GeneralContractDocuments-2.08.gc",
    "https://contrataciondelestado.es/codice/cl/2.11/TenderingDocumentTypeCode-2.11.gc",
    "https://contrataciondelestado.es/codice/cl/2.10/ContractingAuthorityCode-2.10.gc",
    "https://contrataciondelestado.es/codice/cl/2.10/ContractingAuthorityActivityCode-2.10.gc",
    "https://contrataciondelestado.es/codice/cl/1.04/DiligenceTypeCode-1.04.gc",
    "https://contrataciondelestado.es/codice/cl/1.04/TenderDeliveryCode-1.04.gc",
    "https://contrataciondelestado.es/codice/cl/1.04/TenderPresentationCode-1.04.gc",
    "https://contrataciondelestado.es/codice/cl/2.08/FundingProgramCode-2.08.gc",
    "https://contrataciondelestado.es/codice/cl/2.08/ProcurementNationalLegislationCode-2.08.gc",
]

DESTINO = Path(__file__).resolve().parents[1] / "src" / "placsp" / "data" / "codelists"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--local", type=Path, help="carpeta con los .gc ya descargados (nombre de fichero igual al de la URI)")
    args = parser.parse_args()
    DESTINO.mkdir(parents=True, exist_ok=True)
    for uri in URIS:
        fichero = uri.rsplit("/", 1)[1]
        if args.local:
            lista = codelists.leer_genericode((args.local / fichero).read_bytes(), uri=uri)
        else:
            lista = codelists.descargar(uri)
        datos = lista.a_dict()
        datos["descargado"] = date.today().isoformat()
        salida = DESTINO / f"{lista.nombre}.json"
        salida.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"{lista.nombre:40} v{lista.version:6} {len(lista):4} códigos -> {salida.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
