"""Revisión del Código Urbanístico de BA Data en todas las parcelas de la Ciudad, y armado de las tandas dirigidas
para comparar contra Ciudad 3D (pruebas de las teselas, 5/12/2026).

No consulta al GCBA: trabaja con los archivos que baja bajar.py (Parcelas, Manzanas y Código Urbanístico).

Salida (en el repositorio, carpeta teselas/revision-codigo/):
- REVISION.md y revision.json: valores de distritos especiales, catalogación, tipo de manzana y U.E. en toda la Ciudad,
  nombres de distrito con forma vieja, parcelas sin Código y combinaciones raras.
- tandas/A.json, B.json, C.json: 100 parcelas cada una, repartidas por sección, con los datos de BA Data y la forma
  de la parcela, para que tanda_c3d.py las compare contra Ciudad 3D sin volver a bajar BA Data.
  A = APH y catalogadas · B = distritos U, UBP y AE · C = esquinas (50) y grandes predios (50).

Uso: python3 scripts/teselas/revisar_codigo.py --trabajo trabajo/teselas --salida teselas/revision-codigo
"""
import argparse, json, math, os, random, re, sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import armar  # noqa: E402
from armar import a_geojsonl, clave_manzana, clave_parcela, manzana_de, recorrer  # noqa: E402

import shapely  # noqa: E402
from shapely.geometry import Point, mapping, shape  # noqa: E402
from shapely.validation import make_valid  # noqa: E402

LAT0 = -34.61
KX, KY = 111320 * math.cos(math.radians(LAT0)), 110574  # metros por grado (aproximación local, error < 0,5 % en CABA)
GRAN_PREDIO_M2 = 2500
POR_TANDA = 100
SEMILLA = 20261205

NUM = lambda v: (float(str(v).replace(",", ".")) if str(v or "").strip() not in ("", "None") else 0.0)  # noqa: E731


def a_metros(g):
    return shapely.transform(g, lambda c: c * [KX, KY])


def pol(geom):
    try:
        g = shape(geom)
    except Exception:
        return None
    if not g.is_valid:
        g = make_valid(g)
    return g if not g.is_empty and g.area > 0 else None


def distritos(p):
    out = []
    for i in (1, 2, 3, 4):
        grp, esp = str(p.get(f"dist_{i}_grp") or "").strip(), str(p.get(f"dist_{i}_esp") or "").strip()
        if esp and esp != "0":
            out.append((grp, esp))
    return out


# Forma vieja (CPU) de los distritos U de Barrio Parque: BA Data dice «U 31g», Ciudad 3D «UBP 31».
VIEJO_U = re.compile(r"^U\s*\d+\s*[A-Za-z]?$")


def esquinas_de_manzana(g, umbral_grados=35):
    """Vértices de la manzana (en metros) donde el contorno gira más de umbral_grados: las esquinas de la cuadra."""
    out = []
    polys = list(g.geoms) if hasattr(g, "geoms") else [g]
    for p in polys:
        if p.geom_type != "Polygon":
            continue
        c = list(p.exterior.simplify(1.0).coords)[:-1]
        n = len(c)
        for i in range(n):
            (x0, y0), (x1, y1), (x2, y2) = c[i - 1], c[i], c[(i + 1) % n]
            a1, a2 = math.atan2(y1 - y0, x1 - x0), math.atan2(y2 - y1, x2 - x1)
            giro = abs((math.degrees(a2 - a1) + 180) % 360 - 180)
            if giro >= umbral_grados:
                out.append(Point(x1, y1))
    return out


