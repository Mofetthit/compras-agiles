"""Agente de adjuntos — corre en el PC de Mauricio (Windows).

Qué hace cada vez que se ejecuta (la tarea programada lo corre cada 30 min):
  1. Lee de GitHub la lista de Compras Ágiles con adjuntos pendientes
     (archivo pendientes.json en la rama "datos" del repositorio).
  2. Abre la ficha pública de cada compra en Google Chrome (el instalado en el PC)
     y hace clic en cada adjunto, como lo haría una persona.
  3. Sube los archivos descargados a la rama "datos" del repositorio.
     En la siguiente pasada, GitHub los analiza con IA y el informe aparece en el panel.

Configuración en agente.ini (mismo directorio). Registro en agente.log.
"""
from __future__ import annotations

import base64
import configparser
import json
import logging
import os
import re
import sys
import tempfile
import time
from pathlib import Path

import requests

AQUI = Path(__file__).resolve().parent
EXT_OK = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".csv", ".txt", ".png", ".jpg", ".jpeg")
MAX_BYTES = 15 * 1024 * 1024
MAX_ARCHIVOS = 6
API = "https://api.github.com"

log = logging.getLogger("agente")


def nombre_seguro(nombre: str) -> str:
    return re.sub(r"[^\w.\- ]", "_", nombre or "adjunto")[:120]


def parece_archivo(datos: bytes) -> bool:
    if not datos or len(datos) < 8:
        return False
    cabeza = datos[:512].lstrip().lower()
    return not (cabeza.startswith(b"<!doctype") or cabeza.startswith(b"<html"))


# ---------------------------------------------------------------------------
# GitHub (rama "datos")
# ---------------------------------------------------------------------------

class Repo:
    def __init__(self, repo: str, token: str, rama: str = "datos", sesion: requests.Session | None = None):
        self.repo, self.rama = repo, rama
        self.s = sesion or requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                               "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "agente-adjuntos-mft"})

    def _url(self, ruta: str) -> str:
        return f"{API}/repos/{self.repo}/contents/{requests.utils.quote(ruta)}"

    def leer_json(self, ruta: str) -> dict | None:
        r = self.s.get(self._url(ruta), params={"ref": self.rama}, timeout=60,
                       headers={"Accept": "application/vnd.github.raw+json"})
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return json.loads(r.content.decode("utf-8"))

    def existe(self, ruta: str) -> bool:
        r = self.s.get(self._url(ruta), params={"ref": self.rama}, timeout=60)
        return r.status_code == 200

    def subir(self, ruta: str, datos: bytes, mensaje: str) -> None:
        body = {"message": mensaje, "branch": self.rama, "content": base64.b64encode(datos).decode()}
        for intento in range(3):
            r = self.s.put(self._url(ruta), json=body, timeout=120)
            if r.status_code in (200, 201):
                return
            if r.status_code == 422 and "sha" not in body:  # ya existe: reemplazar
                g = self.s.get(self._url(ruta), params={"ref": self.rama}, timeout=60)
                if g.ok:
                    body["sha"] = g.json().get("sha")
                    continue
            if r.status_code in (409, 502, 503):  # otro commit al mismo tiempo: reintentar
                time.sleep(3 * (intento + 1))
                continue
            raise RuntimeError(f"GitHub respondió {r.status_code} al subir {ruta}: {r.text[:200]}")
        raise RuntimeError(f"No se pudo subir {ruta}")


# ---------------------------------------------------------------------------
# Descarga con Chrome
# ---------------------------------------------------------------------------

