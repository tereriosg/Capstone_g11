"""
Analisis exploratorio de datos operacionales 
Datasets: fleet, legs_catalog, airports, traffic_rights, maintenance, ops_rules

HAce:
  - Tablas y csv
  - Graficos
"""

import yaml
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

pd.set_option("display.max_columns", None)
pd.set_option("display.width", 140)

FIGDIR = "figuras_operacional"
OUTDIR = "outputs_operacional"
import os
os.makedirs(FIGDIR, exist_ok=True)
os.makedirs(OUTDIR, exist_ok=True)

# ---------------------------------------------------------------------------
# Carga de datos
# ---------------------------------------------------------------------------
fleet = pd.read_csv("fleet.csv")
legs = pd.read_csv("legs_catalog.csv")
airports = pd.read_csv("airports.csv")
rights = pd.read_csv("traffic_rights.csv")
maint = pd.read_csv("maintenance.csv", parse_dates=["start_datetime", "end_datetime"])
with open("ops_rules.yaml", "r", encoding="utf-8") as f:
    rules = yaml.safe_load(f)

HUB = rules["hub"]
WEEK_START = pd.Timestamp(rules["week_start"])
MAX_BLOCK = rules["max_continuous_block_hours"]
TECH_STOPS = set(rules["technical_stop_airports"])

print("=" * 78)
print("1. FLEET")
print("=" * 78)

by_op = fleet.groupby("operator").agg(
    n_aviones=("aircraft_id", "count"),
    payload_prom=("payload_tons", "mean"),
    payload_min=("payload_tons", "min"),
    payload_max=("payload_tons", "max"),
    payload_total=("payload_tons", "sum"),
).reset_index().sort_values("n_aviones", ascending=False)
print(by_op)
by_op.to_csv(f"{OUTDIR}/fleet_por_operador.csv", index=False)

ct = pd.crosstab(fleet.operator, fleet.payload_tons)
print("\nAviones por operador x capacidad (t):")
print(ct)

fig, axes = plt.subplots(1, 2, figsize=(11, 4))
by_op.set_index("operator")["n_aviones"].plot(kind="bar", ax=axes[0], color="#4C72B0")
axes[0].set_title("N° de aviones por operador")
axes[0].set_ylabel("aviones")
by_op.set_index("operator")["payload_total"].plot(kind="bar", ax=axes[1], color="#55A868")
axes[1].set_title("Capacidad total de payload por operador (t)")
axes[1].set_ylabel("toneladas")
plt.tight_layout()
plt.savefig(f"{FIGDIR}/01_fleet_por_operador.png", dpi=150)
plt.close()

print("\nDuplicados aircraft_id:", fleet.aircraft_id.duplicated().sum())
print("Rango payload_tons:", fleet.payload_tons.min(), "-", fleet.payload_tons.max())

# ---------------------------------------------------------------------------
print("\n" + "=" * 78)
print("2. AIRPORTS")
print("=" * 78)

print("Aeropuertos por region:")
print(airports.region.value_counts())
print("\nAeropuertos por pais (top 10):")
print(airports.country.value_counts().head(10))

used_airports = set(legs.origin) | set(legs.dest)
all_airports = set(airports.iata)
sin_tramos = all_airports - used_airports
no_en_catalogo_aeropuertos = used_airports - all_airports
print(f"\nAeropuertos en airports.csv SIN ningun tramo en legs_catalog: {sorted(sin_tramos)}")
print(f"Aeropuertos en legs_catalog que NO estan en airports.csv: {sorted(no_en_catalogo_aeropuertos)}")
print(f"HUB declarado en ops_rules: {HUB}  (region {airports.set_index('iata').loc[HUB,'region']})")

# ---------------------------------------------------------------------------
print("\n" + "=" * 78)
print("3. LEGS_CATALOG")
print("=" * 78)

print(f"N legs: {len(legs)}  |  aeropuertos distintos involucrados: {len(used_airports)}")

