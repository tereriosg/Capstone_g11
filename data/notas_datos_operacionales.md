# Datos operacionales — Itinerario de carga (Capstone)

Notas para la sección 3 del informe ("Comentario de los datos disponibles").
Cubre los seis datasets operacionales bajo mi responsabilidad: `fleet`,
`legs_catalog`, `airports`, `traffic_rights`, `maintenance` y `ops_rules`.
Todo el análisis fue generado con `data/analisis_operacional.py`, que corre
sobre los CSV/YAML tal como están en la carpeta del proyecto y deja las
figuras en `data/figuras_operacional/` y las tablas en
`data/outputs_operacional/`.

---

## 1. Qué datos vamos a usar y para qué

| Archivo | Filas | Rol en el modelo |
|---|---|---|
| `fleet.csv` | 19 aviones | Define los **recursos**: qué aviones existen, a qué operador están pre-asignados (fijo toda la semana) y su capacidad de payload (50–54 t). |
| `legs_catalog.csv` | 151 tramos dirigidos | Define el **grafo factible**: únicamente se puede programar un vuelo si el tramo (origen→destino) está en este catálogo. Trae `block_hours` y `distance_km`. |
| `airports.csv` | 44 aeropuertos | Atributos de los **nodos** del grafo: país y región. Se cruza con `traffic_rights` para filtrar tramos por operador. |
| `traffic_rights.csv` | 84 filas (4 operadores × 21 países) | **Restricción binaria** por operador-país: un avión de un operador solo puede tocar un aeropuerto si su operador tiene `allowed=1` en el país de ese aeropuerto. Filtra qué subconjunto de `legs_catalog` puede volar cada operador. |
| `maintenance.csv` | 19 ventanas (una por avión) | **Bloqueo de disponibilidad**: cada avión tiene una ventana fija (6–12 h) en la semana en que no puede volar y debe estar en un aeropuerto específico. |
| `ops_rules.yaml` | — | Parámetros operativos transversales: hub (MIA), TAT mínimo según tipo de escala, aeropuertos de escala técnica (PTY, SID), capacidad de combustible, `max_continuous_block_hours` (9 h) y toneladas mínimas para justificar una escala adicional. |

En conjunto, estos seis datasets definen **qué es físicamente factible**
programar (a diferencia de `demand_*`, `cost_params` e
`interchange_airports`, que definen qué **conviene** programar y quién puede
operar un mismo avión — a cargo de mis compañeros).

---

## 2. Análisis de distribuciones (hallazgos)

### Flota (`fleet.csv`)

- 19 aviones, sin duplicados, payload entre 50 y 54 t (rango angosto: 4 t de
  variación entre el avión más chico y el más grande).
- Reparto por operador: **AND 8**, **SUR 7**, **BRA 2**, **PAC 2**. La flota
  está fuertemente concentrada en dos operadores (AND+SUR = 15 de 19
  aviones, 79%), mientras BRA y PAC solo tienen 2 aviones cada uno — con tan
  pocas unidades, casi cualquier decisión de mantenimiento o interchange
  para esos operadores es crítica.
- Capacidad total de payload por operador: AND 418 t, SUR 366 t, BRA 102 t,
  PAC 102 t.
- Ver `01_fleet_por_operador.png`.

### Aeropuertos (`airports.csv`)

- 44 aeropuertos: SAM 18, BRA 14, NAM 5, EUR 4, CEAM 3. La red está centrada
  en Sudamérica/Brasil, con un puñado de nodos norteamericanos (incluido el
  hub) y europeos.
- **Los 44 aeropuertos aparecen en al menos un tramo de `legs_catalog`** (no
  hay aeropuertos "huérfanos" sin conexión) y no hay aeropuertos en
  `legs_catalog` que falten en `airports.csv`. Buena señal de consistencia
  entre ambos archivos.

### Tramos (`legs_catalog.csv`)

- 151 tramos dirigidos, 44 aeropuertos involucrados.
- **Direccionalidad:** solo 20 pares de aeropuertos tienen tramo en ambos
  sentidos; 111 pares tienen tramo en un solo sentido. Esto es consistente
  con una red hub-and-spoke con vuelos de reposicionamiento asimétricos,
  pero conviene confirmarlo con el equipo: si el modelo asume que la carga
  puede volver por el mismo tramo y no existe el tramo de vuelta, esa ruta
  de retorno debe hacerse por otro camino (o no existe).
- **Grado por aeropuerto:** MIA domina claramente (40 tramos: 30 salidas /
  10 llegadas), seguido de VCP (28) y UIO (20). Confirma a MIA como hub:
  40 de 151 tramos (26.5%) tocan el hub; el 73.5% restante son tramos
  regionales punto a punto. Ver `02_grado_aeropuertos.png`.
