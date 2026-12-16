import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import adjuntos  # noqa: E402
from adjuntos import Cache, procesar_adjuntos, productos_desde_informe  # noqa: E402


def test_cache_y_productos(tmp_path):
    c = Cache(str(tmp_path))
    c.put("1-2-COT26", {"archivos": ["a.pdf"], "analisis": {"productos": [{"nombre": "Toner", "cantidad": 4}]}})
    prods = productos_desde_informe(c.get("1-2-COT26"))
    assert prods[0]["nombre"] == "Toner" and prods[0]["cantidad"] == 4 and prods[0]["unidad_medida"] == "UN"
    assert productos_desde_informe({"archivos": []}) == []


def _cfg(tmp_path):
    return {"adjuntos": {"carpeta_cache": str(tmp_path / "cache")}}


def test_pendientes_y_analisis_desde_rama_datos(tmp_path, monkeypatch):
    datos = tmp_path / "datos"
    monkeypatch.setenv("DATOS_DIR", str(datos))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    ops = [{"codigo": "1-1-COT26", "nombre": "A", "documentos": [{"nombre": "bases.pdf"}]},
           {"codigo": "2-2-COT26", "nombre": "B", "documentos": [{"nombre": "tdr.docx"}]},
           {"codigo": "3-3-COT26", "nombre": "C", "productos_solicitados": [{"nombre": "x"}]}]
    # El agente ya subió los archivos de 2-2; 1-1 sigue pendiente; 3-3 no tiene adjuntos.
    c = datos / "adjuntos" / "2-2-COT26"
    c.mkdir(parents=True)
    (c / "tdr.txt").write_text("Se requieren 5 notebooks")
    (c / "_listo.json").write_text("{}")

    class FakeAnalizador:
        tokens_in = tokens_out = 0
        def __init__(self, key): pass
        def analizar(self, op, archivos): return {"resumen": f"ok {archivos[0].name}"}
        def costo_usd(self): return 0
    monkeypatch.setattr(adjuntos, "Analizador", FakeAnalizador)

    inf, _ = procesar_adjuntos(ops, _cfg(tmp_path), str(tmp_path))
    assert inf["1-1-COT26"]["estado"] == "esperando_descarga"
    assert inf["2-2-COT26"]["analisis"]["resumen"] == "ok tdr.txt"
    assert "3-3-COT26" not in inf
    pend = json.loads((datos / "pendientes.json").read_text())["compras"]
    assert [p["codigo"] for p in pend] == ["1-1-COT26"]
    assert pend[0]["ficha"].endswith("code=1-1-COT26")

    # Segunda pasada: 2-2 sale de caché sin volver a analizar.
    monkeypatch.setattr(adjuntos, "Analizador", None)
    inf2, _ = procesar_adjuntos(ops, _cfg(tmp_path), str(tmp_path))
    assert inf2["2-2-COT26"]["analisis"]["resumen"] == "ok tdr.txt"
