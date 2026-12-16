"""Construye el panel web (un solo index.html con datos y PDFs incrustados).

En GitHub Actions el archivo se cifra con contraseña (staticrypt) antes de
publicarse, así nadie sin la clave ve precios ni márgenes.
"""
from __future__ import annotations

import html
import json

from compra_agil import ahora_chile


def construir_panel(registros: list[dict], cfg: dict, avisos: list[str], demo: bool = False,
                    llamadas_api: int = 0, repo: str = "", token: str = "") -> str:
    datos = {
        "repo": repo,
        # Llave con permiso solo para lanzar el workflow de este repositorio.
        # Va dentro del panel cifrado: sin la clave del panel no se puede leer.
        "gh_token": token,
        "generado": ahora_chile().strftime("%d-%m-%Y %H:%M"),
        "empresa": cfg["empresa"]["razon_social"],
        "margen_objetivo": cfg["margenes"].get("objetivo_pct"),
        "margen_minimo": cfg["margenes"].get("minimo_pct"),
        "modo_margen": cfg["margenes"].get("modo"),
        "demo": demo,
        "avisos": avisos,
        "llamadas_api": llamadas_api,
        "oportunidades": registros,
    }
    js = json.dumps(datos, ensure_ascii=False).replace("</", "<\\/")
    titulo = html.escape(cfg["panel"].get("titulo", "Compras Ágiles"))
    color = html.escape(cfg["empresa"].get("color_marca", "#1F4E79"))
    return PLANTILLA.replace("__TITULO__", titulo).replace("__COLOR__", color).replace("__DATOS__", js)


