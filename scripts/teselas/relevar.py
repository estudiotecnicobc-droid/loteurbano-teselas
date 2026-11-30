#!/usr/bin/env python3
"""Relevamiento de la Ciudad completa (diagnóstico, sin generar teselas).

Con los mismos archivos de BA Data que usa armar.py (los deja bajar.py), revisa las 99 secciones y deja, por sección:
  - parcelas en Parcelas (2019) y en el Código Urbanístico (2025): cuántas están en las dos, solo en una o en la otra;
  - si el Código trae geometría: cuántas parcelas cambian de forma entre las dos fuentes (IoU < 0,9 y < 0,5);
  - parcelas con Código sin unidad de edificabilidad;
  - edificios del Tejido (2020): volúmenes, parcelas con edificio, volúmenes cuyo SMP no está en Parcelas y cuántos
    se pueden ubicar por posición (el punto interior del volumen dentro de una parcela);
  - manzanas (2026): cuántas, cuántas sin parcelas, parcelas cuya manzana no está y parcelas fuera de su manzana;
  - geometrías corregidas o descartadas.
Además, las fechas reales de cada archivo (cabecera Last-Modified que anota bajar.py) frente a la fecha del catálogo.

Salida: teselas/relevamiento.json y teselas/RELEVAMIENTO.md (en el repositorio) y, en <trabajo>/relevamiento/, las
listas completas en CSV (artefacto de la corrida). No publica nada en la release ni en R2.

Uso: python3 scripts/teselas/relevar.py --trabajo trabajo/teselas [--entrada-geojsonl DIR] [--salida-repo teselas]
"""
import argparse, csv, json, math, os, sys, time
from collections import Counter, defaultdict
from datetime import datetime, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
import armar  # noqa: E402
from armar import clave_parcela, clave_manzana, manzana_de, recorrer, _campo  # noqa: E402

import shapely  # noqa: E402
from shapely.geometry import shape  # noqa: E402
from shapely.validation import make_valid  # noqa: E402

M2 = 111320 * math.cos(math.radians(-34.61)) * 110540  # grados² → m² en la latitud de la Ciudad
MUESTRA = 25  # SMP de ejemplo por sección y categoría en el JSON (las listas completas van en los CSV)


def poligono(g, est, tema):
    if not g or g.get("type") not in ("Polygon", "MultiPolygon"):
        est[tema + "_sin_poligono"] += 1
        return None
    try:
        s = shape(g)
        if s.is_empty:
            est[tema + "_vacias"] += 1
            return None
        if not s.is_valid:
            s = make_valid(s)
            if s.geom_type == "GeometryCollection":
                polis = [x for x in s.geoms if x.geom_type in ("Polygon", "MultiPolygon")]
                s = shapely.union_all(polis) if polis else None
            if s is None or s.is_empty or s.geom_type not in ("Polygon", "MultiPolygon"):
                est[tema + "_descartadas"] += 1
                return None
            est[tema + "_corregidas"] += 1
        return s
    except Exception:  # noqa: BLE001
        est[tema + "_descartadas"] += 1
        return None


def leer_parcelas(ruta, est, tema, con_campos=None):
    """smp → geometría (y campos pedidos). Cuenta los SMP repetidos y sin SMP."""
    geo, campos = {}, {}
    for f in recorrer(ruta):
        est[tema + "_leidos"] += 1
        p = f.get("properties") or {}
        k = clave_parcela(p)
        if not k:
            est[tema + "_sin_smp"] += 1
            continue
        if k in geo:
            est[tema + "_repetidos"] += 1
            continue
        geo[k] = poligono(f.get("geometry"), est, tema)
        if con_campos:
            campos[k] = {c: _campo(p, c) for c in con_campos}
    return geo, campos


def iou_por_pares(a, b):
    """IoU de cada par (vectorizado; si GEOS falla, par por par)."""
    try:
        inter = shapely.area(shapely.intersection(a, b))
    except Exception:  # noqa: BLE001
        inter = []
        for x, y in zip(a, b):
            try:
                inter.append(x.intersection(y).area)
            except Exception:  # noqa: BLE001
                inter.append(float("nan"))
    out = []
    for x, y, i in zip(a, b, inter):
        u = x.area + y.area - i
        out.append(i / u if u > 0 else float("nan"))
    return out


