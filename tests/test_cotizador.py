import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import yaml
from cotizador import Linea, calcular
from precios import Precio, confianza, armar_consulta, tokens

CFG = yaml.safe_load(open(os.path.join(os.path.dirname(__file__), "..", "config.yaml"), encoding="utf-8"))


def linea(costo, cant=1, conf="alta", servicio=False, fuente="solotodo"):
    return Linea("", "x", "x", cant, "UN", Precio(fuente=fuente, producto="p", costo_neto=costo,
                                                  confianza=conf, es_servicio=servicio))


def test_margen_sobre_costo_iva_y_flete():
    c = calcular([linea(1000, 10)], region=4, presupuesto=None, cfg=CFG)
    assert c.neto_productos == 12000          # 1.000 + 20% = 1.200 x 10
    assert c.despacho == 5000                 # región 4
    assert c.iva == round((12000 + 5000) * 0.19)
    assert c.total == 12000 + 5000 + c.iva
    assert c.utilidad == 2000
    assert c.estado == "lista"


def test_ajusta_margen_a_presupuesto():
    c = calcular([linea(100000, 1)], region=13, presupuesto=140000, cfg=CFG)
    assert c.total <= 140000
    assert 8 <= c.margen_aplicado_pct < 20


def test_no_conviene_si_presupuesto_no_alcanza():
    c = calcular([linea(100000, 1)], region=4, presupuesto=110000, cfg=CFG)
    assert c.estado == "no_conviene"


def test_servicio_sin_flete():
    c = calcular([linea(15000, 60, servicio=True, fuente="tarifa_propia")], region=4, presupuesto=None, cfg=CFG)
    assert c.despacho == 0 and c.neto_productos == 1080000


def test_sin_precio_queda_para_revisar():
    c = calcular([linea(1000), Linea("", "y", "y", 1, "UN", Precio(fuente="sin_precio"))], 4, 500000, CFG)
    assert c.estado == "revisar" and not c.completa


def test_modo_sobre_venta():
    cfg = {**CFG, "margenes": {**CFG["margenes"], "modo": "sobre_venta"}}
    c = calcular([linea(800)], region=4, presupuesto=None, cfg=cfg)
    assert c.neto_productos == 1000           # 800 / (1 - 0,20)


def test_confianza_y_consulta():
    assert confianza("Tóner HP 105A original W1105A", "HP 105A (Negro) [W1105A]")[0] == "alta"
    assert confianza("Tóner HP 105A", "HP 58A (Negro) [CF258A]")[0] == "baja"
    assert "16gb" in tokens("Notebook 16 GB RAM")
    assert armar_consulta("Tóner", "Tóner HP 105A original").startswith("105a")
