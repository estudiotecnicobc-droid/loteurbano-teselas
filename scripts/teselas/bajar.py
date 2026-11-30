#!/usr/bin/env python3
"""Teselas propias, paso 1: inventario y descarga de los conjuntos de BA Data.

Para cada tema de fuentes.json busca el conjunto en el catálogo (API CKAN de data.buenosaires.gob.ar; si no responde,
lee la página del conjunto), elige el recurso, lo baja una sola vez (queda en la caché de la corrida) y anota en
<salida>/fuentes.json: URL, fecha del recurso, fecha de descarga, licencia, tamaño y hash SHA-256, más el inventario
completo de recursos del conjunto (para revisar la elección en la primera corrida).

Son descargas de archivos completos, una por conjunto: no se piden teselas ni se consulta la API de Ciudad 3D.
Corre en GitHub Actions (el entorno de Claude no llega a los servidores del GCBA).

Uso: python3 scripts/teselas/bajar.py --cache .cache/teselas --salida trabajo/teselas
"""
import argparse, hashlib, json, os, re, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone

UA = "loteurbano-teselas/1.0 (+https://loteurbano.com.ar; contacto@loteurbano.com.ar)"
AQUI = os.path.dirname(os.path.abspath(__file__))


def pedir(url, intentos=3, espera=20, timeout=120):
    ult = None
    for i in range(intentos):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            return urllib.request.urlopen(req, timeout=timeout)
        except Exception as e:  # noqa: BLE001
            ult = e
            print(f"  [reintento {i + 1}/{intentos}] {url}: {e}", flush=True)
            time.sleep(espera * (i + 1))
    raise RuntimeError(f"No se pudo abrir {url}: {ult}")


