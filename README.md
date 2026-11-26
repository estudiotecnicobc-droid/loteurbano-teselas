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
   `"013"` (una sección), `"*"` (toda la Ciudad) o `"041-135-021@250"` (el lote y todas
   las manzanas a menos de 250 m: sus inmediaciones). El campo `plan` tiene las etapas previstas.
2. Cada push a `main` que cambie `alcance.json`, `scripts/teselas/` o el workflow dispara GitHub Actions («Teselas»):
   - `probar.py`: prueba la tubería con datos sintéticos, sin bajar nada.
   - `bajar.py`: inventario de cada conjunto en el catálogo de BA Data y descarga de un archivo completo por conjunto
     (caché semanal). Anota URL, fecha del recurso, fecha de descarga, licencia, tamaño y SHA-256.
   - `armar.py`: pasa todo a EPSG:4326, recorta al alcance, une el Código Urbanístico a las parcelas por SMP,
     corrige o descarta geometrías inválidas y cuenta las parcelas sin datos. Genera un PMTiles por tema con
     Tippecanoe (capa `default`, zoom 13 a 17).
   - `verificar.py`: zoom, peso, capas, y que el lote de control y sus edificios aparezcan en el zoom 17.
   - `publicar.py`: arma la carpeta `salida/` con los PMTiles y el `manifiesto.json`; el workflow la sube a la
     release `ultima`. Si la verificación falla o el total pasa de 20 MB, no se publica: queda solo como artefacto.
3. `teselas/AVANCE.md` lleva el avance por sección y `teselas/ultima-corrida.json` el detalle de la última corrida.

Prueba local: `python3 scripts/teselas/probar.py` (requiere `pip install shapely pmtiles mapbox-vector-tile`,
GDAL y Tippecanoe).

## Reglas

- Solo datos que ya son públicos en BA Data. Nunca resultados de LoteUrbano.
- Sin descarga masiva de teselas ni de la API de Ciudad 3D: solo los archivos completos de BA Data.
- Atribución donde se muestren: «Datos: GCBA – BA Data, CC BY 2.5 AR».
- Cada corrida tiene un tope de 30 minutos.
