# Relevamiento de la Ciudad completa

Corrida 46344387183 · 2026-11-30T03:05:30+00:00 · 95 secciones · 112 s. Solo datos de BA Data (CC BY 2.5 AR): Parcelas, Código Urbanístico, Tejido Urbano y Manzanas.

## Resumen

- **Parcelas 2019:** 317,936 · **Código Urbanístico 2025:** 318,013 · en las dos: 317,784.
- **Solo en Parcelas 2019** (probablemente unificadas o renumeradas después): 152. **Solo en el Código 2025** (probablemente subdivisiones o englobamientos nuevos): 229.
- **Geometría:** el Código trae polígonos, pero no coinciden con Parcelas en ningún sistema de coordenadas probado (IoU mediana 0.0; pruebas: {'como está (ya en lon/lat)': 0.0, 'lon/lat con ejes invertidos': 0.0, 'EPSG:9498 POSGAR 2007 / CABA 2019': 0.0, 'Gauss-Krüger BA (USIG)': 0.0, 'EPSG:22185 POSGAR 94 / Argentina 5': 0.0, 'EPSG:5347 POSGAR 2007 / Argentina 5': 0.0, 'EPSG:22195 Campo Inchauspe / Argentina 5': 0.0, 'EPSG:3857 Web Mercator': 0.0}). No se compara la forma; ver «coordenadas_codigo» en relevamiento.json.
- **Código sin unidad de edificabilidad:** 37,222 parcelas (plazas, APH, distritos U y otros casos a revisar).
- **Tejido 2020:** 1,386,616 volúmenes leídos (1 sin altura). Con SMP que no está en Parcelas: 31,765 (de ellos, 702 con SMP que sí figura en el Código 2025); sin SMP: 42,740. **Ubicados por posición:** 70,642; sin resolver: 3,863.
- **Parcelas con edificio:** 308,289; sin edificio en el Tejido: 9,647 (baldíos, plazas o construcciones posteriores a 2020).
- **Manzanas 2026:** 12,631; sin parcelas en ninguna de las dos fuentes: 62. Parcelas cuya manzana no está: 0; parcelas fuera de su manzana (más de 2 m): 180.
- **Geometrías corregidas / descartadas:** Parcelas 1/0, Código 1/0, Manzanas 1/0.

## Fechas de los archivos

La fecha del catálogo es la de los metadatos del recurso; *Last-Modified* es la del archivo publicado en el CDN.

