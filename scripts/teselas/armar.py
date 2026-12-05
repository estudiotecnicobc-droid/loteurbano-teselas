#!/usr/bin/env python3
"""Teselas propias, paso 2: recortar al alcance, unir por SMP, validar y generar los PMTiles.

Lee <trabajo>/fuentes.json (lo deja bajar.py), pasa cada archivo a GeoJSONSeq en EPSG:4326 con ogr2ogr, recorta al
alcance de teselas/alcance.json, une el Código Urbanístico a las parcelas por SMP, corrige o descarta geometrías
inválidas y deja:
  <trabajo>/geo/<tema>.geojsonl        lo que entra en las teselas
  <trabajo>/reporte.json               conteos, parcelas sin datos y esquema de cada conjunto
  <trabajo>/pmtiles/<tema>.pmtiles     con --tippecanoe (una capa «default» por tema, zoom 13 a 17; tejido, 15 a 17)
  teselas/avance.json y AVANCE.md      el avance por sección (se guarda en la rama)

En las teselas solo van datos públicos de BA Data: nunca resultados del motor de LoteUrbano.

Uso: python3 scripts/teselas/armar.py --trabajo trabajo/teselas [--tippecanoe] [--entrada-geojsonl DIR]
"""
import argparse, json, os, re, shutil, subprocess, sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))
CABA = (-58.56, -34.72, -58.32, -34.52)  # caja de control de coordenadas (lon/lat)
ATRIBUCION = "Datos: GCBA – BA Data, CC BY 2.5 AR"

try:
    from shapely.geometry import shape, mapping
    from shapely.validation import make_valid
    from shapely import set_precision
except Exception:  # noqa: BLE001
    shape = None

# ───────── nomenclatura ─────────
_PARTE = re.compile(r"^0*(\d+)([A-Z]?)$")


def _pad(x):
    m = _PARTE.match(str(x).strip().upper())
    return (m.group(1).zfill(3) + m.group(2)) if m else None


def normalizar_smp(v):
    """«13-17-21», «013-017-021», «013-017-021a» → «013-017-021»/«013-017-021A»; otra cosa → None."""
    partes = re.split(r"[-/ ]+", str(v or "").strip().upper())
    if len(partes) != 3:
        return None
    p = [_pad(x) for x in partes]
    return "-".join(p) if all(p) else None


def manzana_de(smp):
    """«013-017-021» → «013-017»; «001-018B-014» → «001-018B» (no cortar por cantidad de caracteres: hay manzanas con letra)."""
    return smp.rsplit("-", 1)[0]


def normalizar_sm(v):
    partes = re.split(r"[-/ ]+", str(v or "").strip().upper())
    if len(partes) < 2:
        return None
    p = [_pad(x) for x in partes[:2]]
    return "-".join(p) if all(p) else None


def _campo(props, *nombres):
    low = {k.lower(): k for k in props}
    for n in nombres:
        if n in low and props[low[n]] not in (None, ""):
            return props[low[n]]
    return None


def clave_parcela(props):
    v = _campo(props, "smp", "smp1", "smp_norm", "nomenclatura")
    if v is not None:
        s = normalizar_smp(v)
        if s:
            return s
    s, m, p = _campo(props, "seccion", "secc", "sec"), _campo(props, "manzana", "manz", "mza"), _campo(props, "parcela", "parc")
    if s is not None and m is not None and p is not None:
        return normalizar_smp(f"{s}-{m}-{p}")
    return None


def clave_manzana(props):
    v = _campo(props, "sm", "smp", "seccion_manzana", "nomenclatura")
    if v is not None:
        s = normalizar_sm(v)
        if s:
            return s
    s, m = _campo(props, "seccion", "secc", "sec"), _campo(props, "manzana", "manz", "mza")
    if s is not None and m is not None:
        return normalizar_sm(f"{s}-{m}")
    return None


