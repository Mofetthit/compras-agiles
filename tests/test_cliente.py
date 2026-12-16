import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from compra_agil import ClienteCompraAgil, contiene_palabra, parse_fecha
from precios import BuscadorPrecios


class R:
    def __init__(self, code, data): self.status_code, self._d, self.text = code, data, ""
    def json(self): return self._d


class S:
    def __init__(self, respuestas): self.r, self.headers, self.calls = list(respuestas), {}, []
    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params)); return self.r.pop(0)


def test_cliente_pagina_y_header():
    c = ClienteCompraAgil("T", pausa_seg=0)
    c.s = S([R(200, {"success": "OK", "payload": {"items": [{"codigo": "A"}], "paginacion": {"total_paginas": 2}}}),
             R(200, {"success": "OK", "payload": {"items": [{"codigo": "B"}], "paginacion": {"total_paginas": 2}}})])
    items = c.buscar("toner", regiones=[4, 13])
    assert [i["codigo"] for i in items] == ["A", "B"]
    url, params = c.s.calls[0]
    assert url.endswith("/v2/compra-agil") and params["region"] == "4,13" and params["estado"] == "publicada"


def test_palabra_completa_y_fechas():
    assert contiene_palabra("Compra de PC de escritorio", "pc")
    assert not contiene_palabra("Otra opción de compra", "pc")
    assert parse_fecha("2026-12-18T15:00:00Z").hour == 15


def test_parse_solotodo():
    b = BuscadorPrecios({"usar_precio_oferta": True})
    out = b._parse_solotodo({"results": [{"bucket": "1", "product_entries": [{
        "product": {"id": 259602, "name": "HP 105A (Negro) [W1105A]", "slug": "hp-105a-negro-w1105a"},
        "metadata": {"score": 18.7, "prices_per_currency": [
            {"currency": "https://publicapi.solotodo.com/currencies/1/", "normal_price": "62990.0", "offer_price": "59990.0"}]}}]}]})
    assert out[0]["precio"] == 59990.0
    assert out[0]["url"] == "https://www.solotodo.cl/products/259602-hp-105a-negro-w1105a"
