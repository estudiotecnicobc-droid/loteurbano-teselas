"""Compara una tanda de parcelas (teselas/revision-codigo/tandas/<T>.json, la arma revisar_codigo.py) contra Ciudad 3D.

Por parcela hace 2 pedidos a epok (catastro/geometria y cur3d/seccion_edificabilidad), con 1 s de pausa entre pedidos:
unos 200 pedidos y 4 a 5 minutos por tanda de 100. Se frena sola si Ciudad 3D rechaza (403/429/5xx o «Request
Rejected») o si fallan 5 pedidos seguidos. Corre en GitHub Actions (el entorno de Claude no llega al GCBA).

Compara: forma (superficie, superposición IoU y corrimiento del centro, con los umbrales acordados: ±1 %, IoU ≥ 0,98,
centro ≤ 0,50 m), U.E., distritos especiales, catalogación, tipo de manzana y rivolta.

Uso: python3 scripts/teselas/tanda_c3d.py --tanda A [--carpeta teselas/revision-codigo]
"""
import argparse, json, os, re, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from revisar_codigo import NUM, a_metros, pol  # noqa: E402

EPOK = "https://epok.buenosaires.gob.ar"
PAUSA = 1.0
TOPE = 100


class Frenado(Exception):
    pass


def pedir(ruta):
    url = EPOK + ruta
    for intento in (1, 2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "loteurbano-pruebas/1.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                t = r.read().decode("utf-8", "replace").strip()
            if t.startswith("<"):
                raise Frenado("rechazado por el GCBA" if re.search("Request Rejected", t, re.I) else "respuesta no JSON")
            return json.loads(t.strip("()"))
        except urllib.error.HTTPError as e:
            if e.code in (403, 429) or e.code >= 500:
                raise Frenado(f"Ciudad 3D respondió {e.code}")
            raise
        except Frenado:
            raise
        except Exception:
            if intento == 2:
                raise
            time.sleep(3)


def norm_dist(s):
    return re.sub(r"[\s/,.-]+", "", str(s or "")).upper()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tanda", required=True)
    ap.add_argument("--carpeta", default="teselas/revision-codigo")
    a = ap.parse_args()
    d = json.load(open(os.path.join(a.carpeta, "tandas", f"{a.tanda}.json"), encoding="utf-8"))
    lista = d["parcelas"][:TOPE]
    res, errores, frenado, seguidos, pedidos = [], [], None, 0, 0
    for x in lista:
        smp = x["smp"]
        q = urllib.parse.quote(smp)
        try:
            g = pedir(f"/catastro/geometria/?smp={q}"); pedidos += 1; time.sleep(PAUSA)
            e = pedir(f"/cur3d/seccion_edificabilidad/?smp={q}"); pedidos += 1; time.sleep(PAUSA)
            seguidos = 0
        except Frenado as err:
            frenado = f"{smp}: {err}"
            print(f"FRENADO en {frenado}", flush=True)
            break
        except Exception as err:
            errores.append({"smp": smp, "error": str(err)})
            seguidos += 1
            if seguidos >= 5:
                frenado = f"5 pedidos seguidos con error (último {smp}: {err})"
                break
            continue
        r = {"smp": smp, "motivo": x.get("motivo")}
        # forma
        feats = (g or {}).get("features") or []
        gc = pol(feats[0]["geometry"]) if feats else None
        gp = pol(x["geom"])
        if gc is not None and gp is not None:
            mc, mp = a_metros(gc), a_metros(gp)
            inter = mc.intersection(mp).area
            union = mc.union(mp).area
            r["forma"] = {"sup_c3d": round(mc.area, 1), "sup_ba": round(mp.area, 1),
                          "dif_sup_pct": round(100 * (mp.area - mc.area) / mc.area, 2) if mc.area else None,
                          "iou": round(inter / union, 4) if union else None,
                          "centro_m": round(mc.centroid.distance(mp.centroid), 2)}
            f = r["forma"]
            r["forma_ok"] = bool(f["dif_sup_pct"] is not None and abs(f["dif_sup_pct"]) <= 1 and f["iou"] >= 0.98 and f["centro_m"] <= 0.5)
        else:
            r["forma"] = None
            r["forma_ok"] = None
        # datos del Código
        cu = x["cu"]
        ue_c = NUM((e.get("unidad_edificabilidad") or [0])[0])
        ue_b = NUM(cu.get("uni_edif_1"))
        dc = sorted(norm_dist(z.get("distrito_especifico")) for z in (e.get("distrito_especial") or []) if z.get("distrito_especifico"))
        db = sorted(norm_dist(cu.get(f"dist_{i}_esp")) for i in (1, 2, 3, 4) if str(cu.get(f"dist_{i}_esp") or "").strip() not in ("", "0"))
        cat_c = (e.get("catalogacion") or {})
        prot = str(cat_c.get("proteccion") or "").upper()
        cat_c_si = prot in ("CAUTELAR", "ESTRUCTURAL", "INTEGRAL")
        cat_b_si = NUM(cu.get("catalogado")) > 0
        r["datos"] = {
            "ue": [ue_c, ue_b], "ue_ok": abs(ue_c - ue_b) < 0.05,
            "distritos": [" ".join(dc), " ".join(db)], "distritos_ok": dc == db,
            "catalogacion": [prot, cu.get("catalogado")], "catalogacion_ok": cat_c_si == cat_b_si,
            "tipo_mza": [e.get("tipica"), cu.get("tipo_mza")],
            # Ciudad 3D marca la manzana típica con «T» y deja vacío si es atípica; BA Data dice TIPICA / ATIPICA (o ATIPICO)
            "tipo_mza_ok": ("TIPICA" if str(e.get("tipica") or "").strip().upper() in ("T", "TIPICA") else "ATIPICA")
                           == ("TIPICA" if str(cu.get("tipo_mza") or "").strip().upper() == "TIPICA" else "ATIPICA"),
            "rivolta": [e.get("rivolta"), cu.get("rivolta")], "rivolta_ok": NUM(e.get("rivolta")) == NUM(cu.get("rivolta")),
        }
        r["c3d"] = {k: e.get(k) for k in ("unidad_edificabilidad", "distrito_especial", "catalogacion", "tipica", "rivolta", "superficie_parcela")}
        res.append(r)
        print(f"{smp}: forma {'ok' if r['forma_ok'] else r['forma_ok']} · " + " ".join(
            f"{k[:-3]} {'ok' if v else 'DIF'}" for k, v in r["datos"].items() if k.endswith("_ok")), flush=True)

    def cuenta(clave, sub=None):
        vals = [(r["datos"][clave] if sub else r.get(clave)) for r in res]
        vals = [v for v in vals if v is not None]
        return sum(1 for v in vals if v), len(vals)

    resumen = {"forma": cuenta("forma_ok")}
    for k in ("ue_ok", "distritos_ok", "catalogacion_ok", "tipo_mza_ok", "rivolta_ok"):
        resumen[k[:-3]] = cuenta(k, True)
    salida = {"tanda": a.tanda, "consultado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "fuente": "Ciudad 3D y Catastro (epok.buenosaires.gob.ar)", "pedidos": pedidos, "pedidas": len(lista),
              "comparadas": len(res), "errores": errores, "frenado": frenado, "resumen": resumen, "parcelas": res}
    json.dump(salida, open(os.path.join(a.carpeta, "tandas", f"{a.tanda}-resultado.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    L = [f"# Tanda {a.tanda} contra Ciudad 3D", "", f"{salida['consultado']} · {len(res)} de {len(lista)} parcelas comparadas · "
         f"{pedidos} pedidos · errores {len(errores)}" + (f" · **frenada**: {frenado}" if frenado else ""), "",
         "| Dato | Coinciden | Comparadas |", "|---|---:|---:|"]
    L += [f"| {k} | {v[0]} | {v[1]} |" for k, v in resumen.items()]
    L += ["", "## Diferencias", "", "| S-M-P | Motivo | Qué difiere | Ciudad 3D | BA Data |", "|---|---|---|---|---|"]
    for r in res:
        if r.get("forma_ok") is False:
            f = r["forma"]
            L.append(f"| {r['smp']} | {r.get('motivo') or ''} | forma | {f['sup_c3d']} m² | {f['sup_ba']} m² ({f['dif_sup_pct']} %, IoU {f['iou']}, centro {f['centro_m']} m) |")
        for k in ("ue", "distritos", "catalogacion", "tipo_mza", "rivolta"):
            if not r["datos"][f"{k}_ok"]:
                c, b = r["datos"][k]
                L.append(f"| {r['smp']} | {r.get('motivo') or ''} | {k} | {c} | {b} |")
    open(os.path.join(a.carpeta, "tandas", f"{a.tanda}-RESULTADO.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L[:12]))


if __name__ == "__main__":
    main()