# ───────── alcance ─────────
def leer_alcance(lista):
    """Devuelve (prefijos de manzana o sección, lotes foco, ciudad completa, radios, secciones con linderas).

    «SSS-MMM-PPP@250» = el lote, su manzana y todas las manzanas a menos de 250 m del lote (inmediaciones).
    «SSS+» = la sección y sus secciones linderas (se calculan con las manzanas)."""
    prefijos, focos, todo, radios, linderas = set(), set(), False, {}, set()
    for e in lista:
        e = str(e).strip().upper()
        if e.endswith("+") and _pad(e[:-1].strip()) and "-" not in e:
            linderas.add(_pad(e[:-1].strip()))
            prefijos.add(_pad(e[:-1].strip()))
            continue
        if "@" in e and not e.startswith("("):
            lote, _, metros = e.partition("@")
            s = normalizar_smp(lote.strip())
            try:
                r = float(metros.strip().rstrip("M"))
            except ValueError:
                r = 0
            if not s or not 0 < r <= 2000:
                raise SystemExit(f"Alcance no reconocido: «{e}» (formato SSS-MMM-PPP@metros, hasta 2000 m)")
            focos.add(s)
            prefijos.add(manzana_de(s))
            radios[s] = r
            continue
        if e == "*":
            todo = True
        elif e.startswith("("):
            continue  # nota, no es un alcance
        elif normalizar_smp(e):
            s = normalizar_smp(e)
            focos.add(s)
            prefijos.add(manzana_de(s))  # la manzana entera del lote
        elif normalizar_sm(e) and e.count("-") == 1:
            prefijos.add(normalizar_sm(e))
        elif _pad(e):
            prefijos.add(_pad(e))
        else:
            raise SystemExit(f"Alcance no reconocido: «{e}»")
    return prefijos, focos, todo, radios, linderas


def ampliar_por_radio(rutas, radios, prefijos):
    """Suma a los prefijos las manzanas a menos de r metros de cada lote foco con radio. Devuelve el detalle."""
    import math
    if not radios or "parcelas" not in rutas or "manzanas" not in rutas:
        return {}
    centros = {}
    for f in recorrer(rutas["parcelas"]):
        k = clave_parcela(f.get("properties") or {})
        if k in radios and k not in centros and f.get("geometry"):
            try:
                c = shape(f["geometry"]).representative_point()
            except Exception:  # noqa: BLE001
                c = shape(f["geometry"]).centroid
            centros[k] = (c.x, c.y)
            if len(centros) == len(radios):
                break
    detalle = {k: {"radio_m": r, "centro": [round(v, 6) for v in centros[k]] if k in centros else None, "manzanas": []} for k, r in radios.items()}
    if not centros:
        return detalle
    for f in recorrer(rutas["manzanas"]):
        sm = clave_manzana(f.get("properties") or {})
        if not sm or not f.get("geometry"):
            continue
        minx, miny, maxx, maxy = shape(f["geometry"]).bounds
        for k, (x, y) in centros.items():
            kx, ky = 111320 * math.cos(math.radians(y)), 110540
            dx, dy = max(minx - x, 0, x - maxx) * kx, max(miny - y, 0, y - maxy) * ky
            if math.hypot(dx, dy) <= radios[k]:
                prefijos.add(sm)
                detalle[k]["manzanas"].append(sm)
    for d in detalle.values():
        d["manzanas"] = sorted(set(d["manzanas"]))
        print(f"[alcance] radio {d['radio_m']:.0f} m: {len(d['manzanas'])} manzanas", flush=True)
    return detalle


def ampliar_linderas(rutas, secciones, prefijos, margen_m=40):
    """«SSS+» = la sección y todas las secciones con alguna manzana a menos de margen_m metros (cruzando la calle).

    Se calcula con el conjunto de Manzanas: no hace falta el plano de secciones. Devuelve el detalle por sección."""
    if not secciones or "manzanas" not in rutas or shape is None:
        return {}
    from shapely import STRtree
    from shapely.ops import unary_union
    grados = margen_m / 111000
    geoms, secs = [], []
    for f in recorrer(rutas["manzanas"]):
        sm = clave_manzana(f.get("properties") or {})
        if not sm or not f.get("geometry"):
            continue
        try:
            g = shape(f["geometry"])
            g = g if g.is_valid else make_valid(g)
        except Exception:  # noqa: BLE001
            continue
        geoms.append(g)
        secs.append(sm[:3])
    arbol = STRtree(geoms)
    detalle = {}
    for s in sorted(secciones):
        propias = [g for g, x in zip(geoms, secs) if x == s]
        if not propias:
            detalle[s] = {"linderas": [], "aviso": "sección sin manzanas"}
            continue
        zona = unary_union(propias).buffer(grados)
        linderas = sorted({secs[i] for i in arbol.query(zona, predicate="intersects")} - {s})
        prefijos.update([s, *linderas])
        detalle[s] = {"margen_m": margen_m, "linderas": linderas}
        print(f"[alcance] sección {s}: linderas {', '.join(linderas) or '(ninguna)'}", flush=True)
    return detalle


