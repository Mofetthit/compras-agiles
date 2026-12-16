"""Datos de ejemplo para probar el sistema sin ticket ni internet (python src/main.py --demo)."""
from __future__ import annotations

from datetime import timedelta

from compra_agil import ahora_chile, contiene_palabra, texto_busqueda
from precios import BuscadorPrecios, tokens


def _f(horas: float) -> str:
    return (ahora_chile() + timedelta(hours=horas)).strftime("%Y-%m-%dT%H:%M:%S")


def _op(codigo, nombre, organismo, unidad, region, nreg, cierre_h, presupuesto, productos, ofertas=0,
        direccion="", descripcion=""):
    return {
        "codigo": codigo, "nombre": nombre, "descripcion": descripcion,
        "estado": {"codigo": "publicada", "glosa": "Publicada"},
        "fechas": {"fecha_publicacion": _f(-20), "fecha_cierre": _f(cierre_h)},
        "presupuesto": {"tipo_presupuesto": "Disponible", "moneda": "CLP", "monto_disponible_clp": presupuesto},
        "institucion": {"organismo_comprador": organismo, "rut": "69.040.400-K", "unidad_compra": unidad,
                        "region": region, "nombre_region": nreg},
        "entrega": {"direccion_entrega": direccion, "plazo_entrega_dias": 5},
        "resumen": {"total_ofertas_recibidas": ofertas},
        "productos_solicitados": [
            {"codigo_producto": c, "nombre": n, "descripcion": d, "cantidad": q, "unidad_medida": u}
            for c, n, d, q, u in productos],
        "links": {},
    }


OPORTUNIDADES = [
    _op("2741-118-COT26", "Adquisición de tóner para impresoras de oficina", "I. Municipalidad de Illapel",
        "Departamento de Administración", 4, "Región de Coquimbo", 30, 1_150_000,
        [("44103103", "Tóner", "Tóner HP 105A original negro W1105A", 10, "UN"),
         ("44103103", "Tóner", "Tóner HP 58A CF258A original", 3, "UN")],
        ofertas=2, direccion="Constitución 276, Illapel"),
    _op("1057-402-COT26", "Compra de notebooks para oficina de partes", "Servicio de Salud Coquimbo",
        "Subdepartamento de Abastecimiento", 4, "Región de Coquimbo", 52, 1_950_000,
        [("43211503", "Computador portátil", "Notebook Lenovo IdeaPad Slim 3 Intel Core i5 16GB 512GB SSD 15.6", 3, "UN")],
        ofertas=4, direccion="Av. Francisco de Aguirre 795, La Serena"),
    _op("3312-77-COT26", "Servicio de difusión radial campaña de reciclaje", "I. Municipalidad de Salamanca",
        "Dirección de Medio Ambiente", 4, "Región de Coquimbo", 70, 1_500_000,
        [("82101601", "Publicidad radial", "Difusión radial de spot de 30 segundos, 3 frases diarias por 20 días", 60, "UN")],
        ofertas=1),
    _op("5520-91-COT26", "Mouse y teclados para laboratorio de computación", "Liceo Bicentenario de Ovalle",
        "Dirección", 4, "Región de Coquimbo", 9, 420_000,
        [("43211708", "Mouse", "Mouse óptico USB con cable", 20, "UN"),
         ("43211706", "Teclado", "Teclado USB español con cable", 20, "UN")],
        ofertas=6),
    _op("1890-33-COT26", "Impresoras multifuncionales para escuelas", "DAEM Los Vilos",
        "Unidad de Compras DAEM", 4, "Región de Coquimbo", 44, 300_000,
        [("44101501", "Impresora multifuncional", "Impresora multifuncional Epson EcoTank L3250 tinta continua wifi", 2, "UN")],
        ofertas=3),
    _op("4410-12-COT26", "Repuestos computacionales & cables HDMI", "Gobierno Regional de Valparaíso",
        "Departamento de Informática", 5, "Región de Valparaíso", 80, 600_000,
        [("43201803", "Disco duro", "Disco SSD Kingston A400 480GB SATA", 4, "UN"),
         ("26121609", "Cable", "Cable HDMI 3 metros", 10, "UN"),
         ("43201401", "Repuesto", "Placa controladora RAID Adaptec serie 8 para servidor torre", 1, "UN")],
        ofertas=0, direccion="Arlegui 37, Viña del Mar"),
    _op("7781-5-COT26", "Arriendo de vehículo para traslado", "Municipalidad de Canela", "Alcaldía", 4,
        "Región de Coquimbo", 40, 500_000,
        [("78111808", "Arriendo de vehículo", "Arriendo de vehículo con chofer", 1, "UN")]),
]

