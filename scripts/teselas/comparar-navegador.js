// Comparación de las teselas propias (R2) contra Ciudad 3D, lote por lote, desde el navegador del autor.
// Sin bibliotecas externas: lector propio de PMTiles v3 y de Mapbox Vector Tiles. Ciudad 3D se consulta de a un lote
// cada PAUSA ms (dos pedidos por lote: geometría y edificabilidad), como lo hace el sitio. Se pega en la consola de una
// pestaña cualquiera (p. ej. la URL del manifiesto de R2) y se usa así:
//   await TES.iniciar("https://pub-….r2.dev");          // lee el manifiesto y fija la versión
//   TES.correr(["013-017-021", …]);                     // corre en segundo plano; TES.estado muestra el avance
//   TES.muestra(100)                                    // SMP al azar de toda la Ciudad, sacados de las teselas
// Resultado por lote en TES.estado.res: forma (superficie, IoU, centro, desvío máximo), datos (U.E., distritos,
// catalogación) y edificios (cantidad y altura máxima en la tesela).
(() => {
  const EPOK = "https://epok.buenosaires.gob.ar";
  const PAUSA = 600;
  const TES = (window.TES = { estado: { hechos: 0, total: 0, res: [], errores: [] } });
  const esperar = (ms) => new Promise((r) => setTimeout(r, ms));
  const gunzip = async (buf) => new Uint8Array(await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());

  // ——— PMTiles v3 ———
  function varint(b, p) { let v = 0, m = 1, x; do { x = b[p.i++]; v += (x & 0x7f) * m; m *= 128; } while (x & 0x80); return v; }
  function u64(dv, o) { return dv.getUint32(o, true) + dv.getUint32(o + 4, true) * 2 ** 32; }
  function zxyId(z, x, y) {
    let acc = 0; for (let a = 0; a < z; a++) acc += 4 ** a;
    const xy = [x, y]; let d = 0;
    for (let s = 2 ** (z - 1); s >= 1; s /= 2) {
      const rx = (xy[0] & s) > 0 ? 1 : 0, ry = (xy[1] & s) > 0 ? 1 : 0;
      d += s * s * ((3 * rx) ^ ry);
      if (ry === 0) { if (rx === 1) { xy[0] = s - 1 - xy[0]; xy[1] = s - 1 - xy[1]; } const t = xy[0]; xy[0] = xy[1]; xy[1] = t; }
    }
    return acc + d;
  }
  async function rango(url, ini, largo) {
    const r = await fetch(url, { headers: { Range: `bytes=${ini}-${ini + largo - 1}` } });
    if (r.status !== 206) throw new Error(`R2 respondió ${r.status}`);
    return new Uint8Array(await r.arrayBuffer());
  }
  function leerDir(b) {
    const p = { i: 0 }, n = varint(b, p), e = [];
    let id = 0; for (let k = 0; k < n; k++) { id += varint(b, p); e.push({ id }); }
    for (let k = 0; k < n; k++) e[k].run = varint(b, p);
    for (let k = 0; k < n; k++) e[k].len = varint(b, p);
    for (let k = 0; k < n; k++) { const v = varint(b, p); e[k].off = v === 0 && k > 0 ? e[k - 1].off + e[k - 1].len : v - 1; }
    return e;
  }
  const archivos = {};
  async function abrir(url) {
    if (archivos[url]) return archivos[url];
    const h = await rango(url, 0, 127), dv = new DataView(h.buffer);
    const a = { url, raiz: [u64(dv, 8), u64(dv, 16)], hojas: u64(dv, 40), datos: u64(dv, 56), comp: h[97], dirs: new Map() };
    a.dir = async (off, len) => {
      const k = off + ":" + len;
      if (!a.dirs.has(k)) { let b = await rango(url, off, len); if (a.comp === 2) b = await gunzip(b); a.dirs.set(k, leerDir(b)); }
      return a.dirs.get(k);
    };
    return (archivos[url] = a);
  }
  async function tesela(url, z, x, y) {
    const a = await abrir(url), id = zxyId(z, x, y);
    let dir = await a.dir(a.raiz[0], a.raiz[1]);
    for (let prof = 0; prof < 4; prof++) {
      let lo = 0, hi = dir.length - 1, m = -1;
      while (lo <= hi) { const c = (lo + hi) >> 1; if (dir[c].id <= id) { m = c; lo = c + 1; } else hi = c - 1; }
      if (m < 0) return null;
      const e = dir[m];
      if (e.run === 0) { dir = await a.dir(a.hojas + e.off, e.len); continue; }
      if (id >= e.id + e.run) return null;
      let b = await rango(url, a.datos + e.off, e.len);
      if (b[0] === 0x1f && b[1] === 0x8b) b = await gunzip(b);
      return b;
    }
    return null;
  }

  // ——— Mapbox Vector Tile (solo lo necesario) ———
  function pb(b) {
    let i = 0;
    const vi = () => { let v = 0, m = 1, x; do { x = b[i++]; v += (x & 0x7f) * m; m *= 128; } while (x & 0x80); return v; };
    return {
      fin: () => i >= b.length, tag: () => { const t = vi(); return [Math.floor(t / 8), t & 7]; }, vi,
      bytes: () => { const n = vi(); const s = b.subarray(i, i + n); i += n; return s; },
      salto: (w) => { if (w === 0) vi(); else if (w === 1) i += 8; else if (w === 2) { const n = vi(); i += n; } else if (w === 5) i += 4; },
      f64: () => { const v = new DataView(b.buffer, b.byteOffset + i, 8).getFloat64(0, true); i += 8; return v; },
      f32: () => { const v = new DataView(b.buffer, b.byteOffset + i, 4).getFloat32(0, true); i += 4; return v; },
    };
  }
  const td = new TextDecoder();
  const zz = (n) => (n % 2 ? -(n + 1) / 2 : n / 2);
  function empaquetados(b) { const r = pb(b), o = []; while (!r.fin()) o.push(r.vi()); return o; }
  function valor(b) {
    const r = pb(b); let v = null;
    while (!r.fin()) { const [f, w] = r.tag(); if (f === 1) v = td.decode(r.bytes()); else if (f === 2) v = r.f32(); else if (f === 3) v = r.f64(); else if (f === 4 || f === 5) v = r.vi(); else if (f === 6) v = zz(r.vi()); else if (f === 7) v = !!r.vi(); else r.salto(w); }
    return v;
  }
  function capas(b) {
    const r = pb(b), out = {};
    while (!r.fin()) {
      const [f, w] = r.tag(); if (f !== 3) { r.salto(w); continue; }
      const l = pb(r.bytes()), keys = [], vals = [], feats = []; let nombre = "", extent = 4096;
      while (!l.fin()) {
        const [g, w2] = l.tag();
        if (g === 1) nombre = td.decode(l.bytes()); else if (g === 3) keys.push(td.decode(l.bytes())); else if (g === 4) vals.push(valor(l.bytes()));
        else if (g === 5) extent = l.vi(); else if (g === 2) feats.push(l.bytes()); else l.salto(w2);
      }
      out[nombre] = { extent, feats: feats.map((fb) => {
        const q = pb(fb); let tags = [], tipo = 0, geom = [];
        while (!q.fin()) { const [h, w3] = q.tag(); if (h === 2) tags = empaquetados(q.bytes()); else if (h === 3) tipo = q.vi(); else if (h === 4) geom = empaquetados(q.bytes()); else q.salto(w3); }
        const props = {}; for (let k = 0; k < tags.length; k += 2) props[keys[tags[k]]] = vals[tags[k + 1]];
        return { props, tipo, geom };
      }) };
    }
    return out;
  }
  function anillos(cmds) {
    const out = []; let x = 0, y = 0, a = null;
    for (let i = 0; i < cmds.length;) {
      const c = cmds[i++], id = c & 7, n = c >> 3;
      if (id === 7) { if (a) { out.push(a); a = null; } continue; }
      for (let k = 0; k < n; k++) { x += zz(cmds[i++]); y += zz(cmds[i++]); if (id === 1) { if (a) out.push(a); a = [[x, y]]; } else a.push([x, y]); }
    }
    if (a) out.push(a);
    return out;
  }

  // ——— Geometría ———
  const lon2x = (lon, z) => ((lon + 180) / 360) * 2 ** z;
  const lat2y = (lat, z) => ((1 - Math.asinh(Math.tan((lat * Math.PI) / 180)) / Math.PI) / 2) * 2 ** z;
  const x2lon = (x, z) => (x / 2 ** z) * 360 - 180;
  const y2lat = (y, z) => (Math.atan(Math.sinh(Math.PI * (1 - (2 * y) / 2 ** z))) * 180) / Math.PI;
  function aMetros(anis, lon0, lat0) {
    const kx = 111320 * Math.cos((lat0 * Math.PI) / 180), ky = 110574;
    return anis.map((a) => a.map(([lo, la]) => [(lo - lon0) * kx, (la - lat0) * ky]));
  }
  const areaS = (a) => { let s = 0; for (let i = 0, j = a.length - 1; i < a.length; j = i++) s += (a[j][0] + a[i][0]) * (a[j][1] - a[i][1]); return s / 2; };
  // superficie de un conjunto de anillos con regla par-impar: exteriores menos huecos (|área| con el signo del exterior)
  function superficie(anis) { const s = anis.map(areaS); const signoExt = Math.sign(s.reduce((m, v) => (Math.abs(v) > Math.abs(m) ? v : m), 0)) || 1; return Math.abs(s.reduce((t, v) => t + v * signoExt, 0)); }
  function adentro(p, anis) { let c = false; for (const a of anis) for (let i = 0, j = a.length - 1; i < a.length; j = i++) { const [xi, yi] = a[i], [xj, yj] = a[j]; if (yi > p[1] !== yj > p[1] && p[0] < ((xj - xi) * (p[1] - yi)) / (yj - yi) + xi) c = !c; } return c; }
  function cajaDe(anis) { const xs = anis.flat().map((p) => p[0]), ys = anis.flat().map((p) => p[1]); return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]; }
  function comparar(A, B) {
    const ca = cajaDe(A), cb = cajaDe(B), c = [Math.min(ca[0], cb[0]), Math.min(ca[1], cb[1]), Math.max(ca[2], cb[2]), Math.max(ca[3], cb[3])];
    const N = 80; let a = 0, b = 0, ab = 0, sx = [0, 0, 0], sy = [0, 0, 0];
    for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) {
      const p = [c[0] + ((i + 0.5) * (c[2] - c[0])) / N, c[1] + ((j + 0.5) * (c[3] - c[1])) / N];
      const ia = adentro(p, A), ib = adentro(p, B);
      if (ia) { a++; sx[0] += p[0]; sy[0] += p[1]; } if (ib) { b++; sx[1] += p[0]; sy[1] += p[1]; } if (ia && ib) ab++;
    }
    const iou = a + b - ab ? ab / (a + b - ab) : 0;
    const centro = a && b ? Math.hypot(sx[0] / a - sx[1] / b, sy[0] / a - sy[1] / b) : null;
    const dSeg = (p, q, r) => { const dx = r[0] - q[0], dy = r[1] - q[1], L = dx * dx + dy * dy; let t = L ? ((p[0] - q[0]) * dx + (p[1] - q[1]) * dy) / L : 0; t = Math.max(0, Math.min(1, t)); return Math.hypot(p[0] - q[0] - t * dx, p[1] - q[1] - t * dy); };
    const dPol = (p, anis) => Math.min(...anis.map((an) => Math.min(...an.map((q, k) => dSeg(p, q, an[(k + 1) % an.length])))));
    const desvio = Math.max(...A.flat().map((p) => dPol(p, B)), ...B.flat().map((p) => dPol(p, A)));
    return { iou: +iou.toFixed(4), centro_m: centro == null ? null : +centro.toFixed(2), desvio_m: +desvio.toFixed(2) };
  }

  // ——— Lote en las teselas propias ———
  async function deTesela(tema, smp, lon, lat) {
    // un lote grande puede quedar cortado por el borde de la tesela: se baja de zoom hasta que entre entero
    for (const z of tema === "parcelas" ? [17, 16, 15, 14] : [17, 16]) {
      const x = Math.floor(lon2x(lon, z)), y = Math.floor(lat2y(lat, z));
      const b = await tesela(`${TES.base}/${tema}.pmtiles`, z, x, y);
      if (!b) continue;
      const cap = capas(b).default; if (!cap) continue;
      const fs = cap.feats.filter((f) => String(f.props.smp || "").toUpperCase() === smp);
      if (!fs.length) { if (tema === "parcelas") continue; return { feats: [], z }; }
      const E = cap.extent, toca = fs.some((f) => anillos(f.geom).flat().some(([px, py]) => px <= 0 || py <= 0 || px >= E || py >= E));
      if (toca && z > 14 && tema === "parcelas") continue; // cortada por el borde de la tesela: se prueba un zoom menos
      const geo = fs.map((f) => anillos(f.geom).map((a) => a.map(([px, py]) => [x2lon(x + px / E, z), y2lat(y + py / E, z)])));
      return { feats: fs, geo, z, toca };
    }
    return null;
  }

  async function epok(ruta) { const r = await fetch(EPOK + ruta); if (!r.ok) throw new Error(`Ciudad 3D respondió ${r.status}`); return r.json(); }
  const n = (v) => (v == null || v === "" ? 0 : +v);
  async function lote(smp) {
    smp = smp.toUpperCase();
    const g = await epok(`/catastro/geometria/?smp=${encodeURIComponent(smp)}`); await esperar(PAUSA);
    const e = await epok(`/cur3d/seccion_edificabilidad/?smp=${encodeURIComponent(smp)}`); await esperar(PAUSA);
    const geom = g?.features?.[0]?.geometry; if (!geom) return { smp, error: "Ciudad 3D sin geometría" };
    const polis = geom.type === "MultiPolygon" ? geom.coordinates : [geom.coordinates];
    const anisC = polis.flat();
    const pts = anisC.flat(), lon0 = pts.reduce((s, p) => s + p[0], 0) / pts.length, lat0 = pts.reduce((s, p) => s + p[1], 0) / pts.length;
    // punto interior de la parcela de Ciudad 3D para buscar la tesela (el promedio puede caer afuera en lotes en L)
    let lon = lon0, lat = lat0;
    if (!adentro([lon0, lat0], anisC)) { const c = cajaDe(anisC); outer: for (let i = 1; i < 20; i++) for (let j = 1; j < 20; j++) { const p = [c[0] + (i * (c[2] - c[0])) / 20, c[1] + (j * (c[3] - c[1])) / 20]; if (adentro(p, anisC)) { [lon, lat] = p; break outer; } } }
    const pa = await deTesela("parcelas", smp, lon, lat);
    const te = await deTesela("tejido", smp, lon, lat).catch(() => null);
    const out = { smp, lon: +lon.toFixed(6), lat: +lat.toFixed(6) };
    const C = aMetros(anisC, lon0, lat0);
    out.c3d = { sup_m2: +superficie(C).toFixed(1), sup_parcela_c3d: n(e.superficie_parcela), ue: n(e.unidad_edificabilidad?.[0]),
      distritos: (e.distrito_especial || []).map((d) => d.distrito_especifico).filter(Boolean).join(" "), proteccion: e.catalogacion?.proteccion || "" };
    if (!pa) { out.error = "no está en las teselas propias"; return out; }
    const P = aMetros(pa.geo.flat(), lon0, lat0), pr = pa.feats[0].props;
    out.propia = { sup_m2: +superficie(P).toFixed(1), z: pa.z, cortado: !!pa.toca, ue: n(pr.cu_uni_edif_1),
      distritos: [1, 2, 3, 4].map((i) => pr[`cu_dist_${i}_esp`]).filter((v) => v && v !== "0").join(" "), catalogado: n(pr.cu_catalogado), con_cu: pr.con_cu };
    Object.assign(out, comparar(P, C));
    out.dif_sup_pct = out.c3d.sup_m2 ? +((100 * (out.propia.sup_m2 - out.c3d.sup_m2)) / out.c3d.sup_m2).toFixed(2) : null;
    out.edificios = te ? { cantidad: te.feats.length, altura_max: Math.max(0, ...te.feats.map((f) => n(f.props.altura))) } : null;
    return out;
  }

  TES.iniciar = async (raiz) => {
    const m = await fetch(`${raiz}/manifiesto.json`, { cache: "no-store" }).then((r) => r.json());
    TES.base = `${raiz}/v/${m.corrida}`; TES.manifiesto = m; return { corrida: m.corrida, etapa: m.etapa };
  };
  TES.correr = (lista) => {
    const s = TES.estado; s.total += lista.length; s.corriendo = true;
    (async () => {
      for (const smp of lista) {
        try { s.res.push(await lote(smp)); } catch (err) { s.errores.push({ smp, error: String(err.message || err) }); if (/respondió (403|429|5\d\d)/.test(String(err))) { s.frenado = String(err); break; } }
        s.hechos++;
      }
      s.corriendo = false;
    })();
    return `en marcha: ${lista.length} lotes`;
  };
  // SMP al azar de toda la Ciudad: puntos al azar dentro de CABA → parcela de la tesela z17 que contiene el punto
  TES.muestra = async (cuantos, semilla = 1) => {
    let r = semilla; const azar = () => ((r = (r * 16807) % 2147483647) / 2147483647);
    const lim = TES.manifiesto.archivos?.parcelas ? [-58.5304, -34.7038, -58.3351, -34.5275] : null;
    const out = new Set(); let intentos = 0;
    while (out.size < cuantos && intentos < cuantos * 20) {
      intentos++;
      const lon = lim[0] + azar() * (lim[2] - lim[0]), lat = lim[1] + azar() * (lim[3] - lim[1]);
      const z = 17, x = Math.floor(lon2x(lon, z)), y = Math.floor(lat2y(lat, z));
      const b = await tesela(`${TES.base}/parcelas.pmtiles`, z, x, y); if (!b) continue;
      const cap = capas(b).default; if (!cap) continue;
      const E = cap.extent, px = (lon2x(lon, z) - x) * E, py = (lat2y(lat, z) - y) * E;
      const f = cap.feats.find((ft) => adentro([px, py], anillos(ft.geom)));
      if (f && f.props.smp) out.add(String(f.props.smp).toUpperCase());
    }
    return [...out];
  };
})();
