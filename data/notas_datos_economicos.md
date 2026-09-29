# Datos económicos — Itinerario de carga (Capstone)

Archivo separado de `notas_datos_operacionales.md`. Cubre los CSV que no
tenía asignados pero que no habíamos abierto todavía: `cost_params`,
`demand_weekly`, `demand_daily`, `landing_fees` e `interchange_airports`
(este último es más bien un dato "legal/operativo" — define dónde un avión
puede cambiar de operador a mitad de rotación — pero lo dejo aquí porque
tampoco estaba abierto y no es parte de mis seis archivos asignados).
Generado con `data/analisis_economico.py`, figuras en
`data/figuras_economico/`, tablas en `data/outputs_economico/`.

**Nota de alcance:** esto no reemplaza el análisis que tenga que hacer la
persona a cargo de estos datos en el grupo — es una primera pasada para
que quede disponible y para detectar cosas que interactúan con mi parte
(sobre todo `interchange_airports`, que se cruza directo con
`traffic_rights` y `legs_catalog`).

---

## 1. Qué es cada archivo

| Archivo | Filas | Contenido |
|---|---|---|
| `cost_params.csv` | 10 | Parámetros de costo: quema de combustible y precio (toda la flota), costo "ex-combustible" por hora de bloque y costo de handling por tonelada (ambos por operador). |
| `demand_weekly.csv` | 57 ODs | Demanda techo semanal por par origen-destino: toneladas, tarifa USD/kg, frecuencia mínima comprometida. |
| `demand_daily.csv` | 57 ODs | La misma demanda repartida en columnas mon…sun (tope diario, no transferible entre días). |
| `landing_fees.csv` | 44 aeropuertos | Tasa fija de aterrizaje por aeropuerto (se cobra en destino). |
| `interchange_airports.csv` | 44 aeropuertos × 4 operadores | Matriz binaria: dónde puede un avión pasar a ser operado por otra filial a mitad de rotación. |

---

## 2. Hallazgos principales

### Costos (`cost_params.csv`)

- Combustible: 930 gal/h para toda la flota, a 4.57 USD/gal → **4 250 USD
  por hora de bloque**, igual para los 19 aviones.
- Costo "ex-combustible" por hora de bloque (tripulación, mantenimiento,
  seguros) varía por operador: PAC 3 300, BRA 3 800, SUR 4 250, AND 4 450
  USD/h. Sumado al combustible, el costo total por hora de bloque queda:
  **PAC 7 550, BRA 8 050, SUR 8 500, AND 8 700 USD/h**.
- Handling por tonelada: SUR 39, PAC 42, AND 44, BRA 52 USD/t.
- **PAC es el operador más barato por hora de bloque**, pero también el más
  restringido en derechos de tráfico (80% del catálogo, visto en la parte
  operacional) — con solo 2 aviones, esa combinación (barato pero
  limitado) importa para decidir qué rutas conviene asignarle.
- **Chequeo cruzado con `ops_rules.fuel_capacity` (validación de
  consistencia):** `max_fuel_at_max_payload_gal` (9 800 gal) menos la
  reserva (1.5 h × 930 gal/h = 1 395 gal) da 8 405 gal útiles, que a 930
  gal/h equivalen a **9.04 h ≈ 9.0 h**, exactamente
  `max_continuous_block_hours`. Los datos de combustible y la regla
  operativa son consistentes entre sí — buena señal de calidad de datos
  entre ambos datasets.
- Ver `01_costos_por_operador.png`.

### Demanda semanal (`demand_weekly.csv`)

- 57 ODs, agrupados en 4 regiones comerciales: **NB 33**, NAM 15, EUR 7,
  DOM 2.
- Distribución de `tons_week` muy sesgada (media 235 t, mediana 34 t,
  máximo 4 307 t en BOG→MIA) — unas pocas rutas grandes concentran la
  mayor parte del volumen. Ver `02_demanda_tons_week_hist.png`.
- Ingreso potencial (techo, si se sirve el 100% de la demanda):
  **≈ USD 20.8 millones/semana**, concentrado en NB (12.9 M) y NAM (5.2 M);
  EUR aporta poco volumen pero tiene la tarifa más alta por kg (promedio
  4.08 USD/kg vs. ~1.4–2.0 en el resto) — ver `03_tons_vs_tariff.png`.