- **`block_hours`:** media 4.18 h, mediana 3.58 h, máximo 9.5 h. La
  distribución es bimodal: un grupo de tramos cortos/regionales (0.7–6 h) y
  un grupo de tramos largos que tocan MIA o cruzan a Europa/Cabo Verde
  (7–9.5 h). Ver `03_block_hours_hist.png`.
- **⚠ Anomalía relevante — 3 tramos exceden `max_continuous_block_hours`
  (9.0 h):**

  | origen | destino | block_hours | distance_km |
  |---|---|---|---|
  | MIA | MVD | 9.08 | 8 335 |
  | SID | EZE | 9.50 | 6 900 |
  | SID | MVD | 9.25 | 6 712 |

  Según `ops_rules.yaml`, ningún tramo debería poder volarse sin escala más
  allá de 9 h continuas, pero el catálogo los incluye como tramos directos.
  Hay que decidir con el equipo (o preguntar al profesor) cómo tratarlos:
  ¿se excluyen del conjunto programable?, ¿se asume que igual son legales
  como excepción?, ¿o el modelo debe forzarlos a pasar por una escala
  técnica que no está explícita en el catálogo? Esto **debe quedar
  explícito como decisión de modelamiento** en el informe.
- **Velocidad implícita (`distance_km / block_hours`):** media 772 km/h,
  con 5 tramos fuera del rango típico (IQR):
  - `GRU↔VCP` (74 km, 0.67 h → 110 km/h): esperable, es un salto muy corto
    donde predominan rodaje/despegue/aterrizaje, no es anomalía real.
  - `UIO→MIA` (1 332 km/h), `MEX→MIA` (1 381 km/h), `BOG→UIO` (1 994 km/h):
    velocidades implícitas muy por encima de lo físicamente razonable para
    un avión de carga (crucero ~850–900 km/h). Vale la pena verificar si
    `block_hours` o `distance_km` tienen un error de tipeo en esas tres
    filas antes de usarlas en el modelo.
  Ver `04_distancia_vs_block_hours.png` (los tramos que tocan el hub se
  distinguen por color).
- **Escalas técnicas:** 20 de 151 tramos tocan PTY o SID.
- **Flujo por región** (matriz origen×destino, `05_flujo_region_heatmap.png`):
  el mayor volumen de tramos es intra-SAM (32) e intra-BRA (24), y SAM↔BRA
  concentra buena parte del resto. Los tramos hacia EUR son pocos y casi
  todos pasan por SID (escala técnica) o por el hub.

### Derechos de tráfico (`traffic_rights.csv`)

- SUR y BRA tienen cobertura del 100% de los 21 países. AND está restringido
  solo en Guyana (95.2% de cobertura). **PAC es el más restringido**, con
  acceso a solo 71.4% de los países (sin Alemania, Bélgica, Cabo Verde,
  Guatemala, Guyana y México). Ver `06_traffic_rights_heatmap.png`.
- **Cruce clave con `legs_catalog`** (tramos factibles por operador, sin
  considerar aún `interchange_airports`):

  | operador | tramos factibles | % del catálogo |
  |---|---|---|
  | SUR | 151 / 151 | 100.0% |
  | BRA | 151 / 151 | 100.0% |
  | AND | 148 / 151 | 98.0% |
  | PAC | 121 / 151 | 80.1% |

  Esto importa porque PAC solo tiene 2 aviones y ya de partida pierde ~20%
  del catálogo de tramos por derechos de tráfico — probablemente limite
  mucho las rotaciones factibles para esos 2 aviones específicos (los que
  incluyen México, dado que ahí concentra varios tramos hacia el hub).

### Mantenimiento (`maintenance.csv`)

- 19 ventanas, una por avión, duración 6–12 h (dentro del rango declarado en
  el diccionario de datos; no se detectaron ventanas fuera de rango).
- 18 de 19 ventanas son en MIA; solo AC-06 mantiene en GRU.
- Todas las ventanas caen dentro de la semana cíclica [0, 168] h.
- Al convertir a "hora desde el lunes 00:00 UTC" se ve que las ventanas
  están razonablemente distribuidas a lo largo de la semana (no hay un
  cuello de botella donde muchos aviones coincidan en mantenimiento al
  mismo tiempo en el mismo lugar). Ver `07_maintenance_gantt.png`.

---

## 3. Filtros preliminares propuestos

1. **Filtrar `legs_catalog` por operador según `traffic_rights`** (tabla de
   la sección anterior): genera, para cada operador, el subgrafo de tramos
   que sus aviones pueden volar legalmente. Es el primer filtro que hay que
   aplicar antes de construir cualquier rotación. Ya lo dejé calculado en
   `outputs_operacional/legs_con_factibilidad_por_operador.csv` (una columna
   booleana `factible_<operador>` por tramo).
