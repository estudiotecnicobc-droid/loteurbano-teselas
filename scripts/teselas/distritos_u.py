"""Tabla de equivalencias de los distritos U de BA Data con el nombre que usa hoy Ciudad 3D (8/12/2026).

BA Data publica los distritos U con la forma anterior («U 40», «U3 a», «U 31g»); Ciudad 3D renombró algunos a «UBP …»
(Urbanizaciones de Barrio Parque) y dejó el resto igual. Por cada distrito U distinto del Código se elige una parcela
(la primera, en orden de SMP, que lo tiene como distrito 1) y se le pregunta a Ciudad 3D: 1 pedido por distrito,
1 por segundo, unos 95 en total. Se frena sola si Ciudad 3D rechaza o no responde.

Salida: teselas/revision-codigo/distritos-u.json ({«U 40»: «UBP 40», «U 20»: «U 20», …} más el detalle por distrito).
Uso: python3 scripts/teselas/distritos_u.py --trabajo trabajo/teselas --salida teselas/revision-codigo
"""
import argparse, json, os, re, sys, time, urllib.parse
from datetime import datetime, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from armar import a_geojsonl, clave_parcela, recorrer  # noqa: E402
from tanda_c3d import Frenado, pedir  # noqa: E402

ES_U = re.compile(r"^U\s*\d", re.I)
norm = lambda s: re.sub(r"[\s/,.-]+", "", str(s or "")).upper()  # noqa: E731


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trabajo", default="trabajo/teselas")
    ap.add_argument("--salida", default="teselas/revision-codigo")
    a = ap.parse_args()
    fuentes = json.load(open(os.path.join(a.trabajo, "fuentes.json"), encoding="utf-8"))["temas"]
    ruta = a_geojsonl(fuentes["codigo"]["archivo"], os.path.join(a.trabajo, "codigo.origen.geojsonl"))
    ejemplo, cuenta = {}, {}
    for f in recorrer(ruta):
        p = {k.lower(): v for k, v in (f.get("properties") or {}).items()}
        smp = clave_parcela(p)
        if not smp:
            continue
        for i in (1, 2, 3, 4):
            esp = str(p.get(f"dist_{i}_esp") or "").strip()
            if ES_U.match(esp):
                cuenta[esp] = cuenta.get(esp, 0) + 1
                if i == 1 and (esp not in ejemplo or smp < ejemplo[esp]):
                    ejemplo[esp] = smp
    for esp in cuenta:  # distritos que nunca aparecen como distrito 1
        if esp not in ejemplo:
            print(f"[aviso] {esp} sin parcela con distrito 1", flush=True)
    print(f"{len(cuenta)} distritos U distintos; {len(ejemplo)} con parcela de ejemplo", flush=True)

    tabla, detalle, frenado = {}, {}, None
    for esp in sorted(ejemplo, key=lambda s: (-cuenta[s], s)):
        smp = ejemplo[esp]
        try:
            e = pedir(f"/cur3d/seccion_edificabilidad/?smp={urllib.parse.quote(smp)}")
        except Frenado as err:
            frenado = f"{smp}: {err}"
            print("FRENADO", frenado, flush=True)
            break
        except Exception as err:
            detalle[esp] = {"smp": smp, "error": str(err)}
            continue
        finally:
            time.sleep(1.0)
        c3d = [str(z.get("distrito_especifico") or "").strip() for z in (e.get("distrito_especial") or []) if z.get("distrito_especifico")]
        num = re.sub(r"^U\s*", "", esp, flags=re.I)
        if norm(esp) in {norm(x) for x in c3d}:
            nuevo = esp
        else:
            cand = [x for x in c3d if norm(x).startswith("UBP") and norm(x)[3:].startswith(re.sub(r"[^0-9]", "", num))]
            nuevo = cand[0] if len(cand) == 1 else None
        tabla[esp] = nuevo
        detalle[esp] = {"smp": smp, "parcelas": cuenta[esp], "c3d": c3d, "equivale": nuevo}
        print(f"{esp} ({cuenta[esp]}) · {smp} · Ciudad 3D {c3d} → {nuevo}", flush=True)
    out = {"generado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "fuente": "Ciudad 3D (epok cur3d/seccion_edificabilidad)",
           "frenado": frenado, "tabla": tabla, "sin_resolver": sorted(k for k, v in tabla.items() if v is None),
           "renombrados": {k: v for k, v in tabla.items() if v and norm(v) != norm(k)}, "detalle": detalle}
    json.dump(out, open(os.path.join(a.salida, "distritos-u.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: out[k] for k in ("frenado", "sin_resolver", "renombrados")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
