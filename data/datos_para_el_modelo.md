# Los datos y su significado para el modelo de optimización

Este documento reorganiza todo el análisis de datos operacionales y comerciales
—no como catálogo de anomalías, sino como insumo directo para las decisiones
de modelamiento que vienen en las próximas etapas del proyecto. Para cada
hallazgo se indica qué implica para las variables, restricciones, parámetros
o la función objetivo, o bien qué hay que investigar más antes de poder
usarlo con confianza.

Recordando el problema: hay que decidir simultáneamente qué tramos vuela
cada avión (rotación cíclica semanal) y cómo se asigna la carga a esos
vuelos, maximizando el margen de la red completa (ingresos − costos), sujeto
a restricciones técnicas, legales, operativas y comerciales. Todo lo que
sigue está organizado pensando en ese objetivo.

---

## 1. El conjunto de datos: qué describe cada pieza y para qué sirve en el modelo

Los diez archivos se dividen naturalmente en dos capas que van a jugar roles
distintos en la formulación:

**Capa operacional — define el espacio de soluciones factibles** (qué se
puede volar, con qué avión, cuándo):

- `fleet.csv` (19 aviones): define el conjunto de recursos (aviones), su
  operador pre-asignado y su capacidad. En el modelo, cada avión es
  esencialmente un agente que debe describir una rotación cerrada; su
  operador fija de antemano qué sub-red le es legal.
- `legs_catalog.csv` (151 tramos): define el conjunto de arcos factibles del
  grafo espacio-temporal. Solo se puede programar un vuelo si el arco existe
  aquí — es, junto con `traffic_rights`, el filtro más determinante del
  tamaño del problema.
- `airports.csv` (44 aeropuertos): atributos de los nodos (país, región),
  usados para cruzar con derechos de tráfico.
- `traffic_rights.csv`: máscara binaria operador × país que, combinada con
  `legs_catalog`, determina qué arcos son legales para cada avión según su
  operador. Reduce el conjunto de variables de asignación avión-tramo.
- `maintenance.csv` (19 ventanas): restricción de disponibilidad temporal
  por avión — bloquea una porción de las 168 horas de la semana y fija dónde
  debe estar el avión en ese momento.
- `ops_rules.yaml`: parámetros transversales (TAT mínimo, escalas técnicas,
  autonomía de combustible, duración máxima de tramo) que van a aparecer
  como restricciones o cotas en casi todas las etapas del modelo.

**Capa comercial — define qué conviene hacer dentro de lo factible**
(ingresos, costos, prioridades):

- `demand_weekly.csv` / `demand_daily.csv` (57 ODs): techos de demanda,
  tarifas y compromisos de frecuencia mínima. Alimentan directamente el
  término de ingresos de la función objetivo y las restricciones de
  compromiso comercial.
- `cost_params.csv`: combustible, costo horario por operador y costo de
  manipulación de carga — alimentan el término de costos.
- `landing_fees.csv`: costo fijo por aterrizaje, adicional al costo por
  hora.
- `interchange_airports.csv`: dónde un avión puede cambiar de operador a
  mitad de rotación — relevante recién cuando se relaje el supuesto de
  operador fijo dentro de una rotación.

La relación clave: la capa operacional dice **qué se puede hacer**, la
comercial dice **qué conviene hacer**. Ningún hallazgo de una capa se
interpreta bien sin cruzarlo con la otra — por eso la sección 4 es, en
nuestra opinión, la más útil de este documento para el diseño del modelo.

---

## 2. Hallazgos operacionales y su implicancia para el modelo

**La red es hub-and-spoke, con MIA concentrando el 26.5% de los tramos**
(40 de 151: 30 de salida, 10 de llegada). Esto no es solo una descripción
de la red: sugiere que conviene anclar cualquier heurística de construcción
de rotaciones (o un *warm start* para el solver) en MIA, y que probablemente
tenga sentido tratar a MIA como un nodo con reglas propias de consolidación
en el modelo de flujo de carga, dado que ahí es donde más se acumula y
redistribuye la carga en tránsito.

**La red es asimétrica: solo 20 de 131 pares de aeropuertos tienen tramo en
ambos sentidos.** Esto tiene una implicancia directa sobre el balance de
flota: la restricción de que "cada avión cierra su rotación donde puede
volver a empezar" no se puede resolver asumiendo que un avión siempre puede
volver por donde llegó. El modelo va a necesitar, con bastante probabilidad,
vuelos de reposicionamiento (tramos con carga parcial o nula, tal como
contempla el enunciado del proyecto) como parte legítima de la solución
óptima, no como un caso de borde. Vale la pena decidir pronto si el
reposicionamiento se modela como una variable de decisión explícita desde la
Etapa 1, o si se aplaza — nosotros creemos que conviene incluirlo desde el
principio, porque la asimetría es demasiado grande (85% de los pares) para
ignorarla.