2. **Excluir o marcar aparte los 3 tramos que exceden `max_continuous_block_hours`**
   hasta que el equipo defina cómo tratarlos (ver anomalía arriba).
3. **Etiquetar tramos con escala técnica** (`origin`/`dest` en {PTY, SID})
   para aplicarles el TAT reducido (50 min) y la exención de tonelaje
   mínimo por escala adicional.
4. **Separar tramos "hub" (tocan MIA) de tramos "regionales"**: dado que
   26.5%/73.5% es la proporción real, tiene sentido modelar por separado la
   lógica de alimentación al hub vs. la distribución regional.
5. **Convertir `maintenance` a intervalos de "hora de semana" [0,168]**
   (ya hecho en el script) para poder cruzarlo directamente contra
   cualquier propuesta de rotación y detectar conflictos de disponibilidad.
6. **Revisar/corregir los 3 tramos con velocidad implícita atípica**
   (`UIO→MIA`, `MEX→MIA`, `BOG→UIO`) antes de usarlos como parámetros de
   costo de combustible (que depende de `block_hours`).

---

## 4. Propuestas de uso posterior (hacia el modelo de optimización)

- **Grafo por operador:** construir, para cada uno de los 4 operadores, el
  grafo dirigido `(aeropuertos, tramos factibles)` combinando
  `legs_catalog` filtrado por `traffic_rights` (y, más adelante,
  `interchange_airports` para permitir cambios de operador a mitad de
  rotación). Sobre ese grafo se arma el problema de ruteo/asignación de
  cada avión.
- **Ventanas de tiempo factibles por tramo:** con `block_hours` + TAT
  (`ops_rules.tat_minutes`, que depende de si el vuelo es full-in/full-out,
  solo combustible, o normal) se puede precomputar, para cada avión, los
  bloques de tiempo en que *no* puede estar volando (mantenimiento) y los
  tiempos mínimos de conexión entre tramos consecutivos.
- **Capacidad por tramo:** `payload_tons` del avión asignado acota cuánta
  carga puede llevar cada vuelo — esto se cruza más adelante con
  `demand_daily`/`demand_weekly` (de otro compañero) para la asignación de
  carga.
- **Restricción de combustible/autonomía:** `max_continuous_block_hours`
  (9 h) ya actúa como cota dura por tramo; los 3 tramos que la exceden son
  el primer caso de prueba para decidir si el modelo necesita descomponer
  tramos largos vía escala técnica o si simplemente se excluyen del
  catálogo utilizable.
- **Chequeo de factibilidad de la operación cíclica:** con el grado de
  entrada/salida por aeropuerto (sección 2) se puede verificar, antes de
  optimizar, que cada avión tenga al menos una combinación de tramos que le
  permita volver a su punto de partida en 168 h (condición cíclica del
  enunciado). Aeropuertos con grado muy desbalanceado (ej. UIO: 3 salidas /
  17 llegadas) son candidatos a revisar primero, porque ofrecen pocas
  opciones de tramo de salida para un avión que llegó ahí.
- **Preguntas para dejar explícitas en el informe / plantear al profesor:**
  (a) tratamiento de los tramos que exceden las 9 h continuas;
  (b) si la asimetría de tramos (111 de 131 pares en un solo sentido) es
  intencional o si se espera que el modelo solo use rutas de ida sin
  necesidad de "tramo de vuelta" directo.

---

## 5. Visualizaciones generadas

Todas en `data/figuras_operacional/`:

1. `01_fleet_por_operador.png` — aviones y capacidad total por operador.
2. `02_grado_aeropuertos.png` — top 15 aeropuertos por grado (tramos
   entrantes+salientes), MIA destacado.
3. `03_block_hours_hist.png` — histograma de duración de tramos con la
   cota de 9 h marcada.
4. `04_distancia_vs_block_hours.png` — dispersión distancia vs. duración,
   separando tramos que tocan el hub.
5. `05_flujo_region_heatmap.png` — matriz de tramos por par de regiones
   origen-destino.
6. `06_traffic_rights_heatmap.png` — matriz operador × país de derechos de
   tráfico.
7. `07_maintenance_gantt.png` — carta Gantt de ventanas de mantenimiento
   por avión a lo largo de la semana.

## 6. Archivos de apoyo generados

En `data/outputs_operacional/`: tablas CSV de cada resumen (flota por
operador, grado de aeropuertos, tramos que exceden el límite de horas,
tramos con velocidad atípica, flujo por región, cobertura de derechos de
tráfico, tramos factibles por operador y el detalle completo tramo×operador
con la columna de factibilidad).

El script `data/analisis_operacional.py` reproduce todo esto y puede
extenderse fácilmente (por ejemplo, agregando el cruce con
`interchange_airports.csv` y `cost_params.csv` cuando estén listos los
avances de tus compañeros).
