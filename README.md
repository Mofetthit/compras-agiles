# Sistema de Compras Ágiles — MFT INVERSIONES SPA

Sistema automático que, varias veces al día y sin que tengas que cargar nada:

1. **Busca** en Mercado Público las Compras Ágiles abiertas que calzan con tus palabras clave (API oficial Compra Ágil v2 de ChileCompra).
2. **Cotiza** cada producto solicitado en tiendas web chilenas (vía Solotodo, que reúne PC Factory, SP Digital, Paris, Falabella y otras). Para servicios como publicidad radial o soporte técnico usa tus tarifas propias.
3. **Calcula** tu precio de venta con margen objetivo, flete según la región, neto + IVA + total, y lo compara con el presupuesto de la compra. Si te pasas, baja el margen hasta caber, sin bajar del mínimo.
4. **Genera la cotización en PDF** con membrete de MFT INVERSIONES SPA.
5. **Publica un panel web protegido con clave** en tu dominio (por ejemplo `compras.ontrends.cl`).

Lo único que el sistema **no** hace es enviar la oferta en Mercado Público. Eso requiere tu Clave Única y es una oferta vinculante, así que lo envías tú después de revisar.

---

## Cómo se lee el panel

Cada Compra Ágil aparece con uno de cuatro estados:

| Estado | Qué significa | Qué haces |
|---|---|---|
| **Lista para ofertar** | Todos los productos se encontraron con buena coincidencia y el precio cabe en el presupuesto | Revisa rápido, descarga el PDF y oferta |
| **Ofertar (verificar)** | Cabe en el presupuesto, pero algún producto tiene coincidencia "media" | Confirma que el modelo encontrado sirve |
| **Revisar a mano** | Falta el precio de algún producto, la coincidencia es baja o la oferta supera el presupuesto | Cotiza ese ítem por tu cuenta |
| **No conviene** | Ni con el margen mínimo cabes en el presupuesto | Descartar |

En "Ver detalle" ves, para cada producto: qué se pidió, qué producto se encontró (con link a la tienda), precio de tienda, tu costo neto, tu precio de venta, el total, la utilidad y el margen máximo que permite el presupuesto.

> **Antes de ofertar, confirma stock y precio en la tienda.** Los precios web cambian durante el día. Por eso el sistema suma un colchón del 3% al costo (ajustable).

---

## Instalación (una sola vez, unos 20 minutos)

### 1. Crear el repositorio en GitHub

1. Entra a <https://github.com> (crea una cuenta si no tienes).
2. Arriba a la derecha: **+ → New repository**.
3. Nombre: `compras-agiles`. Elige **Public**. GitHub Pages es gratis solo en repositorios públicos. En el repositorio no queda ningún dato sensible: el ticket y la clave van como secretos y el panel se publica cifrado.
   *Si tienes GitHub Pro, puedes dejarlo Private.*
4. Clic en **Create repository**.

### 2. Subir los archivos

1. En el repositorio nuevo: **uploading an existing file** (o **Add file → Upload files**).
2. Descomprime el zip y **arrastra todo el contenido de la carpeta** `compras-agiles-mft` a la página, incluida la carpeta `.github`.
   - En Mac la carpeta `.github` está oculta: en Finder presiona `Cmd + Shift + .` para verla.
   - En Windows activa "Elementos ocultos" en la pestaña Vista del Explorador.
3. Clic en **Commit changes**.
4. Revisa que exista el archivo `.github/workflows/actualizar.yml` en el repositorio. Si no aparece, el sistema no correrá solo.

### 3. Guardar el ticket y la clave del panel (secretos)

En el repositorio: **Settings → Secrets and variables → Actions → New repository secret**. Crea dos:

| Nombre | Valor |
|---|---|
| `MP_TICKET` | Tu ticket de la API de Mercado Público (el mismo que ya usas) |
| `PANEL_PASSWORD` | La clave que usarás para entrar al panel. Usa una larga: por ejemplo cuatro palabras al azar |

Sin `PANEL_PASSWORD` el sistema **se niega a publicar**, para que tus precios nunca queden a la vista.
Sin `MP_TICKET` publica el panel con datos de ejemplo.

### 4. Activar GitHub Pages

**Settings → Pages → Build and deployment → Source: GitHub Actions**.

### 5. Conectar tu dominio ontrends

1. En `config.yaml`, en la sección `panel`, deja el subdominio que quieras:
   ```yaml
   panel:
     dominio: "compras.ontrends.cl"
   ```
   (Cambia `.cl` si tu dominio termina distinto.)
2. Donde administras el DNS de ontrends (NIC Chile, Cloudflare, cPanel del hosting, etc.) crea un registro:
   - **Tipo:** `CNAME`
   - **Nombre:** `compras`
   - **Valor:** `TU-USUARIO-GITHUB.github.io`
3. En GitHub: **Settings → Pages → Custom domain** escribe `compras.ontrends.cl`, guarda y, cuando lo permita, marca **Enforce HTTPS**.
   El DNS puede tardar desde minutos hasta unas horas en propagarse.

### 6. Primera ejecución

