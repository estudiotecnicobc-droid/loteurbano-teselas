"""Controles de calidad de los datos antes de publicar (revisión IC-2026-013, propuestos por Gemini, umbrales de Claude).

Los llama verificar.py con el reporte de la corrida (reporte.json), el resultado de los PMTiles y la corrida anterior
publicada (teselas/ultima-corrida.json del repositorio). Devuelve fallas (frenan la publicación), avisos (no la frenan) y
una tabla con cada control, su valor y su umbral, que queda en verificacion.json.
"""

# Envolvente de CABA con un margen: ninguna capa puede salirse.
CABA = (-58.56, -34.73, -58.32, -34.51)
# Cuánto puede cambiar la cantidad de elementos respecto de la corrida anterior del mismo alcance.
VARIACION = (-0.01, 0.05)


def _pct(a, b):
    return a / b if b else 0.0


def controlar(reporte, temas_pm, anterior=None):
    fallas, avisos, tabla = [], [], []

    def control(nombre, valor, umbral, ok, grave=True):
        tabla.append({"control": nombre, "valor": valor, "umbral": umbral, "ok": bool(ok)})
        if not ok:
            (fallas if grave else avisos).append(f"{nombre}: {valor} (umbral {umbral})")

    t = reporte.get("temas", {})
    pa, te, cu, mz = (t.get(k, {}) for k in ("parcelas", "tejido", "codigo", "manzanas"))
    n_pa = pa.get("en_alcance", 0)
    ciudad = "*" in (reporte.get("alcance") or [])

    # 1. Parcelas repetidas: se dibujan una vez, pero si son muchas algo cambió en la fuente
    rep = pa.get("smp_repetido", 0)
    control("parcelas con SMP repetido", rep, "≤ 0,1 % de las parcelas", rep <= max(1, 0.001 * n_pa))

    # 2. Cruce Parcelas – Código
    sc = pa.get("sin_codigo", 0)
    control("parcelas sin Código Urbanístico", f"{sc} ({_pct(sc, n_pa):.2%})", "≤ 0,5 %", _pct(sc, n_pa) <= 0.005)
    dup = cu.get("duplicados", 0)
    control("SMP repetidos en el Código", dup, "≤ 0,1 %", dup <= max(1, 0.001 * cu.get("en_alcance", 0)))

    # 3. Parcelas sin unidad de edificabilidad ni distrito especial (las de APH, U, AE… tienen su propio régimen)
    if "sin_ue_ni_distrito" in pa or "sin_ue_con_distrito" in pa:
        sn = pa.get("sin_ue_ni_distrito", 0)
        # Primera corrida con este control (4/12/2026): queda como aviso hasta conocer el valor real; después, falla.
        control("parcelas sin U.E. ni distrito especial", f"{sn} ({_pct(sn, n_pa):.2%})", "≤ 0,5 %", _pct(sn, n_pa) <= 0.005, grave=False)

    # 4. Edificios que no se pudieron ubicar y no se dibujan
    sin_dibujar = te.get("sin_smp", 0) - te.get("sin_smp_por_posicion", 0) - te.get("sin_smp_compartido", 0)
    leidos = te.get("leidos", 0)
    if leidos:
        control("edificios sin SMP que no se dibujan", f"{sin_dibujar} ({_pct(sin_dibujar, leidos):.2%})", "≤ 0,5 % de los leídos",
                _pct(sin_dibujar, leidos) <= 0.005)

    # 5. Ciudad completa: todas las secciones con parcelas
    if ciudad:
        sec = pa.get("secciones")
        if sec is not None:
            control("secciones con parcelas", sec, "≥ 90", sec >= 90)

    # 6. Geometrías dentro de CABA
    for tema, info in temas_pm.items():
        lim = info.get("limites")
        if lim:
            dentro = lim[0] >= CABA[0] and lim[1] >= CABA[1] and lim[2] <= CABA[2] and lim[3] <= CABA[3]
            control(f"{tema}: límites dentro de CABA", [round(x, 4) for x in lim], "dentro de la envolvente", dentro)

    # 7. Cambio respecto de la corrida anterior del mismo alcance (un archivo cortado o vacío se nota acá)
    rep_ant = (anterior or {}).get("reporte") or {}
    if rep_ant and rep_ant.get("alcance") == reporte.get("alcance"):
        for tema, clave in (("parcelas", "en_alcance"), ("manzanas", "en_alcance"), ("tejido", "en_alcance"), ("codigo", "en_alcance")):
            antes = (rep_ant.get("temas", {}).get(tema) or {}).get(clave)
            ahora = (t.get(tema) or {}).get(clave)
            if antes and ahora is not None:
                v = (ahora - antes) / antes
                control(f"{tema}: cambio respecto de la corrida anterior", f"{antes} → {ahora} ({v:+.2%})",
                        f"entre {VARIACION[0]:+.0%} y {VARIACION[1]:+.0%}", VARIACION[0] <= v <= VARIACION[1])
    else:
        avisos.append("Sin corrida anterior del mismo alcance: no se comparan cantidades.")

    return fallas, avisos, tabla
