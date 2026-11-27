#!/usr/bin/env python3
"""Prueba de armar.py con datos sintéticos (no baja nada): python3 scripts/teselas/probar.py"""
import json, os, shutil, subprocess, sys, tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))


def cuadro(x, y, d=0.0002):
    return {"type": "Polygon", "coordinates": [[[x, y], [x + d, y], [x + d, y + d], [x, y + d], [x, y]]]}


def escribir(ruta, feats):
    with open(ruta, "w", encoding="utf-8") as f:
        for p, g in feats:
            f.write(json.dumps({"type": "Feature", "properties": p, "geometry": g}) + "\n")


def main():
    tmp = tempfile.mkdtemp()
    ent, trab = os.path.join(tmp, "ent"), os.path.join(tmp, "trab")
    os.makedirs(ent)
    x0, y0 = -58.4210, -34.6040
    moño = {"type": "Polygon", "coordinates": [[[x0, y0], [x0 + 0.0002, y0 + 0.0002], [x0 + 0.0002, y0], [x0, y0 + 0.0002], [x0, y0]]]}
    escribir(os.path.join(ent, "parcelas.geojsonl"), [
        ({"SMP": "13-17-21", "superficie": 250}, cuadro(x0, y0)),          # el lote foco, en formato corto
        ({"smp": "013-017-022"}, cuadro(x0 + 0.0002, y0)),
        ({"seccion": "13", "manzana": "17", "parcela": "3a"}, moño),     # geometría inválida (moño) y SMP en tres campos
        ({"smp": "013-018-001"}, cuadro(x0, y0 + 0.001)),                # otra manzana: fuera del alcance
        ({"smp": ""}, cuadro(x0, y0)),                                   # sin SMP
        ({"smp": "013-017-099"}, cuadro(100000.0, 200000.0)),            # coordenadas sin reproyectar
    ])
    escribir(os.path.join(ent, "codigo.geojsonl"), [
        ({"smp": "013-017-021", "uni_edif_1": 17.2, "dist_1_esp": "APH 1", "gid": 99, "plano_l_ob": "x" * 200}, None),
        ({"smp": "013-017-003A", "uni_edif_1": 11.2}, None),
        ({"smp": "013-017-021", "uni_edif_1": 99}, None),
        ({"smp": "013-017-050", "uni_edif_1": 22.8}, None),              # Código sin parcela
    ])
    escribir(os.path.join(ent, "tejido.geojsonl"), [
        ({"smp": "013-017-021", "altura": "9.5", "consolidad": "1"}, cuadro(x0, y0, 0.0001)),
        ({"smp": "013-017-021", "altura": 3}, cuadro(x0 + 0.0001, y0, 0.0001)),
        ({"smp": "013-017-022", "altura": 0}, cuadro(x0 + 0.0002, y0)),  # sin altura
    ])
    escribir(os.path.join(ent, "manzanas.geojsonl"), [({"sm": "13-17"}, cuadro(x0, y0, 0.001)), ({"sm": "013-018"}, cuadro(x0, y0 + 0.001, 0.001))])
    alc = os.path.join(tmp, "alcance.json")
    json.dump({"etapa": "prueba", "alcance": ["013-017-021"]}, open(alc, "w"))
    # avance de prueba: no tocar el del repositorio
    respaldo = {n: open(os.path.join(RAIZ, "teselas", n), encoding="utf-8").read() for n in ("avance.json", "AVANCE.md") if os.path.exists(os.path.join(RAIZ, "teselas", n))}
    try:
        r = subprocess.run([sys.executable, os.path.join(AQUI, "armar.py"), "--trabajo", trab, "--alcance", alc, "--entrada-geojsonl", ent], capture_output=True, text=True)
        print(r.stdout, r.stderr)
        rep = json.load(open(os.path.join(trab, "reporte.json")))
    finally:
        for n in ("avance.json", "AVANCE.md"):
            ruta = os.path.join(RAIZ, "teselas", n)
            if n in respaldo:
                open(ruta, "w", encoding="utf-8").write(respaldo[n])
            elif os.path.exists(ruta):
                os.remove(ruta)
    pa, cu, te, mz = (rep["temas"][k] for k in ("parcelas", "codigo", "tejido", "manzanas"))
    parcelas = [json.loads(l) for l in open(os.path.join(trab, "geo", "parcelas.geojsonl"))]
    foco = next(p for p in parcelas if p["properties"]["smp"] == "013-017-021")["properties"]
    chequeos = {
        "3 parcelas en la manzana": pa["en_alcance"] == 3,
        "SMP corto normalizado y lote marcado": foco.get("foco") == 1,
        "Código unido al lote": foco.get("cu_uni_edif_1") == 17.2 and foco.get("cu_dist_1_esp") == "APH 1" and foco.get("con_cu") == 1,
        "campos fuera de la lista excluidos": "cu_gid" not in foco,
        "texto largo fuera de la tesela": "cu_plano_l_ob" not in foco and "cu_plano_l" not in foco,
        "Código repetido contado": cu["duplicados"] == 1,
        "SMP en tres campos y con letra": any(p["properties"]["smp"] == "013-017-003A" for p in parcelas),
        "moño corregido": pa["invalidas_corregidas"] == 1,
        "sin SMP contado": pa["sin_smp"] == 1,
        "fuera de la Ciudad detectado": pa["fuera_de_caba"] == 1 and any("fuera de la Ciudad" in a for a in rep["avisos"]),
        "lote sin Código listado": pa["sin_codigo"] == 1,
        "Código sin parcela listado": pa["codigo_sin_parcela"] == ["013-017-050"],
        "dos volúmenes del lote y uno sin altura": te["en_alcance"] == 2 and te["sin_altura"] == 1 and foco["con_tejido"] == 1,
        "manzana en alcance": mz["en_alcance"] == 1,
        "esquema con muestras": "SMP" in pa["campos"],
    }
    mal = [k for k, v in chequeos.items() if not v]
    for k, v in chequeos.items():
        print(("ok   " if v else "FALLA") + " " + k)
    shutil.rmtree(tmp)
    sys.exit(1 if mal else 0)


if __name__ == "__main__":
    main()