**3 tramos del catálogo exceden `max_continuous_block_hours` (9.0 h): MIA–MVD
(9.08 h), SID–EZE (9.5 h) y SID–MVD (9.25 h).** Esto es una restricción real
del modelo, no un error a "limpiar y listo": esos arcos, tal como están
catalogados, no son legales como vuelo directo. Antes de fijar el conjunto
de arcos programables (el conjunto A del grafo), hay que decidir con el
equipo/profesor una de estas rutas: (a) excluirlos del conjunto factible, (b)
verificar si existe una alternativa en el catálogo que conecte esos mismos
pares vía una escala técnica (PTY o SID) y dejar que el modelo la use en su
lugar, o (c) tratarlos como una excepción documentada. Cruzamos esto con la
demanda: ninguno de los tres tiene una OD de demanda directa asociada, así
que la opción (a) tiene bajo costo de oportunidad inmediato — pero conviene
resolverlo formalmente porque condiciona el tamaño del conjunto A.

**Las escalas técnicas (PTY, SID) son un tipo de arco/nodo especial**: no
generan carga propia (demanda forzada a cero ahí) y tienen TAT reducido (50
min vs. 70–90 del resto). El modelo de tiempos en tierra necesita distinguir
al menos tres tipos de conexión (solo combustible, llega lleno/sale lleno,
resto), lo que implica que el TAT no puede ser una constante única en las
restricciones de encadenamiento de tramos por avión — depende de la carga
que se mueve en esa escala, lo cual acopla la decisión de rotación con la de
asignación de carga desde el nivel más básico del modelo.

**El mantenimiento (19 ventanas, 6–12 h cada una) está concentrado en MIA
(18 de 19 aviones).** Esto es, en el fondo, una buena noticia operacional:
como la mayoría de los aviones ya tiene incentivos comerciales para pasar
por MIA, la restricción de mantenimiento probablemente no obligue a
kilómetros adicionales de reposicionamiento solo para cumplirla. Aun así,
cada ventana debe entrar al modelo como una restricción dura de
no-disponibilidad en un intervalo de tiempo y lugar específico por avión —
conviene representarlo como un bloqueo directo sobre la variable de posición
temporal del avión, no como una penalización blanda.

**Derechos de tráfico e interchange definen, juntos, la verdadera "malla
legal" de la red.** Ya calculamos el cruce: SUR y BRA pueden operar el 100%
del catálogo, AND el 98%, PAC el 80.1% (121 de 151 tramos). Esto reduce
directamente el número de variables de asignación avión-tramo posibles —
conviene pre-computar esta máscara de factibilidad (ya está hecha,
`legs_con_factibilidad_por_operador.csv`) y usarla para generar solo las
variables relevantes, en lugar de crear todas las combinaciones avión-tramo
y luego restringirlas. Con 19 aviones y 151 tramos eso es una reducción no
trivial del tamaño del modelo.

**3 tramos tienen una velocidad implícita (distancia/tiempo) fuera de rango
razonable: UIO→MIA, MEX→MIA y BOG→UIO.** A diferencia de los tres tramos
anteriores, esto no es una restricción del problema sino una posible
inconsistencia del dato de entrada. Como `block_hours` alimenta directamente
el costo de combustible y de tripulación (vía costo por hora), un error acá
se traduce en un sesgo directo en la función objetivo para esas rutas —
justamente dos de ellas (UIO→MIA y BOG–UIO en la dirección opuesta) tocan
corredores de alta demanda, así que antes de fijar los coeficientes de costo
conviene confirmar estos tres valores con quien administra los datos.

---

## 3. Hallazgos comerciales y su implicancia para el modelo

**La estructura de costos difiere por operador de forma no trivial**: PAC es
el más barato por hora de bloque (7.550 USD/h) frente a AND (8.700), SUR
(8.500) y BRA (8.050); en handling por tonelada el orden cambia (SUR el más
barato, BRA el más caro). Esto significa que el costo de operar un mismo
tramo no es un solo número — depende de qué avión (y por lo tanto qué
operador) se le asigna. La consecuencia para el modelo es que la decisión de
qué avión específico cubre cada tramo no es indiferente aunque el tramo sea
el mismo: hay un trade-off costo-cobertura que solo aparece si el modelo
optimiza la asignación avión-tramo de forma conjunta con la de carga, no en
dos pasos separados.

