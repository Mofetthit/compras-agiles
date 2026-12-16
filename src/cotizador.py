"""Cálculo de precios de venta, flete, IVA, márgenes y comparación con presupuesto."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

from precios import Precio

ESTADOS = {
    "lista": "Lista para ofertar",
    "verificar": "Ofertar (verificar productos)",
    "revisar": "Revisar a mano",
    "no_conviene": "No conviene",
}


@dataclass
class Linea:
    codigo_producto: str
    nombre_solicitado: str
    descripcion_solicitada: str
    cantidad: float
    unidad: str
    precio: Precio
    precio_unit_neto: int = 0
    total_neto: int = 0
    costo_total_neto: float = 0.0


@dataclass
class Cotizacion:
    lineas: list[Linea]
    margen_aplicado_pct: float = 0.0
    margen_real_sobre_venta_pct: float = 0.0
    neto_productos: int = 0
    despacho: int = 0
    iva: int = 0
    total: int = 0
    costo_total: int = 0
    utilidad: int = 0
    presupuesto: int | None = None
    holgura_presupuesto: int | None = None
    margen_maximo_en_presupuesto_pct: float | None = None
    estado: str = "revisar"
    motivos: list[str] = field(default_factory=list)
    completa: bool = False

    def to_dict(self) -> dict:
        d = asdict(self)
        d["estado_glosa"] = ESTADOS.get(self.estado, self.estado)
        return d


def _precio_desde_costo(costo: float, margen: float, modo: str) -> int:
    if modo == "sobre_venta":
        margen = min(margen, 0.95)
        return math.ceil(costo / (1 - margen))
    return math.ceil(costo * (1 + margen))


def _margen_para_neto(costo_productos: float, neto_objetivo: float, modo: str) -> float:
    if costo_productos <= 0:
        return 0.0
    if modo == "sobre_venta":
        return 1 - costo_productos / neto_objetivo if neto_objetivo > 0 else -1
    return neto_objetivo / costo_productos - 1


def calcular(lineas: list[Linea], region: int | None, presupuesto: float | None, cfg: dict) -> Cotizacion:
    m_cfg = cfg["margenes"]
    modo = m_cfg.get("modo", "sobre_costo")
    objetivo = m_cfg.get("objetivo_pct", 20) / 100
    minimo = m_cfg.get("minimo_pct", 8) / 100
    iva_pct = m_cfg.get("iva_pct", 19) / 100

    cot = Cotizacion(lineas=lineas)
    cot.presupuesto = int(presupuesto) if presupuesto else None

    sin_precio = [l for l in lineas if l.precio.fuente == "sin_precio"]
    bajas = [l for l in lineas if l.precio.fuente != "sin_precio" and l.precio.confianza == "baja"]
    medias = [l for l in lineas if l.precio.confianza == "media"]
    cot.completa = not sin_precio and bool(lineas)

    # Flete: solo si hay al menos un producto físico.
    hay_fisicos = any(not l.precio.es_servicio for l in lineas)
    cobra_serv = cfg["flete"].get("cobrar_flete_en_servicios", False)
    if hay_fisicos or cobra_serv:
        tabla = {int(k): v for k, v in (cfg["flete"].get("por_region") or {}).items()}
        cot.despacho = int(tabla.get(int(region or 0), max(tabla.values()) if tabla else 0))

    costo_productos = sum(l.precio.costo_neto * l.cantidad for l in lineas if l.precio.fuente != "sin_precio")

    def aplicar(margen: float):
        neto = 0
        for l in lineas:
            if l.precio.fuente == "sin_precio":
                l.precio_unit_neto = l.total_neto = 0
                continue
            l.precio_unit_neto = _precio_desde_costo(l.precio.costo_neto, margen, modo)
            l.total_neto = int(round(l.precio_unit_neto * l.cantidad))
            l.costo_total_neto = round(l.precio.costo_neto * l.cantidad, 2)
            neto += l.total_neto
        cot.neto_productos = neto
        cot.iva = int(round((neto + cot.despacho) * iva_pct))
        cot.total = neto + cot.despacho + cot.iva
        cot.costo_total = int(round(costo_productos + cot.despacho))
        cot.utilidad = int(round(neto - costo_productos))
        cot.margen_aplicado_pct = round(margen * 100, 1)
        cot.margen_real_sobre_venta_pct = round(100 * cot.utilidad / neto, 1) if neto else 0.0

    aplicar(objetivo)

    if cot.presupuesto and costo_productos > 0:
        neto_max = cot.presupuesto / (1 + iva_pct) - cot.despacho
        # Redondeos hacia arriba por línea: dejamos 0,3% de margen de seguridad.
        m_max = _margen_para_neto(costo_productos, neto_max * 0.997, modo)
        cot.margen_maximo_en_presupuesto_pct = round(m_max * 100, 1)
        if cot.total > cot.presupuesto and m_cfg.get("ajustar_a_presupuesto", True) and m_max >= minimo:
            aplicar(math.floor(m_max * 1000) / 1000)
            cot.motivos.append(f"Margen ajustado de {objetivo*100:.0f}% a {cot.margen_aplicado_pct}% para caber en el presupuesto.")
        cot.holgura_presupuesto = cot.presupuesto - cot.total

    # Estado
    if sin_precio:
        cot.estado = "revisar"
        cot.motivos.append(f"{len(sin_precio)} producto(s) sin precio encontrado.")
    if bajas:
        cot.estado = "revisar"
        cot.motivos.append(f"{len(bajas)} producto(s) con coincidencia baja: revisar que sea el producto correcto.")
    if cot.presupuesto and cot.completa and cot.margen_maximo_en_presupuesto_pct is not None \
            and cot.margen_maximo_en_presupuesto_pct < minimo * 100:
        cot.estado = "no_conviene"
        cot.motivos.append(
            f"El presupuesto (${cot.presupuesto:,.0f}) solo permite margen de "
            f"{cot.margen_maximo_en_presupuesto_pct}% (mínimo {minimo*100:.0f}%).".replace(",", "."))
    elif not sin_precio and not bajas:
        cot.estado = "verificar" if medias else "lista"
        if medias:
            cot.motivos.append(f"{len(medias)} producto(s) con coincidencia media: confirmar modelo.")
    if cot.completa and cot.holgura_presupuesto is not None and cot.holgura_presupuesto < 0 \
            and cot.estado != "no_conviene":
        cot.estado = "revisar"
        cot.motivos.append("La oferta supera el presupuesto informado.")
    if not cot.presupuesto:
        cot.motivos.append("La compra no informa presupuesto.")
    return cot