class Ubicador:
    """Busca la parcela que contiene un edificio del Tejido cuando su SMP no está en Parcelas (subdivisiones o
    renumeraciones posteriores al relevamiento, o volúmenes sin SMP). Toma el punto interior del volumen; si cae en el
    borde, la parcela que se lleva más de la mitad de su superficie."""

    def __init__(self, parcelas):
        self.ok = shape is not None and bool(parcelas)
        if not self.ok:
            return
        from shapely import STRtree
        self.smp = [k for k, _, _ in parcelas]
        self.geoms = [shape(g) for _, _, g in parcelas]
        self.arbol = STRtree(self.geoms)
        xs = [b for g in self.geoms for b in (g.bounds[0], g.bounds[2])]
        ys = [b for g in self.geoms for b in (g.bounds[1], g.bounds[3])]
        self.caja = (min(xs), min(ys), max(xs), max(ys))

    def en_caja(self, g):
        p = primer_punto((g or {}).get("coordinates")) if self.ok else None
        return p is not None and self.caja[0] <= p[0] <= self.caja[2] and self.caja[1] <= p[1] <= self.caja[3]

    def parcela_de(self, g):
        if not self.ok:
            return None
        try:
            v = shape(g)
            punto = v.representative_point()
        except Exception:  # noqa: BLE001
            return None
        # Se mide siempre qué parte del volumen cae en cada parcela (antes, si el punto interior caía en una sola,
        # se la elegía sin medir): gana la parcela con más de la mitad del volumen; si ninguna, queda sin resolver.
        area = v.area or 0
        if not area:  # volumen degenerado: alcanza con el punto interior
            dentro = list(self.arbol.query(punto, predicate="intersects"))
            return self.smp[dentro[0]] if len(dentro) == 1 else None
        mejor, mejor_a = None, 0.0
        for i in self.arbol.query(v, predicate="intersects"):
            a = self.geoms[i].intersection(v).area
            if a > mejor_a:
                mejor, mejor_a = i, a
        return self.smp[mejor] if mejor is not None and area and mejor_a / area > 0.5 else None

    def parcela_por_punto(self, g):
        """Parcela donde cae el punto interior del volumen (sin medir superficie): solo para no dejar de dibujar un
        edificio sin SMP que se reparte entre dos parcelas sin mayoría; se marca como «compartido»."""
        if not self.ok:
            return None
        try:
            punto = shape(g).representative_point()
        except Exception:  # noqa: BLE001
            return None
        dentro = list(self.arbol.query(punto, predicate="intersects"))
        return self.smp[dentro[0]] if len(dentro) == 1 else None


def en_alcance(clave, prefijos, todo):
    if not clave:
        return False
    return todo or any(clave == p or clave.startswith(p + "-") for p in prefijos)


# ───────── lectura ─────────
PREFERIDOS = (".shp", ".gpkg", ".geojson", ".json", ".csv")