# direccionalidad
pares = legs[["origin", "dest"]].apply(lambda r: tuple(sorted([r.origin, r.dest])), axis=1)
legs["par_od"] = pares
conteo_par = legs.groupby("par_od").size()
simetricos = (conteo_par == 2).sum()
un_solo_sentido = (conteo_par == 1).sum()
print(f"Pares de aeropuertos con tramo en AMBOS sentidos: {simetricos}")
print(f"Pares de aeropuertos con tramo en UN SOLO sentido: {un_solo_sentido}")

# grado por aeropuerto (hub-and-spoke check)
out_deg = legs.groupby("origin").size().rename("salidas")
in_deg = legs.groupby("dest").size().rename("llegadas")
deg = pd.concat([out_deg, in_deg], axis=1).fillna(0).astype(int)
deg["total"] = deg.salidas + deg.llegadas
deg = deg.sort_values("total", ascending=False)
print("\nTop 10 aeropuertos por grado total (salidas+llegadas) en el catalogo:")
print(deg.head(10))
deg.to_csv(f"{OUTDIR}/grado_aeropuertos.csv")

top15 = deg.head(15)
fig, ax = plt.subplots(figsize=(9, 5))
colors = ["#C44E52" if a == HUB else "#4C72B0" for a in top15.index]
ax.bar(top15.index, top15["total"], color=colors)
ax.set_title("Grado total (tramos) por aeropuerto - top 15")
ax.set_ylabel("N tramos (in+out)")
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig(f"{FIGDIR}/02_grado_aeropuertos.png", dpi=150)
plt.close()

# hub vs no-hub
tocan_hub = ((legs.origin == HUB) | (legs.dest == HUB)).sum()
print(f"\nTramos que tocan el hub {HUB}: {tocan_hub} ({tocan_hub/len(legs):.1%})")
print(f"Tramos regionales (no tocan el hub): {len(legs)-tocan_hub} ({1-tocan_hub/len(legs):.1%})")

# escalas tecnicas
tocan_tech = legs.apply(lambda r: r.origin in TECH_STOPS or r.dest in TECH_STOPS, axis=1).sum()
print(f"Tramos que tocan escalas tecnicas {TECH_STOPS}: {tocan_tech}")

# block_hours
print("\nDistribucion block_hours:")
print(legs.block_hours.describe())
excede = legs[legs.block_hours > MAX_BLOCK]
print(f"\n*** Tramos que EXCEDEN max_continuous_block_hours ({MAX_BLOCK} h): {len(excede)} ***")
print(excede[["origin", "dest", "block_hours", "distance_km"]].to_string(index=False))
excede.to_csv(f"{OUTDIR}/tramos_exceden_max_block_hours.csv", index=False)

fig, ax = plt.subplots(figsize=(8, 5))
ax.hist(legs.block_hours, bins=25, color="#4C72B0", edgecolor="white")
ax.axvline(MAX_BLOCK, color="#C44E52", linestyle="--", label=f"max_continuous_block_hours = {MAX_BLOCK} h")
ax.set_title("Distribucion de block_hours en legs_catalog")
ax.set_xlabel("horas")
ax.set_ylabel("N tramos")
ax.legend()
plt.tight_layout()
plt.savefig(f"{FIGDIR}/03_block_hours_hist.png", dpi=150)
plt.close()

# velocidad implicita (outliers / calidad de datos)
legs["vel_kmh"] = legs.distance_km / legs.block_hours
print("\nDistribucion velocidad implicita distance_km/block_hours:")
print(legs.vel_kmh.describe())
q1, q3 = legs.vel_kmh.quantile([0.25, 0.75])
iqr = q3 - q1
low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
outliers_vel = legs[(legs.vel_kmh < low) | (legs.vel_kmh > high)]
print(f"\nTramos con velocidad implicita fuera de [Q1-1.5IQR, Q3+1.5IQR] = [{low:.0f}, {high:.0f}] km/h: {len(outliers_vel)}")
print(outliers_vel[["origin", "dest", "block_hours", "distance_km", "vel_kmh"]].sort_values("vel_kmh").to_string(index=False))
outliers_vel.to_csv(f"{OUTDIR}/tramos_outlier_velocidad.csv", index=False)