# Sistemas de coordenadas que usa el GCBA (o que pueden venir mal declarados en un SHP).
CANDIDATOS = {
    "como está (ya en lon/lat)": None,
    "lon/lat con ejes invertidos": "invertir",
    "EPSG:9498 POSGAR 2007 / CABA 2019": "EPSG:9498",
    "Gauss-Krüger BA (USIG), datum Campo Inchauspe": "+proj=tmerc +lat_0=-34.6297166 +lon_0=-58.4627 +k=1 +x_0=100000 +y_0=100000 +ellps=intl +towgs84=-148,136,90,0,0,0,0 +units=m +no_defs",
    "Gauss-Krüger BA (variante k 0,999998), datum Campo Inchauspe": "+proj=tmerc +lat_0=-34.629269 +lon_0=-58.4633 +k=0.999998 +x_0=100000 +y_0=100000 +ellps=intl +towgs84=-148,136,90,0,0,0,0 +units=m +no_defs",
    "Gauss-Krüger BA (USIG), sin cambio de datum": "+proj=tmerc +lat_0=-34.6297166 +lon_0=-58.4627 +k=1 +x_0=100000 +y_0=100000 +ellps=intl +units=m +no_defs",
    "EPSG:22185 POSGAR 94 / Argentina 5": "EPSG:22185",
    "EPSG:5347 POSGAR 2007 / Argentina 5": "EPSG:5347",
    "EPSG:22195 Campo Inchauspe / Argentina 5": "EPSG:22195",
    "EPSG:3857 Web Mercator": "EPSG:3857",
}


def caja(geoms):
    b = shapely.bounds([g for g in geoms if g is not None])
    return [round(float(b[:, 0].min()), 4), round(float(b[:, 1].min()), 4), round(float(b[:, 2].max()), 4), round(float(b[:, 3].max()), 4)] if len(b) else None


def transformar(geoms, crs):
    if crs is None:
        return list(geoms)
    if crs == "invertir":
        return list(shapely.transform(geoms, lambda c: c[:, ::-1]))
    from pyproj import Transformer
    t = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    return list(shapely.transform(geoms, lambda c: __import__("numpy").column_stack(t.transform(c[:, 0], c[:, 1]))))


