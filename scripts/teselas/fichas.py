#!/usr/bin/env python3
"""Teselas propias, paso 2b: fichas por manzana para el modo respaldo de LoteUrbano.

Una ficha es un JSON por manzana con todo lo que hace falta para consultar una parcela sin pedirle nada al GCBA en
vivo: el polígono de la manzana, cada parcela con su polígono y sus atributos del Código Urbanístico (BA Data) y los
edificios existentes del Tejido. El sitio la pide solo cuando Ciudad 3D o Catastro no responden.

Lee lo que deja armar.py en <trabajo>/geo/ (parcelas, manzanas y tejido, ya recortados al alcance y unidos por SMP)
y escribe <trabajo>/fichas/<SSS-MMM>.json más <trabajo>/fichas-reporte.json. Para no cargar toda la Ciudad en
memoria, primero reparte las líneas por sección en archivos temporales y después arma las fichas sección por sección.

En las fichas solo van datos públicos de BA Data (licencia CC BY 2.5 AR): nunca resultados del motor de LoteUrbano.

Uso: python3 scripts/teselas/fichas.py --trabajo trabajo/teselas [--corrida ID] [--muestra teselas/muestra-fichas.json]
"""
import argparse, json, os, shutil, sys
from collections import defaultdict
from datetime import datetime, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))
ATRIBUCION = "Datos: GCBA – BA Data, CC BY 2.5 AR"
FORMATO = 1
DEC = 7  # decimales de las coordenadas (≈ 1 cm)
# Propiedades que arma.py agrega para las teselas y que en la ficha sobran (la ficha ya está agrupada por manzana)
SOBRAN = {"smp", "s", "sm", "foco", "con_cu", "con_tejido"}


def redondear(c):
    if isinstance(c, (int, float)):
        return round(c, DEC)
    return [redondear(x) for x in c]


def geom(g):
    if not g or not g.get("coordinates"):
        return None
    return {"type": g["type"], "coordinates": redondear(g["coordinates"])}


def caja(*geoms):
    """[oeste, sur, este, norte] de una o más geometrías (5 decimales, ≈ 1 m, redondeado hacia afuera)."""
    xs, ys = [], []

    def rec(c):
        if c and isinstance(c[0], (int, float)):
            xs.append(c[0]); ys.append(c[1])
        else:
            for x in c or []:
                rec(x)
    for g in geoms:
        if g:
            rec(g.get("coordinates"))
    if not xs:
        return None
    f = 1e5
    import math
    return [math.floor(min(xs) * f) / f, math.floor(min(ys) * f) / f, math.ceil(max(xs) * f) / f, math.ceil(max(ys) * f) / f]


def manzana_de(smp):
    return smp.rsplit("-", 1)[0]


def repartir(geo, tmp):
    """Reparte cada tema por sección (tres primeros caracteres del SMP o de la manzana). Devuelve las secciones vistas."""
    secciones = set()
    for tema in ("parcelas", "manzanas", "tejido"):
        ruta = os.path.join(geo, f"{tema}.geojsonl")
        if not os.path.exists(ruta):
            continue
        abiertos = {}
        try:
            with open(ruta, encoding="utf-8") as f:
                for linea in f:
                    if not linea.strip():
                        continue
                    p = json.loads(linea).get("properties") or {}
                    clave = p.get("sm") if tema == "manzanas" else p.get("smp")
                    if not clave:
                        continue
                    s = clave[:3]
                    secciones.add(s)
                    if s not in abiertos:
                        abiertos[s] = open(os.path.join(tmp, f"{s}.{tema}.jsonl"), "a", encoding="utf-8")
                    abiertos[s].write(linea if linea.endswith("\n") else linea + "\n")
        finally:
            for a in abiertos.values():
                a.close()
    return sorted(secciones)


def leer(tmp, s, tema):
    ruta = os.path.join(tmp, f"{s}.{tema}.jsonl")
    if not os.path.exists(ruta):
        return
    with open(ruta, encoding="utf-8") as f:
        for linea in f:
            if linea.strip():
                yield json.loads(linea)


