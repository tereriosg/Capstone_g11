# Caso base greedy: supuestos y reglas

Versión vigente al 30-09-2026. El caso base replica una planificación secuencial en dos etapas: primero se arman los itinerarios de los aviones mirando dos tramos a la vez, y después se asigna la carga sobre esos itinerarios fijos.

## Supuestos

| # | Supuesto |
|---|---|
| 1 | Semana cíclica de 168 horas, desde el lunes 00:00 UTC. |
| 2 | Cada avión parte desde su aeropuerto de mantención (su base: MIA para 18 aviones, GRU para 1) al terminarla, y vuelve antes de su siguiente mantención. |
| 3 | Cada avión tiene su propia ventana entre mantenciones, y su itinerario se construye dentro de ella. |
| 4 | No hay interchange: el operador es fijo por avión. |
| 5 | Un tramo solo se vuela si el operador tiene derechos de tráfico en el país de origen y en el de destino. |
| 6 | Solo tramos de hasta 9 horas. Se excluyen MIA–MVD, SID–EZE y SID–MVD. |
| 7 | 90 minutos en tierra en todas las conexiones, salvo 50 minutos en escalas técnicas (PTY, SID). Es conservador y siempre factible. Mismo supuesto en el modelo de generación de columnas. |
| 8 | Carga solo en vuelo directo: un vuelo A→B solo lleva demanda de la ruta A→B. Se excluyen las 17 rutas sin tramo directo (310 t, 2,3 % de la demanda; 0,76 M USD, 3,7 % del ingreso potencial). Mismo supuesto en el modelo. |
| 9 | La carga es divisible. |
| 10 | Las frecuencias mínimas (99 vuelos semanales en 25 rutas) no se fuerzan; se reporta su porcentaje de cumplimiento. |
| 11 | Costos: lineales en horas de vuelo (combustible de 930 gal/h × 4,57 USD/gal, igual para toda la flota e independiente de la carga, más el costo ex-combustible del operador), más la tasa de aterrizaje del destino en cada vuelo. Manipulación por tonelada según el operador (sobre toneladas esperadas al armar rutas y sobre la carga asignada en los resultados). Sin costos fijos. |
| 12 | Demanda diaria no traspasable: cada vuelo atiende la demanda del día en que despega (UTC), y la demanda no atendida se pierde. Mismo supuesto en el modelo. |
| 13 | Todo es conocido: sin atrasos, clima ni fallas, y con tripulación siempre disponible. |
| 14 | Para armar las rutas se usa una demanda esperada. **Pendiente:** opción A (diaria real) u opción B (semanal ÷ 7). |

## Reglas

### Orden de los aviones

**R1.** Los aviones se programan de menor a mayor costo por tonelada-hora de capacidad (costo horario del operador ÷ capacidad). Desempates, en orden: mayor capacidad → mayor cobertura del operador → mayor tiempo disponible → número de avión.

| Orden | Avión | Operador | Base | Capacidad (t) | Costo/h (USD) | USD por t·h | Cobertura (tramos) | Mantención (h) | Tiempo disponible (h) | Qué define su lugar |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | AC-07 | PAC | MIA | 52 | 7.550 | 145,2 | 120 | 6 | 162 | Criterio |
| 2 | AC-15 | PAC | MIA | 50 | 7.550 | 151,0 | 120 | 6 | 162 | Criterio |
| 3 | AC-10 | BRA | MIA | 52 | 8.050 | 154,8 | 148 | 8 | 160 | Criterio |
| 4 | AC-02 | SUR | MIA | 54 | 8.500 | 157,4 | 148 | 12 | 156 | Número de avión |
| 5 | AC-04 | SUR | MIA | 54 | 8.500 | 157,4 | 148 | 12 | 156 | Número de avión |
| 6 | AC-06 | BRA | GRU | 50 | 8.050 | 161,0 | 148 | 6 | 162 | Criterio |
| 7 | AC-16 | AND | MIA | 54 | 8.700 | 161,1 | 145 | 8 | 160 | Tiempo disponible |
| 8 | AC-08 | AND | MIA | 54 | 8.700 | 161,1 | 145 | 10 | 158 | Tiempo disponible |
| 9 | AC-09 | SUR | MIA | 52 | 8.500 | 163,5 | 148 | 6 | 162 | Tiempo disp. → número |
| 10 | AC-13 | SUR | MIA | 52 | 8.500 | 163,5 | 148 | 6 | 162 | Tiempo disp. → número |
| 11 | AC-11 | SUR | MIA | 52 | 8.500 | 163,5 | 148 | 8 | 160 | Tiempo disponible |
| 12 | AC-01 | SUR | MIA | 52 | 8.500 | 163,5 | 148 | 12 | 156 | Tiempo disponible |
| 13 | AC-03 | AND | MIA | 52 | 8.700 | 167,3 | 145 | 8 | 160 | Tiempo disp. → número |
| 14 | AC-19 | AND | MIA | 52 | 8.700 | 167,3 | 145 | 8 | 160 | Tiempo disp. → número |
| 15 | AC-12 | AND | MIA | 52 | 8.700 | 167,3 | 145 | 10 | 158 | Tiempo disponible |
| 16 | AC-05 | AND | MIA | 52 | 8.700 | 167,3 | 145 | 12 | 156 | Tiempo disp. → número |
| 17 | AC-18 | AND | MIA | 52 | 8.700 | 167,3 | 145 | 12 | 156 | Tiempo disp. → número |
| 18 | AC-17 | SUR | MIA | 50 | 8.500 | 170,0 | 148 | 12 | 156 | Criterio |
| 19 | AC-14 | AND | MIA | 50 | 8.700 | 174,0 | 145 | 6 | 162 | Criterio |

