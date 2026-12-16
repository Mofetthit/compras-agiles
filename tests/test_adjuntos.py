import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import adjuntos
from adjuntos import Cache, procesar_adjuntos, productos_desde_informe, _parece_archivo


def test_cache_y_productos(tmp_path):
    c = Cache(str(tmp_path))
    c.put("1-2-COT26", {"archivos": ["a.pdf"], "analisis": {"productos": [{"nombre": "Toner", "cantidad": 4}]}})
    info = c.get("1-2-COT26")
    prods = productos_desde_informe(info)
    assert prods[0]["nombre"] == "Toner" and prods[0]["cantidad"] == 4 and prods[0]["unidad_medida"] == "UN"
    assert productos_desde_informe({"archivos": []}) == []


def test_usa_cache_sin_descargar(tmp_path, monkeypatch):
    cfg = {"adjuntos": {"carpeta_cache": str(tmp_path)}}
    Cache(str(tmp_path)).put("9-9-COT26", {"archivos": ["x.pdf"], "analisis": {"resumen": "ok"}})
    monkeypatch.setattr(adjuntos, "descargar", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no debe descargar")))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    inf, av = procesar_adjuntos([{"codigo": "9-9-COT26", "documentos": [{"nombre": "x.pdf"}]}], cfg, "/")
    assert inf["9-9-COT26"]["analisis"]["resumen"] == "ok"


def test_descarta_html():
    assert not _parece_archivo(b"<!DOCTYPE html><html>")
    assert _parece_archivo(b"%PDF-1.7 ....")
