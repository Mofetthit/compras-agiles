"""Orquestador: busca Compras Ágiles, cotiza, calcula márgenes, genera PDFs y el panel.

Uso:
  MP_TICKET=xxxx python src/main.py           # ejecución real
  python src/main.py --demo                   # datos de ejemplo, sin internet
"""
from __future__ import annotations

import argparse
import base64
import json
import logging
import os
import sys
import time
from datetime import datetime, timedelta

import yaml

sys.path.insert(0, os.path.dirname(__file__))

from compra_agil import (ClienteCompraAgil, CuotaAgotada, ahora_chile, coincidencias,  # noqa: E402
                         contiene_palabra, ficha_url, iso_chile, parse_fecha, texto_busqueda)
from adjuntos import procesar_adjuntos, productos_desde_informe  # noqa: E402
from cotizador import Linea, calcular  # noqa: E402
from panel import construir_panel  # noqa: E402
from pdf_cotizacion import generar_pdf  # noqa: E402
from precios import BuscadorPrecios  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
log = logging.getLogger("compras_agiles")


def cargar_config(ruta: str) -> dict:
    with open(ruta, encoding="utf-8") as f:
        return yaml.safe_load(f)


def presupuesto_de(op: dict) -> float | None:
    p = op.get("presupuesto") or {}
    m = op.get("montos") or {}
    for v in (p.get("monto_disponible_clp"), p.get("monto_disponible"), p.get("presupuesto_estimado"),
              m.get("monto_disponible_clp"), m.get("monto_disponible")):
        try:
            if v and float(v) > 0:
                return float(v)
        except (TypeError, ValueError):
            continue
    return None


