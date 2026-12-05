# Teselas abiertas de la Ciudad de Buenos Aires

Teselas vectoriales (PMTiles) de parcelas, manzanas y edificios existentes de la Ciudad Autónoma de Buenos Aires,
hechas solamente con datos abiertos publicados en BA Data. Las usa [LoteUrbano](https://loteurbano.com.ar) en su mapa.

**Datos: GCBA – BA Data (data.buenosaires.gob.ar), licencia CC BY 2.5 AR.** Este repositorio no incluye resultados
ni cálculos de LoteUrbano: solo procesa y reorganiza los datos publicados por el Gobierno de la Ciudad.

## Descarga

La última corrida está en la release [`ultima`](../../releases/tag/ultima): un archivo `.pmtiles` por tema y un
`manifiesto.json` con el alcance, la URL de cada recurso, su fecha, la fecha de descarga, la licencia y el hash SHA-256.

## Cómo funciona

1. `teselas/alcance.json` dice qué se arma: `"013-017-021"` (un lote con su manzana), `"013-017"` (una manzana),
   `"013"` (una sección), `"013+"` (la sección y sus secciones linderas, calculadas con las manzanas),
   `"*"` (toda la Ciudad) o `"041-135-021@250"` (el lote y todas las manzanas a menos de 250 m: sus inmediaciones).
   El campo `plan` tiene las etapas previstas.
2. Cada push a `main` que cambie `alcance.json`, `scripts/teselas/` o el workflow dispara GitHub Actions («Teselas»):
   - `probar.py`: prueba la tubería con datos sintéticos, sin bajar nada.
   - `bajar.py`: inventario de cada conjunto en el catálogo de BA Data y descarga de un archivo completo por conjunto
     (caché semanal). Anota URL, fecha del recurso, fecha de descarga, licencia, tamaño y SHA-256.
   - `armar.py`: pasa todo a EPSG:4326, recorta al alcance, une el Código Urbanístico a las parcelas por SMP,
     corrige o descarta geometrías inválidas y cuenta las parcelas sin datos. Los edificios del Tejido cuyo SMP no
     está en Parcelas (subdivisiones o renumeraciones posteriores, o volúmenes sin SMP) se ubican por posición en la
     parcela que los contiene: llevan `ubicado: 1` y, si tenían otro SMP, `smp_tejido`. Genera un PMTiles por tema con
     Tippecanoe (capa `default`, zoom 13 a 17).
   - `fichas.py`: una ficha JSON por manzana (`fichas/<SSS-MMM>.json`) con el polígono de la manzana, cada parcela
     con su polígono y sus atributos del Código Urbanístico, y los edificios del Tejido. Es lo que lee el modo
     respaldo de LoteUrbano cuando Ciudad 3D o Catastro no responden. Van solo a R2 (`v/<corrida>/fichas/`), no a la
     release, y el manifiesto las anuncia en `fichas`. El workflow «Fichas de muestra» arma solo las manzanas de
     `teselas/muestra-fichas.json` y las guarda en `teselas/muestra-fichas/` (banco de pruebas).
   - `verificar.py`: zoom, peso, capas, y que el lote de control y sus edificios aparezcan en el zoom 17.
   - `publicar.py`: arma la carpeta `salida/` con los PMTiles y el `manifiesto.json`; el workflow la sube a la
     release `ultima`. Si la verificación falla o el total pasa de 20 MB, la release queda con la corrida anterior.
     Si la verificación pasó, deja además `salida-r2/` (sin tope) para Cloudflare R2.
     Solo se publica con aprobación expresa de `verificar.py` (las tres capas presentes y sin fallas). En R2 cada
     versión va a `v/<corrida>-<intento>-<commit>/`, que nunca se pisa; el manifiesto de la raíz se cambia al final,
     después de comprobar que cada archivo subido pesa lo mismo que el local. El manifiesto lleva el SHA-256 de cada
     archivo. Las parcelas con SMP repetido se dibujan una sola vez (queda la primera) y se anotan en el reporte.
3. `teselas/AVANCE.md` lleva el avance por sección y `teselas/ultima-corrida.json` el detalle de la última corrida.
4. **Relevamiento de la Ciudad** (workflow «Relevamiento», manual o al cambiar `relevar.py`): diagnóstico de las 99
   secciones sin generar teselas. Compara Parcelas (2019) con el Código Urbanístico (2025), cruza el Tejido y las
   Manzanas y anota la fecha real de cada archivo. Deja `teselas/RELEVAMIENTO.md` y `teselas/relevamiento.json`;
   las listas completas quedan como artefacto. Tope de 60 minutos.

Prueba local: `python3 scripts/teselas/probar.py` (requiere `pip install shapely pmtiles mapbox-vector-tile`,
GDAL y Tippecanoe).

## Reglas

- Solo datos que ya son públicos en BA Data. Nunca resultados de LoteUrbano.
- Sin descarga masiva de teselas ni de la API de Ciudad 3D: solo los archivos completos de BA Data.
- Atribución donde se muestren: «Datos: GCBA – BA Data, CC BY 2.5 AR».
- Cada corrida de teselas tiene un tope de 30 minutos; el relevamiento de la Ciudad, 60.