def repartir(cands, n, rnd):
    """n parcelas al azar, repartidas por sección (una ronda por sección, en orden aleatorio, hasta completar)."""
    por_sec = defaultdict(list)
    for c in cands:
        por_sec[c["smp"][:3]].append(c)
    for v in por_sec.values():
        rnd.shuffle(v)
    secs = sorted(por_sec)
    rnd.shuffle(secs)
    out = []
    while len(out) < n and any(por_sec.values()):
        for s in secs:
            if por_sec[s] and len(out) < n:
                out.append(por_sec[s].pop())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trabajo", default="trabajo/teselas")
    ap.add_argument("--salida", default="teselas/revision-codigo")
    ap.add_argument("--excluir", default="", help="JSON con una lista de SMP ya comparados (se dejan afuera de las tandas)")
    a = ap.parse_args()
    fuentes = json.load(open(os.path.join(a.trabajo, "fuentes.json"), encoding="utf-8"))["temas"]
    rutas = {t: a_geojsonl(fuentes[t]["archivo"], os.path.join(a.trabajo, f"{t}.origen.geojsonl"))
             for t in ("codigo", "parcelas", "manzanas") if fuentes.get(t, {}).get("archivo")}

    # Código por parcela (todos los campos: es una revisión)
    cu, dup = {}, 0
    for f in recorrer(rutas["codigo"]):
        p = f.get("properties") or {}
        k = clave_parcela(p)
        if not k:
            continue
        if k in cu:
            dup += 1
            continue
        cu[k] = {kk.lower(): v for kk, v in p.items()}
    print(f"[código] {len(cu)} parcelas ({dup} repetidas)", flush=True)

    # Parcelas (forma)
    pa = {}
    for f in recorrer(rutas["parcelas"]):
        k = clave_parcela(f.get("properties") or {})
        if k and k not in pa:
            g = pol(f.get("geometry"))
            if g is not None:
                pa[k] = g
    print(f"[parcelas] {len(pa)}", flush=True)

    # Esquinas: parcelas que tocan un vértice de esquina de su manzana
    esq_mz = {}
    for f in recorrer(rutas["manzanas"]):
        k = clave_manzana(f.get("properties") or {})
        g = pol(f.get("geometry"))
        if k and g is not None and k not in esq_mz:
            esq_mz[k] = esquinas_de_manzana(a_metros(g))
    print(f"[manzanas] {len(esq_mz)}", flush=True)

    c_dist, c_grp, c_cat, c_tipo, c_ue, viejos = Counter(), Counter(), Counter(), Counter(), Counter(), Counter()
    raras = defaultdict(list)
    cands = {"A": [], "B": [], "C_esq": [], "C_gran": []}
    excluir = set(json.load(open(a.excluir))) if a.excluir and os.path.exists(a.excluir) else set()
    sin_cu = sorted(set(pa) - set(cu))
    cu_sin_pa = sorted(set(cu) - set(pa))
    for smp, g in pa.items():
        p = cu.get(smp)
        if p is None:
            continue
        ds = distritos(p)
        for grp, esp in ds:
            c_dist[esp] += 1
            c_grp[grp or "(sin grupo)"] += 1
            if VIEJO_U.match(esp):
                viejos[esp] += 1
        cat = NUM(p.get("catalogado"))
        c_cat[str(p.get("catalogado"))] += 1
        c_tipo[str(p.get("tipo_mza") or "")] += 1
        ue = NUM(p.get("uni_edif_1"))
        c_ue[f"{ue:g}"] += 1
        grupos = {grp.upper() for grp, _ in ds}
        es_aph = "APH" in grupos or any(e.upper().startswith("APH") for _, e in ds)
        if cat > 0 and not es_aph:
            raras["catalogada fuera de APH"].append(smp)
        if ue > 0 and es_aph:
            raras["APH con U.E. cargada"].append(smp)
        if not ds and ue == 0:
            raras["sin U.E. ni distrito especial"].append(smp)
        if ue > 0 and ue not in (6.5, 9, 11.2, 14.6, 16.5, 17.2, 22.8, 31.2, 38):
            raras["U.E. con altura fuera de la tabla"].append(f"{smp} ({ue:g})")
        gm = a_metros(g)
        area = gm.area
        if smp in excluir:
            continue
        datos = {"smp": smp, "area_m2": round(area, 1), "cu": {k: p.get(k) for k in (
            "uni_edif_1", "uni_edif_2", "dist_1_grp", "dist_1_esp", "dist_2_grp", "dist_2_esp", "dist_3_esp", "dist_4_esp",
            "catalogado", "tipo_mza", "rivolta", "alicuota", "inc_uva_21")}, "geom": mapping(g)}
        if es_aph or cat > 0:
            cands["A"].append(datos)
        elif grupos & {"U", "UBP", "AE"} or any(re.match(r"^(U|UBP|AE)\b", e.upper()) for _, e in ds):
            cands["B"].append(datos)
        if area >= GRAN_PREDIO_M2:
            cands["C_gran"].append(dict(datos, motivo="gran predio"))
        else:
            vs = esq_mz.get(manzana_de(smp)) or []
            if any(gm.distance(v) < 1.5 for v in vs):
                cands["C_esq"].append(dict(datos, motivo="esquina"))

    rnd = random.Random(SEMILLA)
    tandas = {
        "A": repartir(cands["A"], POR_TANDA, rnd),
        "B": repartir(cands["B"], POR_TANDA, rnd),
        "C": repartir(cands["C_esq"], POR_TANDA // 2, rnd) + repartir(cands["C_gran"], POR_TANDA // 2, rnd),
    }
    os.makedirs(os.path.join(a.salida, "tandas"), exist_ok=True)
    for t, lista in tandas.items():
        json.dump({"tanda": t, "generado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "parcelas": lista},
                  open(os.path.join(a.salida, "tandas", f"{t}.json"), "w", encoding="utf-8"), ensure_ascii=False)

    n = len([s for s in pa if s in cu])
    rev = {
        "generado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "fuentes": {t: {"fecha_recurso": (fuentes[t].get("recurso") or {}).get("modificado"), "descargado": fuentes[t].get("descargado")} for t in rutas},
        "parcelas": len(pa), "con_codigo": n, "codigo_repetidos": dup,
        "sin_codigo": sin_cu, "codigo_sin_parcela": cu_sin_pa[:500], "codigo_sin_parcela_total": len(cu_sin_pa),
        "distritos": c_dist.most_common(), "grupos": c_grp.most_common(), "nombres_viejos_U": viejos.most_common(),
        "catalogado": c_cat.most_common(), "tipo_mza": c_tipo.most_common(), "ue": c_ue.most_common(),
        "raras": {k: {"total": len(v), "lista": v[:300]} for k, v in raras.items()},
        "candidatas": {k: len(v) for k, v in cands.items()}, "tandas": {k: len(v) for k, v in tandas.items()},
    }
    json.dump(rev, open(os.path.join(a.salida, "revision.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    L = [f"# Revisión del Código Urbanístico de BA Data en toda la Ciudad", "",
         f"Generado {rev['generado']} · parcelas {len(pa):,} · con Código {n:,} · Código repetido {dup} · "
         f"parcelas sin Código {len(sin_cu)} · Código sin parcela {len(cu_sin_pa)}".replace(",", "."), "",
         "## Nombres de distrito con forma vieja (U + número, Ciudad 3D usa UBP en los barrios populares de la Ley 6776)", ""]
    L += [f"- {k}: {v}" for k, v in viejos.most_common()] or ["- ninguno"]
    L += ["", f"Total: {sum(viejos.values())} parcelas.", "", "## Combinaciones raras", ""]
    L += [f"- {k}: {len(v)} (ej.: {', '.join(v[:8])})" for k, v in raras.items()] or ["- ninguna"]
    L += ["", "## Grupos de distrito especial", ""] + [f"- {k}: {v}" for k, v in c_grp.most_common()]
    L += ["", "## Distritos especiales (los 60 más frecuentes)", ""] + [f"- {k}: {v}" for k, v in c_dist.most_common(60)]
    L += ["", "## Catalogado (valor del campo)", ""] + [f"- {k}: {v}" for k, v in c_cat.most_common()]
    L += ["", "## Tipo de manzana", ""] + [f"- «{k}»: {v}" for k, v in c_tipo.most_common()]
    L += ["", "## U.E. (altura)", ""] + [f"- {k}: {v}" for k, v in c_ue.most_common(25)]
    L += ["", "## Parcelas sin Código", ""] + [f"- {s}" for s in sin_cu[:100]]
    L += ["", "## Tandas para comparar contra Ciudad 3D", ""] + [f"- {k}: {len(v)} parcelas (candidatas: {', '.join(f'{c} {len(x)}' for c, x in cands.items() if c.startswith(k))})" for k, v in tandas.items()]
    open(os.path.join(a.salida, "REVISION.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L[:40]), flush=True)


if __name__ == "__main__":
    main()
