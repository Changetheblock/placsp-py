"""Modelo tipado de una licitación CODICE tal y como la publica el feed de PLACSP, y su lectura desde XML.

Cada entrada `<entry>` del feed contiene un `cac-place-ext:ContractFolderStatus` con el expediente, el órgano,
el objeto del contrato, los lotes, las condiciones, los documentos y, cuando procede, los resultados
(`cac:TenderResult`, uno por lote adjudicado). Aquí se convierte en dataclasses con los códigos acompañados
de su nombre oficial. Lo que el XML no trae queda a None o lista vacía: nada se inventa.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Optional
from xml.etree.ElementTree import Element

from . import codelists
from ._xml import (ATOM, atributo, booleano, buscar, buscar_todos, entero, fecha, leer_fecha_hora,
                   leer_numero, numero, texto, textos)

__all__ = [
    "Organo", "Lote", "Documento", "Anuncio", "Adjudicacion", "Licitacion", "EntradaEliminada",
    "parse_entry", "parse_deleted_entry", "leer_numero", "ZONA_HORARIA",
]

try:
    from zoneinfo import ZoneInfo
    ZONA_HORARIA = ZoneInfo("Europe/Madrid")
except Exception:  # sin base de datos de zonas horarias: hora peninsular fija de invierno
    from datetime import timedelta, timezone
    ZONA_HORARIA = timezone(timedelta(hours=1))

DIAS_POR_MES = 365.25 / 12


@dataclass
class Organo:
    """Órgano de contratación (`cac-place-ext:LocatedContractingParty`)."""
    nombre: Optional[str] = None
    nif: Optional[str] = None
    dir3: Optional[str] = None
    id_plataforma: Optional[str] = None      # esquema ID_PLATAFORMA (perfiles alojados en PLACSP)
    id_oc_plataforma: Optional[str] = None   # esquema ID_OC_PLAT (plataformas agregadas, que no publican NIF)
    tipo: Optional[str] = None               # ContractingAuthorityCode
    tipo_nombre: Optional[str] = None
    actividad: Optional[str] = None          # ContractingAuthorityActivityCode
    actividad_nombre: Optional[str] = None
    ciudad: Optional[str] = None
    codigo_postal: Optional[str] = None
    direccion: Optional[str] = None
    pais: Optional[str] = None
    perfil_url: Optional[str] = None         # BuyerProfileURIID
    web: Optional[str] = None
    email: Optional[str] = None
    telefono: Optional[str] = None
    jerarquia: list[str] = field(default_factory=list)   # entidades matriz, de la más cercana a la raíz


@dataclass
class Lote:
    """Lote (`cac:ProcurementProjectLot`)."""
    id: str
    nombre: Optional[str] = None
    presupuesto_sin_impuestos: Optional[float] = None
    presupuesto_con_impuestos: Optional[float] = None
    cpv: list[str] = field(default_factory=list)
    lugar_ejecucion: Optional[str] = None
    nuts: Optional[str] = None


@dataclass
class Documento:
    """Documento enlazado. `tipo`: pliego_administrativo, pliego_tecnico, adicional o general."""
    tipo: str
    nombre: Optional[str] = None
    url: Optional[str] = None
    hash: Optional[str] = None
    codigo_tipo: Optional[str] = None        # DocumentTypeCode, en los documentos generales
    codigo_tipo_nombre: Optional[str] = None


@dataclass
class Anuncio:
    """Anuncio publicado (`cac-place-ext:ValidNoticeInfo`) y sus fechas de publicación."""
    tipo: str                                # TenderingNoticeTypeCode
    tipo_nombre: Optional[str] = None
    medio: Optional[str] = None
    fechas: list[date] = field(default_factory=list)


@dataclass
class Adjudicacion:
    """Resultado de la licitación o de un lote (`cac:TenderResult`)."""
    lote_id: Optional[str] = None
    resultado: Optional[str] = None          # TenderResultCode
    resultado_nombre: Optional[str] = None
    fecha: Optional[date] = None
    adjudicatario: Optional[str] = None
    adjudicatario_nif: Optional[str] = None
    nacionalidad_adjudicatario: Optional[str] = None
    importe_sin_impuestos: Optional[float] = None
    importe_con_impuestos: Optional[float] = None
    ofertas_recibidas: Optional[int] = None
    ofertas_pyme: Optional[int] = None
    pyme_adjudicataria: Optional[bool] = None
    oferta_mas_baja: Optional[float] = None
    oferta_mas_alta: Optional[float] = None
    ofertas_anormalmente_bajas: Optional[bool] = None
    fecha_formalizacion: Optional[date] = None
    contrato_id: Optional[str] = None
    descripcion: Optional[str] = None


@dataclass
class Licitacion:
    """Una entrada del feed: la foto de un expediente en el momento de su última actualización."""
    id: str
    titulo: Optional[str] = None
    enlace: Optional[str] = None
    resumen: Optional[str] = None
    actualizado: Optional[datetime] = None
    expediente: Optional[str] = None
    estado: Optional[str] = None             # SyndicationContractFolderStatusCode: PRE, PUB, EV, ADJ, RES, ANUL
    estado_nombre: Optional[str] = None
    uuid_ted: Optional[str] = None
    organo: Optional[Organo] = None
    objeto: Optional[str] = None
    tipo_contrato: Optional[str] = None      # ContractCode
    tipo_contrato_nombre: Optional[str] = None
    subtipo_contrato: Optional[str] = None
    subtipo_contrato_nombre: Optional[str] = None
    valor_estimado: Optional[float] = None
    presupuesto_sin_impuestos: Optional[float] = None
    presupuesto_con_impuestos: Optional[float] = None
    moneda: Optional[str] = None
    cpv: list[str] = field(default_factory=list)
    lugar_ejecucion: Optional[str] = None
    nuts: Optional[str] = None
    duracion_valor: Optional[float] = None
    duracion_unidad: Optional[str] = None    # MON, DAY, ANN, WEE
    fecha_inicio: Optional[date] = None
    fecha_fin: Optional[date] = None
    plazo_fecha: Optional[date] = None       # TenderSubmissionDeadlinePeriod
    plazo_hora: Optional[time] = None
    procedimiento: Optional[str] = None      # SyndicationTenderingProcessCode
    procedimiento_nombre: Optional[str] = None
    tramitacion: Optional[str] = None        # DiligenceTypeCode: ordinaria, urgente, emergencia
    tramitacion_nombre: Optional[str] = None
    sistema_contratacion: Optional[str] = None   # ContractingSystemTypeCode
    sistema_contratacion_nombre: Optional[str] = None
    forma_presentacion: Optional[str] = None     # TenderDeliveryCode
    forma_presentacion_nombre: Optional[str] = None
    sobre_umbral_ue: Optional[bool] = None
    financiacion: list[str] = field(default_factory=list)   # FundingProgramCode
    lotes: list[Lote] = field(default_factory=list)
    documentos: list[Documento] = field(default_factory=list)
    anuncios: list[Anuncio] = field(default_factory=list)
    adjudicaciones: list[Adjudicacion] = field(default_factory=list)
    fuente: Optional[str] = None             # nombre del canal o fichero de origen

    @property
    def plazo_presentacion(self) -> Optional[datetime]:
        """Fin del plazo de presentación como fecha y hora en hora peninsular (Europe/Madrid).
        Si el feed solo da la fecha, se toma el inicio de ese día."""
        if self.plazo_fecha is None:
            return None
        return datetime.combine(self.plazo_fecha, self.plazo_hora or time(0, 0), tzinfo=ZONA_HORARIA)

    @property
    def duracion_meses(self) -> Optional[float]:
        """Duración convertida a meses (DAY y WEE con 30,44 días por mes). None si no hay dato."""
        if self.duracion_valor is None or not self.duracion_unidad:
            return None
        unidad = self.duracion_unidad.upper()
        if unidad == "MON":
            return float(self.duracion_valor)
        if unidad == "ANN":
            return float(self.duracion_valor) * 12
        if unidad == "DAY":
            return float(self.duracion_valor) / DIAS_POR_MES
        if unidad == "WEE":
            return float(self.duracion_valor) * 7 / DIAS_POR_MES
        return None


@dataclass
class EntradaEliminada:
    """Licitación retirada del feed (`at:deleted-entry`, RFC 6721). `motivo` suele ser ANULADA."""
    ref: str
    cuando: Optional[datetime] = None
    motivo: Optional[str] = None


# --- lectura ---------------------------------------------------------------------------------------

def _codigo(el: Optional[Element], ruta: str, lista_por_defecto: str) -> tuple[Optional[str], Optional[str]]:
    """Código y nombre oficial. Usa la lista que el propio elemento declara en listURI si la tenemos
    empaquetada; si no, la lista por defecto."""
    nodo = buscar(el, ruta)
    if nodo is None:
        return None, None
    codigo = texto(nodo)
    if codigo is None:
        return None, None
    lista = codelists.por_uri(nodo.get("listURI")) or codelists.get(lista_por_defecto)
    return codigo, lista.nombre_de(codigo) or _limpio(nodo.get("name"))


def _limpio(valor: Optional[str]) -> Optional[str]:
    if not valor:
        return None
    valor = " ".join(valor.split())
    return valor or None


def _id_por_esquema(el: Optional[Element], esquema: str) -> Optional[str]:
    for nodo in buscar_todos(el, "cac:PartyIdentification/cbc:ID"):
        if (nodo.get("schemeName") or "").upper() == esquema:
            return texto(nodo)
    return None


def _organo(cfs: Element) -> Optional[Organo]:
    lcp = buscar(cfs, "cac-place-ext:LocatedContractingParty")
    if lcp is None:
        return None
    party = buscar(lcp, "cac:Party")
    tipo, tipo_nombre = _codigo(lcp, "cbc:ContractingPartyTypeCode", "ContractingAuthorityCode")
    actividad, actividad_nombre = _codigo(lcp, "cbc:ActivityCode", "ContractingAuthorityActivityCode")
    jerarquia = []
    padre = buscar(lcp, "cac-place-ext:ParentLocatedParty")
    while padre is not None:
        nombre = texto(padre, "cac:PartyName/cbc:Name")
        if nombre:
            jerarquia.append(nombre)
        padre = buscar(padre, "cac-place-ext:ParentLocatedParty")
    return Organo(
        nombre=texto(party, "cac:PartyName/cbc:Name"),
        nif=_id_por_esquema(party, "NIF"),
        dir3=_id_por_esquema(party, "DIR3"),
        id_plataforma=_id_por_esquema(party, "ID_PLATAFORMA"),
        id_oc_plataforma=_id_por_esquema(party, "ID_OC_PLAT"),
        tipo=tipo, tipo_nombre=tipo_nombre,
        actividad=actividad, actividad_nombre=actividad_nombre,
        ciudad=texto(party, "cac:PostalAddress/cbc:CityName"),
        codigo_postal=texto(party, "cac:PostalAddress/cbc:PostalZone"),
        direccion=texto(party, "cac:PostalAddress/cac:AddressLine/cbc:Line"),
        pais=texto(party, "cac:PostalAddress/cac:Country/cbc:IdentificationCode"),
        perfil_url=texto(lcp, "cbc:BuyerProfileURIID"),
        web=texto(party, "cbc:WebsiteURI"),
        email=texto(party, "cac:Contact/cbc:ElectronicMail"),
        telefono=texto(party, "cac:Contact/cbc:Telephone"),
        jerarquia=jerarquia,
    )


def _lote(nodo: Element) -> Lote:
    proyecto = buscar(nodo, "cac:ProcurementProject")
    return Lote(
        id=texto(nodo, "cbc:ID") or "",
        nombre=texto(proyecto, "cbc:Name"),
        presupuesto_sin_impuestos=numero(proyecto, "cac:BudgetAmount/cbc:TaxExclusiveAmount"),
        presupuesto_con_impuestos=numero(proyecto, "cac:BudgetAmount/cbc:TotalAmount"),
        cpv=textos(proyecto, "cac:RequiredCommodityClassification/cbc:ItemClassificationCode"),
        lugar_ejecucion=texto(proyecto, "cac:RealizedLocation/cbc:CountrySubentity"),
        nuts=texto(proyecto, "cac:RealizedLocation/cbc:CountrySubentityCode"),
    )


def _documento(nodo: Element, tipo: str) -> Optional[Documento]:
    referencia = buscar(nodo, "cac:Attachment/cac:ExternalReference")
    url = texto(referencia, "cbc:URI")
    nombre = texto(referencia, "cbc:FileName") or texto(nodo, "cbc:ID")
    if not url and not nombre:
        return None
    codigo_tipo, codigo_tipo_nombre = _codigo(nodo, "cbc:DocumentTypeCode", "GeneralContractDocuments")
    return Documento(tipo=tipo, nombre=nombre, url=url, hash=texto(referencia, "cbc:DocumentHash"),
                     codigo_tipo=codigo_tipo, codigo_tipo_nombre=codigo_tipo_nombre)


def _documentos(cfs: Element) -> list[Documento]:
    rutas = [
        ("cac:LegalDocumentReference", "pliego_administrativo"),
        ("cac:TechnicalDocumentReference", "pliego_tecnico"),
        ("cac:AdditionalDocumentReference", "adicional"),
        ("cac-place-ext:GeneralDocument/cac-place-ext:GeneralDocumentDocumentReference", "general"),
    ]
    documentos = []
    for ruta, tipo in rutas:
        for nodo in buscar_todos(cfs, ruta):
            doc = _documento(nodo, tipo)
            if doc:
                documentos.append(doc)
    return documentos


def _anuncios(cfs: Element) -> list[Anuncio]:
    anuncios = []
    for nodo in buscar_todos(cfs, "cac-place-ext:ValidNoticeInfo"):
        tipo, tipo_nombre = _codigo(nodo, "cbc-place-ext:NoticeTypeCode", "TenderingNoticeTypeCode")
        if not tipo:
            continue
        estado = buscar(nodo, "cac-place-ext:AdditionalPublicationStatus")
        fechas = [f for f in (fecha(ref, "cbc:IssueDate") for ref in
                              buscar_todos(estado, "cac-place-ext:AdditionalPublicationDocumentReference")) if f]
        anuncios.append(Anuncio(tipo=tipo, tipo_nombre=tipo_nombre,
                                medio=texto(estado, "cbc-place-ext:PublicationMediaName"), fechas=fechas))
    return anuncios


def _adjudicacion(nodo: Element) -> Adjudicacion:
    resultado, resultado_nombre = _codigo(nodo, "cbc:ResultCode", "TenderResultCode")
    ganador = buscar(nodo, "cac:WinningParty")
    proyecto = buscar(nodo, "cac:AwardedTenderedProject")
    return Adjudicacion(
        lote_id=texto(proyecto, "cbc:ProcurementProjectLotID"),
        resultado=resultado, resultado_nombre=resultado_nombre,
        fecha=fecha(nodo, "cbc:AwardDate"),
        adjudicatario=texto(ganador, "cac:PartyName/cbc:Name"),
        adjudicatario_nif=_id_por_esquema(ganador, "NIF"),
        nacionalidad_adjudicatario=texto(nodo, "cbc:AwardedOwnerNationalityCode"),
        importe_sin_impuestos=numero(proyecto, "cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount"),
        importe_con_impuestos=numero(proyecto, "cac:LegalMonetaryTotal/cbc:PayableAmount"),
        ofertas_recibidas=entero(nodo, "cbc:ReceivedTenderQuantity"),
        ofertas_pyme=entero(nodo, "cbc:SMEsReceivedTenderQuantity"),
        pyme_adjudicataria=booleano(nodo, "cbc:SMEAwardedIndicator"),
        oferta_mas_baja=numero(nodo, "cbc:LowerTenderAmount"),
        oferta_mas_alta=numero(nodo, "cbc:HigherTenderAmount"),
        ofertas_anormalmente_bajas=booleano(nodo, "cbc:AbnormallyLowTendersIndicator"),
        fecha_formalizacion=fecha(nodo, "cac:Contract/cbc:IssueDate"),
        contrato_id=texto(nodo, "cac:Contract/cbc:ID"),
        descripcion=_limpio(texto(nodo, "cbc:Description")),
    )


def _hora(valor: Optional[str]) -> Optional[time]:
    if not valor:
        return None
    try:
        return time.fromisoformat(valor.strip())
    except ValueError:
        return None


def parse_entry(entry: Element, fuente: Optional[str] = None) -> Licitacion:
    """Convierte un `<entry>` ATOM del feed de PLACSP en una `Licitacion`."""
    enlace = entry.find(f"{ATOM}link")
    lic = Licitacion(
        id=texto(entry, f"{ATOM}id") or "",
        titulo=_limpio(texto(entry, f"{ATOM}title")),
        enlace=enlace.get("href") if enlace is not None else None,
        resumen=_limpio(texto(entry, f"{ATOM}summary")),
        actualizado=leer_fecha_hora(texto(entry, f"{ATOM}updated")),
        fuente=fuente,
    )
    cfs = buscar(entry, "cac-place-ext:ContractFolderStatus")
    if cfs is None:
        return lic

    lic.expediente = texto(cfs, "cbc:ContractFolderID")
    lic.estado, lic.estado_nombre = _codigo(cfs, "cbc-place-ext:ContractFolderStatusCode",
                                            "SyndicationContractFolderStatusCode")
    for uuid in buscar_todos(cfs, "cbc:UUID"):
        if (uuid.get("schemeName") or "").upper() == "TED":
            lic.uuid_ted = texto(uuid)
    lic.organo = _organo(cfs)

    proyecto = buscar(cfs, "cac:ProcurementProject")
    if proyecto is not None:
        lic.objeto = _limpio(texto(proyecto, "cbc:Name"))
        lic.tipo_contrato, lic.tipo_contrato_nombre = _codigo(proyecto, "cbc:TypeCode", "ContractCode")
        lic.subtipo_contrato, lic.subtipo_contrato_nombre = _codigo(proyecto, "cbc:SubTypeCode", "ServiceContractCode")
        presupuesto = buscar(proyecto, "cac:BudgetAmount")
        lic.valor_estimado = numero(presupuesto, "cbc:EstimatedOverallContractAmount")
        lic.presupuesto_sin_impuestos = numero(presupuesto, "cbc:TaxExclusiveAmount")
        lic.presupuesto_con_impuestos = numero(presupuesto, "cbc:TotalAmount")
        for ruta in ("cbc:EstimatedOverallContractAmount", "cbc:TaxExclusiveAmount", "cbc:TotalAmount"):
            moneda = atributo(presupuesto, ruta, "currencyID")
            if moneda:
                lic.moneda = moneda
                break
        lic.cpv = textos(proyecto, "cac:RequiredCommodityClassification/cbc:ItemClassificationCode")
        lic.lugar_ejecucion = texto(proyecto, "cac:RealizedLocation/cbc:CountrySubentity")
        lic.nuts = texto(proyecto, "cac:RealizedLocation/cbc:CountrySubentityCode")
        periodo = buscar(proyecto, "cac:PlannedPeriod")
        lic.duracion_valor = numero(periodo, "cbc:DurationMeasure")
        lic.duracion_unidad = atributo(periodo, "cbc:DurationMeasure", "unitCode")
        lic.fecha_inicio = fecha(periodo, "cbc:StartDate")
        lic.fecha_fin = fecha(periodo, "cbc:EndDate")

    lic.lotes = [_lote(n) for n in buscar_todos(cfs, "cac:ProcurementProjectLot")]

    terminos = buscar(cfs, "cac:TenderingTerms")
    lic.financiacion = textos(terminos, "cbc:FundingProgramCode")

    proceso = buscar(cfs, "cac:TenderingProcess")
    if proceso is not None:
        lic.procedimiento, lic.procedimiento_nombre = _codigo(proceso, "cbc:ProcedureCode", "SyndicationTenderingProcessCode")
        lic.tramitacion, lic.tramitacion_nombre = _codigo(proceso, "cbc:UrgencyCode", "DiligenceTypeCode")
        lic.sistema_contratacion, lic.sistema_contratacion_nombre = _codigo(
            proceso, "cbc:ContractingSystemCode", "ContractingSystemTypeCode")
        lic.forma_presentacion, lic.forma_presentacion_nombre = _codigo(
            proceso, "cbc:SubmissionMethodCode", "TenderDeliveryCode")
        lic.sobre_umbral_ue = booleano(proceso, "cbc:OverThresholdIndicator")
        plazo = buscar(proceso, "cac:TenderSubmissionDeadlinePeriod")
        lic.plazo_fecha = fecha(plazo, "cbc:EndDate")
        lic.plazo_hora = _hora(texto(plazo, "cbc:EndTime"))

    lic.documentos = _documentos(cfs)
    lic.anuncios = _anuncios(cfs)
    lic.adjudicaciones = [_adjudicacion(n) for n in buscar_todos(cfs, ".//cac:TenderResult")]
    return lic


def parse_deleted_entry(nodo: Element) -> EntradaEliminada:
    """Convierte un `<at:deleted-entry>` en `EntradaEliminada`."""
    comentario = buscar(nodo, "at:comment")
    return EntradaEliminada(
        ref=nodo.get("ref") or "",
        cuando=leer_fecha_hora(nodo.get("when")),
        motivo=(comentario.get("type") if comentario is not None else None) or texto(comentario),
    )
