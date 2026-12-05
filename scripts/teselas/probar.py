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
        ({"smp": "013-017-026A"}, cuadro(x0 + 0.0004, y0)),              # subdivisión posterior al Tejido
        ({"smp": "13-19a-2"}, cuadro(x0, y0 + 0.0015)),                  # manzana con letra (fuera del alcance del lote)
        ({"smp": "013-017-022"}, cuadro(x0 + 0.0002, y0)),               # repetida, misma forma: no se dibuja dos veces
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
        ({"smp": "013-017-026", "altura": 12}, cuadro(x0 + 0.00045, y0 + 0.00005, 0.0001)),  # SMP viejo: cae en 026A
        ({"altura": 6}, cuadro(x0 + 0.00025, y0 + 0.00005, 0.0001)),     # sin SMP: cae en 022
        ({"smp": "013-017-077", "altura": 4}, cuadro(x0, y0 + 0.0005, 0.0001)),  # sin parcela debajo
        ({"altura": 6}, cuadro(x0 + 0.05, y0 + 0.05, 0.0001)),           # sin SMP y lejos: se descarta
        # sin SMP, cruza dos parcelas: 30 % en 022 y 70 % en 026A → va a 026A por superficie
        ({"altura": 7}, {"type": "Polygon", "coordinates": [[[x0 + 0.00037, y0 + 0.00005], [x0 + 0.00047, y0 + 0.00005], [x0 + 0.00047, y0 + 0.00015],
                                                              [x0 + 0.00037, y0 + 0.00015], [x0 + 0.00037, y0 + 0.00005]]]}),
        # sin SMP, 36 % en 022, 44 % en 026A y 20 % en la calle: sin mayoría → se dibuja igual, marcado «compartido»
        ({"altura": 8}, {"type": "Polygon", "coordinates": [[[x0 + 0.00035, y0 + 0.00012], [x0 + 0.00035, y0 - 0.00003], [x0 + 0.00046, y0 - 0.00003],
                                                              [x0 + 0.00046, y0 + 0.00012], [x0 + 0.00035, y0 + 0.00012]]]}),
    ])
    escribir(os.path.join(ent, "manzanas.geojsonl"), [({"sm": "13-17"}, cuadro(x0, y0, 0.001)), ({"sm": "013-018"}, cuadro(x0, y0 + 0.001, 0.001)),
                                                     ({"sm": "014-001"}, cuadro(x0 + 0.00125, y0, 0.001)),    # sección lindera, cruzando la calle (≈ 25 m)
                                                     ({"sm": "015-001"}, cuadro(x0 + 0.02, y0, 0.001)),       # lejos: no es lindera
                                                     ({"sm": "013 - 019A"}, cuadro(x0, y0 + 0.0014, 0.001))])  # manzana con letra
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
    tejido = [json.loads(l)["properties"] for l in open(os.path.join(trab, "geo", "tejido.geojsonl"))]
    p026a = next(p for p in parcelas if p["properties"]["smp"] == "013-017-026A")["properties"]
    # segunda corrida: sección con linderas
    json.dump({"etapa": "prueba-linderas", "alcance": ["013+"]}, open(alc, "w"))
    trab2 = os.path.join(tmp, "trab2")
    try:
        r2 = subprocess.run([sys.executable, os.path.join(AQUI, "armar.py"), "--trabajo", trab2, "--alcance", alc, "--entrada-geojsonl", ent], capture_output=True, text=True)
        print(r2.stdout, r2.stderr)
        rep2 = json.load(open(os.path.join(trab2, "reporte.json")))
        p_letra = [json.loads(l)["properties"] for l in open(os.path.join(trab2, "geo", "parcelas.geojsonl")) if "019A" in l]
    finally:
        for n in ("avance.json", "AVANCE.md"):
            ruta = os.path.join(RAIZ, "teselas", n)
            if n in respaldo:
                open(ruta, "w", encoding="utf-8").write(respaldo[n])
            elif os.path.exists(ruta):
                os.remove(ruta)
    foco = next(p for p in parcelas if p["properties"]["smp"] == "013-017-021")["properties"]
    chequeos = {
        "4 parcelas en la manzana": pa["en_alcance"] == 4,
        "SMP corto normalizado y lote marcado": foco.get("foco") == 1,
        "Código unido al lote": foco.get("cu_uni_edif_1") == 17.2 and foco.get("cu_dist_1_esp") == "APH 1" and foco.get("con_cu") == 1,
        "campos fuera de la lista excluidos": "cu_gid" not in foco,
        "texto largo fuera de la tesela": "cu_plano_l_ob" not in foco and "cu_plano_l" not in foco,
        "Código repetido contado": cu["duplicados"] == 1,
        "SMP en tres campos y con letra": any(p["properties"]["smp"] == "013-017-003A" for p in parcelas),
        "moño corregido": pa["invalidas_corregidas"] == 1,
        "sin SMP contado": pa["sin_smp"] == 1,
        "fuera de la Ciudad detectado": pa["fuera_de_caba"] == 1 and any("fuera de la Ciudad" in a for a in rep["avisos"]),
        "lotes sin Código listados": pa["sin_codigo"] == 2,
        "Código sin parcela listado": pa["codigo_sin_parcela"] == ["013-017-050"],
        "dos volúmenes del lote y uno sin altura": sum(1 for t in tejido if t["smp"] == "013-017-021") == 2 and te["sin_altura"] == 1 and foco["con_tejido"] == 1,
        "SMP viejo del Tejido ubicado en la subdivisión": te["por_posicion"] == 1 and p026a["con_tejido"] == 1 and any(t.get("smp_tejido") == "013-017-026" and t["smp"] == "013-017-026A" for t in tejido),
        "volumen sin SMP ubicado por posición": te["sin_smp_por_posicion"] == 2 and any(t["smp"] == "013-017-022" and t.get("ubicado") == 1 for t in tejido),
        "volumen que cruza dos parcelas va a la de mayor superficie": any(t["smp"] == "013-017-026A" and t.get("altura") == 7 and t.get("ubicado") == 1 for t in tejido),
        "volumen sin parcela debajo contado y listado": te["sin_parcela"] == 1 and pa["tejido_sin_parcela"] == ["013-017-077"],
        "volumen sin SMP lejos descartado": te["en_alcance"] == 7,
        "volumen sin mayoría: se dibuja y queda marcado como compartido": te.get("sin_smp_compartido") == 1
                                                                          and any(t.get("altura") == 8 and t.get("compartido") == 1 for t in tejido),
        "parcela repetida: se dibuja una sola vez y se anota": pa["smp_repetido"] == 1 and pa.get("smp_repetido_misma_forma") == 1
                                                               and sum(1 for p in parcelas if p["properties"]["smp"] == "013-017-022") == 1
                                                               and pa["repetidas_lista"] == [{"smp": "013-017-022", "misma_forma": True}],
        "reasignación listada": te["reasignados_lista"] == [{"smp_tejido": "013-017-026", "smp_parcela": "013-017-026A", "volumenes": 1}],
        "manzana con letra («013-019A»)": [x.get("sm") for x in p_letra] == ["013-019A"],
        "sección lindera calculada con las manzanas": rep2.get("linderas", {}).get("013", {}).get("linderas") == ["014"] and rep2["temas"]["manzanas"]["en_alcance"] == 4,
        "manzana en alcance": mz["en_alcance"] == 1,
        "esquema con muestras": "SMP" in pa["campos"],
    }
    # relevamiento de la Ciudad (relevar.py) con un Código que trae geometría
    ent3, rep_dir = os.path.join(tmp, "ent3"), os.path.join(tmp, "relev")
    shutil.copytree(ent, ent3)
    corrido = {"type": "Polygon", "coordinates": [[[x0 + 0.0003, y0], [x0 + 0.0005, y0], [x0 + 0.0005, y0 + 0.0002], [x0 + 0.0003, y0 + 0.0002], [x0 + 0.0003, y0]]]}
    escribir(os.path.join(ent3, "codigo.geojsonl"), [
        ({"smp1": "013-017-021", "uni_edif_1": 17.2}, cuadro(x0, y0)),   # igual
        ({"smp1": "013-017-022"}, corrido),                               # corrida a la mitad y sin U.E.
        ({"smp1": "013-017-050", "uni_edif_1": 22.8}, cuadro(x0 + 0.0006, y0)),  # nueva en 2025
    ])
    r3 = subprocess.run([sys.executable, os.path.join(AQUI, "relevar.py"), "--trabajo", os.path.join(tmp, "trab3"), "--entrada-geojsonl", ent3, "--salida-repo", rep_dir],
                        capture_output=True, text=True)
    print(r3.stdout, r3.stderr)
    rl = json.load(open(os.path.join(rep_dir, "relevamiento.json"))) if r3.returncode == 0 else {"total": {}}
    tt = rl["total"]
    chequeos.update({
        "relevamiento: solo en 2019 y solo en 2025": tt.get("solo_2019") == 5 and tt.get("solo_2025") == 1,
        "relevamiento: forma distinta detectada": tt.get("geometria_distinta") == 1 and tt.get("geometria_muy_distinta") == 1 and tt.get("geometria_comparada") == 2,
        "relevamiento: Código sin U.E.": tt.get("codigo_sin_ue") == 1,
        "relevamiento: edificios ubicados por posición": tt.get("vol_ubicados_por_posicion") == 4 and tt.get("vol_sin_resolver") == 2,
        "relevamiento: manzanas sin parcelas y parcela fuera de su manzana": tt.get("manzanas_sin_parcelas") == 2 and tt.get("parcela_fuera_de_su_manzana") == 1 and tt.get("parcela_sin_manzana", 0) == 0,
        "relevamiento: coordenadas del Código controladas": rl.get("forma_comparable") is True and rl.get("coordenadas_codigo", {}).get("resultado") == "coinciden",
        "relevamiento: RELEVAMIENTO.md": os.path.exists(os.path.join(rep_dir, "RELEVAMIENTO.md")),
    })
    # publicar.py: sin aprobación expresa de la verificación no se publica, y el manifiesto lleva hash por archivo
    ruta_uc = os.path.join(RAIZ, "teselas", "ultima-corrida.json")
    uc = open(ruta_uc, encoding="utf-8").read() if os.path.exists(ruta_uc) else None
    trab4 = os.path.join(tmp, "trab4")
    os.makedirs(os.path.join(trab4, "pmtiles"))
    for n in ("manzanas", "parcelas", "tejido"):
        open(os.path.join(trab4, "pmtiles", f"{n}.pmtiles"), "wb").write(b"PMTiles" + n.encode())

    def publicar(verif):
        ruta_v = os.path.join(trab4, "verificacion.json")
        if verif is None:
            if os.path.exists(ruta_v):
                os.remove(ruta_v)
        else:
            json.dump(verif, open(ruta_v, "w"))
        d, d2 = os.path.join(tmp, "sal"), os.path.join(tmp, "sal-r2")
        shutil.rmtree(d, ignore_errors=True)
        shutil.rmtree(d2, ignore_errors=True)
        subprocess.run([sys.executable, os.path.join(AQUI, "publicar.py"), "--trabajo", trab4, "--destino", d, "--destino-r2", d2, "--corrida", "1-2-abc1234"],
                       capture_output=True, text=True)
        return json.load(open(os.path.join(d2, "manifiesto.json"))) if os.path.exists(os.path.join(d2, "manifiesto.json")) else None

    try:
        temas3 = {n: {"zoom": [13, 17]} for n in ("manzanas", "parcelas", "tejido")}
        sin_verif = publicar(None)
        sin_tejido = publicar({"estado": "aprobado", "fallas": [], "temas": {k: v for k, v in temas3.items() if k != "tejido"}})
        con_falla = publicar({"estado": "rechazado", "fallas": ["x"], "temas": temas3})
        bien = publicar({"estado": "aprobado", "fallas": [], "temas": temas3})
    finally:
        if uc is not None:
            open(ruta_uc, "w", encoding="utf-8").write(uc)
    chequeos.update({
        "publicar: sin verificacion.json no se publica": sin_verif is None,
        "publicar: si falta una capa en la verificación no se publica": sin_tejido is None,
        "publicar: con fallas no se publica": con_falla is None,
        "publicar: aprobado, con versión e intento y hash por archivo": bool(bien) and bien["corrida"] == "1-2-abc1234" and bien["validado"] is True
                                                                       and all(len(v.get("sha256") or "") == 64 for v in bien["archivos"].values()),
    })
    # controles.py: una fuente cortada, una capa fuera de CABA o un cruce roto frenan la publicación
    sys.path.insert(0, AQUI)
    from controles import controlar
    base_rep = {"alcance": ["*"], "temas": {"parcelas": {"en_alcance": 300000, "sin_codigo": 100, "secciones": 93, "sin_ue_ni_distrito": 10},
                                           "codigo": {"en_alcance": 300100, "duplicados": 0}, "manzanas": {"en_alcance": 12000},
                                           "tejido": {"leidos": 1000000, "en_alcance": 990000, "sin_smp": 40000, "sin_smp_por_posicion": 38000, "sin_smp_compartido": 100}}}
    pm_ok = {"parcelas": {"limites": [-58.53, -34.70, -58.34, -34.53]}}
    anterior = {"reporte": json.loads(json.dumps(base_rep))}
    cortado = json.loads(json.dumps(base_rep)); cortado["temas"]["parcelas"]["en_alcance"] = 150000
    sin_cruce = json.loads(json.dumps(base_rep)); sin_cruce["temas"]["parcelas"]["sin_codigo"] = 5000
    f_ok, _, _ = controlar(base_rep, pm_ok, anterior)
    f_cortado, _, _ = controlar(cortado, pm_ok, anterior)
    f_fuera, _, _ = controlar(base_rep, {"parcelas": {"limites": [-58.53, -34.70, -57.0, -34.53]}}, anterior)
    f_cruce, _, _ = controlar(sin_cruce, pm_ok, anterior)
    chequeos.update({
        "controles: corrida normal sin fallas": f_ok == [],
        "controles: la mitad de las parcelas frena la publicación": any("parcelas: cambio" in x for x in f_cortado),
        "controles: una capa fuera de CABA frena la publicación": any("límites dentro de CABA" in x for x in f_fuera),
        "controles: un cruce Parcelas–Código roto frena la publicación": any("sin Código" in x for x in f_cruce),
    })
    # fichas.py: una ficha por manzana con parcelas, Código y edificios, a partir de lo que dejó armar.py
    import fichas
    rf = fichas.generar(trab, "prueba")
    f17 = json.load(open(os.path.join(trab, "fichas", "013-017.json"), encoding="utf-8"))
    lote = next((p for p in f17["parcelas"] if p["smp"] == "013-017-021"), {})
    chequeos.update({
        "fichas: una por manzana con parcelas": rf["manzanas"] == 1 and sorted(os.listdir(os.path.join(trab, "fichas"))) == ["013-017.json", "_indice.json"],
        "fichas: índice de manzanas por caja": (lambda c: c[0] <= x0 and c[1] <= y0 and c[2] >= x0 + 0.0006 and c[3] >= y0 + 0.0002)(
            json.load(open(os.path.join(trab, "fichas", "_indice.json")))["cajas"]["013-017"]),
        "fichas: polígono de la manzana y de cada parcela": f17["manzana"]["type"] == "Polygon" and all(p["g"] for p in f17["parcelas"]) and len(f17["parcelas"]) == 4,
        "fichas: Código del lote, sin propiedades de las teselas": lote.get("p", {}).get("cu_uni_edif_1") == 17.2 and "foco" not in lote["p"] and "con_cu" not in lote["p"],
        "fichas: edificios del Tejido con altura": sum(1 for e in f17["edificios"] if e["smp"] == "013-017-021") == 2 and any(e["h"] == 9.5 and e.get("c") == 1 for e in f17["edificios"]),
        "fichas: atribución y formato": f17["formato"] == 1 and "BA Data" in f17["atribucion"] and f17["corrida"] == "prueba",
        "fichas: coordenadas con 7 decimales": all(len(str(c).split(".")[-1]) <= 7 for c in f17["parcelas"][0]["g"]["coordinates"][0][0]),
    })
    # publicar.py con fichas: van a salida-r2/fichas comprimidas con gzip y el manifiesto las anuncia
    import gzip as _gz
    trab5 = os.path.join(tmp, "trab5"); os.makedirs(os.path.join(trab5, "pmtiles"))
    for n in ("manzanas", "parcelas", "tejido"):
        open(os.path.join(trab5, "pmtiles", f"{n}.pmtiles"), "wb").write(b"PMTiles")
    shutil.copytree(os.path.join(trab, "fichas"), os.path.join(trab5, "fichas"))
    shutil.copy(os.path.join(trab, "fichas-reporte.json"), os.path.join(trab5, "fichas-reporte.json"))
    json.dump({"estado": "aprobado", "fallas": [], "temas": {n: {"zoom": [13, 17]} for n in ("manzanas", "parcelas", "tejido")}}, open(os.path.join(trab5, "verificacion.json"), "w"))
    ruta_uc5 = os.path.join(RAIZ, "teselas", "ultima-corrida.json")
    uc5 = open(ruta_uc5, encoding="utf-8").read() if os.path.exists(ruta_uc5) else None
    try:
        d5, d52 = os.path.join(tmp, "sal5"), os.path.join(tmp, "sal5r2")
        subprocess.run([sys.executable, os.path.join(AQUI, "publicar.py"), "--trabajo", trab5, "--destino", d5, "--destino-r2", d52, "--corrida", "5-1-abc"], capture_output=True, text=True)
        m5 = json.load(open(os.path.join(d52, "manifiesto.json")))
        f5 = json.loads(_gz.decompress(open(os.path.join(d52, "fichas", "013-017.json"), "rb").read()))
    finally:
        if uc5 is not None:
            open(ruta_uc5, "w", encoding="utf-8").write(uc5)
    chequeos.update({
        "publicar: las fichas van a R2 comprimidas y el manifiesto las anuncia": m5.get("fichas", {}).get("manzanas") == 1 and m5["fichas"]["compresion"] == "gzip" and f5["sm"] == "013-017",
        "fichas: con muestra solo se escriben las pedidas": fichas.generar(trab, "prueba", ["013-099"])["manzanas"] == 0,
    })
    import armar
    cuadrado = cuadro(x0, y0)["coordinates"]
    chequeos["geometría con una parte vacía (caja de la Ciudad)"] = armar.caja_ok({"coordinates": [[], cuadrado]}) and not armar.caja_ok({"coordinates": [[], [[]]]}) and not armar.caja_ok({"coordinates": []})
    mal = [k for k, v in chequeos.items() if not v]
    for k, v in chequeos.items():
        print(("ok   " if v else "FALLA") + " " + k)
    shutil.rmtree(tmp)
    sys.exit(1 if mal else 0)


if __name__ == "__main__":
    main()
