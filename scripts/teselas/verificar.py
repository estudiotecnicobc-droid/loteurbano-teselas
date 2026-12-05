#!/usr/bin/env python3
"""Teselas propias, paso 3: controlar los PMTiles antes de guardarlos.

Para cada archivo: zoom mínimo y máximo, límites, cantidad de teselas y peso; y que en el zoom 17 aparezcan, en la
tesela de cada lote foco, el lote (parcelas) y sus edificios (tejido) con el SMP y la altura. Deja el resultado en
<trabajo>/verificacion.json y termina con error si algo falta.

Uso: python3 scripts/teselas/verificar.py --trabajo trabajo/teselas
Requiere: pip install pmtiles mapbox-vector-tile
"""
import argparse, gzip, json, math, os, sys

from pmtiles.reader import MmapSource, Reader, all_tiles
import mapbox_vector_tile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))
REQUERIDOS = ("manzanas", "parcelas", "tejido")  # sin las tres capas no se publica
ZOOM_MIN = {"tejido": 15}  # los edificios empiezan en el zoom 15; parcelas y manzanas, en el 13


def zxy(lon, lat, z):
    n = 2 ** z
    x = int((lon + 180) / 360 * n)
    y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    return z, x, y


def centro(g):
    pts = []

    def rec(c):
        if isinstance(c[0], (int, float)):
            pts.append(c)
        else:
            for x in c:
                rec(x)
    rec(g["coordinates"])
    return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


def leer_tesela(r, h, z, x, y):
    b = r.get(z, x, y)
    if not b:
        return None
    if b[:2] == b"\x1f\x8b":  # gzip (lo que deja Tippecanoe)
        b = gzip.decompress(b)
    return mapbox_vector_tile.decode(b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trabajo", default="trabajo/teselas")
    a = ap.parse_args()
    carpeta = os.path.join(a.trabajo, "pmtiles")
    focos = []
    ruta_geo = os.path.join(a.trabajo, "geo", "parcelas.geojsonl")
    if os.path.exists(ruta_geo):
        for l in open(ruta_geo, encoding="utf-8"):
            f = json.loads(l)
            if f["properties"].get("foco"):
                focos.append((f["properties"]["smp"], centro(f["geometry"])))
    out, fallas = {}, []
    for nombre in sorted(os.listdir(carpeta)) if os.path.isdir(carpeta) else []:
        if not nombre.endswith(".pmtiles"):
            continue
        tema = nombre[:-8]
        with open(os.path.join(carpeta, nombre), "rb") as f:
            r = Reader(MmapSource(f))
            h = r.header()
            meta = r.metadata()
            n = sum(1 for _ in all_tiles(r.get_bytes))
            info = {"bytes": os.path.getsize(os.path.join(carpeta, nombre)), "teselas": n, "zoom": [h["min_zoom"], h["max_zoom"]],
                    "limites": [h["min_lon_e7"] / 1e7, h["min_lat_e7"] / 1e7, h["max_lon_e7"] / 1e7, h["max_lat_e7"] / 1e7],
                    "capas": [c.get("id") for c in meta.get("vector_layers", [])], "atribucion": meta.get("attribution")}
            zmin = ZOOM_MIN.get(tema, 13)
            if h["min_zoom"] > zmin or h["max_zoom"] < 17:
                fallas.append(f"{tema}: zoom {h['min_zoom']}–{h['max_zoom']} (se pedía {zmin}–17)")
            if "default" not in info["capas"]:
                fallas.append(f"{tema}: falta la capa «default»")
            if tema in ("parcelas", "tejido"):
                for smp, (lon, lat) in focos:
                    t = leer_tesela(r, h, *zxy(lon, lat, 17))
                    fs = [f["properties"] for f in (t or {}).get("default", {}).get("features", [])]
                    hay = [p for p in fs if p.get("smp") == smp]
                    info.setdefault("foco", {})[smp] = {"en_tesela_z17": len(fs), "del_lote": len(hay), "alturas": sorted({p.get("altura") for p in hay if "altura" in p})}
                    if tema == "parcelas" and not hay:
                        fallas.append(f"parcelas: el lote {smp} no aparece en su tesela del zoom 17")
                    if tema == "tejido" and hay and not all(isinstance(p.get("altura"), (int, float)) for p in hay):
                        fallas.append(f"tejido: el lote {smp} tiene edificios sin altura numérica")
        out[tema] = info
        print(f"[{tema}] {info['bytes'] / 1e6:.2f} MB · {n} teselas · zoom {info['zoom']} · capas {info['capas']}", flush=True)
    if not out:
        fallas.append("No se generó ningún PMTiles")
    for tema in REQUERIDOS:
        if tema not in out:
            fallas.append(f"falta {tema}.pmtiles")
    # Controles de calidad de los datos (controles.py): comparan también con la corrida anterior publicada
    avisos, tabla = [], []
    ruta_rep = os.path.join(a.trabajo, "reporte.json")
    if os.path.exists(ruta_rep):
        sys.path.insert(0, AQUI)
        from controles import controlar
        ruta_ant = os.path.join(RAIZ, "teselas", "ultima-corrida.json")
        anterior = json.load(open(ruta_ant, encoding="utf-8")) if os.path.exists(ruta_ant) else None
        f2, avisos, tabla = controlar(json.load(open(ruta_rep, encoding="utf-8")), out, anterior)
        fallas += f2
        for c in tabla:
            print(f"{'ok   ' if c['ok'] else 'NO   '} {c['control']}: {c['valor']} (umbral {c['umbral']})", flush=True)
        for x in avisos:
            print(f"AVISO {x}", flush=True)
    json.dump({"temas": out, "fallas": fallas, "avisos": avisos, "controles": tabla, "estado": "aprobado" if not fallas else "rechazado"}, open(os.path.join(a.trabajo, "verificacion.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for f in fallas:
        print(f"FALLA {f}", flush=True)
    sys.exit(1 if fallas else 0)


if __name__ == "__main__":
    main()
