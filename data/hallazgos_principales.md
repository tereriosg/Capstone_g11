# Hallazgos principales — datos operacionales y económicos

Síntesis que cruza los datos operacionales (`fleet`, `legs_catalog`,
`airports`, `traffic_rights`, `maintenance`, `ops_rules`) con los
económicos (`cost_params`, `demand_weekly`, `demand_daily`,
`landing_fees`, `interchange_airports`). El detalle completo de cada
grupo está en `notas_datos_operacionales.md` y `notas_datos_economicos.md`;
este documento se queda solo con lo que es *hallazgo* — algo que cambia
cómo hay que plantear el modelo — y con los cruces nuevos entre ambos
mundos. Generado con `data/analisis_integrado.py`
(`figuras_integrado/`, `outputs_integrado/`).

---

## 1. La red es hub-and-spoke, centrada en MIA, con estructura asimétrica

MIA concentra 40 de 151 tramos del catálogo (26.5%), muy por encima del
siguiente aeropuerto (VCP, 28). Solo 20 de 131 pares de aeropuertos tienen
tramo en ambos sentidos — la mayoría de las rutas son de un solo sentido,
lo que hay que tener presente al construir rotaciones cíclicas (un avión
que llega a un aeropuerto puede no tener cómo volver por el mismo tramo).

## 2. Tres tramos del catálogo violan la regla de horas de vuelo, pero no afectan demanda directa

`MIA–MVD` (9.08 h), `SID–EZE` (9.5 h) y `SID–MVD` (9.25 h) superan las 9.0 h
de `max_continuous_block_hours`. Al cruzarlos con `demand_weekly` se
confirma que **ninguno de los tres corresponde a una OD con demanda
directa** — así que excluirlos del conjunto de tramos programables (hasta
aclarar con el equipo/profesor si es un error de datos o una excepción
válida) tiene bajo impacto inmediato en el servicio a la demanda. Si se
llegaran a necesitar como reposicionamiento (ferry), es otro tema a
revisar aparte.

## 3. El operador más barato es también el más restringido — y eso cuesta ~5.5% de la demanda

PAC tiene el costo más bajo por hora de bloque (7 550 USD/h, vs. 8 050–8 700
del resto) y por eso sale elegido como "operador más barato factible" en
la mayoría de las rutas rentables. Pero no tiene derechos de tráfico en
Alemania, Bélgica, Cabo Verde, Guatemala, Guyana y México. Eso deja **10
ODs de demanda (741.7 t/semana, 5.5% de la demanda total) fuera de su
alcance** — sobre todo las rutas hacia Europa (BRU, FRA) y Guatemala (GUA).
Con solo 2 aviones, PAC probablemente conviene concentrarlo en las rutas
donde es barato *y* tiene derechos, dejando el resto a SUR/AND/BRA aunque
sean más caros.

## 4. Ranking preliminar de rentabilidad por ruta directa (40 ODs)

Cruzando `demand_weekly` (ingreso = tarifa × toneladas) con `legs_catalog`
(horas de vuelo), `cost_params` (costo por hora y handling) y
`landing_fees`, usando en cada ruta el operador factible más barato según
`traffic_rights`:

- **Las 4 rutas más rentables son las que alimentan el hub con mayor
  volumen**: BOG–MIA (~USD 3.26 M/semana de margen estimado), UIO–MIA
  (~1.61 M), MIA–BOG (~0.84 M) y MIA–UIO (~0.80 M). Concentran la mayor
  parte del margen potencial de toda la red.
- **7 de las 40 rutas dan margen estimado negativo**: VCP–LIM, SCL–BOG,
  SCL–MIA, MVD–BOG, LAX–MIA, VCP–UIO y MIA–EZE. Todas son de bajo tonelaje
  (8–350 t/semana) y tarifa relativamente baja — candidatas a revisar
  primero: ¿conviene servirlas igual por compromiso de frecuencia mínima,
  dejarlas para cuando sobre capacidad, o no servirlas?
- Ver `01_margen_por_ruta.png` y el detalle completo en
  `outputs_integrado/rentabilidad_preliminar_por_ruta.csv`.
- **Importante — supuesto simplificador**: esta estimación asume que se
  dedica la capacidad necesaria para mover toda la demanda semanal de esa
  OD en tramos directos con el operador más barato factible, sin considerar
  reposicionamiento, ocupación parcial de la carga real ni interchange. Es
  un ranking relativo para priorizar, no un costo de itinerario real —
  eso solo lo da el modelo de optimización final.

## 5. El mantenimiento no se concentra en el día de mayor demanda

El viernes es el día con más demanda total (2 347 t, ver
`demand_daily.csv`). De las 19 ventanas de mantenimiento, solo 3 empiezan
un viernes (AC-03, AC-07, AC-09), y están bien distribuidas el resto de la
semana (0 lunes, 3 martes, 4 miércoles, 6 jueves, 3 viernes, 3 sábado, 0
domingo). No hay una señal de que el mantenimiento esté comprometiendo
sistemáticamente el día de mayor demanda, pero jueves concentra 6 de 19
ventanas — vale la pena vigilarlo al construir las rotaciones.

## 6. Orden de magnitud: la demanda techo total (13 377 t/semana) equivale a ~13.5 "cargas completas" de toda la flota

La flota completa (988 t de payload total) tendría que volar, en
promedio, del orden de 13–14 veces su capacidad total en la semana para
cubrir el 100% de la demanda techo. Esto es una estimación muy gruesa
(ignora que la carga no es fungible entre rutas, la conectividad real del
grafo y el reposicionamiento), pero sugiere que **el problema no está
obviamente limitado por horas de vuelo disponibles** (168 h/semana por
avión da margen de sobra para ~13–14 tramos de ~4 h en promedio); lo más
probable es que las restricciones que realmente aprieten sean la
conectividad del grafo, los derechos de tráfico y la factibilidad de la
rotación cíclica — no la capacidad bruta de la flota. Es una hipótesis a
confirmar cuando se corra el modelo, no una conclusión cerrada.

---

## Recomendaciones para las siguientes etapas

1. Llevar la pregunta de los 3 tramos que exceden `max_continuous_block_hours`
   al equipo/profesor antes de fijar el conjunto de tramos programables.
2. Priorizar en el diseño de rotaciones las 4 rutas hub de mayor margen
   (BOG–MIA, UIO–MIA, MIA–BOG, MIA–UIO) — son las que más pesan en el
   resultado económico.
3. Revisar caso a caso las 7 rutas con margen preliminar negativo,
   cruzándolas con si tienen compromiso de frecuencia mínima
   (`min_weekly_freq`) — si lo tienen, son restricción dura igual.
4. Al asignar aviones a rutas, cruzar simultáneamente costo por operador
   (barato: PAC, SUR, BRA, AND en ese orden) y derechos de tráfico —
   PAC no sirve para las rutas europeas ni GUA/MIA.
5. Usar la lista de 17 ODs sin tramo directo (en `notas_datos_economicos.md`)
   para decidir temprano qué cadenas de conexión se necesitan modelar.

## Archivos generados en esta etapa

- `data/analisis_integrado.py` — script reproducible de esta síntesis.
- `data/figuras_integrado/01_margen_por_ruta.png`.
- `data/outputs_integrado/rentabilidad_preliminar_por_ruta.csv` — las 40
  rutas directas con ingreso, costo y margen estimados.
