# Capstone G11 — Diseño óptimo del itinerario semanal de una flota carguera

Proyecto del curso **ICS2122 – Taller de Investigación Operativa (Capstone)**, Pontificia Universidad Católica de Chile, 2026-2. Grupo 11.

## Descripción

Una aerolínea de carga opera 19 aviones (4 operadores: AND, BRA, PAC, SUR) sobre una red hub & spoke centrada en Miami (MIA), con 44 aeropuertos y 151 tramos dirigidos. La demanda potencial es de 13.377 t semanales en 57 pares origen-destino (OD).

El proyecto decide, en conjunto, **(i) la rotación semanal de cada avión** y **(ii) la carga asignada a cada vuelo**, con el objetivo de maximizar el margen neto semanal (ingreso por carga menos costo de vuelo, tasas de aterrizaje y manipulación).

## Metodología

Modelo de programación lineal entera mixta (MILP) resuelto con **generación de columnas**:

- **Maestro:** elige una rotación por avión (variable λ) y asigna carga a los vuelos (variable x), sujeto a capacidad por tramo y día y a demanda por par OD.
- **Pricing:** un camino más largo sobre un grafo acíclico por avión, resuelto por programación dinámica en Python (sin solver), usando los valores duales del maestro.
- **Solución entera:** price-and-branch. Se fija λ binario sobre las columnas generadas y se resuelve con Gurobi (límite de 600 s, MIPGap 1%).
- **Caso base:** itinerarios construidos avión por avión con una regla greedy, y luego asignación de la carga. Sirve como referencia para medir el aporte del modelo.

Alcance actual (Entrega 2): 40 pares OD con tramo directo, sin interchange, y frecuencia mínima evaluada como indicador (no como restricción). Las extensiones (57 pares con escala, interchange, frecuencia como restricción y análisis de sensibilidad) quedan como trabajo futuro.

## Resultados principales

| Indicador | Caso base | Metodología |
|---|---|---|
| Margen neto semanal | USD 5,04 M | USD 5,16 M |
| Reposicionamiento (horas vacías) | 26,4% | 15,6% |
| Aviones activos | 16 de 19 | 10 de 19 |
| Cumplimiento de frecuencias mínimas | 84,0% | 87,9% |

La solución entera no es un óptimo certificado: gap de 8,86% tras 600 s. El detalle, los KPIs completos y la discusión están en el informe.

## Estructura del repositorio

```
Capstone_g11/
├── Caso_base/                       Implementación y validación del caso base
├── Proyecto/                        Material del proyecto
├── data/                            Datos de la instancia
├── Código Metodología.ipynb         Generación de columnas + price-and-branch
├── Informe 2 Flota Carguera (1).pdf Informe de la Entrega 2
├── LICENSE
└── README.md
```

## Datos

La instancia se carga desde una carpeta con los siguientes archivos:

`fleet.csv`, `legs_catalog.csv`, `traffic_rights.csv`, `maintenance.csv`, `cost_params.csv`, `landing_fees.csv`, `airports.csv`, `ops_rules.yaml`, `demand_weekly.csv`, `demand_daily.csv`.

El tiempo se discretiza en pasos de 10 minutos (1.008 pasos por semana).

## Cómo ejecutar

1. Abrir `Código Metodología.ipynb` en Google Colab.
2. Copiar la carpeta de datos a Google Drive y ajustar la variable `RUTA_DRIVE` en la celda de carga.
3. Instalar `gurobipy` (la primera celda lo hace) e ingresar las credenciales de la licencia de Gurobi en la celda correspondiente (`WLSACCESSID`, `WLSSECRET`, `LICENSEID`). Se puede usar la licencia académica de la universidad.
4. Ejecutar las celdas en orden: carga de datos, pricing, ciclo de generación de columnas (bloques de 20 iteraciones) y resolución entera final.

Dependencias: Python 3, `gurobipy`, `numpy`, `pandas`, `pyyaml`.

## Equipo

Rubén Ariztía, Tomás Bustamante, Sebastián Covarrubias, María Isabel Fernández, Teresita Ríos y Antonio Vergara.

Profesor guía: José Ignacio Baboun Larach. Ayudante tutor: Juan Ignacio Vega.

## Licencia

MIT. Ver `LICENSE`.