def desde_zip(archivo, trabajo, nivel=0):
    """Descomprime un ZIP de BA Data y devuelve la ruta del archivo de datos que tiene adentro.

    Los ZIP no siempre traen los datos en la raíz: pueden venir en una subcarpeta, con varios archivos o con otro ZIP
    adentro. Se descomprime en <trabajo>/zip/<nombre>/ (con zipfile o, si usa un método que Python no lee, con unzip)
    y se elige el archivo por extensión, en el orden de PREFERIDOS; si hay varios, el más grande."""
    import zipfile
    carpeta = os.path.join(trabajo, "zip", re.sub(r"[^\w.-]+", "_", os.path.basename(archivo)))
    shutil.rmtree(carpeta, ignore_errors=True)
    os.makedirs(carpeta, exist_ok=True)
    try:
        with zipfile.ZipFile(archivo) as z:
            z.extractall(carpeta)
    except (NotImplementedError, zipfile.BadZipFile) as e:
        if not shutil.which("unzip"):
            raise SystemExit(f"No se pudo abrir {archivo}: {e}")
        print(f"  [zip] {e}: se usa unzip", flush=True)
        subprocess.run(["unzip", "-o", "-q", archivo, "-d", carpeta], check=True)
    todos = [os.path.join(r, n) for r, _, ns in os.walk(carpeta) for n in ns if not n.startswith(("._", "."))]
    print(f"  [zip] {os.path.basename(archivo)}: {', '.join(sorted(os.path.relpath(t, carpeta) for t in todos)[:12])}", flush=True)
    for ext in PREFERIDOS:
        c = [t for t in todos if t.lower().endswith(ext)]
        if c:
            return max(c, key=os.path.getsize)
    anidados = [t for t in todos if t.lower().endswith(".zip")]
    if anidados and nivel < 2:
        return desde_zip(max(anidados, key=os.path.getsize), trabajo, nivel + 1)
    raise SystemExit(f"{archivo}: no hay un archivo de datos adentro ({len(todos)} archivos)")