| Conjunto | Recurso | Formato | Fecha catálogo | Last-Modified (CDN) | MB | Usado |
|---|---|---|---|---|---:|---|
| Parcelas | Parcelas | csv | 2019-05-22 | Tue, 07 Jul 2026 13:12:07 GMT | 329.4 |  |
| Parcelas | Parcelas (XLSX) | xlsx | 2019-05-22 | Tue, 07 Jul 2026 13:12:32 GMT | 104.7 |  |
| Parcelas | Parcelas (SHP) | zip | 2019-04-23 | Tue, 07 Jul 2026 13:12:18 GMT | 77.0 | **sí** |
| Parcelas | Parcelas (GeoJSON) | json | 2019-10-07 | Tue, 07 Jul 2026 13:12:13 GMT | 438.4 |  |
| Parcelas | Frentes parcelas | csv | 2019-10-07 | Thu, 07 Jan 2021 12:35:53 GMT | 49.3 |  |
| Parcelas | Frentes parcelas (XLSX) | xlsx | 2019-10-07 | Thu, 07 Jan 2021 12:37:34 GMT | 33.1 |  |
| Parcelas | Frentes de parcelas (SHP) | zip | 2019-04-23 | Thu, 07 Jan 2021 12:39:41 GMT | 39.5 |  |
| Parcelas | Frentes parcelas (GeoJSON) | json | 2019-10-07 | Thu, 07 Jan 2021 12:43:04 GMT | 236.2 |  |
| Manzanas | Manzanas Catastrales (CSV) | csv | 2019-05-22 | Wed, 04 Nov 2026 18:12:18 GMT | 5.4 |  |
| Manzanas | Manzanas Catastrales (SHP) | zip | 2026-11-04 | Wed, 04 Nov 2026 18:12:19 GMT | 1.7 | **sí** |
| Manzanas | Manzanas Catastrales (GEOJSON) | json | 2019-05-03 | Wed, 04 Nov 2026 18:12:19 GMT | 7.7 |  |
| Manzanas | Manzanas Catastrales (XLSX) | xlsx | 2019-05-22 | Wed, 04 Nov 2026 18:12:19 GMT | 2.0 |  |
| Código Urbanístico | Anexo I – Inmuebles Catalogados (PDF) | pdf | 2025-05-14 | Wed, 14 May 2025 12:55:44 GMT | 7.7 |  |
| Código Urbanístico | Anexo II – Áreas Especiales Individualizadas (PDF) | pdf | 2025-05-14 | Wed, 14 May 2025 12:55:41 GMT | 7.7 |  |
| Código Urbanístico | Codigo Urbanistico - Anexo III (PDF) | pdf | 2025-05-14 | Wed, 14 May 2025 13:34:24 GMT | 379.5 |  |
| Código Urbanístico | Anexo IV – Planchetas de Edificabilidad y Usos (PDF) | pdf | 2025-05-14 | Wed, 14 May 2025 13:35:29 GMT | 145.9 |  |
| Código Urbanístico | Cuerpo Principal del Código Urbanístico (PDF) | pdf | 2025-05-14 | Wed, 14 May 2025 12:56:03 GMT | 46.9 |  |
| Código Urbanístico | Código Urbanístico actualizado al 31 de diciembre de 2024 (CSV) | csv | 2025-05-14 | Wed, 14 May 2025 12:02:35 GMT | 53.0 |  |
| Código Urbanístico | Código Urbanístico actualizado al 31 de diciembre de 2024 (GEOJSON) | geojson | 2025-05-14 | Wed, 14 May 2025 12:07:49 GMT | 5.8 |  |
| Código Urbanístico | Código Urbanístico actualizado al 31 de diciembre de 2024 (XLSX) | xlsx | 2025-05-14 | Wed, 14 May 2025 12:19:52 GMT | 50.4 |  |
| Código Urbanístico | Código Urbanístico actualizado al 31 de diciembre de 2024 (SHP) | zip | 2025-05-14 | Wed, 14 May 2025 12:16:43 GMT | 78.9 | **sí** |
| Tejido Urbano | Tejido (SHP) | zip | 2020-12-22 | Mon, 10 May 2021 16:30:42 GMT | 168.7 | **sí** |
| Tejido Urbano | Tejido (CSV) | csv | 2021-05-10 | Mon, 10 May 2021 16:21:19 GMT | 121.9 |  |
| Tejido Urbano | Tejido (GEOJSON) | json | 2021-05-10 | – | – |  |
| Tejido Urbano | Tejido (XLSX) | xlsx | 2021-05-10 | Mon, 10 May 2021 16:23:28 GMT | 47.0 |  |

## Por sección