def buscar_oportunidades(cliente, cfg: dict) -> tuple[list[dict], list[str]]:
    b = cfg["busqueda"]
    avisos: list[str] = []
    listado: dict[str, dict] = {}
    inicio = time.monotonic()
    regiones = b.get("regiones") or None

    # La API Compra Ágil (Beta) a veces responde 504 a ciertos tipos de consulta.
    # Se prueban tres formas y se usa la primera que funcione.
    modo = None
    palabras = list(b["palabras_clave"])
    try:
        for it in cliente.buscar(palabras[0], regiones=regiones, max_paginas=1):
            listado.setdefault(it.get("codigo"), it)
        modo = "palabras"
    except PermissionError:
        raise
    except CuotaAgotada as e:
        avisos.append(str(e))
        return [], avisos
    except Exception as e:  # noqa: BLE001
        log.warning("Modo 'palabras' no disponible: %s", str(e)[:100])
    if modo is None:
        base = {"estado": "publicada", "tamano_pagina": 50}
        if regiones:
            base["region"] = ",".join(str(r) for r in regiones)
        desde = ahora_chile() - timedelta(days=b.get("dias_publicacion", 3))
        alternativas = [
            ("publicadas_recientes", {**base, "publicado_desde": iso_chile(desde),
                                      "publicado_hasta": iso_chile(ahora_chile() + timedelta(hours=1))}),
            ("cambios_recientes", {**base, "ttl_cambio_ms": b.get("dias_publicacion", 3) * 86_400_000}),
            ("solo_publicadas", dict(base)),
        ]
        for nombre_modo, params in alternativas:
            try:
                items = cliente.listar(params, max_paginas=b.get("max_paginas_barrido", 20), intentos=1)
            except PermissionError:
                raise
            except CuotaAgotada as e:
                avisos.append(str(e))
                return [], avisos
            except Exception as e:  # noqa: BLE001
                log.warning("Modo '%s' no disponible: %s", nombre_modo, str(e)[:100])
                continue
            modo = nombre_modo
            if getattr(cliente, "parcial", None):
                avisos.append(cliente.parcial)
            # Sin búsqueda por texto en la API: se filtra por nombre aquí.
            for it in items:
                if it.get("codigo") and coincidencias(it, palabras):
                    listado.setdefault(it["codigo"], it)
            log.info("Modo '%s': %d publicadas revisadas, %d calzan por nombre.", modo, len(items), len(listado))
            break
    log.info("Modo de consulta usado: %s", modo or "ninguno")
    if modo is None:
        avisos.append("La API de Compra Ágil de ChileCompra no está respondiendo (errores 504). "
                      "El sistema lo reintentará en la próxima ejecución automática.")
        return [], avisos
    if modo != "palabras":
        palabras = []  # ya se filtró el barrido completo
    else:
        palabras = palabras[1:]
    limite = b.get("minutos_max_busqueda", 15) * 60
    fallidas, sin_tiempo = [], []
    for palabra in palabras:
        if time.monotonic() - inicio > limite:
            sin_tiempo.append(palabra)
            continue
        try:
            for it in cliente.buscar(palabra, regiones=regiones):
                if it.get("codigo"):
                    listado.setdefault(it["codigo"], it)
        except CuotaAgotada as e:
            avisos.append(str(e))
            break
        except PermissionError:
            raise
        except Exception as e:  # noqa: BLE001  (504/timeout de la API Beta: seguir con la siguiente)
            log.warning("Búsqueda '%s' falló: %s", palabra, str(e)[:120])
            fallidas.append(palabra)
    if fallidas:
        avisos.append(f"La API de Compra Ágil no respondió para {len(fallidas)} palabra(s): "
                      f"{', '.join(fallidas)}. Se reintentará en la próxima ejecución.")
    if sin_tiempo:
        avisos.append(f"Se alcanzó el tiempo máximo de búsqueda; quedaron sin revisar: {', '.join(sin_tiempo)}.")
    log.info("Listado: %d compras ágiles publicadas que calzan con alguna palabra.", len(listado))

    ahora = ahora_chile()
    min_h = b.get("horas_minimas_para_cierre", 2)
    vigentes = []
    for it in listado.values():
        cierre = parse_fecha((it.get("fechas") or {}).get("fecha_cierre"))
        if cierre and (cierre - ahora).total_seconds() / 3600 < min_h:
            continue
        vigentes.append((cierre or datetime.max, it))
    vigentes.sort(key=lambda x: x[0])

    excluidas = b.get("palabras_excluidas") or []
    detalles = []
    for _, it in vigentes[: b.get("max_detalles", 120)]:
        if time.monotonic() - inicio > limite * 2:
            avisos.append("Se alcanzó el tiempo máximo leyendo detalles; algunas compras quedaron para la próxima ejecución.")
            break
        try:
            det = cliente.detalle(it["codigo"]) or {}
        except CuotaAgotada as e:
            avisos.append(str(e))
            break
        except Exception as e:  # noqa: BLE001
            log.warning("No se pudo leer detalle de %s: %s", it["codigo"], e)
            continue
        op = {**it, **det}
        if any(contiene_palabra(texto_busqueda(op), x) for x in excluidas):
            continue
        hits = coincidencias(op, b["palabras_clave"])
        if not hits:
            continue
        op["_palabras"] = hits
        detalles.append(op)
    log.info("Detalle: %d oportunidades relevantes.", len(detalles))
    return detalles, avisos