def descargar_ficha(page, ctx, url: str, esperados: list[str], carpeta: Path, timeout: int = 90) -> list[Path]:
    """Abre la ficha y descarga cada adjunto con clic. Devuelve los archivos guardados."""
    patron = re.compile(r"\.(pdf|docx?|xlsx?|csv|txt|png|jpe?g)\s*$", re.I)
    descargas, respuestas = [], []

    def on_resp(resp):
        try:
            ct = (resp.headers.get("content-type") or "").lower()
            if resp.url.startswith("http") and resp.ok and not any(x in ct for x in ("html", "json", "javascript", "css", "font")) \
                    and any(ct.startswith(t) for t in ("application/", "image/", "text/csv")):
                respuestas.append(resp)
        except Exception:  # noqa: BLE001
            pass

    ctx.on("response", on_resp)
    ctx.on("page", lambda p: p.on("download", lambda d: descargas.append(d)))
    page.on("download", lambda d: descargas.append(d))
    guardados: list[Path] = []
    try:
        page.goto(url, timeout=timeout * 1000, wait_until="domcontentloaded")
        if esperados:
            objetivos = [page.get_by_text(n, exact=True).first for n in esperados[:MAX_ARCHIVOS]]
            listo = lambda: objetivos[0].count() > 0  # noqa: E731
        else:
            enlaces = page.locator("a, button, [role=link]").filter(has_text=patron)
            listo = lambda: enlaces.count() > 0  # noqa: E731
        fin = time.time() + timeout
        while not listo() and time.time() < fin:
            page.wait_for_timeout(1000)
        if not listo():
            titulo = page.title()
            log.warning("No aparecieron los adjuntos en %s (título: %r).", url, titulo)
            if "403" in titulo or "could not be satisfied" in titulo.lower():
                raise PermissionError("Mercado Público bloqueó la ficha (403).")
            return []
        if not esperados:
            objetivos = [enlaces.nth(i) for i in range(min(enlaces.count(), MAX_ARCHIVOS))]
        for obj in objetivos:
            if obj.count() == 0:
                continue
            nombre = nombre_seguro(obj.inner_text().strip())
            descargas.clear()
            respuestas.clear()
            obj.click()
            limite = time.time() + 45
            while not descargas and not respuestas and time.time() < limite:
                page.wait_for_timeout(500)
            ruta = carpeta / nombre
            if descargas:
                d = descargas[0]
                ruta = carpeta / nombre_seguro(d.suggested_filename or nombre)
                d.save_as(ruta)
                datos = ruta.read_bytes()
            elif respuestas:
                resp = respuestas[0]
                try:
                    datos = resp.body()
                except Exception:  # noqa: BLE001
                    datos = b""
                if not parece_archivo(datos):
                    datos = ctx.request.get(resp.url, timeout=60_000).body()
                ruta.write_bytes(datos)
            else:
                log.warning("El adjunto %s no se descargó.", nombre)
                continue
            if parece_archivo(datos) and len(datos) <= MAX_BYTES and ruta.suffix.lower() in EXT_OK:
                guardados.append(ruta)
            for p in ctx.pages:
                if p is not page:
                    p.close()
    finally:
        ctx.remove_listener("response", on_resp)
    return guardados


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------

def cargar_config() -> configparser.SectionProxy:
    cp = configparser.ConfigParser()
    ruta = AQUI / "agente.ini"
    if not ruta.exists():
        sys.exit(f"Falta {ruta}. Copia agente.ini.ejemplo como agente.ini y complétalo.")
    cp.read(ruta, encoding="utf-8")
    return cp["agente"]


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(AQUI / "agente.log", encoding="utf-8"),
                                  logging.StreamHandler(sys.stdout)])
    cfg = cargar_config()
    candado = AQUI / ".ejecutando"
    if candado.exists() and time.time() - candado.stat().st_mtime < 3600:
        log.info("Ya hay una ejecución en curso; salgo.")
        return 0
    candado.write_text(str(os.getpid()))
    try:
        repo = Repo(cfg.get("repositorio", "Mofetthit/compras-agiles"), cfg["token"].strip())
        pend = (repo.leer_json("pendientes.json") or {}).get("compras") or []
        maximo = cfg.getint("max_compras_por_vez", 15)
        hacer = []
        for c in pend:
            if len(hacer) >= maximo:
                break
            if not repo.existe(f"adjuntos/{nombre_seguro(c['codigo'])}/_listo.json"):
                hacer.append(c)
        log.info("Pendientes en GitHub: %d · por descargar ahora: %d", len(pend), len(hacer))
        if not hacer:
            return 0

        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw, tempfile.TemporaryDirectory() as tmp:
            visible = cfg.getboolean("mostrar_navegador", False)
            browser = pw.chromium.launch(channel="chrome", headless=not visible)
            ctx = browser.new_context(accept_downloads=True, locale="es-CL")
            page = ctx.new_page()
            for c in hacer:
                codigo = c["codigo"]
                carpeta = Path(tmp) / nombre_seguro(codigo)
                carpeta.mkdir(parents=True, exist_ok=True)
                try:
                    archivos = descargar_ficha(page, ctx, c["ficha"], c.get("archivos") or [], carpeta)
                except PermissionError as e:
                    log.error("%s Se reintentará en la próxima ejecución.", e)
                    break
                except Exception as e:  # noqa: BLE001
                    log.warning("Falló la ficha %s: %s", codigo, str(e)[:150])
                    continue
                base = f"adjuntos/{nombre_seguro(codigo)}"
                for a in archivos:
                    repo.subir(f"{base}/{a.name}", a.read_bytes(), f"Adjunto {codigo}: {a.name}")
                marca = {"fecha": time.strftime("%Y-%m-%dT%H:%M:%S"), "archivos": [a.name for a in archivos],
                         "esperados": c.get("archivos") or []}
                repo.subir(f"{base}/_listo.json", json.dumps(marca, ensure_ascii=False).encode(),
                           f"Adjuntos listos {codigo}")
                log.info("Compra %s: %d archivo(s) subidos.", codigo, len(archivos))
            browser.close()
    finally:
        candado.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