fig, ax = plt.subplots(figsize=(8, 5))
tocante_hub_mask = (legs.origin == HUB) | (legs.dest == HUB)
ax.scatter(legs.loc[~tocante_hub_mask, "distance_km"], legs.loc[~tocante_hub_mask, "block_hours"],
           alpha=0.6, label="regional", color="#4C72B0")
ax.scatter(legs.loc[tocante_hub_mask, "distance_km"], legs.loc[tocante_hub_mask, "block_hours"],
           alpha=0.6, label=f"toca {HUB}", color="#C44E52")
ax.axhline(MAX_BLOCK, color="gray", linestyle="--", linewidth=1)
ax.set_xlabel("distancia (km)")
ax.set_ylabel("block_hours")
ax.set_title("Distancia vs. duracion de tramo")
ax.legend()
plt.tight_layout()
plt.savefig(f"{FIGDIR}/04_distancia_vs_block_hours.png", dpi=150)
plt.close()

# flujo por region
leg_reg = legs.merge(airports[["iata", "region"]], left_on="origin", right_on="iata") \
              .rename(columns={"region": "region_origen"}).drop(columns="iata") \
              .merge(airports[["iata", "region"]], left_on="dest", right_on="iata") \
              .rename(columns={"region": "region_destino"}).drop(columns="iata")
flujo_region = pd.crosstab(leg_reg.region_origen, leg_reg.region_destino)
print("\nMatriz de tramos region_origen x region_destino:")
print(flujo_region)
flujo_region.to_csv(f"{OUTDIR}/flujo_tramos_por_region.csv")

fig, ax = plt.subplots(figsize=(6.5, 5.5))
im = ax.imshow(flujo_region.values, cmap="Blues")
ax.set_xticks(range(len(flujo_region.columns)))
ax.set_xticklabels(flujo_region.columns)
ax.set_yticks(range(len(flujo_region.index)))
ax.set_yticklabels(flujo_region.index)
for i in range(flujo_region.shape[0]):
    for j in range(flujo_region.shape[1]):
        v = flujo_region.values[i, j]
        if v:
            ax.text(j, i, v, ha="center", va="center",
                    color="white" if v > flujo_region.values.max()/2 else "black", fontsize=9)
ax.set_title("N° de tramos por par de regiones (origen x destino)")
plt.colorbar(im, ax=ax, shrink=0.8)
plt.tight_layout()
plt.savefig(f"{FIGDIR}/05_flujo_region_heatmap.png", dpi=150)
plt.close()

# ---------------------------------------------------------------------------
print("\n" + "=" * 78)
print("4. TRAFFIC_RIGHTS")
print("=" * 78)

pivot = rights.pivot(index="operator", columns="country", values="allowed")
print(pivot)
cobertura = rights.groupby("operator").allowed.mean().sort_values()
print("\n% de paises habilitados por operador:")
print((cobertura * 100).round(1))

restringidos = rights[rights.allowed == 0]
print("\nRestricciones (operator, country) con allowed=0:")
print(restringidos[["operator", "country"]].to_string(index=False))

fig, ax = plt.subplots(figsize=(10, 4.5))
im = ax.imshow(pivot.values, cmap="RdYlGn", vmin=0, vmax=1, aspect="auto")
ax.set_xticks(range(len(pivot.columns)))
ax.set_xticklabels(pivot.columns, rotation=60, ha="right")
ax.set_yticks(range(len(pivot.index)))
ax.set_yticklabels(pivot.index)
ax.set_title("Derechos de trafico: operador x pais (1=permitido, 0=no)")
plt.colorbar(im, ax=ax, shrink=0.7)
plt.tight_layout()
plt.savefig(f"{FIGDIR}/06_traffic_rights_heatmap.png", dpi=150)
plt.close()