PLANTILLA = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>__TITULO__</title>
<style>
:root{--marca:__COLOR__;--bg:#f3f5f8;--card:#fff;--txt:#1d2733;--sub:#5f6b7a;--borde:#e2e7ee;
--verde:#1e8e4f;--verde-bg:#e5f5ec;--ambar:#a56300;--ambar-bg:#fdf1dc;--rojo:#b3261e;--rojo-bg:#fbe7e6;
--azul-bg:#e7eef7;--gris-bg:#eef1f4}
*{box-sizing:border-box}
body{margin:0;font:14px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--txt)}
header{background:var(--marca);color:#fff;padding:18px 24px}
header h1{margin:0;font-size:20px;font-weight:650}
header .meta{opacity:.85;font-size:12.5px;margin-top:3px}
.hrow{display:flex;justify-content:space-between;align-items:center;gap:16px;max-width:1180px;margin:0 auto}
.hbtn{text-align:right}
.btn-buscar{background:#fff;color:var(--marca);border:0;border-radius:8px;padding:9px 16px;font-weight:650;font-size:14px;cursor:pointer}
.btn-buscar:disabled{opacity:.6;cursor:default}
.estado-busqueda{font-size:12px;opacity:.9;margin-top:5px;max-width:320px}
@media (max-width:760px){.hrow{flex-direction:column;align-items:flex-start}.hbtn{text-align:left}}
main{max-width:1180px;margin:0 auto;padding:18px 16px 60px}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:16px}
.kpi{background:var(--card);border:1px solid var(--borde);border-radius:10px;padding:12px 14px}
.kpi .v{font-size:22px;font-weight:700;font-variant-numeric:tabular-nums}
.kpi .l{color:var(--sub);font-size:12.5px}
.aviso{background:var(--ambar-bg);color:var(--ambar);border-radius:8px;padding:9px 12px;margin-bottom:12px;font-size:13px}
.filtros{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:14px}
.chip{border:1px solid var(--borde);background:#fff;border-radius:999px;padding:6px 12px;cursor:pointer;font-size:13px;color:var(--txt)}
.chip.on{background:var(--marca);color:#fff;border-color:var(--marca)}
.chip .n{opacity:.7;margin-left:4px}
input[type=search],select{border:1px solid var(--borde);border-radius:8px;padding:7px 10px;font-size:13px;background:#fff}
input[type=search]{flex:1;min-width:200px}
.card{background:var(--card);border:1px solid var(--borde);border-radius:12px;margin-bottom:12px;overflow:hidden}
.top{display:grid;grid-template-columns:1fr auto;gap:14px;padding:14px 16px}
.badge{display:inline-block;border-radius:6px;padding:2px 8px;font-size:12px;font-weight:600}
.b-lista{background:var(--verde-bg);color:var(--verde)}
.b-verificar{background:var(--azul-bg);color:var(--marca)}
.b-revisar{background:var(--ambar-bg);color:var(--ambar)}
.b-no_conviene{background:var(--rojo-bg);color:var(--rojo)}
.cod{color:var(--sub);font-size:12.5px;margin-left:6px}
.nombre{font-weight:650;font-size:15px;margin:5px 0 2px}
.org{color:var(--sub);font-size:13px}
.cierre{font-size:12.5px;margin-top:6px}
.urg{color:var(--rojo);font-weight:600}
.cifras{text-align:right;min-width:230px}
.total{font-size:19px;font-weight:700;font-variant-numeric:tabular-nums}
.small{font-size:12.5px;color:var(--sub)}
.barra{height:7px;background:var(--gris-bg);border-radius:4px;margin:6px 0 3px;overflow:hidden;position:relative}
.barra i{display:block;height:100%;background:var(--verde);border-radius:4px}
.barra i.over{background:var(--rojo)}
.acc{display:flex;gap:8px;justify-content:flex-end;margin-top:8px;flex-wrap:wrap}
.btn{border:1px solid var(--borde);background:#fff;border-radius:8px;padding:6px 11px;font-size:13px;cursor:pointer;color:var(--txt);text-decoration:none}
.btn.pri{background:var(--marca);border-color:var(--marca);color:#fff}
.det{display:none;border-top:1px solid var(--borde);padding:12px 16px;background:#fbfcfd}
.det.on{display:block}
table{width:100%;border-collapse:collapse;font-size:13px}
th{text-align:left;color:var(--sub);font-weight:600;font-size:12px;border-bottom:1px solid var(--borde);padding:6px}
td{border-bottom:1px solid var(--borde);padding:7px 6px;vertical-align:top}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.conf{font-size:11px;border-radius:5px;padding:1px 6px;font-weight:600}
.c-alta{background:var(--verde-bg);color:var(--verde)}.c-media{background:var(--azul-bg);color:var(--marca)}
.c-baja{background:var(--ambar-bg);color:var(--ambar)}
.resumen{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:12px}
.resumen div{background:#fff;border:1px solid var(--borde);border-radius:8px;padding:8px 10px}
.resumen b{display:block;font-size:15px;font-variant-numeric:tabular-nums}
.motivos{margin:10px 0 0;padding-left:18px;color:var(--ambar);font-size:13px}
.alertas{margin-top:6px;display:flex;flex-wrap:wrap;gap:5px}
.al{font-size:11.5px;border-radius:5px;padding:2px 7px;background:var(--rojo-bg);color:var(--rojo);font-weight:600}
.al.info{background:var(--azul-bg);color:var(--marca)}
.adj{margin-top:14px;border:1px solid var(--borde);border-radius:10px;background:#fff;padding:12px 14px}
.adj h4{margin:0 0 6px;font-size:13.5px}
.adj p{margin:4px 0;font-size:13px}
.adj ul{margin:4px 0 8px;padding-left:18px;font-size:13px}
.adj .cols{display:grid;grid-template-columns:1fr 1fr;gap:4px 18px}
@media (max-width:760px){.adj .cols{grid-template-columns:1fr}}
.vacio{text-align:center;color:var(--sub);padding:50px 0}
a{color:var(--marca)}
@media (max-width:760px){.kpis{grid-template-columns:repeat(2,1fr)}.top{grid-template-columns:1fr}.cifras{text-align:left}
.acc{justify-content:flex-start}.resumen{grid-template-columns:repeat(2,1fr)}table{font-size:12px}.hide-m{display:none}}
</style>
</head>
<body>
<header><div class="hrow"><div><h1>__TITULO__</h1><div class="meta" id="meta"></div></div>
<div class="hbtn"><button id="buscar" class="btn-buscar">Buscar ahora</button><div id="estado-busqueda" class="estado-busqueda"></div></div></div></header>
<main>
  <div id="avisos"></div>
  <section class="kpis" id="kpis"></section>
  <section class="filtros">
    <div id="chips"></div>
    <input type="search" id="q" placeholder="Buscar por producto, organismo o código…">
    <select id="region"><option value="">Todas las regiones</option></select>
    <select id="orden">
      <option value="cierre">Cierra antes</option>
      <option value="utilidad">Mayor utilidad</option>
      <option value="total">Mayor monto</option>
    </select>
  </section>
  <section id="lista"></section>
</main>
<script id="datos" type="application/json">__DATOS__</script>
<script>
const D = JSON.parse(document.getElementById('datos').textContent);
const OPS = D.oportunidades;
const ESTADOS = {lista:'Lista para ofertar', verificar:'Ofertar (verificar)', revisar:'Revisar a mano', no_conviene:'No conviene'};
const fmt = n => n==null ? '—' : '$' + Math.round(n).toLocaleString('es-CL');
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let filtroEstado = '';

document.getElementById('meta').textContent =
  `${D.empresa} · actualizado ${D.generado} · margen objetivo ${D.margen_objetivo}% (${D.modo_margen==='sobre_venta'?'sobre venta':'sobre costo'}), mínimo ${D.margen_minimo}%` + (D.demo ? ' · DATOS DE EJEMPLO' : '');
document.getElementById('avisos').innerHTML = (D.demo ? ['Este panel usa datos de ejemplo. Al configurar el ticket se llenará con Compras Ágiles reales.'] : []).concat(D.avisos || [])
  .map(a => `<div class="aviso">${esc(a)}</div>`).join('');

const ofertables = OPS.filter(o => ['lista','verificar'].includes(o.cot.estado));
document.getElementById('kpis').innerHTML = [
  [OPS.length, 'Compras Ágiles relevantes abiertas'],
  [ofertables.length, 'Listas para ofertar'],
  [fmt(ofertables.reduce((s,o)=>s+o.cot.total,0)), 'Monto ofertable (con IVA)'],
  [fmt(ofertables.reduce((s,o)=>s+o.cot.utilidad,0)), 'Utilidad potencial'],
].map(([v,l]) => `<div class="kpi"><div class="v">${v}</div><div class="l">${l}</div></div>`).join('');

const regiones = [...new Map(OPS.filter(o=>o.region).map(o=>[o.region, o.nombre_region || ('Región '+o.region)])).entries()].sort((a,b)=>a[0]-b[0]);
document.getElementById('region').innerHTML += regiones.map(([id,n]) => `<option value="${id}">${esc(n)}</option>`).join('');

function chips(){
  const c = {'':OPS.length}; OPS.forEach(o => c[o.cot.estado] = (c[o.cot.estado]||0)+1);
  document.getElementById('chips').innerHTML = [['','Todas'],...Object.entries(ESTADOS)]
    .map(([k,l]) => `<button class="chip ${filtroEstado===k?'on':''}" data-e="${k}">${l}<span class="n">${c[k]||0}</span></button>`).join(' ');
  document.querySelectorAll('.chip').forEach(b => b.onclick = () => { filtroEstado = b.dataset.e; chips(); render(); });
}

function cierreTxt(o){
  if(!o.cierre) return 'Cierre no informado';
  const h = o.horas_restantes; let r = '';
  if(h != null) r = h < 24 ? `quedan ${Math.max(0,Math.floor(h))} h` : `quedan ${Math.floor(h/24)} d ${Math.floor(h%24)} h`;
  return `Cierra ${o.cierre.slice(8,10)}-${o.cierre.slice(5,7)} ${o.cierre.slice(11)} · <span class="${h!=null&&h<24?'urg':''}">${r}</span>`;
}

const ALERTAS = {visita_terreno:'Visita a terreno', muestras:'Pide muestras', boleta_garantia:'Boleta de garantía',
  experiencia_previa:'Exige experiencia', instalacion_o_capacitacion:'Instalación / capacitación', marca_especifica:'Marca específica'};
function alertasHtml(o){
  const a = o.adjuntos && o.adjuntos.analisis && o.adjuntos.analisis.alertas; if(!a) return '';
  const xs = Object.entries(ALERTAS).filter(([k]) => a[k]).map(([,l]) => `<span class="al">${l}</span>`);
  (a.certificaciones||[]).forEach(c => xs.push(`<span class="al">${esc(c)}</span>`));
  return xs.length ? `<div class="alertas">${xs.join('')}</div>` : '';
}
function lista(t, xs){ return (xs && xs.length) ? `<h4>${t}</h4><ul>${xs.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>` : ''; }
function adjuntosHtml(o){
  const ad = o.adjuntos; if(!ad || !(ad.archivos||[]).length && !ad.analisis) return '';
  const arch = (ad.archivos||[]).map(esc).join(' · ');
  const a = ad.analisis;
  if(!a){
    const est = ad.estado === 'esperando_descarga' ? 'Esperando que el programa de tu PC descargue los archivos.'
      : ad.estado === 'sin_archivos' ? 'No se pudieron descargar los archivos.' : 'Aún sin análisis.';
    return `<div class="adj"><h4>Adjuntos</h4><p class="small">${arch || 'Sin adjuntos'} — <a href="${esc(o.ficha)}" target="_blank" rel="noopener">ver en la ficha</a>. ${est}</p></div>`;
  }
  const dato = (l, v) => v ? `<p><b>${l}:</b> ${esc(v)}</p>` : '';
  return `<div class="adj"><h4>Informe de adjuntos (IA)</h4>
    <p>${esc(a.resumen)}</p>
    <div class="cols">${dato('Plazo de entrega', a.plazo_entrega)}${dato('Lugar de entrega', a.lugar_entrega)}${dato('Garantía', a.garantia)}${dato('Cómo evalúan', a.criterios_evaluacion)}</div>
    ${lista('Requisitos técnicos', a.requisitos_tecnicos)}${lista('Documentos a presentar', a.documentos_a_presentar)}
    ${(a.riesgos||[]).length ? `<h4 style="color:var(--rojo)">Riesgos</h4><ul>${a.riesgos.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>` : ''}
    <p class="small">Archivos: ${arch} — <a href="${esc(o.ficha)}" target="_blank" rel="noopener">ver en la ficha</a>. Resumen automático: confirma en el documento original antes de ofertar.</p></div>`;
}

function card(o, i){
  const c = o.cot;
  const pres = c.presupuesto;
  const pct = pres ? Math.min(100, 100*c.total/pres) : 0;
  const over = pres && c.total > pres;
  const lineas = c.lineas.map(l => {
    const p = l.precio;
    const prod = p.fuente==='sin_precio' ? '<i>Sin precio encontrado</i>'
      : (p.url ? `<a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.producto)}</a>` : esc(p.producto));
    const conf = p.fuente==='sin_precio' ? '<span class="conf c-baja">sin precio</span>'
      : `<span class="conf c-${p.confianza}">${p.fuente==='tarifa_propia'?'tarifa propia':p.confianza}</span>`;
    const alts = (p.alternativas||[]).length ? `<div class="small">Otras: ${p.alternativas.map(a=>`<a href="${esc(a.url)}" target="_blank" rel="noopener">${esc(a.nombre)}</a> (${fmt(a.precio)})`).join(' · ')}</div>` : '';
    return `<tr><td><b>${esc(l.nombre_solicitado)}</b><div class="small">${esc(l.descripcion_solicitada)}</div></td>
      <td class="n">${l.cantidad.toLocaleString('es-CL')} ${esc(l.unidad)}</td>
      <td>${prod} ${conf}${alts}</td>
      <td class="n hide-m">${p.fuente==='sin_precio'?'—':fmt(p.precio_publicado)}</td>
      <td class="n">${p.fuente==='sin_precio'?'—':fmt(p.costo_neto)}</td>
      <td class="n">${fmt(l.precio_unit_neto)}</td>
      <td class="n">${fmt(l.total_neto)}</td></tr>`;
  }).join('');
  return `<article class="card">
  <div class="top">
    <div>
      <span class="badge b-${c.estado}">${ESTADOS[c.estado]}</span><span class="cod">${esc(o.codigo)}</span>
      <div class="nombre">${esc(o.nombre)}</div>
      <div class="org">${esc(o.organismo)}${o.nombre_region?' · '+esc(o.nombre_region):''}${o.ofertas_recibidas!=null?' · '+o.ofertas_recibidas+' oferta(s) recibidas':''}</div>
      <div class="cierre">${cierreTxt(o)}</div>
      ${alertasHtml(o)}
      ${(o.adjuntos && (o.adjuntos.archivos||[]).length) ? `<div class="small" style="margin-top:4px">📎 ${o.adjuntos.archivos.length} adjunto(s)${o.adjuntos.analisis?' · informe IA listo':''}${o.productos_desde_adjunto?' · productos tomados del adjunto':''}</div>` : ''}
    </div>
    <div class="cifras">
      <div class="small">Tu oferta (con IVA)</div>
      <div class="total">${c.completa?fmt(c.total):'—'}</div>
      ${!c.completa ? '<div class="small" style="color:var(--ambar)">Faltan precios: revisar detalle</div>' : pres ? `<div class="barra"><i class="${over?'over':''}" style="width:${pct}%"></i></div>
      <div class="small">Presupuesto ${fmt(pres)} · ${over?'<b style="color:var(--rojo)">te pasas</b>':'holgura '+fmt(c.holgura_presupuesto)}</div>` : '<div class="small">Sin presupuesto informado</div>'}
      ${c.completa ? `<div class="small">Margen ${c.margen_aplicado_pct}% · utilidad <b>${fmt(c.utilidad)}</b></div>` : ''}
      <div class="acc">
        <button class="btn" data-det="${i}">Ver detalle</button>
        <a class="btn" href="${esc(o.ficha)}" target="_blank" rel="noopener">Ficha Mercado Público</a>
        ${o.pdf_b64 ? `<button class="btn pri" data-pdf="${i}">Cotización PDF</button>` : ''}
      </div>
    </div>
  </div>
  <div class="det" id="det${i}">
    <table><thead><tr><th>Solicitado</th><th class="n">Cant.</th><th>Producto cotizado</th><th class="n hide-m">Precio tienda</th><th class="n">Costo neto u.</th><th class="n">Venta neto u.</th><th class="n">Total neto</th></tr></thead>
    <tbody>${lineas}</tbody></table>
    <div class="resumen">
      <div><span class="small">Neto productos</span><b>${fmt(c.neto_productos)}</b></div>
      <div><span class="small">Despacho</span><b>${fmt(c.despacho)}</b></div>
      <div><span class="small">IVA</span><b>${fmt(c.iva)}</b></div>
      <div><span class="small">Total oferta</span><b>${fmt(c.total)}</b></div>
      <div><span class="small">Tu costo total (neto)</span><b>${fmt(c.costo_total)}</b></div>
      <div><span class="small">Utilidad</span><b>${fmt(c.utilidad)}</b></div>
      <div><span class="small">Margen sobre venta</span><b>${c.margen_real_sobre_venta_pct}%</b></div>
      <div><span class="small">Margen máx. en presupuesto</span><b>${c.margen_maximo_en_presupuesto_pct==null?'—':c.margen_maximo_en_presupuesto_pct+'%'}</b></div>
    </div>
    ${c.motivos.length ? `<ul class="motivos">${c.motivos.map(m=>`<li>${esc(m)}</li>`).join('')}</ul>` : ''}
    ${o.direccion_entrega ? `<p class="small">Entrega: ${esc(o.direccion_entrega)}</p>` : ''}
    ${adjuntosHtml(o)}
  </div>
</article>`;
}

function render(){
  const q = document.getElementById('q').value.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'');
  const reg = document.getElementById('region').value;
  const orden = document.getElementById('orden').value;
  let xs = OPS.map((o,i)=>[o,i]).filter(([o]) => (!filtroEstado || o.cot.estado===filtroEstado) && (!reg || String(o.region)===reg));
  if(q) xs = xs.filter(([o]) => JSON.stringify([o.codigo,o.nombre,o.organismo,o.cot.lineas.map(l=>l.nombre_solicitado+' '+l.descripcion_solicitada),o.adjuntos&&o.adjuntos.analisis&&o.adjuntos.analisis.resumen]).toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'').includes(q));
  const prio = {lista:0, verificar:1, revisar:2, no_conviene:3};
  xs.sort(([a],[b]) => orden==='utilidad' ? b.cot.utilidad-a.cot.utilidad : orden==='total' ? b.cot.total-a.cot.total
    : (prio[a.cot.estado]-prio[b.cot.estado]) || ((a.horas_restantes??1e9)-(b.horas_restantes??1e9)));
  const el = document.getElementById('lista');
  el.innerHTML = xs.length ? xs.map(([o,i]) => card(o,i)).join('') : '<div class="vacio">No hay Compras Ágiles con estos filtros.</div>';
  el.querySelectorAll('[data-det]').forEach(b => b.onclick = () => {
    const d = document.getElementById('det'+b.dataset.det); d.classList.toggle('on');
    b.textContent = d.classList.contains('on') ? 'Ocultar detalle' : 'Ver detalle'; });
  el.querySelectorAll('[data-pdf]').forEach(b => b.onclick = () => {
    const o = OPS[b.dataset.pdf]; const bin = atob(o.pdf_b64); const u = new Uint8Array(bin.length);
    for(let k=0;k<bin.length;k++) u[k] = bin.charCodeAt(k);
    const url = URL.createObjectURL(new Blob([u], {type:'application/pdf'}));
    const a = document.createElement('a'); a.href = url; a.download = o.pdf_nombre; document.body.appendChild(a); a.click();
    setTimeout(() => { URL.revokeObjectURL(url); a.remove(); }, 1000); });
}
['q','region','orden'].forEach(id => document.getElementById(id).addEventListener('input', render));
chips(); render();

// ---- Botón "Buscar ahora" ----------------------------------------------
(function(){
  const btn = document.getElementById('buscar'), est = document.getElementById('estado-busqueda');
  const WF = 'actualizar.yml';
  const api = p => 'https://api.github.com/repos/' + D.repo + p;
  const H = () => ({'Accept':'application/vnd.github+json','Authorization':'Bearer ' + D.gh_token,'X-GitHub-Api-Version':'2022-11-28'});
  const say = t => est.textContent = t;
  if(!D.repo){ btn.style.display='none'; return; }
  if(!D.gh_token){
    btn.onclick = () => { window.open('https://github.com/' + D.repo + '/actions/workflows/' + WF, '_blank', 'noopener');
      say('En GitHub haz clic en "Run workflow" → "Run workflow". En ~15 min recarga esta página.'); };
    return;
  }
  async function ultimaCorrida(){
    const r = await fetch(api('/actions/workflows/' + WF + '/runs?per_page=1'), {headers:H()});
    if(!r.ok) throw new Error('HTTP ' + r.status);
    return ((await r.json()).workflow_runs || [])[0];
  }
  function seguir(desde){
    let t0 = Date.now();
    const tick = async () => {
      try{
        const run = await ultimaCorrida();
        if(!run || new Date(run.created_at).getTime() < desde - 60000){ say('Iniciando búsqueda…'); }
        else if(run.status !== 'completed'){
          const min = Math.floor((Date.now()-new Date(run.created_at).getTime())/60000);
          say('Buscando y cotizando… ' + min + ' min (suele tardar 10–15 min). Puedes cerrar esta página.');
        } else if(run.conclusion === 'success'){
          say('¡Listo! Publicando el panel actualizado…'); setTimeout(() => location.reload(), 60000); return;
        } else { say('La búsqueda terminó con error (' + run.conclusion + '). Revisa GitHub → Actions.'); btn.disabled=false; return; }
      }catch(e){ say('No se pudo consultar el avance (' + e.message + ').'); }
      if(Date.now() - t0 < 45*60000) setTimeout(tick, 20000); else btn.disabled=false;
    };
    tick();
  }
  btn.onclick = async () => {
    btn.disabled = true; say('Solicitando búsqueda…');
    const desde = Date.now();
    try{
      const r = await fetch(api('/actions/workflows/' + WF + '/dispatches'), {method:'POST', headers:H(), body: JSON.stringify({ref:'main'})});
      if(r.status === 204){ try{ sessionStorage.setItem('busqueda_desde', String(desde)); }catch(e){} setTimeout(() => seguir(desde), 5000); }
      else { say('GitHub rechazó la solicitud (HTTP ' + r.status + '). Revisa la llave PANEL_GH_TOKEN.'); btn.disabled=false; }
    }catch(e){ say('Error de conexión: ' + e.message); btn.disabled=false; }
  };
  // Si había una búsqueda en curso (página recargada), seguir mostrando el avance.
  try{ const d = +sessionStorage.getItem('busqueda_desde'); if(d && Date.now()-d < 45*60000){ btn.disabled=true; seguir(d); } }catch(e){}
})();
</script>
</body>
</html>
"""