def fichas_de_seccion(tmp, s, meta):
    """Arma las fichas de una sección: {sm: ficha}."""
    por_sm = defaultdict(lambda: {"manzana": None, "parcelas": [], "edificios": []})
    for f in leer(tmp, s, "manzanas"):
        sm = f["properties"].get("sm")
        if sm and por_sm[sm]["manzana"] is None:
            por_sm[sm]["manzana"] = geom(f.get("geometry"))
    for f in leer(tmp, s, "parcelas"):
        p = f["properties"]
        smp = p.get("smp")
        if not smp:
            continue
        attrs = {k: v for k, v in p.items() if k not in SOBRAN and v not in (None, "")}
        por_sm[manzana_de(smp)]["parcelas"].append({"smp": smp, "g": geom(f.get("geometry")), "p": attrs})
    for f in leer(tmp, s, "tejido"):
        p = f["properties"]
        smp = p.get("smp")
        if not smp:
            continue
        e = {"smp": smp, "h": p.get("altura"), "g": geom(f.get("geometry"))}
        if p.get("consolidado"):
            e["c"] = 1
        for k in ("ubicado", "compartido", "smp_tejido"):
            if p.get(k):
                e[k] = p[k]
        por_sm[manzana_de(smp)]["edificios"].append(e)
    out = {}
    for sm, d in por_sm.items():
        if not d["parcelas"]:
            continue  # manzana sin parcelas (plaza, vía): no sirve para consultar
        d["parcelas"].sort(key=lambda x: x["smp"])
        out[sm] = {"formato": FORMATO, "sm": sm, **meta, **d}
    return out


def generar(trabajo, corrida, muestra=None):
    geo = os.path.join(trabajo, "geo")
    destino = os.path.join(trabajo, "fichas")
    tmp = os.path.join(trabajo, "fichas-tmp")
    shutil.rmtree(destino, ignore_errors=True)
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(destino)
    os.makedirs(tmp)
    fuentes = {}
    ruta_f = os.path.join(trabajo, "fuentes.json")
    if os.path.exists(ruta_f):
        for t, v in (json.load(open(ruta_f, encoding="utf-8")).get("temas") or {}).items():
            fuentes[t] = {"conjunto": v.get("titulo"), "fecha_recurso": (v.get("recurso") or {}).get("modificado"), "descargado": v.get("descargado"), "licencia": v.get("licencia")}
    meta = {"corrida": corrida, "generado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "atribucion": ATRIBUCION, "fuentes": fuentes}
    elegidas = set(muestra or [])
    rep = {"generado": meta["generado"], "corrida": corrida, "manzanas": 0, "parcelas": 0, "edificios": 0, "bytes": 0, "mayor": None, "secciones": 0}
    secciones = repartir(geo, tmp)
    rep["secciones"] = len(secciones)
    mayor = (0, None)
    indice = {}
    for s in secciones:
        for sm, ficha in fichas_de_seccion(tmp, s, meta).items():
            if elegidas and sm not in elegidas:
                continue
            c = caja(ficha["manzana"], *[p["g"] for p in ficha["parcelas"]])
            if c:
                indice[sm] = c
            txt = json.dumps(ficha, ensure_ascii=False, separators=(",", ":"))
            with open(os.path.join(destino, f"{sm}.json"), "w", encoding="utf-8") as f:
                f.write(txt)
            b = len(txt.encode("utf-8"))
            rep["manzanas"] += 1
            rep["parcelas"] += len(ficha["parcelas"])
            rep["edificios"] += len(ficha["edificios"])
            rep["bytes"] += b
            if b > mayor[0]:
                mayor = (b, sm)
    rep["mayor"] = {"sm": mayor[1], "bytes": mayor[0]}
    # índice de manzanas por caja: permite encontrar la ficha de un punto (una dirección geocodificada) sin el GCBA
    if indice:
        txt = json.dumps({"formato": FORMATO, "corrida": corrida, "atribucion": ATRIBUCION, "cajas": dict(sorted(indice.items()))}, ensure_ascii=False, separators=(",", ":"))
        open(os.path.join(destino, "_indice.json"), "w", encoding="utf-8").write(txt)
        rep["indice_bytes"] = len(txt.encode("utf-8"))
    shutil.rmtree(tmp, ignore_errors=True)
    json.dump(rep, open(os.path.join(trabajo, "fichas-reporte.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trabajo", default="trabajo/teselas")
    ap.add_argument("--corrida", default=os.environ.get("CORRIDA") or os.environ.get("GITHUB_RUN_ID", "local"))
    ap.add_argument("--muestra", default=None, help="JSON con {\"manzanas\": [...]}: solo se escriben esas fichas")
    a = ap.parse_args()
    muestra = json.load(open(a.muestra, encoding="utf-8")).get("manzanas") if a.muestra else None
    rep = generar(a.trabajo, a.corrida, muestra)
    print(f"[fichas] {rep['manzanas']} manzanas · {rep['parcelas']} parcelas · {rep['edificios']} edificios · {rep['bytes'] / 1e6:.1f} MB "
          f"(mayor: {rep['mayor']['sm']}, {rep['mayor']['bytes'] / 1e3:.0f} KB)", flush=True)
    sys.exit(0 if rep["manzanas"] else 1)


if __name__ == "__main__":
    main()
