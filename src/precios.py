"""Búsqueda automática de costos para cada producto solicitado.

Fuentes, en orden:
  1. Tarifas propias (config.yaml) — servicios como publicidad radial o soporte.
  2. Solotodo (publicapi.solotodo.com) — comparador chileno de precios de
     tecnología: reúne PC Factory, SP Digital, Paris, Falabella y otras.
     No requiere clave.

Cada resultado trae una "confianza" (alta/media/baja) que mide cuánto se
parece el producto encontrado al pedido. Lo de confianza baja se marca para
revisión y no entra a la cotización automática.
"""
from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field

import requests

from compra_agil import contiene_palabra, normalizar

log = logging.getLogger(__name__)

SOLOTODO_API = "https://publicapi.solotodo.com/products/browse/"
SOLOTODO_PRODUCTO = "https://www.solotodo.cl/products/{id}-{slug}"

STOPWORDS = set("""
a al algun alguna con de del el en entre es esta este la las lo los o para por que se segun sin
su sus un una uno unos unas y e u tipo marca modelo similar equivalente superior calidad
unidad unidades und un. c/u cada cantidad requerido requiere requieren solicita solicitado
adjunto adjunta especificaciones tecnicas tecnica caracteristicas detalle detalles ver bases
producto productos item items articulo articulos necesario favor incluir incluye debe deben
nuevo nueva nuevos nuevas referencia ref aprox aproximadamente minimo maximo mas menos
compra agil cotizar cotizacion oferta entregar entrega despacho color colores
""".split())


@dataclass
class Precio:
    fuente: str                     # "solotodo" | "tarifa_propia" | "sin_precio"
    producto: str = ""              # nombre del producto encontrado
    precio_publicado: float = 0.0   # precio en tienda (con IVA si aplica)
    costo_neto: float = 0.0         # costo neto unitario (sin IVA, con colchón)
    confianza: str = "baja"         # alta | media | baja
    url: str = ""
    es_servicio: bool = False
    alternativas: list = field(default_factory=list)
    consulta: str = ""


UNIDADES = r"(gb|tb|mb|ghz|mhz|hz|w|mah|ml|mm|cm|mts|metros|m|pulgadas|pulg|mp|ppm)"
RE_CAPACIDAD = re.compile(r"^\d+(?:[.,]\d+)?" + UNIDADES + r"$")


def tokens(texto: str) -> list[str]:
    t = normalizar(texto)
    t = t.replace('"', " pulgadas ")
    t = re.sub(r"(\d+(?:[.,]\d+)?)\s+" + UNIDADES + r"\b", r"\1\2", t)  # "16 GB" -> "16gb"
    t = re.sub(r"[^a-z0-9ñ\-\.]+", " ", t)
    out = []
    for w in t.split():
        w = w.strip(".-")
        if len(w) < 2 or w in STOPWORDS:
            continue
        out.append(w)
    return out


def es_codigo(tok: str) -> bool:
    """Tokens con letras y números (modelos/códigos: 105a, w1105a, i5-1235u)."""
    if RE_CAPACIDAD.match(tok):  # 16gb, 512gb, 3m: son especificaciones, no modelos
        return False
    return bool(re.search(r"\d", tok)) and bool(re.search(r"[a-z]", tok)) and len(tok) >= 3


def armar_consulta(nombre: str, descripcion: str, max_tokens: int = 7) -> str:
    """Prioriza la descripción del comprador (suele traer marca/modelo)."""
    base = tokens(descripcion) or tokens(nombre)
    codigos = [t for t in base if es_codigo(t)]
    resto = [t for t in base if not es_codigo(t)]
    elegidos: list[str] = []
    for t in codigos + resto:
        if t not in elegidos:
            elegidos.append(t)
        if len(elegidos) >= max_tokens:
            break
    return " ".join(elegidos)


def confianza(pedido: str, encontrado: str) -> tuple[str, float]:
    req = tokens(pedido)[:10]
    if not req:
        return "baja", 0.0
    prod = set(tokens(encontrado))
    prod_txt = " " + " ".join(prod) + " "
    codigos = [t for t in req if es_codigo(t)]
    cod_ok = [c for c in codigos if c in prod or c.replace("-", "") in prod_txt.replace("-", "")]
    comunes = [t for t in req if t in prod]
    ratio = len(set(comunes)) / len(set(req))
    if codigos and cod_ok:
        nivel = "alta"
    elif codigos and not cod_ok:
        nivel = "baja" if ratio < 0.5 else "media"
    elif ratio >= 0.6:
        nivel = "alta"
    elif ratio >= 0.35:
        nivel = "media"
    else:
        nivel = "baja"
    return nivel, round(ratio, 2)