**Actions → Actualizar Compras Ágiles → Run workflow**. En 3 a 10 minutos el panel queda publicado.
Desde ahí corre solo **cada 2 horas entre las 8:00 y las 22:00** (hora de Chile).

---

## Ajustes (todo en `config.yaml`)

Edítalo en GitHub con el ícono del lápiz y guarda (**Commit changes**). Cada cambio vuelve a generar el panel.

- **Datos de la empresa y membrete**: `empresa`. Para poner el logo, sube un PNG como `assets/logo.png`.
- **Palabras clave y exclusiones**: `busqueda.palabras_clave`, `busqueda.palabras_excluidas`.
- **Regiones**: `busqueda.regiones` (vacío = todo Chile).
- **Márgenes**: `margenes.objetivo_pct`, `margenes.minimo_pct`, y `margenes.modo`:
  - `sobre_costo`: costo $1.000 + 20% = $1.200
  - `sobre_venta`: el 20% del precio final es ganancia → $1.250
- **Flete por región**: `flete.por_region` (valores netos, por compra).
- **Servicios propios** (publicidad radial, soporte, mantención, audiovisual): `precios.tarifas_propias`. Cada uno tiene las palabras que lo activan y tu **costo neto**. El margen se aplica encima.
- **Condiciones y validez de la cotización**: `cotizacion`.

---

## Cómo calcula

Para cada producto:

1. Busca el producto en Solotodo usando la descripción del comprador. Prioriza modelos y códigos, por ejemplo `105A` o `W1105A`.
2. Toma el precio de transferencia/efectivo. Le **quita el IVA**, porque como empresa lo recuperas como crédito fiscal, y le suma el colchón: así obtiene tu **costo neto**.
3. Le aplica el margen y obtiene el **precio unitario neto de venta**.

Para la compra completa: `neto productos + despacho (según región) = subtotal neto → + IVA 19% = total`.
Si el total supera el presupuesto, calcula el margen máximo que cabe. Si ese margen es mayor o igual al mínimo, lo aplica. Si no, marca **No conviene**.

**Confianza de la coincidencia:**
- **alta**: el modelo o código pedido aparece en el producto encontrado, o la mayoría de las palabras calzan.
- **media**: calzan algunas palabras.
- **baja**: probablemente no es el mismo producto. No se genera PDF hasta que lo revises.

---

## Seguridad

- El ticket de la API y la clave del panel viven solo como **secretos de GitHub**: no aparecen en el código ni en los registros.
- El panel se publica **cifrado** (AES-256 con [StaticRypt](https://github.com/robinmoisson/staticrypt)). Sin la clave solo se ve la pantalla de ingreso. Los PDF van dentro del panel cifrado, no como archivos sueltos.
- Los registros de ejecución en GitHub solo muestran conteos, nunca precios.
- El sitio pide a los buscadores no indexarlo.
- **Cambiar la clave:** actualiza el secreto `PANEL_PASSWORD` y vuelve a correr el workflow.

---

## Problemas frecuentes

| Síntoma | Solución |
|---|---|
| El workflow falla en "Proteger el panel con clave" | Falta el secreto `PANEL_PASSWORD` |
| "Ticket rechazado por la API (HTTP 401/403)" | Revisa el secreto `MP_TICKET` (sin espacios). Si el ticket es antiguo, pide uno nuevo en chilecompra.cl/api con Clave Única |
| "Cuota diaria del ticket agotada (HTTP 429)" | Baja `busqueda.max_detalles` o la cantidad de palabras clave. La cuota se renueva al cambiar el día |
| Errores 504 de la API | La API de Compra Ágil está en versión Beta y a veces responde lento. El sistema reintenta solo; si falla, la siguiente ejecución lo intenta de nuevo |
| El dominio no carga | Revisa el CNAME en el DNS y espera la propagación. Mientras tanto el panel funciona en `TU-USUARIO.github.io/compras-agiles` |
| Las ejecuciones automáticas se detuvieron | GitHub pausa los workflows programados tras 60 días sin cambios en el repositorio. El sistema hace un commit cada 45 días para evitarlo. Si igual pasa: Actions → el workflow → **Enable workflow** |

---

## Probar en tu computador (opcional)

```bash
pip install -r requirements.txt
python src/main.py --demo --pdfs        # datos de ejemplo, sin internet
MP_TICKET=tu_ticket python src/main.py --pdfs   # datos reales
python -m pytest -q tests               # verificación de cálculos
```
El resultado queda en `site/index.html` (sin cifrar, solo para tu equipo) y los PDF en `site/pdf/`.

## Estructura

```
config.yaml                 ← todo lo ajustable
src/compra_agil.py          ← cliente API Compra Ágil v2 (api2.mercadopublico.cl)
src/precios.py              ← búsqueda de costos (Solotodo + tarifas propias)
src/cotizador.py            ← márgenes, flete, IVA, presupuesto, estado
src/pdf_cotizacion.py       ← cotización PDF con membrete
src/panel.py                ← panel web
src/main.py                 ← orquestador
src/demo.py                 ← datos de ejemplo
.github/workflows/actualizar.yml  ← ejecución automática y publicación
```