| Sec. | Parcelas 2019 | Código 2025 | Solo 2019 | Solo 2025 | Forma distinta | Sin U.E. | Con edificio | Vol. sin parcela | Ubicados | Sin resolver | Manzanas | Mz. sin parcelas |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 001 | 1087 | 1087 | 0 | 0 | 0 | 577 | 1051 | 247 | 247 | 0 | 81 | 1 |
| 002 | 1159 | 1159 | 0 | 0 | 0 | 1054 | 1110 | 194 | 185 | 9 | 78 | 0 |
| 003 | 1080 | 1068 | 12 | 0 | 0 | 392 | 954 | 11025 | 11024 | 1 | 155 | 13 |
| 004 | 1384 | 1384 | 0 | 0 | 0 | 1319 | 1331 | 437 | 432 | 5 | 61 | 2 |
| 005 | 1779 | 1781 | 1 | 3 | 0 | 305 | 1736 | 312 | 309 | 3 | 94 | 0 |
| 006 | 1881 | 1881 | 0 | 0 | 0 | 198 | 1678 | 416 | 411 | 5 | 128 | 2 |
| 007 | 1477 | 1477 | 0 | 0 | 0 | 172 | 1462 | 177 | 172 | 5 | 58 | 1 |
| 008 | 1805 | 1805 | 0 | 0 | 0 | 646 | 1770 | 429 | 428 | 1 | 75 | 0 |
| 009 | 2369 | 2369 | 0 | 0 | 0 | 73 | 2352 | 338 | 338 | 0 | 82 | 0 |
| 010 | 2432 | 2433 | 1 | 2 | 0 | 109 | 2373 | 258 | 250 | 8 | 131 | 2 |
| 011 | 2107 | 2109 | 2 | 4 | 0 | 191 | 2073 | 322 | 317 | 5 | 88 | 1 |
| 012 | 1837 | 1837 | 0 | 0 | 0 | 262 | 1780 | 270 | 269 | 1 | 86 | 0 |
| 013 | 2804 | 2805 | 1 | 2 | 0 | 259 | 2739 | 679 | 652 | 27 | 103 | 0 |
| 014 | 1953 | 1953 | 0 | 0 | 0 | 411 | 1765 | 752 | 727 | 25 | 73 | 1 |
| 015 | 4324 | 4325 | 1 | 2 | 0 | 455 | 4261 | 3023 | 3007 | 16 | 193 | 5 |
| 016 | 1872 | 1872 | 0 | 0 | 0 | 44 | 1805 | 636 | 636 | 0 | 86 | 2 |
| 017 | 3673 | 3674 | 4 | 5 | 0 | 6 | 3619 | 723 | 707 | 16 | 113 | 0 |
| 018 | 3603 | 3603 | 0 | 0 | 0 | 566 | 3251 | 585 | 585 | 0 | 165 | 0 |
| 019 | 5395 | 5397 | 2 | 4 | 0 | 49 | 5300 | 965 | 965 | 0 | 198 | 0 |
| 020 | 2280 | 2281 | 1 | 2 | 0 | 20 | 2232 | 373 | 373 | 0 | 73 | 0 |
| 021 | 2009 | 2010 | 1 | 2 | 0 | 145 | 1972 | 866 | 850 | 16 | 129 | 2 |
| 022 | 2344 | 2345 | 1 | 2 | 0 | 192 | 2205 | 383 | 383 | 0 | 72 | 1 |
| 023 | 2910 | 2912 | 5 | 7 | 0 | 468 | 2850 | 1973 | 1972 | 1 | 170 | 2 |
| 024 | 3007 | 3013 | 2 | 8 | 0 | 22 | 2946 | 760 | 753 | 7 | 108 | 0 |
| 025 | 2476 | 2477 | 6 | 7 | 0 | 1073 | 2344 | 1062 | 1036 | 26 | 133 | 0 |
| 026 | 1112 | 1112 | 0 | 0 | 0 | 450 | 1044 | 9211 | 9131 | 80 | 110 | 0 |
| 027 | 3483 | 3485 | 1 | 3 | 0 | 915 | 3413 | 894 | 887 | 7 | 170 | 0 |
| 028 | 2188 | 2190 | 2 | 4 | 0 | 5 | 2147 | 386 | 385 | 1 | 68 | 0 |
| 029 | 2197 | 2199 | 4 | 6 | 0 | 682 | 2167 | 745 | 738 | 7 | 128 | 1 |
| 030 | 3065 | 3068 | 1 | 4 | 0 | 288 | 2892 | 224 | 224 | 0 | 96 | 0 |
| 031 | 3884 | 3891 | 5 | 12 | 0 | 5 | 3837 | 539 | 537 | 2 | 118 | 0 |
| 032 | 3352 | 3349 | 5 | 2 | 0 | 15 | 3284 | 256 | 251 | 5 | 133 | 0 |
| 033 | 2846 | 2847 | 1 | 2 | 0 | 834 | 2795 | 629 | 623 | 6 | 112 | 0 |
| 034 | 2445 | 2444 | 2 | 1 | 0 | 104 | 2332 | 460 | 415 | 45 | 141 | 0 |
| 035 | 3565 | 3571 | 4 | 10 | 0 | 2638 | 3493 | 1331 | 1330 | 1 | 129 | 0 |
| 036 | 5171 | 5171 | 0 | 0 | 0 | 332 | 4958 | 432 | 432 | 0 | 147 | 0 |
| 037 | 4474 | 4477 | 3 | 6 | 0 | 390 | 4394 | 616 | 607 | 9 | 166 | 1 |
| 038 | 7147 | 7147 | 0 | 0 | 0 | 89 | 7078 | 713 | 693 | 20 | 248 | 1 |
| 039 | 2294 | 2294 | 0 | 0 | 0 | 685 | 2257 | 475 | 456 | 19 | 104 | 0 |
| 040 | 6091 | 6096 | 1 | 6 | 0 | 1393 | 5766 | 400 | 400 | 0 | 201 | 0 |
| 041 | 4648 | 4655 | 5 | 12 | 0 | 65 | 4585 | 468 | 466 | 2 | 167 | 0 |
| 042 | 2819 | 2819 | 0 | 0 | 0 | 80 | 2751 | 400 | 399 | 1 | 94 | 0 |
| 043 | 4492 | 4496 | 4 | 8 | 0 | 32 | 4414 | 505 | 504 | 1 | 198 | 0 |
| 044 | 5752 | 5751 | 2 | 1 | 0 | 849 | 5574 | 1505 | 1504 | 1 | 252 | 2 |
| 045 | 4162 | 4163 | 1 | 2 | 0 | 1022 | 4116 | 741 | 720 | 21 | 160 | 1 |
| 046 | 3579 | 3579 | 2 | 2 | 0 | 61 | 3481 | 518 | 514 | 4 | 173 | 9 |
| 047 | 5244 | 5245 | 3 | 4 | 0 | 226 | 5173 | 570 | 570 | 0 | 204 | 0 |
| 048 | 6030 | 6035 | 3 | 8 | 0 | 1147 | 5881 | 393 | 364 | 29 | 195 | 0 |
| 049 | 5201 | 5205 | 4 | 8 | 0 | 636 | 4911 | 920 | 873 | 47 | 202 | 0 |
| 050 | 1792 | 1792 | 0 | 0 | 0 | 137 | 1686 | 650 | 647 | 3 | 76 | 0 |
| 051 | 4564 | 4572 | 6 | 14 | 0 | 745 | 4522 | 722 | 705 | 17 | 146 | 0 |
| 052 | 1950 | 1950 | 2 | 2 | 0 | 48 | 1863 | 349 | 347 | 2 | 84 | 0 |
| 053 | 4418 | 4417 | 3 | 2 | 0 | 351 | 4217 | 365 | 358 | 7 | 168 | 1 |
| 054 | 7882 | 7882 | 2 | 2 | 0 | 475 | 7643 | 331 | 330 | 1 | 256 | 1 |
| 055 | 3922 | 3923 | 1 | 2 | 0 | 780 | 3592 | 372 | 372 | 0 | 195 | 0 |
| 056 | 1653 | 1653 | 0 | 0 | 0 | 396 | 1253 | 816 | 803 | 13 | 142 | 0 |
| 057 | 3908 | 3908 | 0 | 0 | 0 | 765 | 3850 | 624 | 615 | 9 | 126 | 0 |
| 058 | 248 | 248 | 0 | 0 | 0 | 34 | 209 | 719 | 715 | 4 | 22 | 0 |
| 059 | 6465 | 6465 | 0 | 0 | 0 | 811 | 6387 | 456 | 443 | 13 | 194 | 0 |
| 060 | 4953 | 4953 | 0 | 0 | 0 | 159 | 4879 | 445 | 427 | 18 | 165 | 0 |
| 061 | 5078 | 5078 | 0 | 0 | 0 | 2381 | 4942 | 272 | 269 | 3 | 201 | 0 |
| 062 | 6576 | 6577 | 1 | 2 | 0 | 3 | 6490 | 220 | 214 | 6 | 212 | 4 |
| 063 | 5095 | 5095 | 0 | 0 | 0 | 16 | 5056 | 271 | 266 | 5 | 171 | 0 |
| 064 | 3745 | 3745 | 0 | 0 | 0 | 206 | 3539 | 285 | 276 | 9 | 178 | 1 |
| 065 | 4364 | 4365 | 1 | 2 | 0 | 224 | 4314 | 536 | 523 | 13 | 146 | 0 |
| 066 | 2236 | 2231 | 10 | 5 | 0 | 626 | 1617 | 178 | 175 | 3 | 131 | 0 |
| 067 | 5645 | 5645 | 0 | 0 | 0 | 424 | 5606 | 337 | 336 | 1 | 169 | 0 |
| 068 | 271 | 272 | 1 | 2 | 0 | 259 | 48 | 240 | 240 | 0 | 46 | 0 |
| 069 | 4012 | 4013 | 1 | 2 | 0 | 4 | 3980 | 191 | 191 | 0 | 124 | 0 |
| 070 | 6 | 6 | 0 | 0 | 0 | 4 | 3 | 26 | 26 | 0 | 1 | 0 |
| 071 | 3043 | 3044 | 1 | 2 | 0 | 119 | 2986 | 343 | 341 | 2 | 121 | 0 |
| 072 | 6447 | 6448 | 4 | 5 | 0 | 1714 | 6402 | 162 | 162 | 0 | 255 | 0 |
| 073 | 3359 | 3360 | 1 | 2 | 0 | 1 | 3189 | 106 | 104 | 2 | 106 | 0 |
| 074 | 5101 | 5101 | 0 | 0 | 0 | 12 | 5059 | 174 | 174 | 0 | 177 | 1 |
| 075 | 3352 | 3353 | 1 | 2 | 0 | 22 | 3336 | 140 | 134 | 6 | 121 | 0 |
| 076 | 5306 | 5307 | 2 | 3 | 0 | 70 | 5177 | 696 | 694 | 2 | 182 | 0 |
| 077 | 4799 | 4800 | 1 | 2 | 0 | 585 | 4711 | 325 | 313 | 12 | 176 | 0 |
| 078 | 2273 | 2276 | 1 | 4 | 0 | 149 | 2159 | 5167 | 5164 | 3 | 140 | 0 |
| 079 | 6073 | 6072 | 1 | 0 | 0 | 693 | 6042 | 192 | 192 | 0 | 202 | 0 |
| 080 | 3174 | 3174 | 0 | 0 | 0 | 229 | 2853 | 351 | 350 | 1 | 125 | 0 |
| 081 | 6776 | 6776 | 0 | 0 | 0 | 6 | 6729 | 404 | 404 | 0 | 198 | 0 |
| 082 | 3531 | 3531 | 0 | 0 | 0 | 653 | 3416 | 1607 | 1591 | 16 | 120 | 0 |
| 083 | 6697 | 6700 | 3 | 6 | 0 | 964 | 6582 | 384 | 366 | 18 | 299 | 1 |
| 084 | 337 | 337 | 0 | 0 | 0 | 22 | 275 | 151 | 151 | 0 | 32 | 0 |
| 085 | 4383 | 4383 | 0 | 0 | 0 | 2 | 4341 | 132 | 132 | 0 | 138 | 0 |
| 087 | 5410 | 5413 | 2 | 5 | 0 | 23 | 5348 | 241 | 236 | 5 | 185 | 0 |
| 089 | 3028 | 3028 | 0 | 0 | 0 | 0 | 2990 | 247 | 230 | 17 | 114 | 0 |
| 091 | 2595 | 2595 | 0 | 0 | 0 | 4 | 2549 | 71 | 71 | 0 | 81 | 1 |
| 093 | 7316 | 7324 | 1 | 9 | 0 | 678 | 7177 | 165 | 165 | 0 | 274 | 1 |
| 095 | 1587 | 1587 | 0 | 0 | 0 | 209 | 1443 | 266 | 263 | 3 | 77 | 1 |
| 096 | 54 | 54 | 0 | 0 | 0 | 54 | 28 | 412 | 412 | 0 | 21 | 0 |
| 097 | 60 | 60 | 0 | 0 | 0 | 60 | 25 | 185 | 185 | 0 | 25 | 0 |
| 098 | 164 | 154 | 13 | 3 | 0 | 154 | 74 | 555 | 479 | 76 | 60 | 0 |
| 099 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 187 | 0 | 187 | 0 | 0 |
| s/d | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2901 | 0 | 2901 | 0 | 0 |

Las listas completas (CSV) quedan como artefacto de la corrida en GitHub Actions; en `relevamiento.json` hay hasta 25 SMP de ejemplo por sección y categoría.