def a_geojsonl(archivo, destino):
    """Cualquier formato de BA Data (GeoJSON, SHP en ZIP, CSV con WKT) → GeoJSONSeq EPSG:4326."""
    if archivo.endswith((".geojsonl", ".geojsons", ".jsonl")):
        return archivo
    if not shutil.which("ogr2ogr"):
        raise SystemExit("Falta ogr2ogr (GDAL)")
    origen = desde_zip(archivo, os.path.dirname(destino)) if archivo.lower().endswith(".zip") else archivo
    cmd = ["ogr2ogr", "-f", "GeoJSONSeq", "-t_srs", "EPSG:4326", "-lco", "RS=NO", "-lco", "COORDINATE_PRECISION=7", destino, origen]
    if archivo.lower().endswith(".csv"):
        cmd[1:1] = ["-oo", "GEOM_POSSIBLE_NAMES=geometry,geom,wkt,the_geom", "-oo", "KEEP_GEOM_COLUMNS=NO", "-s_srs", "EPSG:4326"]
    print("  " + " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)
    return destino


def recorrer(ruta):
    with open(ruta, encoding="utf-8", errors="replace") as f:
        for linea in f:
            linea = linea.strip().lstrip("\x1e")
            if linea:
                yield json.loads(linea)


def corto(v):
    return isinstance(v, (int, float, bool)) or (isinstance(v, str) and len(v) <= 80)


def vacio_no(v):
    """Verdadero si el campo trae un valor (no vacío, no cero, no «-»)."""
    if v is None:
        return False
    t = str(v).strip()
    return t not in ("", "0", "0.0", "-", "None", "null")


def elegir_campos(props, campos, prefijo="", excluir=()):
    out = {}
    low = {k.lower(): k for k in props}
    claves = [low[c.lower()] for c in campos if c.lower() in low] if campos is not None else list(props)
    for k in claves:
        v = props[k]
        if v is None or v == "" or not corto(v) or k.lower() in excluir:
            continue
        out[prefijo + k.lower()] = v
    return out


def geometria(g, est):
    """Valida y corrige la geometría; None si queda vacía o no es un polígono."""
    if not g or g.get("type") not in ("Polygon", "MultiPolygon"):
        est["no_poligono"] += 1
        return None
    if shape is None:
        return g
    try:
        s = shape(g)
        if s.is_empty:
            est["vacias"] += 1
            return None
        if not s.is_valid:
            s = make_valid(s)
            if s.geom_type == "GeometryCollection":
                from shapely.geometry import MultiPolygon
                polis = [x for x in s.geoms if x.geom_type in ("Polygon", "MultiPolygon")]
                s = MultiPolygon([p for x in polis for p in (x.geoms if x.geom_type == "MultiPolygon" else [x])]) if polis else None
            if s is None or s.is_empty or s.geom_type not in ("Polygon", "MultiPolygon"):
                est["invalidas_descartadas"] += 1
                return None
            est["invalidas_corregidas"] += 1
        s = set_precision(s, 1e-7)
        if s.is_empty:
            est["vacias"] += 1
            return None
        return mapping(s)
    except Exception:  # noqa: BLE001
        est["invalidas_descartadas"] += 1
        return None


def primer_punto(c):
    """Primer vértice de unas coordenadas GeoJSON, salteando anillos o partes vacías; None si no hay ninguno."""
    if not c:
        return None
    if isinstance(c[0], (int, float)):
        return c
    for x in c:
        p = primer_punto(x)
        if p is not None:
            return p
    return None


def caja_ok(g):
    p = primer_punto((g or {}).get("coordinates"))
    return p is not None and CABA[0] <= p[0] <= CABA[2] and CABA[1] <= p[1] <= CABA[3]


def esquema(ruta, n=3000):
    """Campos del conjunto con hasta tres valores de muestra (para fijar la lista de campos antes de la ciudad completa)."""
    vistos = defaultdict(list)
    for i, f in enumerate(recorrer(ruta)):
        if i >= n:
            break
        for k, v in (f.get("properties") or {}).items():
            if v not in (None, "") and len(vistos[k]) < 3 and v not in vistos[k]:
                vistos[k].append(v if corto(v) else str(v)[:80] + "…")
            vistos.setdefault(k, [])
    return dict(vistos)


# ───────── armado ─────────
def armar(trabajo, alcance_json, entradas, tippecanoe):
    cfg = json.load(open(os.path.join(AQUI, "fuentes.json"), encoding="utf-8"))
    alc = json.load(open(alcance_json, encoding="utf-8"))
    prefijos, focos, todo, radios, linderas = leer_alcance(alc["alcance"])
    geo = os.path.join(trabajo, "geo")
    os.makedirs(geo, exist_ok=True)
    rutas = {}
    for tema in cfg["temas"]:
        if entradas and os.path.exists(os.path.join(entradas, f"{tema}.geojsonl")):
            rutas[tema] = os.path.join(entradas, f"{tema}.geojsonl")
            continue
        info = json.load(open(os.path.join(trabajo, "fuentes.json"), encoding="utf-8"))["temas"].get(tema, {})
        if not info.get("archivo"):
            print(f"[{tema}] sin archivo: se omite", flush=True)
            continue
        print(f"[{tema}] convirtiendo", flush=True)
        rutas[tema] = a_geojsonl(info["archivo"], os.path.join(trabajo, f"{tema}.origen.geojsonl"))

    rep = {"generado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "etapa": alc.get("etapa"), "alcance": alc["alcance"], "temas": {}, "avisos": []}
    est = lambda: Counter()  # noqa: E731

    if radios:
        rep["radios"] = ampliar_por_radio(rutas, radios, prefijos)
    if linderas:
        rep["linderas"] = ampliar_linderas(rutas, linderas, prefijos)

    # Código Urbanístico por parcela (solo atributos; se une a las parcelas)
    cu, cu_dup, e_cu = {}, 0, est()
    if "codigo" in rutas:
        t = cfg["temas"]["codigo"]
        for f in recorrer(rutas["codigo"]):
            e_cu["leidos"] += 1
            k = clave_parcela(f.get("properties") or {})
            if not k:
                e_cu["sin_smp"] += 1
                continue
            if not en_alcance(k, prefijos, todo):
                continue
            if k in cu:
                cu_dup += 1
                continue
            cu[k] = elegir_campos(f["properties"], t.get("campos"), t.get("prefijo", "cu_"), excluir=("smp", "smp1"))
        e_cu["en_alcance"] = len(cu)
        e_cu["duplicados"] = cu_dup
        rep["temas"]["codigo"] = {**e_cu, "campos": esquema(rutas["codigo"])}

    # Parcelas del alcance (se leen primero: los edificios que no cruzan por SMP se ubican por posición)
    parcelas, vistas, e_pa, por_sec = [], set(), est(), defaultdict(Counter)
    indice_pa, repetidas, sin_norma = {}, [], []
    e_pa["sin_ue_ni_distrito"] += 0  # que la cuenta figure en el reporte aunque sea 0
    e_pa["sin_ue_con_distrito"] += 0  # SMP → posición en «parcelas»; SMP repetidos (se queda la primera, como relevar.py)
    if "parcelas" in rutas:
        t = cfg["temas"]["parcelas"]
        for f in recorrer(rutas["parcelas"]):
            e_pa["leidos"] += 1
            p = f.get("properties") or {}
            k = clave_parcela(p)
            if not k:
                e_pa["sin_smp"] += 1
                continue
            if not en_alcance(k, prefijos, todo):
                continue
            g = geometria(f.get("geometry"), e_pa)
            if g is None:
                continue
            if not caja_ok(g):
                e_pa["fuera_de_caba"] += 1
                continue
            if k in vistas:  # no se dibuja dos veces: se anota si la forma es la misma o distinta
                e_pa["smp_repetido"] += 1
                igual = parcelas[indice_pa[k]][2] == g
                e_pa["smp_repetido_misma_forma" if igual else "smp_repetido_forma_distinta"] += 1
                if len(repetidas) < 200:
                    repetidas.append({"smp": k, "misma_forma": igual})
                continue
            indice_pa[k] = len(parcelas)
            parcelas.append((k, elegir_campos(p, t.get("campos"), "p_", excluir=("smp",)), g))
            vistas.add(k)
    ubicar = Ubicador(parcelas)

    # Tejido: edificios existentes (uno o varios volúmenes por parcela)
    con_tejido, e_te, reasignados = Counter(), est(), []
    if "tejido" in rutas:
        with open(os.path.join(geo, "tejido.geojsonl"), "w", encoding="utf-8") as sal:
            for f in recorrer(rutas["tejido"]):
                e_te["leidos"] += 1
                p = f.get("properties") or {}
                k = clave_parcela(p)
                if not k:
                    e_te["sin_smp"] += 1
                    if not ubicar.en_caja(f.get("geometry")):
                        continue  # sin SMP y lejos del alcance
                elif not en_alcance(k, prefijos, todo):
                    continue
                try:
                    h = float(str(_campo(p, "altura") or "").replace(",", "."))
                except ValueError:
                    h = float("nan")
                if not (0 < h <= 400):
                    e_te["sin_altura"] += 1
                    continue
                g = geometria(f.get("geometry"), e_te)
                if g is None:
                    continue
                if not caja_ok(g):
                    e_te["fuera_de_caba"] += 1
                    continue
                extra = {}
                if k not in vistas:  # SMP que no está en Parcelas (subdivisión, renumeración) o sin SMP: por posición
                    nuevo = ubicar.parcela_de(g)
                    if nuevo:
                        e_te["por_posicion" if k else "sin_smp_por_posicion"] += 1
                        if k:
                            extra["smp_tejido"] = k
                            reasignados.append((k, nuevo))
                        extra["ubicado"] = 1
                        k = nuevo
                    elif not k:
                        alt = ubicar.parcela_por_punto(g)  # sin mayoría: se dibuja igual, marcado como compartido
                        if not alt:
                            continue
                        e_te["sin_smp_compartido"] += 1
                        extra.update({"ubicado": 1, "compartido": 1})
                        k = alt
                    else:
                        e_te["sin_parcela"] += 1
                cons = 1 if str(_campo(p, "consolidad", "consolidado") or "") in ("1", "1.0", "True", "true", "S", "SI") else 0
                sal.write(json.dumps({"type": "Feature", "properties": {"smp": k, "altura": round(h, 2), "consolidado": cons, **extra, **({"foco": 1} if k in focos else {})}, "geometry": g}, ensure_ascii=False) + "\n")
                e_te["en_alcance"] += 1
                con_tejido[k] += 1
        pares = Counter(reasignados)
        rep["temas"]["tejido"] = {**e_te, "parcelas_con_edificio": len(set(con_tejido) & vistas),
                                  "reasignados_lista": [{"smp_tejido": a, "smp_parcela": b, "volumenes": n} for (a, b), n in sorted(pares.items())][:200],
                                  "campos": esquema(rutas["tejido"])}

    # Parcelas, con el Código Urbanístico unido
    if "parcelas" in rutas:
        with open(os.path.join(geo, "parcelas.geojsonl"), "w", encoding="utf-8") as sal:
            for k, campos_p, g in parcelas:
                props = {"smp": k, "s": k[:3], "sm": manzana_de(k), **campos_p, **cu.get(k, {}),
                         "con_cu": 1 if k in cu else 0, "con_tejido": 1 if k in con_tejido else 0}
                if k in focos:
                    props["foco"] = 1
                sal.write(json.dumps({"type": "Feature", "properties": props, "geometry": g}, ensure_ascii=False) + "\n")
                e_pa["en_alcance"] += 1
                s = por_sec[k[:3]]
                s["parcelas"] += 1
                s["con_cu"] += k in cu
                s["con_tejido"] += k in con_tejido
                if k in cu:  # con Código pero sin unidad de edificabilidad: ¿lo explica un distrito especial (APH, U, AE…)?
                    c = cu[k]
                    if not any(vacio_no(c.get(f"cu_uni_edif_{i}")) for i in range(1, 5)):
                        if any(vacio_no(c.get(f"cu_dist_{i}_{t}")) for i in range(1, 5) for t in ("grp", "esp")):
                            e_pa["sin_ue_con_distrito"] += 1
                        else:
                            e_pa["sin_ue_ni_distrito"] += 1
                            s["sin_norma"] += 1
                            if len(sin_norma) < 200:
                                sin_norma.append(k)
        sin_cu = sorted(vistas - set(cu))
        sin_te = sorted(vistas - set(con_tejido))
        rep["temas"]["parcelas"] = {**e_pa, "secciones": len([x for x in por_sec.values() if x.get("parcelas")]), "sin_codigo": len(sin_cu), "sin_codigo_lista": sin_cu[:200], "sin_tejido": len(sin_te), "sin_tejido_lista": sin_te[:200],
                                    "codigo_sin_parcela": sorted(set(cu) - vistas)[:200], "tejido_sin_parcela": sorted(set(con_tejido) - vistas)[:200],
                                    "repetidas_lista": repetidas, "sin_ue_ni_distrito_lista": sin_norma,
                                    "campos": esquema(rutas["parcelas"])}
        for fo in focos:
            if fo not in vistas:
                rep["avisos"].append(f"El lote {fo} no está en el conjunto de parcelas.")

    # Manzanas
    e_mz = est()
    if "manzanas" in rutas:
        t = cfg["temas"]["manzanas"]
        with open(os.path.join(geo, "manzanas.geojsonl"), "w", encoding="utf-8") as sal:
            for f in recorrer(rutas["manzanas"]):
                e_mz["leidos"] += 1
                p = f.get("properties") or {}
                k = clave_manzana(p)
                if not k:
                    e_mz["sin_sm"] += 1
                    continue
                if not en_alcance(k, prefijos, todo):
                    continue
                g = geometria(f.get("geometry"), e_mz)
                if g is None:
                    continue
                if not caja_ok(g):
                    e_mz["fuera_de_caba"] += 1
                    continue
                sal.write(json.dumps({"type": "Feature", "properties": {"sm": k, "s": k[:3], **elegir_campos(p, t.get("campos"), "m_", excluir=("sm",))}, "geometry": g}, ensure_ascii=False) + "\n")
                e_mz["en_alcance"] += 1
                por_sec[k[:3]]["manzanas"] += 1
        rep["temas"]["manzanas"] = {**e_mz, "campos": esquema(rutas["manzanas"])}

    for tema, r in rep["temas"].items():
        if tema != "codigo" and r.get("leidos") and not r.get("en_alcance"):
            rep["avisos"].append(f"{tema}: no quedó nada dentro del alcance (revisar el campo SMP en el esquema).")
        if r.get("fuera_de_caba"):
            rep["avisos"].append(f"{tema}: {r['fuera_de_caba']} geometrías fuera de la Ciudad (¿sistema de coordenadas?).")
    if shape is None:
        rep["avisos"].append("Sin shapely: no se validaron las geometrías.")

    # PMTiles
    if tippecanoe:
        rep["pmtiles"] = generar_pmtiles(trabajo, alc)
    json.dump(rep, open(os.path.join(trabajo, "reporte.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    escribir_avance(alc, por_sec, rep)
    for a in rep["avisos"]:
        print(f"AVISO {a}", flush=True)
    return rep


def generar_pmtiles(trabajo, alc):
    sal = os.path.join(trabajo, "pmtiles")
    os.makedirs(sal, exist_ok=True)
    version = subprocess.run(["tippecanoe", "--version"], capture_output=True, text=True)
    out = {"tippecanoe": (version.stdout + version.stderr).strip()}
    for tema in ("parcelas", "manzanas", "tejido"):
        entrada = os.path.join(trabajo, "geo", f"{tema}.geojsonl")
        if not os.path.exists(entrada) or os.path.getsize(entrada) == 0:
            continue
        destino = os.path.join(sal, f"{tema}.pmtiles")
        # Los edificios empiezan en el zoom 15 (antes, 13): pesan menos y en los zooms alejados no se ven en 3D.
        # En el 17 están todos (--extend-zooms-if-still-dropping); en el 15 y el 16 se pueden ralear los más chicos.
        zmin = "-Z15" if tema == "tejido" else "-Z13"
        cmd = ["tippecanoe", "-o", destino, "--force", "-l", "default", "-P", zmin, "-z17",
               "--drop-densest-as-needed", "--extend-zooms-if-still-dropping", "--simplify-only-low-zooms",
               "--name", f"LoteUrbano – {tema}", "--description", f"Teselas propias, etapa {alc.get('etapa')}",
               "--attribution", ATRIBUCION, entrada]
        if tema != "tejido":
            cmd.insert(-1, "--detect-shared-borders")
        print("  " + " ".join(cmd), flush=True)
        subprocess.run(cmd, check=True)
        out[tema] = {"bytes": os.path.getsize(destino)}
    return out


def escribir_avance(alc, por_sec, rep):
    ruta = os.path.join(RAIZ, "teselas", "avance.json")
    previo = json.load(open(ruta, encoding="utf-8")) if os.path.exists(ruta) else {"secciones": {}}
    secs = previo.get("secciones", {})
    for s, c in por_sec.items():
        secs[s] = {**dict(c), "actualizado": rep["generado"][:10], "etapa": alc.get("etapa")}
    av = {"etapa": alc.get("etapa"), "alcance": alc["alcance"], "generado": rep["generado"], "secciones": dict(sorted(secs.items())),
          "total": {k: sum(v.get(k, 0) for v in secs.values()) for k in ("parcelas", "con_cu", "con_tejido", "manzanas")}}
    json.dump(av, open(ruta, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    filas = ["# Avance de las teselas propias", "", f"Etapa: **{av['etapa']}** · alcance: {', '.join(av['alcance'])} · generado {av['generado']}", "",
             "| Sección | Parcelas | Con Código Urbanístico | Con edificio (Tejido) | Manzanas | Etapa | Fecha |", "|---|---:|---:|---:|---:|---|---|"]
    for s, v in av["secciones"].items():
        filas.append(f"| {s} | {v.get('parcelas', 0)} | {v.get('con_cu', 0)} | {v.get('con_tejido', 0)} | {v.get('manzanas', 0)} | {v.get('etapa', '')} | {v.get('actualizado', '')} |")
    t = av["total"]
    filas += [f"| **Total** | {t['parcelas']} | {t['con_cu']} | {t['con_tejido']} | {t['manzanas']} | | |", "",
              "La Ciudad tiene 99 secciones. Una sección pasa a «verificada» cuando se compara en la vista previa con el mapa de USIG (ver teselas/README.md).", ""]
    open(os.path.join(RAIZ, "teselas", "AVANCE.md"), "w", encoding="utf-8").write("\n".join(filas))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trabajo", default="trabajo/teselas")
    ap.add_argument("--alcance", default=os.path.join(RAIZ, "teselas", "alcance.json"))
    ap.add_argument("--entrada-geojsonl", default=None, help="carpeta con <tema>.geojsonl ya convertidos (pruebas)")
    ap.add_argument("--tippecanoe", action="store_true")
    a = ap.parse_args()
    rep = armar(a.trabajo, a.alcance, a.entrada_geojsonl, a.tippecanoe)
    pa = rep["temas"].get("parcelas", {})
    print(f"[listo] parcelas {pa.get('en_alcance', 0)} · sin Código {pa.get('sin_codigo', '-')} · sin edificio {pa.get('sin_tejido', '-')} · avisos {len(rep['avisos'])}", flush=True)
    sys.exit(1 if not pa.get("en_alcance") else 0)


if __name__ == "__main__":
    main()
