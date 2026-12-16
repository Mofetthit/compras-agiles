"""Cliente de la API Compra Ágil v2 de Mercado Público (ChileCompra).

Base: https://api2.mercadopublico.cl  — autenticación con header `ticket`.
Endpoints:
  GET /v2/compra-agil             listado/búsqueda paginada
  GET /v2/compra-agil/{codigo}    detalle con productos_solicitados
"""
from __future__ import annotations

import logging
import re
import time
import unicodedata
from datetime import datetime, timedelta, timezone

import requests

log = logging.getLogger(__name__)

BASE_URL = "https://api2.mercadopublico.cl"
FICHA_URL = "https://buscador.mercadopublico.cl/ficha?code={codigo}"


class CuotaAgotada(Exception):
    """La API respondió 429: se acabó la cuota diaria del ticket."""


class ClienteCompraAgil:
    def __init__(self, ticket: str, base_url: str = BASE_URL, pausa_seg: float = 0.4,
                 timeout_seg: int = 30, intentos: int = 2):
        if not ticket:
            raise ValueError("Falta el ticket de la API (secreto MP_TICKET).")
        self.base_url = base_url.rstrip("/")
        self.pausa = pausa_seg
        self.s = requests.Session()
        self.s.headers.update({"ticket": ticket, "Accept": "application/json",
                               "User-Agent": "MFT-ComprasAgiles/1.0"})
        self.llamadas = 0
        self.timeout = timeout_seg
        self.pausa_paginas = 1.5
        self.parcial: str | None = None
        self.intentos = intentos

    def _get(self, path: str, params: dict | None = None, intentos: int | None = None) -> dict:
        intentos = intentos or self.intentos
        url = f"{self.base_url}{path}"
        espera = 2.0
        for intento in range(1, intentos + 1):
            time.sleep(self.pausa)
            self.llamadas += 1
            try:
                r = self.s.get(url, params=params, timeout=self.timeout)
            except requests.RequestException as e:
                log.warning("Error de red (%s), intento %d/%d", e.__class__.__name__, intento, intentos)
                time.sleep(espera); espera *= 2
                continue
            if r.status_code == 200:
                data = r.json()
                if data.get("success") not in ("OK", True):
                    raise RuntimeError(f"API respondió error: {data.get('errors')}")
                return data.get("payload") or {}
            if r.status_code == 429:
                espera_api = r.headers.get("Retry-After", "") if hasattr(r, "headers") else ""
                if espera_api.isdigit() and int(espera_api) <= 120 and intento < intentos:
                    log.warning("API pidió esperar %ss (HTTP 429)", espera_api)
                    time.sleep(int(espera_api) + 1)
                    continue
                if intento < intentos and not espera_api:
                    time.sleep(20)  # puede ser límite por minuto: una pausa y un reintento
                    continue
                raise CuotaAgotada("La API de Compra Ágil limitó las consultas del ticket (HTTP 429). "
                                   "Se usó lo que alcanzó a descargar.")
            if r.status_code in (401, 403):
                raise PermissionError(f"Ticket rechazado por la API (HTTP {r.status_code}). Revisa el secreto MP_TICKET.")
            if r.status_code == 404:
                return {}
            if r.status_code in (500, 502, 503, 504):
                log.warning("API HTTP %s, reintento %d/%d", r.status_code, intento, intentos)
                time.sleep(espera); espera *= 2
                continue
            raise RuntimeError(f"API HTTP {r.status_code}: {r.text[:200]}")
        raise RuntimeError(f"La API no respondió tras {intentos} intentos: {path}")

    def buscar(self, q: str, estado: str = "publicada", regiones: list[int] | None = None,
               max_paginas: int = 3, tamano: int = 20) -> list[dict]:
        """Busca Compras Ágiles por palabra clave. Devuelve items del listado."""
        items: list[dict] = []
        for pagina in range(1, max_paginas + 1):
            # Consulta liviana: la API Beta responde 504 con páginas grandes u orden explícito.
            params = {"q": q, "estado": estado, "tamano_pagina": tamano, "numero_pagina": pagina}
            if regiones:
                params["region"] = ",".join(str(r) for r in regiones)
            payload = self._get("/v2/compra-agil", params)
            lote = payload.get("items") or []
            items.extend(lote)
            pag = payload.get("paginacion") or {}
            if not lote or pagina >= int(pag.get("total_paginas") or 1):
                break
        return items

    def listar(self, params: dict, max_paginas: int = 20, intentos: int | None = None) -> list[dict]:
        """Listado genérico paginado (sin palabra clave)."""
        items: list[dict] = []
        self.parcial = None
        for pagina in range(1, max_paginas + 1):
            p = {**params, "numero_pagina": pagina}
            if pagina > 1:
                time.sleep(self.pausa_paginas)
            try:
                payload = self._get("/v2/compra-agil", p, intentos=intentos if pagina == 1 else None)
            except CuotaAgotada as e:
                if not items:
                    raise
                self.parcial = str(e)
                break
            except Exception as e:  # noqa: BLE001
                if not items:
                    raise
                self.parcial = f"Listado incompleto: la página {pagina} falló ({str(e)[:60]})."
                break
            lote = payload.get("items") or []
            items.extend(lote)
            pag = payload.get("paginacion") or {}
            if not lote or pagina >= int(pag.get("total_paginas") or 1):
                break
        return items

    def detalle(self, codigo: str) -> dict:
        return self._get(f"/v2/compra-agil/{codigo}")


# ---------------------------------------------------------------------------
# Utilidades de texto y fechas
# ---------------------------------------------------------------------------

def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto or "")
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", texto.lower()).strip()


def contiene_palabra(texto: str, palabra: str) -> bool:
    """Coincidencia por palabra completa, sin tildes ('pc' no calza en 'opción')."""
    patron = r"\b" + re.escape(normalizar(palabra)) + r"\b"
    return re.search(patron, normalizar(texto)) is not None


def parse_fecha(valor: str | None) -> datetime | None:
    """La API usa hora civil chilena aunque traiga sufijo Z: se interpreta como hora Chile."""
    if not valor:
        return None
    v = valor.strip().replace("Z", "")
    v = re.sub(r"[+-]\d{2}:\d{2}$", "", v)
    for fmt in ("%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(v, fmt)
        except ValueError:
            continue
    return None


def iso_chile(dt: datetime) -> str:
    """Formato que espera la API: hora civil chilena con sufijo Z."""
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def ahora_chile() -> datetime:
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/Santiago")).replace(tzinfo=None)
    except Exception:  # pragma: no cover
        return datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=3)


def texto_busqueda(item: dict) -> str:
    partes = [item.get("nombre", ""), item.get("descripcion", "")]
    for p in item.get("productos_solicitados") or []:
        partes += [p.get("nombre", ""), p.get("descripcion", "")]
    return " ".join(x for x in partes if x)


def coincidencias(item: dict, palabras: list[str]) -> list[str]:
    t = texto_busqueda(item)
    return [p for p in palabras if contiene_palabra(t, p)]


def ficha_url(item: dict) -> str:
    link = ((item.get("links") or {}).get("detalle") or "")
    if link.startswith("http") and "buscador" in link:
        return link
    return FICHA_URL.format(codigo=item.get("codigo", ""))