class BuscadorPrecios:
    def __init__(self, cfg_precios: dict, iva_pct: float = 19, sesion: requests.Session | None = None):
        self.cfg = cfg_precios
        self.iva = iva_pct / 100
        self.s = sesion or requests.Session()
        self.s.headers.setdefault("User-Agent", "MFT-ComprasAgiles/1.0 (+cotizador)")
        self._cache: dict[str, list] = {}

    # -- costo neto ---------------------------------------------------------
    def _a_neto(self, precio: float) -> float:
        neto = precio / (1 + self.iva) if self.cfg.get("precios_tienda_incluyen_iva", True) else precio
        return round(neto * (1 + self.cfg.get("colchon_costo_pct", 0) / 100), 2)

    # -- tarifas propias ----------------------------------------------------
    def tarifa_propia(self, nombre: str, descripcion: str) -> Precio | None:
        texto = f"{nombre} {descripcion}"
        for t in self.cfg.get("tarifas_propias") or []:
            if any(contiene_palabra(texto, p) for p in t.get("palabras", [])):
                return Precio(fuente="tarifa_propia", producto=t.get("descripcion", nombre),
                              precio_publicado=float(t["costo_neto"]), costo_neto=float(t["costo_neto"]),
                              confianza="alta", es_servicio=True)
        return None

    # -- Solotodo -----------------------------------------------------------
    def _solotodo(self, consulta: str) -> list[dict]:
        if consulta in self._cache:
            return self._cache[consulta]
        params = {"search": consulta, "countries": 1,
                  "page_size": self.cfg.get("resultados_por_busqueda", 5)}
        resultados: list[dict] = []
        for intento in range(3):
            try:
                time.sleep(0.5)
                r = self.s.get(SOLOTODO_API, params=params, timeout=30)
                if r.status_code == 200:
                    resultados = self._parse_solotodo(r.json())
                    break
                log.warning("Solotodo HTTP %s para '%s'", r.status_code, consulta)
                if r.status_code < 500 and r.status_code != 429:
                    break
            except requests.RequestException as e:
                log.warning("Solotodo error de red: %s", e.__class__.__name__)
            time.sleep(2 * (intento + 1))
        self._cache[consulta] = resultados
        return resultados

    def _parse_solotodo(self, data: dict) -> list[dict]:
        out = []
        for res in data.get("results") or []:
            for entry in res.get("product_entries") or []:
                prod = entry.get("product") or {}
                meta = entry.get("metadata") or {}
                precio = None
                for ppc in meta.get("prices_per_currency") or []:
                    cur = str(ppc.get("currency", ""))
                    cur_id = re.findall(r"\d+", cur)
                    if cur_id and cur_id[-1] != "1":
                        continue  # solo CLP
                    normal = float(ppc.get("normal_price") or 0)
                    oferta = float(ppc.get("offer_price") or 0)
                    if self.cfg.get("usar_precio_oferta", True) and oferta > 0:
                        precio = min(oferta, normal) if normal > 0 else oferta
                    else:
                        precio = normal or oferta
                    break
                if not precio:
                    continue
                out.append({
                    "nombre": prod.get("name", ""),
                    "precio": precio,
                    "url": SOLOTODO_PRODUCTO.format(id=prod.get("id", ""), slug=prod.get("slug", "")),
                    "score": float(meta.get("score") or 0),
                })
                break  # una entrada por bucket
        return out

    # -- API pública ---------------------------------------------------------
    def cotizar(self, nombre: str, descripcion: str) -> Precio:
        propia = self.tarifa_propia(nombre, descripcion)
        if propia:
            return propia

        pedido = f"{descripcion} {nombre}"
        consultas = [armar_consulta(nombre, descripcion), armar_consulta(nombre, "")]
        mejor: Precio | None = None
        for consulta in dict.fromkeys(c for c in consultas if c):
            resultados = self._solotodo(consulta)
            if not resultados:
                continue
            evaluados = []
            for r in resultados:
                nivel, ratio = confianza(pedido, r["nombre"])
                evaluados.append((nivel, ratio, r))
            orden = {"alta": 2, "media": 1, "baja": 0}
            # Mejor coincidencia; a igual coincidencia, el más barato.
            evaluados.sort(key=lambda x: (-orden[x[0]], -x[1], x[2]["precio"]))
            nivel, ratio, r = evaluados[0]
            cand = Precio(fuente="solotodo", producto=r["nombre"], precio_publicado=r["precio"],
                          costo_neto=self._a_neto(r["precio"]), confianza=nivel, url=r["url"],
                          consulta=consulta,
                          alternativas=[{"nombre": e[2]["nombre"], "precio": e[2]["precio"],
                                         "url": e[2]["url"], "confianza": e[0]} for e in evaluados[1:6] if e[0] != "baja"][:3])
            if mejor is None or orden[cand.confianza] > orden[mejor.confianza]:
                mejor = cand
            if mejor.confianza == "alta":
                break
        return mejor or Precio(fuente="sin_precio", producto="", confianza="baja",
                               consulta=consultas[0])