**La demanda techo total es de ~13.377 t/semana, muy concentrada**: pocas
rutas explican la mayor parte del volumen (media 235 t, mediana solo 34 t
por OD) y 25 de las 57 ODs tienen compromiso de frecuencia mínima. Esto
separa la demanda en dos categorías con tratamiento distinto en el modelo:
la comprometida (`min_weekly_freq > 0`) debe entrar como restricción dura,
independiente de si es rentable — mientras que el resto es una oportunidad
de ingreso que el modelo puede decidir libremente no servir si no conviene
(tal como plantea el enunciado del proyecto: "no toda la demanda merece ser
servida"). Conviene, desde ya, separar estas dos poblaciones de ODs en la
formulación en lugar de tratarlas de forma homogénea.

**La demanda no es un agregado semanal**: el desglose diario confirma que
hay ODs que solo tienen actividad 2–3 días de la semana (32 de 57 ODs con
solo 3 días activos) y que un tope diario no es transferible a otro día.
Aunque la Etapa 1 del proyecto trabaja con el agregado semanal, esta
irregularidad diaria ya está en el dato disponible — vale la pena guardar el
desglose por día desde ahora, porque la Etapa 3 (dimensión comercial-temporal)
lo va a necesitar directamente y evita tener que re-procesar `demand_daily.csv`
más adelante.

**17 de las 57 ODs no tienen tramo directo en el catálogo** (por ejemplo
EZE–MIA, BOG–MDE, BRU–MIA). Esto tiene una implicancia estructural
importante: el modelo de asignación de carga no puede limitarse a "OD →
vuelo directo"; tiene que permitir que la carga de una OD viaje encadenando
varios tramos consecutivos del mismo avión sin transbordo, como dice el
enunciado. En términos de modelamiento, esto convierte la asignación de
carga en un problema de conservación de flujo sobre la red que resulten las
rotaciones (carga que entra a un nodo en tránsito debe poder salir en otro
tramo del mismo avión), y no en una simple asignación de demanda a arcos
individuales. Es, junto con el acoplamiento avión-carga que pide el
enunciado, uno de los puntos donde vale la pena invertir tiempo de diseño
antes de escribir la formulación.

**Las tasas de aterrizaje varían bastante entre aeropuertos** (800–1.490
USD) y las escalas técnicas están entre las más baratas, lo cual es
consistente con que ahí no hay operación comercial. No es un costo
despreciable frente al costo por hora en tramos cortos — conviene incluirlo
desde la primera versión del modelo, no como refinamiento posterior, porque
en rutas regionales cortas puede pesar proporcionalmente más que en las de
larga distancia hacia el hub.

**Hicimos un chequeo cruzado que valida la consistencia de los parámetros de
costo y de combustible**: `max_fuel_at_max_payload_gal` (9.800 gal) menos la
reserva (1.5 h × 930 gal/h) da 8.405 gal útiles, que a 930 gal/h equivalen a
9.04 h — prácticamente idéntico al límite de 9.0 h de `max_continuous_block_hours`.
Esto es un hallazgo "silencioso" pero importante: da confianza para usar los
parámetros de combustible del modelo sin necesidad de una validación
adicional, y confirma que el límite de horas no es arbitrario sino que se
deriva directamente de la física del avión a carga máxima.

---

## 4. Hallazgos en conjunto y su significado para el problema de optimización

Esta es la parte que, en nuestra opinión, más debería influir en cómo se
plantea el modelo, porque ningún hallazgo aislado (solo operacional o solo
comercial) la muestra completa.

**MIA concentra mucha más demanda entrante que saliente (7.749 t que entran
vs. 2.627 t que salen a la semana), pero operacionalmente tiene más
alternativas de salida que de llegada (30 tramos de salida vs. 10 de
llegada).** Esta combinación es clave: sugiere que el reposicionamiento de
aviones vacíos o parcialmente cargados desde MIA hacia el resto de la red va
a ser una pieza necesaria de la solución óptima, no un desperdicio a
minimizar a toda costa — es lo que permite que la flota vuelva a estar
donde se necesita para capturar la próxima ronda de demanda. Para el modelo,
esto refuerza que la función objetivo debe evaluarse a nivel de red completa
(como pide el enunciado) y que penalizar los tramos vacíos de forma
demasiado agresiva en la función objetivo podría llevar a soluciones
infactibles para el balance cíclico de la flota.

**UIO combina la segunda demanda más grande de toda la red (2.202,4 t/semana
en UIO→MIA) con solo 3 tramos de salida en el catálogo, frente a 17 de
llegada.** A diferencia del caso de MIA, acá la asimetría operacional va en
contra de la demanda, no a favor: hay mucha carga que quiere salir y pocas
alternativas de tramo para sacar el avión. Esto es candidato serio a cuello
de botella real del modelo, y proponemos tratarlo como dato a analizar en
profundidad antes de fijar expectativas de servicio: calcular la capacidad
máxima teórica de esos 3 tramos de salida (frecuencia máxima posible en la
semana, dado el TAT y el ciclo, multiplicada por el payload de los aviones
que puedan operarlos) y compararla contra las 2.202,4 t de demanda. Si la
capacidad teórica queda por debajo de la demanda, es información valiosa
para justificar de antemano por qué el modelo no podrá servir el 100% de esa
OD, en vez de que aparezca como una sorpresa al correr la optimización.

**Las rutas hacia Europa tienen las tarifas más altas de toda la red (sobre
USD 4/kg, frente a 1.4–2.0 en Latinoamérica), pero PAC —uno de los cuatro
operadores— no tiene derechos de tráfico en Alemania, Bélgica ni Cabo Verde,
y en general solo puede operar el 80% del catálogo.** Esto ilustra un
principio que conviene dejar explícito en la discusión metodológica:
rentabilidad potencial no es lo mismo que factibilidad operacional. Una ruta
que parece atractiva por tarifa puede no estar disponible para cualquier
avión de la flota. La implicancia para el modelo es que no se puede
pre-filtrar o priorizar rutas usando solo la tarifa antes de aplicar la
máscara de derechos de tráfico por operador — hay que evaluar las
combinaciones avión-tramo factibles y su rentabilidad de forma simultánea,
razón adicional (además de la que ya da el enunciado) para que el margen se
optimice a nivel de red y no tramo por tramo.

**La demanda techo total (~13.377 t/semana) equivale, en orden de magnitud,
a unas 13-14 veces la capacidad total de la flota en un solo vuelo (988 t).**
Esta es una estimación gruesa —no considera que la carga no es fungible
entre rutas ni la conectividad real del grafo— pero como primera
aproximación sugiere que la red, en agregado, no está limitada por horas de
vuelo disponibles (168 h por avión a la semana dan margen de sobra para el
número de tramos que se necesitarían). Esto es útil para priorizar en la
Etapa 2 del proyecto: probablemente las restricciones que más aprieten no
sean de capacidad bruta, sino de conectividad del grafo, derechos de tráfico
y la factibilidad de cerrar rotaciones cíclicas — que es exactamente lo que
sugieren, por separado, los casos de MIA y UIO de arriba. Recomendamos
confirmar o refutar esta hipótesis apenas se tenga una primera corrida del
modelo de la Etapa 1, comparando la demanda servida real contra este techo
teórico.

---

## 5. Datos que conviene analizar en profundidad antes (o durante) el modelamiento

En lugar de una lista de errores, esto es una lista de tareas concretas que
se desprenden de lo anterior:

1. **Definir qué pasa con los 3 tramos que exceden las 9 h continuas**
   (MIA–MVD, SID–EZE, SID–MVD): decidir si se excluyen del conjunto de arcos
   programables o si existe una alternativa vía escala técnica en el
   catálogo que los reemplace.
2. **Confirmar los 3 tramos con velocidad implícita atípica** (UIO→MIA,
   MEX→MIA, BOG→UIO) antes de fijar los coeficientes de costo de combustible
   que dependen de `block_hours`.
3. **Calcular la capacidad máxima teórica de salida de UIO** (3 tramos,
   frecuencia posible en la semana, payload) y compararla con la demanda de
   2.202,4 t — para saber si el modelo enfrentará ahí una restricción
   estructuralmente imposible de cumplir al 100%.
4. **Cruzar `interchange_airports.csv` con `traffic_rights.csv`** para
   obtener los puntos de interchange realmente utilizables por cada par de
   operadores (un interchange solo tiene sentido si ambos operadores tienen,
   además, derecho de tráfico en ese país) — necesario recién cuando se
   relaje el supuesto de operador fijo dentro de una rotación.
5. **Decidir cómo representar el reposicionamiento (tramos con carga
   parcial o nula)** como variable de decisión desde la Etapa 1, dado lo que
   muestran la asimetría general de la red y el caso específico de MIA.
6. **Separar, desde la formulación, la demanda con compromiso de frecuencia
   mínima (25 de 57 ODs) de la demanda opcional** — tienen naturaleza
   distinta como restricción vs. oportunidad de ingreso.
