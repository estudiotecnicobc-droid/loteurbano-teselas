#!/usr/bin/env python3
"""Teselas propias, paso 4: dejar los PMTiles donde los lee la vista previa.

Copia <trabajo>/pmtiles/*.pmtiles a la carpeta de salida (por defecto salida/, que el workflow sube como release
«ultima» del repositorio público loteurbano-teselas) con un manifiesto público (alcance, fuentes, licencias,
fechas y hashes; sin resultados del motor) y guarda el detalle completo de la corrida en teselas/ultima-corrida.json.
Si el total pasa el tope (20 MB por defecto) no toca la release (sigue la corrida anterior, la que lee la vista previa).
Aparte, si la verificación pasó, deja siempre los PMTiles y el manifiesto en salida-r2/ para Cloudflare R2, que no
tiene ese tope (el paso 6 del workflow los sube cuando están cargadas las claves).

Uso: python3 scripts/teselas/publicar.py --trabajo trabajo/teselas [--destino salida] [--destino-r2 salida-r2] [--tope-mb 20]
"""
import argparse, gzip, hashlib, json, os, shutil, sys
from datetime import datetime, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))
ATRIBUCION = "Datos: GCBA – BA Data, CC BY 2.5 AR"
REQUERIDOS = ("manzanas", "parcelas", "tejido")


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trabajo", default="trabajo/teselas")
    ap.add_argument("--tope-mb", type=float, default=20)
    ap.add_argument("--destino", default=os.path.join(RAIZ, "salida"))
    ap.add_argument("--destino-r2", default=os.path.join(RAIZ, "salida-r2"))
    # Identificador de la versión publicada: corrida, intento y commit. Si se reejecuta una corrida, el intento cambia y
    # la carpeta de R2 es otra: una versión publicada nunca se pisa.
    ap.add_argument("--corrida", default=os.environ.get("CORRIDA") or os.environ.get("GITHUB_RUN_ID", "local"))
    a = ap.parse_args()
    cargar = lambda n: json.load(open(os.path.join(a.trabajo, n), encoding="utf-8")) if os.path.exists(os.path.join(a.trabajo, n)) else {}  # noqa: E731
    fuentes, reporte, verif = cargar("fuentes.json"), cargar("reporte.json"), cargar("verificacion.json")
    alc = json.load(open(os.path.join(RAIZ, "teselas", "alcance.json"), encoding="utf-8"))
    pm = os.path.join(a.trabajo, "pmtiles")
    archivos = sorted(n for n in os.listdir(pm) if n.endswith(".pmtiles")) if os.path.isdir(pm) else []
    total = sum(os.path.getsize(os.path.join(pm, n)) for n in archivos)
    # Se publica solo con aprobación expresa de verificar.py: si falta verificacion.json, una capa o hay fallas, no.
    faltan = [t for t in REQUERIDOS if f"{t}.pmtiles" not in archivos or t not in verif.get("temas", {})]
    aprobado = verif.get("estado") == "aprobado" and not verif.get("fallas") and not faltan
    if not aprobado:
        print(f"[publicar] sin aprobación de la verificación (estado: {verif.get('estado')}, fallas: {len(verif.get('fallas') or [])}, faltan: {faltan}): no se publica", flush=True)
    en_repo = total <= a.tope_mb * 1e6 and aprobado
    destino = os.path.abspath(a.destino)
    if en_repo:
        shutil.rmtree(destino, ignore_errors=True)
        os.makedirs(destino, exist_ok=True)
        for n in archivos:
            shutil.copy2(os.path.join(pm, n), os.path.join(destino, n))
    temas = fuentes.get("temas", {})
    manifiesto = {
        "schema": 2, "validado": aprobado,
        "etapa": alc.get("etapa"), "alcance": alc.get("alcance"), "generado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "corrida": a.corrida,
        "atribucion": ATRIBUCION,
        "archivos": {n[:-8]: {"bytes": os.path.getsize(os.path.join(pm, n)), "sha256": sha256(os.path.join(pm, n)),
                              "zoom": verif.get("temas", {}).get(n[:-8], {}).get("zoom")} for n in archivos},
        "fuentes": {t: {"conjunto": v.get("titulo"), "catalogo": v.get("catalogo"), "url": (v.get("recurso") or {}).get("url"), "fecha_recurso": (v.get("recurso") or {}).get("modificado"),
                        "descargado": v.get("descargado"), "licencia": v.get("licencia"), "sha256": v.get("sha256")} for t, v in temas.items()},
        "nota": "Solo datos publicados en BA Data. No incluye resultados de LoteUrbano.",
    }
    # Fichas por manzana (fichas.py): van solo a R2, en v/<corrida>/fichas/<SSS-MMM>.json
    dir_fichas = os.path.join(a.trabajo, "fichas")
    rep_fichas = cargar("fichas-reporte.json")
    n_fichas = len([n for n in os.listdir(dir_fichas) if n.endswith(".json") and not n.startswith("_")]) if os.path.isdir(dir_fichas) else 0
    if n_fichas:
        manifiesto["fichas"] = {"carpeta": "fichas/", "formato": 1, "manzanas": n_fichas, "parcelas": rep_fichas.get("parcelas"),
                                "bytes": rep_fichas.get("bytes"), "nombre": "<SSS-MMM>.json", "indice": "_indice.json", "compresion": "gzip"}
    if en_repo:
        json.dump(manifiesto, open(os.path.join(destino, "manifiesto.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    para_r2 = aprobado
    if para_r2:
        d2 = os.path.abspath(a.destino_r2)
        shutil.rmtree(d2, ignore_errors=True)
        os.makedirs(d2, exist_ok=True)
        for n in archivos:
            shutil.copy2(os.path.join(pm, n), os.path.join(d2, n))
        if n_fichas:
            # comprimidas con gzip (unas 7 veces menos): R2 las sirve con Content-Encoding: gzip y el navegador las abre solo
            os.makedirs(os.path.join(d2, "fichas"), exist_ok=True)
            for n in os.listdir(dir_fichas):
                with open(os.path.join(dir_fichas, n), "rb") as fe, open(os.path.join(d2, "fichas", n), "wb") as fs:
                    fs.write(gzip.compress(fe.read(), 9, mtime=0))
        json.dump(manifiesto, open(os.path.join(d2, "manifiesto.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    sin_rutas = {t: {k: v for k, v in e.items() if k != "archivo"} for t, e in temas.items()}
    json.dump({"manifiesto": manifiesto, "en_repositorio": en_repo, "para_r2": para_r2, "total_mb": round(total / 1e6, 2), "fuentes": sin_rutas, "reporte": reporte, "verificacion": verif},
              open(os.path.join(RAIZ, "teselas", "ultima-corrida.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[publicar] {len(archivos)} archivos, {total / 1e6:.2f} MB → release: {'sí' if en_repo else 'no (pasa el tope o hubo fallas)'} · R2: {'listo' if para_r2 else 'no'}"
          f" · fichas: {n_fichas}", flush=True)
    sys.exit(0)


if __name__ == "__main__":
    main()