# cruce clave: tramos factibles por operador segun derechos de trafico
leg_country = legs.merge(airports[["iata", "country"]], left_on="origin", right_on="iata") \
                   .rename(columns={"country": "pais_origen"}).drop(columns="iata") \
                   .merge(airports[["iata", "country"]], left_on="dest", right_on="iata") \
                   .rename(columns={"country": "pais_destino"}).drop(columns="iata")

rights_map = rights.set_index(["operator", "country"]).allowed.to_dict()
resumen_factibles = []
for op in fleet.operator.unique():
    factible = leg_country.apply(
        lambda r: rights_map.get((op, r.pais_origen), 0) == 1 and rights_map.get((op, r.pais_destino), 0) == 1,
        axis=1,
    )
    resumen_factibles.append({"operator": op, "tramos_factibles": factible.sum(),
                               "tramos_totales": len(leg_country),
                               "pct_factible": round(100 * factible.mean(), 1)})
    leg_country[f"factible_{op}"] = factible

df_factibles = pd.DataFrame(resumen_factibles)
print("\nTramos del catalogo factibles por operador (segun derechos de trafico, sin considerar interchange):")
print(df_factibles)
df_factibles.to_csv(f"{OUTDIR}/tramos_factibles_por_operador.csv", index=False)
leg_country.to_csv(f"{OUTDIR}/legs_con_factibilidad_por_operador.csv", index=False)

# ---------------------------------------------------------------------------
print("\n" + "=" * 78)
print("5. MAINTENANCE")
print("=" * 78)

maint["duracion_h"] = (maint.end_datetime - maint.start_datetime).dt.total_seconds() / 3600
print(maint[["aircraft_id", "airport", "start_datetime", "end_datetime", "duracion_h"]])
print("\nDistribucion duracion (h):")
print(maint.duracion_h.describe())
fuera_rango = maint[(maint.duracion_h < 6) | (maint.duracion_h > 12)]
print(f"\nVentanas fuera del rango declarado [6,12] h: {len(fuera_rango)}")
if len(fuera_rango):
    print(fuera_rango)

print("\nAeropuerto de mantenimiento:")
print(maint.airport.value_counts())

maint["h_inicio_semana"] = (maint.start_datetime - WEEK_START).dt.total_seconds() / 3600
maint["h_fin_semana"] = (maint.end_datetime - WEEK_START).dt.total_seconds() / 3600
fuera_semana = maint[(maint.h_inicio_semana < 0) | (maint.h_fin_semana > 168)]
print(f"\nVentanas fuera de la semana ciclica [0,168] h: {len(fuera_semana)}")

maint_sorted = maint.sort_values("h_inicio_semana")
fig, ax = plt.subplots(figsize=(10, 6))
colors_map = {"MIA": "#4C72B0", "GRU": "#C44E52"}
for i, row in enumerate(maint_sorted.itertuples()):
    ax.barh(i, row.h_fin_semana - row.h_inicio_semana, left=row.h_inicio_semana,
            color=colors_map.get(row.airport, "#999999"))
ax.set_yticks(range(len(maint_sorted)))
ax.set_yticklabels(maint_sorted.aircraft_id)
for d in range(0, 8):
    ax.axvline(d * 24, color="lightgray", linewidth=0.7, zorder=0)
ax.set_xlabel("horas desde inicio de semana (lunes 00:00 UTC)")
ax.set_title("Ventanas de mantenimiento por avion durante la semana")
ax.set_xlim(0, 168)
handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in colors_map.values()]
ax.legend(handles, colors_map.keys(), title="Aeropuerto", loc="upper right")
plt.tight_layout()
plt.savefig(f"{FIGDIR}/07_maintenance_gantt.png", dpi=150)
plt.close()

print("\nListo. Graficos en ./figuras_operacional/  |  tablas en ./outputs_operacional/")