# Catálogo de ejemplo con precios de tienda CON IVA (referenciales, no reales).
CATALOGO = [
    ("HP 105A (Negro) [W1105A]", 62990),
    ("HP 58A (Negro) [CF258A]", 129990),
    ("HP 58X (Negro) [CF258X]", 219990),
    ("Lenovo IdeaPad Slim 3 15IAH8 [83ER00EVCL] Intel Core i5-12450H / 16 GB RAM / 512 GB SSD / 15.6\" FHD", 499990),
    ("Lenovo IdeaPad Slim 3 15IRU9 Intel Core i5-120U / 8 GB / 512 GB SSD", 459990),
    ("Logitech M90 Mouse óptico USB", 5990),
    ("Genius DX-110 Mouse USB", 4490),
    ("Logitech K120 Teclado USB Español", 9990),
    ("Epson EcoTank L3250 Multifuncional Wi-Fi", 189990),
    ("Epson EcoTank L3210 Multifuncional", 159990),
    ("Kingston A400 480 GB SSD SATA 2.5 [SA400S37/480G]", 32990),
    ("Ugreen Cable HDMI 2.0 4K 3 metros", 8990),
    ("Cable USB-C a HDMI 2 metros", 12990),
]


class ClienteDemo:
    llamadas = 0

    def buscar(self, q, estado="publicada", regiones=None, max_paginas=4):
        self.llamadas += 1
        return [o for o in OPORTUNIDADES if contiene_palabra(texto_busqueda(o), q)]

    def detalle(self, codigo):
        self.llamadas += 1
        return next(o for o in OPORTUNIDADES if o["codigo"] == codigo)


class BuscadorDemo(BuscadorPrecios):
    def _solotodo(self, consulta):
        q = set(tokens(consulta))
        scored = []
        for nombre, precio in CATALOGO:
            overlap = len(q & set(tokens(nombre)))
            if overlap:
                scored.append((overlap, {"nombre": nombre, "precio": precio, "score": overlap,
                                         "url": "https://www.solotodo.cl/search?search=" + consulta.replace(" ", "+")}))
        scored.sort(key=lambda x: -x[0])
        return [s[1] for s in scored[:5]]


def informes_demo() -> dict:
    """Informes de adjuntos de ejemplo (como los que devuelve la IA)."""
    base_alertas = {"visita_terreno": False, "muestras": False, "boleta_garantia": False, "certificaciones": [],
                    "experiencia_previa": False, "instalacion_o_capacitacion": False, "marca_especifica": False}
    return {
        "2741-118-COT26": {"archivos": ["Especificaciones_toner.pdf"], "analisis": {
            "resumen": "Tóner original HP para las impresoras del edificio consistorial. Exigen productos originales "
                       "con sello y entrega en bodega municipal en 5 días hábiles.",
            "productos": [{"nombre": "Tóner HP 105A", "descripcion": "Original W1105A", "cantidad": 10, "unidad": "UN"},
                          {"nombre": "Tóner HP 58A", "descripcion": "Original CF258A", "cantidad": 3, "unidad": "UN"}],
            "requisitos_tecnicos": ["Solo cartuchos originales HP, no alternativos ni remanufacturados"],
            "documentos_a_presentar": ["Cotización firmada", "Ficha técnica de los productos"],
            "plazo_entrega": "5 días hábiles", "lugar_entrega": "Bodega municipal, Constitución 276, Illapel",
            "garantia": "Cambio inmediato ante falla de fábrica",
            "alertas": {**base_alertas, "marca_especifica": True},
            "criterios_evaluacion": "Menor precio", "riesgos": ["Multa de 1% diario por atraso en la entrega"]}},
        "3312-77-COT26": {"archivos": ["TDR_difusion_radial.docx"], "analisis": {
            "resumen": "Difusión radial de una campaña de reciclaje: 3 frases diarias de 30 segundos durante 20 días "
                       "en radio con cobertura comunal. Piden certificado de emisión al final.",
            "productos": [{"nombre": "Spot radial 30 segundos", "descripcion": "3 frases diarias, 20 días",
                           "cantidad": 60, "unidad": "UN"}],
            "requisitos_tecnicos": ["Cobertura en toda la comuna de Salamanca", "Horario entre 7:00 y 20:00"],
            "documentos_a_presentar": ["Certificado de cobertura de la radio", "Pauta de emisión propuesta"],
            "plazo_entrega": "Inicio dentro de 3 días desde la OC", "lugar_entrega": "",
            "garantia": "", "alertas": {**base_alertas, "certificaciones": ["Certificado de emisión firmado"],
                                        "experiencia_previa": True},
            "criterios_evaluacion": "Precio 70%, cobertura 30%",
            "riesgos": ["Exigen experiencia previa con municipios: adjuntar órdenes de compra anteriores"]}},
        "5520-91-COT26": {"archivos": ["Bases_laboratorio.pdf"], "analisis": {
            "resumen": "Mouse y teclados USB para laboratorio de computación. Requieren instalación y prueba en el liceo.",
            "productos": [], "requisitos_tecnicos": ["Teclado con distribución en español (ñ)"],
            "documentos_a_presentar": ["Cotización"], "plazo_entrega": "10 días corridos",
            "lugar_entrega": "Liceo Bicentenario de Ovalle", "garantia": "6 meses",
            "alertas": {**base_alertas, "visita_terreno": True, "instalacion_o_capacitacion": True},
            "criterios_evaluacion": "", "riesgos": ["Visita a terreno obligatoria el día antes del cierre"]}},
    }