def cabeceras(url):
    """Fecha y tamaño reales del archivo en el CDN (pedido HEAD: no baja nada). La fecha del catálogo es la de los
    metadatos del recurso y puede no coincidir con la del archivo publicado."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA}, method="HEAD")
        with urllib.request.urlopen(req, timeout=30) as r:
            h = r.headers
            return {"last_modified": h.get("Last-Modified"), "bytes": int(h["Content-Length"]) if h.get("Content-Length") else None, "etag": h.get("ETag")}
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)[:120]}


def paquete_ckan(base, pid):
    """Devuelve (metadatos, recursos) del conjunto con la API CKAN, o None si no responde."""
    try:
        with pedir(f"{base}/api/3/action/package_show?id={urllib.parse.quote(pid)}", intentos=2, espera=10) as r:
            j = json.load(r)
        if not j.get("success"):
            return None
        p = j["result"]
        recursos = [{
            "nombre": x.get("name") or "", "url": x.get("url") or "", "formato": (x.get("format") or "").lower(),
            "modificado": x.get("last_modified") or x.get("metadata_modified") or x.get("created") or "",
            "descripcion": (x.get("description") or "")[:300],
        } for x in p.get("resources", [])]
        meta = {"titulo": p.get("title"), "licencia": p.get("license_title") or p.get("license_id"),
                "licencia_id": p.get("license_id"), "modificado": p.get("metadata_modified"), "organizacion": (p.get("organization") or {}).get("title")}
        return meta, recursos
    except Exception as e:  # noqa: BLE001
        print(f"  [ckan] {pid}: {e}", flush=True)
        return None


def paquete_html(base, pid):
    """Plan B: los enlaces de descarga que figuran en la página del conjunto."""
    with pedir(f"{base}/dataset/{pid}", intentos=2, espera=10) as r:
        html = r.read().decode("utf-8", "replace")
    urls = sorted(set(re.findall(r'https?://cdn\.buenosaires\.gob\.ar/datosabiertos/[^"\'<> ]+', html)))
    lic = "CC-BY-2.5-AR" if re.search(r"(?i)cc[- ]?by[- ]?2\.5", html) else None
    recursos = [{"nombre": u.rsplit("/", 1)[-1], "url": u, "formato": u.rsplit(".", 1)[-1].lower(), "modificado": "", "descripcion": ""} for u in urls]
    return {"titulo": pid, "licencia": lic, "licencia_id": None, "modificado": None, "organizacion": None}, recursos


def elegir(recursos, criterio):
    """El recurso que cumple las palabras pedidas, en el primer formato disponible de la lista de preferencia."""
    tiene = [t.lower() for t in criterio.get("tiene", [])]
    no_tiene = [t.lower() for t in criterio.get("no_tiene", [])]
    formatos = criterio.get("formatos", [])

    def fmt(x):
        f = x["formato"] or x["url"].rsplit(".", 1)[-1].lower()
        return f.split("?")[0]

    candidatos = []
    for x in recursos:
        texto = f"{x['nombre']} {x['url'].rsplit('/', 1)[-1]}".lower()
        if tiene and not all(t in texto for t in tiene):
            continue
        if any(t in texto for t in no_tiene):
            continue
        f = fmt(x)
        if f in formatos:
            candidatos.append((formatos.index(f), x))
    candidatos.sort(key=lambda c: c[0])
    return candidatos[0][1] if candidatos else None


def bajar(url, cache):
    os.makedirs(cache, exist_ok=True)
    nombre = re.sub(r"[^A-Za-z0-9._-]", "_", url.rsplit("/", 1)[-1].split("?")[0]) or "recurso"
    destino = os.path.join(cache, nombre)
    if os.path.exists(destino) and os.path.getsize(destino) > 0:
        print(f"  en caché: {nombre}", flush=True)
    else:
        print(f"  bajando {url}", flush=True)
        t0 = time.time()
        with pedir(url, timeout=900) as r, open(destino + ".parcial", "wb") as f:
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                f.write(b)
        os.replace(destino + ".parcial", destino)
        print(f"  {os.path.getsize(destino) / 1e6:.1f} MB en {time.time() - t0:.0f} s", flush=True)
    h = hashlib.sha256()
    with open(destino, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return destino, h.hexdigest(), os.path.getsize(destino)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=".cache/teselas")
    ap.add_argument("--salida", default="trabajo/teselas")
    ap.add_argument("--fuentes", default=os.path.join(AQUI, "fuentes.json"))
    a = ap.parse_args()
    cfg = json.load(open(a.fuentes, encoding="utf-8"))
    base = cfg["catalogo"].rstrip("/")
    os.makedirs(a.salida, exist_ok=True)
    out, errores = {}, []
    for tema, t in cfg["temas"].items():
        print(f"[{tema}] conjunto «{t['paquete']}»", flush=True)
        info = paquete_ckan(base, t["paquete"])
        via = "ckan"
        if info is None:
            try:
                info, via = paquete_html(base, t["paquete"]), "html"
            except Exception as e:  # noqa: BLE001
                info, via = ({"titulo": None, "licencia": None}, []), "sin-catalogo"
                print(f"  [html] {e}", flush=True)
        meta, recursos = info
        for x in recursos:  # fechas reales de cada archivo del conjunto (un HEAD por recurso, con pausa)
            if x.get("url", "").startswith("http"):
                x["cdn"] = cabeceras(x["url"])
                time.sleep(0.5)
        rec = {"url": t["url"], "nombre": t["url"].rsplit("/", 1)[-1], "formato": t["url"].rsplit(".", 1)[-1], "modificado": ""} if t.get("url") else elegir(recursos, t.get("elegir", {}))
        if t.get("url"):  # recurso fijo: tomar la fecha del inventario si figura
            for x in recursos:
                if x["url"] == t["url"]:
                    rec["modificado"] = x["modificado"]
        ent = {"paquete": t["paquete"], "catalogo": f"{base}/dataset/{t['paquete']}", "via": via, **{k: meta.get(k) for k in ("titulo", "licencia", "licencia_id", "organizacion")},
               "recurso": rec, "inventario": recursos}
        if not rec:
            errores.append(f"{tema}: no hay un recurso que cumpla el criterio (ver inventario)")
            out[tema] = ent
            continue
        try:
            ruta, sha, tam = bajar(rec["url"], a.cache)
            ent.update({"archivo": ruta, "sha256": sha, "bytes": tam, "descargado": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        except Exception as e:  # noqa: BLE001
            errores.append(f"{tema}: {e}")
        lic = (ent.get("licencia") or "") + " " + (ent.get("licencia_id") or "")
        ent["licencia_ok"] = bool(re.search(r"(?i)cc[- _]?by.*2\.5|creative commons.*atribuci|attribution 2\.5", lic))
        if not ent["licencia_ok"]:
            print(f"  ATENCIÓN: licencia no confirmada como CC-BY-2.5-AR ({lic.strip() or 'sin dato'})", flush=True)
        out[tema] = ent
    json.dump({"generado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "temas": out, "errores": errores},
              open(os.path.join(a.salida, "fuentes.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for e in errores:
        print(f"ERROR {e}", flush=True)
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()