def mediana(v):
    v = sorted(x for x in v if x == x)
    return v[len(v) // 2] if v else float("nan")


def revisar_coordenadas_codigo(p19, c25, fuentes, trabajo, est):
    """Compara una muestra de geometrías del Código con Parcelas. Si no coinciden (IoU mediana < 0,8), vuelve a leer el
    archivo del Código sin reproyectar y prueba los sistemas de coordenadas de CANDIDATOS; si alguno coincide, pasa
    todo el Código a ese sistema. Devuelve el diagnóstico y el Código (corregido o no)."""
    pares = [k for k in sorted(set(p19) & set(c25)) if p19[k] is not None and c25[k] is not None]
    paso = max(1, len(pares) // 400)
    muestra = pares[::paso][:400]
    diag = {"muestra": len(muestra), "caja_parcelas": caja(p19[k] for k in muestra), "caja_codigo": caja(c25[k] for k in muestra)}
    if not muestra:
        return diag, c25
    diag["iou_mediana"] = round(mediana(iou_por_pares([p19[k] for k in muestra], [c25[k] for k in muestra])), 3)
    if diag["iou_mediana"] >= 0.8:
        diag["resultado"] = "coinciden"
        return diag, c25
    origen = (fuentes.get("codigo") or {}).get("archivo")
    if not origen:
        diag["resultado"] = "no coinciden; sin archivo de origen para reintentar"
        return diag, c25
    import subprocess
    datos = armar.desde_zip(origen, trabajo) if origen.lower().endswith(".zip") else origen
    try:
        info = subprocess.run(["ogrinfo", "-so", "-al", datos], capture_output=True, text=True, timeout=120).stdout
        diag["ogrinfo"] = [l.strip() for l in info.splitlines() if any(x in l for x in ("PROJCRS", "GEOGCRS", "PROJCS", "GEOGCS", "Extent", "Geometry", "Feature Count", "Layer SRS", "ID["))][:12]
    except Exception as e:  # noqa: BLE001
        diag["ogrinfo"] = [str(e)[:200]]
    crudo = os.path.join(trabajo, "codigo.crudo.geojsonl")
    subprocess.run(["ogr2ogr", "-f", "GeoJSONSeq", "-a_srs", "EPSG:4326", "-lco", "RS=NO", crudo, datos], check=True)  # sin reproyectar
    c_crudo, _ = leer_parcelas(crudo, Counter(), "crudo")
    diag["caja_codigo_crudo"] = caja(c_crudo[k] for k in muestra if k in c_crudo)
    pruebas, ajustes = {}, {}
    base = [p19[k] for k in muestra if c_crudo.get(k) is not None]
    sm = [c_crudo[k] for k in muestra if c_crudo.get(k) is not None]
    cb = shapely.centroid(base)
    for nombre, crs in CANDIDATOS.items():
        try:
            t = transformar(sm, crs)
            directo = mediana(iou_por_pares(base, t))
            # desplazamiento medido: mediana de la diferencia entre centroides (corrige un datum mal declarado)
            ct = shapely.centroid(t)
            dx = mediana(list(shapely.get_x(cb) - shapely.get_x(ct)))
            dy = mediana(list(shapely.get_y(cb) - shapely.get_y(ct)))
            corrido = mediana(iou_por_pares(base, list(shapely.transform(t, lambda c, dx=dx, dy=dy: c + [dx, dy])))) if abs(dx) < 0.05 and abs(dy) < 0.05 else float("nan")
            pruebas[nombre] = {"iou": round(directo, 3), "iou_con_desplazamiento": round(corrido, 3) if corrido == corrido else None,
                               "desplazamiento_m": [round(dx * 111320 * math.cos(math.radians(-34.61)), 1), round(dy * 110540, 1)]}
            ajustes[nombre] = (dx, dy)
        except Exception as e:  # noqa: BLE001
            pruebas[nombre] = {"error": str(e)[:80]}
    diag["pruebas"] = pruebas
    opciones = []
    for n, v in pruebas.items():
        if isinstance(v.get("iou"), float) and v["iou"] == v["iou"]:
            opciones.append((v["iou"], n, False))
        if isinstance(v.get("iou_con_desplazamiento"), float):
            opciones.append((v["iou_con_desplazamiento"] - 0.02, n, True))  # se prefiere sin desplazamiento si empatan
    opciones.sort(reverse=True)
    if opciones and opciones[0][0] >= 0.8:
        _, mejor, con_corr = opciones[0]
        claves = [k for k, g in c_crudo.items() if g is not None]
        nuevas = transformar([c_crudo[k] for k in claves], CANDIDATOS[mejor])
        if con_corr:
            dx, dy = ajustes[mejor]
            nuevas = list(shapely.transform(nuevas, lambda c: c + [dx, dy]))
        c25 = {**{k: None for k in c_crudo}, **dict(zip(claves, nuevas))}
        v = pruebas[mejor]
        diag["resultado"] = (f"corregido: el archivo dice WGS 84 pero viene en metros; se leyó como «{mejor}»"
                             + (f" con un desplazamiento medido de {v['desplazamiento_m'][0]} m (E) y {v['desplazamiento_m'][1]} m (N)" if con_corr else "")
                             + f" (IoU mediana {v['iou_con_desplazamiento'] if con_corr else v['iou']})")
        est["codigo_reproyectado"] = len(claves)
    else:
        diag["resultado"] = "no coinciden con ningún sistema probado: la comparación de forma no es confiable"
    print(f"[coordenadas] {diag['resultado']}", flush=True)
    return diag, c25


def relevar(trabajo, entradas, salida_repo):
    t0 = time.time()
    cfg = json.load(open(os.path.join(AQUI, "fuentes.json"), encoding="utf-8"))
    fuentes = {}
    if os.path.exists(os.path.join(trabajo, "fuentes.json")):
        fuentes = json.load(open(os.path.join(trabajo, "fuentes.json"), encoding="utf-8")).get("temas", {})
    rutas = {}
    for tema in cfg["temas"]:
        if entradas and os.path.exists(os.path.join(entradas, f"{tema}.geojsonl")):
            rutas[tema] = os.path.join(entradas, f"{tema}.geojsonl")
            continue
        destino = os.path.join(trabajo, f"{tema}.origen.geojsonl")
        if os.path.exists(destino) and os.path.getsize(destino) > 0:
            rutas[tema] = destino
        elif fuentes.get(tema, {}).get("archivo"):
            print(f"[{tema}] convirtiendo", flush=True)
            rutas[tema] = armar.a_geojsonl(fuentes[tema]["archivo"], destino)
    faltan = [t for t in ("parcelas", "codigo", "tejido", "manzanas") if t not in rutas]
    if faltan:
        raise SystemExit(f"Faltan conjuntos: {', '.join(faltan)}")

    est = Counter()
    sec = defaultdict(Counter)
    listas = defaultdict(list)  # categoría → filas para CSV

    print("[parcelas 2019] leyendo", flush=True)
    p19, campos19 = leer_parcelas(rutas["parcelas"], est, "parcelas", ("barrio", "comuna"))
    print(f"  {len(p19)} SMP · {time.time() - t0:.0f} s", flush=True)
    print("[código 2025] leyendo", flush=True)
    c25, campos25 = leer_parcelas(rutas["codigo"], est, "codigo", ("uni_edif_1", "dist_1_grp", "dist_1_esp"))
    c25_con_geo = sum(1 for g in c25.values() if g is not None)
    print(f"  {len(c25)} SMP, {c25_con_geo} con geometría · {time.time() - t0:.0f} s", flush=True)

    ambos = set(p19) & set(c25)
    for k in p19:
        s = sec[k[:3]]
        s["parcelas_2019"] += 1
        if k in c25:
            s["en_ambos"] += 1
        else:
            s["solo_2019"] += 1
            listas["solo_2019"].append({"smp": k, "barrio": (campos19.get(k) or {}).get("barrio")})
    for k in c25:
        s = sec[k[:3]]
        s["codigo_2025"] += 1
        if k not in p19:
            s["solo_2025"] += 1
            listas["solo_2025"].append({"smp": k, "distrito": (campos25.get(k) or {}).get("dist_1_grp")})
        ue = (campos25.get(k) or {}).get("uni_edif_1")
        try:
            ue_ok = float(str(ue).replace(",", ".")) > 0
        except (TypeError, ValueError):
            ue_ok = False
        if not ue_ok:
            s["codigo_sin_ue"] += 1
            listas["codigo_sin_ue"].append({"smp": k, "distrito": (campos25.get(k) or {}).get("dist_1_grp"), "especial": (campos25.get(k) or {}).get("dist_1_esp")})

    # Geometría: Parcelas 2019 contra Código 2025 (antes, controlar que estén en el mismo sistema de coordenadas)
    coord = {}
    if c25_con_geo:
        coord, c25 = revisar_coordenadas_codigo(p19, c25, fuentes, trabajo, est)
    if c25_con_geo and coord.get("resultado", "").startswith(("coinciden", "corregido")):
        pares = sorted(k for k in ambos if p19[k] is not None and c25[k] is not None)
        print(f"[geometría] comparando {len(pares)} parcelas", flush=True)
        ious = iou_por_pares([p19[k] for k in pares], [c25[k] for k in pares])
        for k, v in zip(pares, ious):
            s = sec[k[:3]]
            s["geometria_comparada"] += 1
            if not v == v:  # nan
                s["geometria_error"] += 1
            elif v < 0.9:
                s["geometria_distinta"] += 1
                if v < 0.5:
                    s["geometria_muy_distinta"] += 1
                listas["geometria_distinta"].append({"smp": k, "iou": round(v, 3), "m2_2019": round(p19[k].area * M2, 1), "m2_2025": round(c25[k].area * M2, 1)})
        print(f"  listo · {time.time() - t0:.0f} s", flush=True)

    # Manzanas
    print("[manzanas] leyendo", flush=True)
    mz = {}
    for f in recorrer(rutas["manzanas"]):
        est["manzanas_leidas"] += 1
        k = clave_manzana(f.get("properties") or {})
        if not k:
            est["manzanas_sin_sm"] += 1
            continue
        if k in mz:
            est["manzanas_repetidas"] += 1
            continue
        mz[k] = poligono(f.get("geometry"), est, "manzanas")
    sm_parcelas = {manzana_de(k) for k in p19} | {manzana_de(k) for k in c25}
    for k in mz:
        s = sec[k[:3]]
        s["manzanas"] += 1
        if k not in sm_parcelas:
            s["manzanas_sin_parcelas"] += 1
            listas["manzanas_sin_parcelas"].append({"sm": k})
    fuera_k, fuera_mz, fuera_pt = [], [], []
    for k, g in p19.items():
        m = manzana_de(k)
        if m not in mz:
            sec[k[:3]]["parcela_sin_manzana"] += 1
            listas["parcela_sin_manzana"].append({"smp": k})
        elif g is not None and mz[m] is not None:
            fuera_k.append(k)
            fuera_mz.append(mz[m])
            fuera_pt.append(g.representative_point())
    if fuera_k:
        holgada = {id(g): g.buffer(2 / 111000) for g in mz.values() if g is not None}  # 2 m de tolerancia, una vez por manzana
        dentro = shapely.covers([holgada[id(g)] for g in fuera_mz], fuera_pt)
        for k, ok in zip(fuera_k, dentro):
            if not ok:
                sec[k[:3]]["parcela_fuera_de_su_manzana"] += 1
                listas["parcela_fuera_de_su_manzana"].append({"smp": k})
    print(f"  {len(mz)} manzanas · {time.time() - t0:.0f} s", flush=True)

    # Tejido
    print("[tejido] leyendo", flush=True)
    con_edificio = set()
    pendientes_k, pendientes_pt = [], []
    for f in recorrer(rutas["tejido"]):
        est["tejido_leidos"] += 1
        p = f.get("properties") or {}
        k = clave_parcela(p)
        try:
            h = float(str(_campo(p, "altura") or "").replace(",", "."))
        except ValueError:
            h = float("nan")
        if not (0 < h <= 400):
            est["tejido_sin_altura"] += 1
            continue
        if k and k in p19:
            sec[k[:3]]["volumenes"] += 1
            con_edificio.add(k)
            continue
        g = poligono(f.get("geometry"), est, "tejido")
        if g is None:
            continue
        pendientes_k.append(k)
        pendientes_pt.append(g.representative_point())
    print(f"  {est['tejido_leidos']} volúmenes, {len(pendientes_k)} sin parcela por SMP · {time.time() - t0:.0f} s", flush=True)
    claves19 = [k for k, g in p19.items() if g is not None]
    arbol = shapely.STRtree([p19[k] for k in claves19])
    idx_in, idx_arbol = arbol.query(pendientes_pt, predicate="within") if pendientes_pt else ([], [])
    ubicado = {}
    for i, j in zip(idx_in, idx_arbol):
        ubicado.setdefault(int(i), claves19[int(j)])
    reasig = Counter()
    for i, k in enumerate(pendientes_k):
        nuevo = ubicado.get(i)
        s = sec[(nuevo or k or "s/d")[:3]]
        s["volumenes"] += 1
        if k:
            s["vol_smp_sin_parcela"] += 1
            if k in c25:
                s["vol_smp_solo_en_codigo"] += 1
        else:
            s["vol_sin_smp"] += 1
        if nuevo:
            s["vol_ubicados_por_posicion"] += 1
            con_edificio.add(nuevo)
            if k:
                reasig[(k, nuevo)] += 1
        else:
            s["vol_sin_resolver"] += 1
            listas["tejido_sin_resolver"].append({"smp_tejido": k or "", "lon": round(pendientes_pt[i].x, 6), "lat": round(pendientes_pt[i].y, 6)})
    for (a, b), n in sorted(reasig.items()):
        listas["tejido_reasignado"].append({"smp_tejido": a, "smp_parcela": b, "volumenes": n})
    for k in con_edificio:
        sec[k[:3]]["parcelas_con_edificio"] += 1
    for k in p19:
        if k not in con_edificio:
            sec[k[:3]]["parcelas_sin_edificio"] += 1

    # Salidas
    secciones = {s: dict(sorted(c.items())) for s, c in sorted(sec.items())}
    total = Counter()
    for c in sec.values():
        total.update(c)
    fechas = {}
    for tema, v in fuentes.items():
        fechas[tema] = {"conjunto": v.get("titulo"), "elegido": (v.get("recurso") or {}).get("url"),
                        "recursos": [{"nombre": x.get("nombre"), "formato": x.get("formato"), "url": x.get("url"), "fecha_catalogo": (x.get("modificado") or "")[:10],
                                      "last_modified": (x.get("cdn") or {}).get("last_modified"), "bytes": (x.get("cdn") or {}).get("bytes")} for x in v.get("inventario", [])]}
    res = {
        "generado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "corrida": os.environ.get("GITHUB_RUN_ID", "local"),
        "nota": "Diagnóstico con datos de BA Data (CC BY 2.5 AR). No incluye resultados de LoteUrbano.",
        "duracion_s": round(time.time() - t0),
        "codigo_trae_geometria": bool(c25_con_geo),
        "coordenadas_codigo": coord,
        "forma_comparable": bool(c25_con_geo) and coord.get("resultado", "").startswith(("coinciden", "corregido")),
        "generales": dict(sorted(est.items())),
        "total": dict(sorted(total.items())),
        "secciones": secciones,
        "muestras": {cat: {} for cat in listas},
        "fechas": fechas,
    }
    for cat, filas in listas.items():
        por = defaultdict(list)
        for f in filas:
            clave = f.get("smp") or f.get("sm") or f.get("smp_parcela") or f.get("smp_tejido") or ""
            if len(por[clave[:3]]) < MUESTRA:
                por[clave[:3]].append(clave)
        res["muestras"][cat] = dict(sorted(por.items()))
    carpeta = os.path.join(trabajo, "relevamiento")
    os.makedirs(carpeta, exist_ok=True)
    for cat, filas in listas.items():
        if not filas:
            continue
        with open(os.path.join(carpeta, f"{cat}.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
            w.writeheader()
            w.writerows(filas)
    os.makedirs(salida_repo, exist_ok=True)
    json.dump(res, open(os.path.join(salida_repo, "relevamiento.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(os.path.join(salida_repo, "RELEVAMIENTO.md"), "w", encoding="utf-8").write(markdown(res))
    try:
        import resource
        mem = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    except Exception:  # noqa: BLE001
        mem = 0
    print(f"[listo] {len(secciones)} secciones · {time.time() - t0:.0f} s · memoria máxima {mem:.0f} MB", flush=True)
    return res


def pct(a, b):
    return f"{100 * a / b:.1f} %" if b else "–"


def markdown(r):
    t, g = r["total"], r["generales"]
    L = ["# Relevamiento de la Ciudad completa", "",
         f"Corrida {r['corrida']} · {r['generado']} · {len(r['secciones'])} secciones · {r['duracion_s']} s. "
         "Solo datos de BA Data (CC BY 2.5 AR): Parcelas, Código Urbanístico, Tejido Urbano y Manzanas.", "",
         "## Resumen", "",
         f"- **Parcelas 2019:** {t.get('parcelas_2019', 0):,} · **Código Urbanístico 2025:** {t.get('codigo_2025', 0):,} · en las dos: {t.get('en_ambos', 0):,}.",
         f"- **Solo en Parcelas 2019** (probablemente unificadas o renumeradas después): {t.get('solo_2019', 0):,}. "
         f"**Solo en el Código 2025** (probablemente subdivisiones o englobamientos nuevos): {t.get('solo_2025', 0):,}.",
         ]
    co = r.get("coordenadas_codigo") or {}
    if r["codigo_trae_geometria"] and not r.get("forma_comparable"):
        L.append(f"- **Geometría:** el Código trae polígonos, pero no coinciden con Parcelas en ningún sistema de coordenadas probado "
                 f"(IoU mediana {co.get('iou_mediana')}). No se compara la forma; ver «coordenadas_codigo» en relevamiento.json.")
    elif r["codigo_trae_geometria"]:
        if co.get("resultado", "").startswith("corregido"):
            L.append(f"- **Coordenadas del Código:** {co['resultado']}. Las teselas no se ven afectadas: armar.py toma del Código solo atributos, no la forma.")
        L.append(f"- **Geometría:** de {t.get('geometria_comparada', 0):,} parcelas comparadas, {t.get('geometria_distinta', 0):,} cambian de forma entre 2019 y 2025 "
                 f"(IoU < 0,9; {pct(t.get('geometria_distinta', 0), t.get('geometria_comparada', 0))}) y {t.get('geometria_muy_distinta', 0):,} cambian mucho (IoU < 0,5).")
    else:
        L.append("- **Geometría:** el archivo del Código Urbanístico no trae polígonos; no se pudo comparar la forma de las parcelas.")
    L += [f"- **Código sin unidad de edificabilidad:** {t.get('codigo_sin_ue', 0):,} parcelas (plazas, APH, distritos U y otros casos a revisar).",
          f"- **Tejido 2020:** {g.get('tejido_leidos', 0):,} volúmenes leídos ({g.get('tejido_sin_altura', 0):,} sin altura). "
          f"Con SMP que no está en Parcelas: {t.get('vol_smp_sin_parcela', 0):,} (de ellos, {t.get('vol_smp_solo_en_codigo', 0):,} con SMP que sí figura en el Código 2025); "
          f"sin SMP: {t.get('vol_sin_smp', 0):,}. **Ubicados por posición:** {t.get('vol_ubicados_por_posicion', 0):,}; sin resolver: {t.get('vol_sin_resolver', 0):,}.",
          f"- **Parcelas con edificio:** {t.get('parcelas_con_edificio', 0):,}; sin edificio en el Tejido: {t.get('parcelas_sin_edificio', 0):,} "
          "(baldíos, plazas o construcciones posteriores a 2020).",
          f"- **Manzanas 2026:** {t.get('manzanas', 0):,}; sin parcelas en ninguna de las dos fuentes: {t.get('manzanas_sin_parcelas', 0):,}. "
          f"Parcelas cuya manzana no está: {t.get('parcela_sin_manzana', 0):,}; parcelas fuera de su manzana (más de 2 m): {t.get('parcela_fuera_de_su_manzana', 0):,}.",
          f"- **Geometrías corregidas / descartadas:** Parcelas {g.get('parcelas_corregidas', 0)}/{g.get('parcelas_descartadas', 0)}, "
          f"Código {g.get('codigo_corregidas', 0)}/{g.get('codigo_descartadas', 0)}, Manzanas {g.get('manzanas_corregidas', 0)}/{g.get('manzanas_descartadas', 0)}.",
          "", "## Fechas de los archivos", "",
          "La fecha del catálogo es la de los metadatos del recurso; *Last-Modified* es la del archivo publicado en el CDN.", "",
          "| Conjunto | Recurso | Formato | Fecha catálogo | Last-Modified (CDN) | MB | Usado |", "|---|---|---|---|---|---:|---|"]
    for tema, f in r["fechas"].items():
        for x in f["recursos"]:
            mb = f"{x['bytes'] / 1e6:.1f}" if x.get("bytes") else "–"
            L.append(f"| {f['conjunto'] or tema} | {x['nombre']} | {x['formato']} | {x['fecha_catalogo'] or '–'} | {x['last_modified'] or '–'} | {mb} | {'**sí**' if x['url'] == f['elegido'] else ''} |")
    L += ["", "## Por sección", "",
          "| Sec. | Parcelas 2019 | Código 2025 | Solo 2019 | Solo 2025 | Forma distinta | Sin U.E. | Con edificio | Vol. sin parcela | Ubicados | Sin resolver | Manzanas | Mz. sin parcelas |",
          "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for s, c in r["secciones"].items():
        L.append(f"| {s} | {c.get('parcelas_2019', 0)} | {c.get('codigo_2025', 0)} | {c.get('solo_2019', 0)} | {c.get('solo_2025', 0)} | {c.get('geometria_distinta', 0)} | "
                 f"{c.get('codigo_sin_ue', 0)} | {c.get('parcelas_con_edificio', 0)} | {c.get('vol_smp_sin_parcela', 0) + c.get('vol_sin_smp', 0)} | {c.get('vol_ubicados_por_posicion', 0)} | "
                 f"{c.get('vol_sin_resolver', 0)} | {c.get('manzanas', 0)} | {c.get('manzanas_sin_parcelas', 0)} |")
    L += ["", "Las listas completas (CSV) quedan como artefacto de la corrida en GitHub Actions; en `relevamiento.json` hay hasta "
          f"{MUESTRA} SMP de ejemplo por sección y categoría.", ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trabajo", default="trabajo/teselas")
    ap.add_argument("--entrada-geojsonl", default=None)
    ap.add_argument("--salida-repo", default=os.path.join(RAIZ, "teselas"))
    a = ap.parse_args()
    relevar(a.trabajo, a.entrada_geojsonl, a.salida_repo)


if __name__ == "__main__":
    main()