El desempate por cobertura no se activa con estos datos, porque todos los empates son entre aviones del mismo operador. La misma tabla está en `prioridad_aviones.csv`.

### Fase 1: construir la ruta de cada avión

| # | Regla |
|---|---|
| R2 | Secuencial: cada avión arma su itinerario completo dentro de su ventana antes de pasar al siguiente. Parte en su base al terminar la mantención. |
| R3 | Opciones en cada decisión: (a) un tramo simple A→X, o (b) un par de tramos A→X→Y, donde el segundo sale de X después del tiempo en tierra. Ambos tramos deben ser volables por su operador. |
| R4 | Factibilidad: fin de la opción + tiempo en tierra + tiempo de regreso a la base (camino más corto) ≤ fin de la ventana. |
| R5 | Margen esperado de cada tramo = (tarifa − manipulación) × q̂ − costo del tramo, con q̂ = min(capacidad, demanda esperada no cubierta de la ruta el día en que despega ese tramo). Puntaje: tramo simple = su margen; par = margen del primero + margen del segundo. |
| R6 | Se elige la opción de mayor puntaje. Si es un par, se vuelan los dos tramos. Empate: la de menor duración total. |
| R7 | Capacidad programada: por cada tramo volado, la demanda esperada no cubierta de esa ruta ese día baja en la capacidad del avión. |
| R8 | Si ninguna opción tiene puntaje positivo: en su base, el avión espera hasta las 00:00 del día siguiente; fuera de ella, vuela el primer tramo del camino más corto hacia la base. |
| R9 | Cierre: si no hay ninguna opción factible, vuelve a su base y termina. También termina si está en su base y el día siguiente queda fuera de su ventana. |

### Fase 2: asignar la carga

| # | Regla |
|---|---|
| R10 | Se recorren todos los vuelos en orden de hora de salida. |
| R11 | Cada vuelo lleva min(capacidad, demanda real pendiente de su ruta el día de salida), y se descuenta. Con carga solo directa, esta asignación es la mejor posible dados los itinerarios. |

### Fase 3: evaluar

| # | Regla |
|---|---|
| R12 | Verificación: 0 violaciones en derechos, tiempos en tierra, ventana, regreso a la base, capacidad y demanda diaria. |
| R13 | KPIs: margen neto; % de demanda atendida (sobre la total y sobre la directa); factor de ocupación; % de horas en reposicionamiento; horas de vuelo por avión; % de cumplimiento de frecuencias. |

## Por qué se miran dos tramos

La demanda hacia MIA (7.749 t/semana) casi triplica la demanda desde MIA (2.627 t/semana). Ejemplo con un avión SUR en MIA, cuando ya no queda carga MIA→BOG ese día:

| Opción | Detalle | Puntaje (USD) |
|---|---|---|
| Tramo simple MIA→BOG | vacío | −30.740 |
| Par MIA→BOG→MIA | ida vacía (−30.740) + vuelta llena, 52 t (+36.830) | +6.090 |

Mirando un tramo, el avión se quedaba esperando en MIA; mirando dos, vuela el par. Con un PAC, el mismo par da +12.740.