def procesar(op: dict, buscador: BuscadorPrecios, cfg: dict, info_adj: dict | None = None) -> dict:
    lineas = []
    productos = op.get("productos_solicitados") or []
    desde_adj = productos_desde_informe(info_adj)
    # Si la API no trae el desglose (o trae un solo ítem genérico) y el adjunto sí,
    # se cotiza con los productos y cantidades del adjunto.
    usa_adjunto = bool(desde_adj) and (not productos or (len(productos) == 1 and len(desde_adj) >= 2))
    if usa_adjunto:
        productos = desde_adj
    if not productos:  # sin desglose: se cotiza el nombre de la compra como 1 ítem
        productos = [{"codigo_producto": "", "nombre": op.get("nombre", ""),
                      "descripcion": op.get("descripcion", ""), "cantidad": 1, "unidad_medida": "UN"}]
    for p in productos:
        precio = buscador.cotizar(p.get("nombre", ""), p.get("descripcion", ""))
        try:
            cantidad = float(p.get("cantidad") or 1)
        except (TypeError, ValueError):
            cantidad = 1.0
        lineas.append(Linea(codigo_producto=str(p.get("codigo_producto") or ""),
                            nombre_solicitado=p.get("nombre", ""),
                            descripcion_solicitada=p.get("descripcion", ""),
                            cantidad=cantidad, unidad=p.get("unidad_medida") or "UN", precio=precio))
    inst = op.get("institucion") or {}
    region = inst.get("region")
    cot = calcular(lineas, region, presupuesto_de(op), cfg).to_dict()

    cierre = parse_fecha((op.get("fechas") or {}).get("fecha_cierre"))
    horas = round((cierre - ahora_chile()).total_seconds() / 3600, 1) if cierre else None
    reg = {
        "codigo": op["codigo"],
        "nombre": op.get("nombre", ""),
        "descripcion": op.get("descripcion", ""),
        "organismo": inst.get("organismo_comprador", ""),
        "unidad": inst.get("unidad_compra", ""),
        "region": region,
        "nombre_region": inst.get("nombre_region", ""),
        "publicacion": (op.get("fechas") or {}).get("fecha_publicacion"),
        "cierre": cierre.strftime("%Y-%m-%d %H:%M") if cierre else None,
        "horas_restantes": horas,
        "tipo_presupuesto": (op.get("presupuesto") or {}).get("tipo_presupuesto", ""),
        "ofertas_recibidas": (op.get("resumen") or {}).get("total_ofertas_recibidas"),
        "direccion_entrega": (op.get("entrega") or {}).get("direccion_entrega", ""),
        "ficha": ficha_url(op),
        "palabras": op.get("_palabras", []),
        "cot": cot,
        "adjuntos": info_adj or None,
        "productos_desde_adjunto": usa_adjunto,
        "pdf_nombre": None,
        "pdf_b64": None,
    }
    if cot["completa"] and cot["estado"] != "no_conviene":
        pdf = generar_pdf(op, cot, cfg, base_dir=RAIZ)
        reg["pdf_nombre"] = f"Cotizacion_{op['codigo']}.pdf"
        reg["pdf_b64"] = base64.b64encode(pdf).decode()
    return reg


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=os.path.join(RAIZ, "config.yaml"))
    ap.add_argument("--salida", default=os.path.join(RAIZ, "site"))
    ap.add_argument("--demo", action="store_true", help="Usa datos de ejemplo (sin internet).")
    ap.add_argument("--pdfs", action="store_true", help="Además guarda los PDF como archivos sueltos.")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    cfg = cargar_config(args.config)
    iva = cfg["margenes"].get("iva_pct", 19)
    if args.demo:
        from demo import ClienteDemo, BuscadorDemo
        cliente, buscador = ClienteDemo(), BuscadorDemo(cfg["precios"], iva)
    else:
        cliente = ClienteCompraAgil(os.environ.get("MP_TICKET", "").strip())
        buscador = BuscadorPrecios(cfg["precios"], iva)

    ops, avisos = buscar_oportunidades(cliente, cfg)
    if args.demo:
        from demo import informes_demo
        informes = informes_demo()
    else:
        informes, avisos_adj = procesar_adjuntos(ops, cfg, RAIZ)
        avisos += avisos_adj
    registros = []
    for op in ops:
        try:
            registros.append(procesar(op, buscador, cfg, informes.get(op["codigo"])))
        except Exception as e:  # noqa: BLE001
            log.exception("Error cotizando %s: %s", op.get("codigo"), e)

    os.makedirs(args.salida, exist_ok=True)
    html = construir_panel(registros, cfg, avisos, demo=args.demo,
                           llamadas_api=getattr(cliente, "llamadas", 0),
                           repo=os.environ.get("GITHUB_REPOSITORY", ""),
                           token=os.environ.get("PANEL_GH_TOKEN", "").strip())
    with open(os.path.join(args.salida, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)
    if cfg["panel"].get("dominio"):
        with open(os.path.join(args.salida, "CNAME"), "w") as f:
            f.write(cfg["panel"]["dominio"].strip() + "\n")
    if args.pdfs:
        os.makedirs(os.path.join(args.salida, "pdf"), exist_ok=True)
        for r in registros:
            if r["pdf_b64"]:
                with open(os.path.join(args.salida, "pdf", r["pdf_nombre"]), "wb") as f:
                    f.write(base64.b64decode(r["pdf_b64"]))

    conteo: dict[str, int] = {}
    for r in registros:
        conteo[r["cot"]["estado"]] = conteo.get(r["cot"]["estado"], 0) + 1
    # Solo conteos en el log (el log de GitHub puede ser público: nada de precios).
    log.info("Listo. Oportunidades: %d · por estado: %s · llamadas API: %s",
             len(registros), json.dumps(conteo), getattr(cliente, "llamadas", "-"))
    for a in avisos:
        log.warning(a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