- 25 de 57 ODs tienen compromiso de frecuencia mínima (`min_weekly_freq>0`),
  lo que las convierte en restricciones duras del modelo, no solo en
  oportunidades de ingreso.
- **Cruce con `legs_catalog` (relevante para mi parte):** 40 de 57 ODs
  tienen tramo directo en el catálogo; **17 ODs solo se pueden servir
  encadenando tramos** (listadas en el script y en
  `demanda_semanal_enriquecida.csv`, columna `tiene_tramo_directo`). Esto
  confirma lo que dice el README y da la lista concreta de ODs que
  necesitan lógica de conexión en el modelo.

### Demanda diaria (`demand_daily.csv`)

- Demanda total por día bastante pareja (1 418–2 347 t), con mínimo el
  domingo y máximo el viernes. Ver `04_demanda_por_dia_semana.png`.
- **Chequeo de consistencia:** la suma mon…sun de cada OD coincide con su
  `tons_week` (diferencia máxima 0.2 t, redondeo) — sin inconsistencias
  entre ambos archivos de demanda.
- La mayoría de las ODs (32 de 57) tiene actividad en solo 3 días de la
  semana; 7 ODs operan los 7 días. Ver `05_dias_activos_hist.png`. Esto
  importa porque un patrón de servicio no diario reduce la utilización
  necesaria de la flota en ciertos días — vale la pena cruzarlo después con
  la disponibilidad de aviones (mantenimiento) por día.

### Tasas de aterrizaje (`landing_fees.csv`)

- Rango 800–1 490 USD, promedio 1 099 USD. Las escalas técnicas (PTY, SID)
  están entre las más baratas (PTY es la más barata de todas, 800 USD),
  consistente con que ahí solo se reabastece combustible y no se
  carga/descarga. Ver `06_landing_fees_bar.png`.

### Interchange (`interchange_airports.csv`)

- Cobertura por operador: BRA 36/44 aeropuertos habilitados, SUR 35, AND
  31, PAC 27 — mismo orden que la cobertura de derechos de tráfico.
- Solo 1 aeropuerto está habilitado para un único operador (interchange
  ahí es imposible); 14 aeropuertos están habilitados para los 4
  operadores a la vez.
- Pares de operadores con más aeropuertos de interchange en común:
  BRA-SUR (29), AND-BRA (25); los pares que involucran a PAC son los más
  bajos (21–22). Ver `07_interchange_heatmap.png`.

---

## 3. Filtros y cruces que propongo dejar preparados

1. **Lista de ODs sin tramo directo** (17 de 57) — ya calculada — para que
   la persona que arme la asignación de carga sepa de entrada cuáles
   necesitan conexión.
2. **Costo total por hora de bloque y por tonelada, por operador** — tabla
   lista para meter directo como parámetro de costo en la función
   objetivo, sin tener que recalcularla desde `cost_params.csv` cada vez.
3. **ODs con compromiso de frecuencia mínima** (25 de 57) separadas del
   resto, porque son restricciones duras y no solo demanda "deseable".
4. **Demanda diaria por OD ya validada contra la semanal** — se puede usar
   con confianza `demand_daily.csv` como el tope diario real por ruta.
5. **Matriz de interchange cruzada con `traffic_rights`**: un interchange
   entre dos operadores en un aeropuerto solo tiene sentido si además
   ambos tienen derecho de tráfico en ese país — se puede combinar el
   `interchange_resumen.csv` con la tabla de derechos de tráfico de la
   parte operacional para obtener los puntos de interchange realmente
   utilizables por par de operadores.

## 4. Archivos generados

- `data/analisis_economico.py` — script reproducible.
- `data/figuras_economico/` — 7 gráficos (costos por operador, histograma
  de demanda, dispersión toneladas vs. tarifa, demanda por día de semana,
  histograma de días activos, tasas de aterrizaje, heatmap de interchange).
- `data/outputs_economico/` — tablas CSV (costo por operador, demanda por
  región, demanda semanal enriquecida con flag de tramo directo, chequeo
  demanda diaria vs. semanal, resumen de interchange).
