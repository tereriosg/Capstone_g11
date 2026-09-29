"""
Analisis exploratorio de datos economicos 
Datasets: cost_params, demand_weekly, demand_daily, landing_fees, interchange_airports
"""

import os
import yaml
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

pd.set_option("display.max_columns", None)
pd.set_option("display.width", 140)

FIGDIR = "figuras_economico"
OUTDIR = "outputs_economico"
os.makedirs(FIGDIR, exist_ok=True)
os.makedirs(OUTDIR, exist_ok=True)

cost = pd.read_csv("cost_params.csv")
dweek = pd.read_csv("demand_weekly.csv")
dday = pd.read_csv("demand_daily.csv")
fees = pd.read_csv("landing_fees.csv")
interchange = pd.read_csv("interchange_airports.csv")
legs = pd.read_csv("legs_catalog.csv")
airports = pd.read_csv("airports.csv")
with open("ops_rules.yaml", "r", encoding="utf-8") as f:
    rules = yaml.safe_load(f)

DIAS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

# ---------------------------------------------------------------------------
print("=" * 78)
print("1. COST_PARAMS")
print("=" * 78)
print(cost)

fuel_burn = cost.loc[cost.param == "fuel_burn_gal_per_hour", "value"].iloc[0]
fuel_price = cost.loc[cost.param == "fuel_price_usd_per_gal", "value"].iloc[0]
fuel_cost_hr = fuel_burn * fuel_price
print(f"\nCosto de combustible por hora de bloque (toda la flota): "
      f"{fuel_burn} gal/h x {fuel_price} USD/gal = {fuel_cost_hr:.1f} USD/h")

ex_fuel = cost[cost.param == "ex_fuel_usd_per_block_hour"].set_index("operator").value
handling = cost[cost.param == "handling_usd_per_ton"].set_index("operator").value
resumen_op = pd.DataFrame({
    "ex_fuel_usd_h": ex_fuel,
    "handling_usd_ton": handling,
})
resumen_op["costo_total_usd_por_hora_bloque"] = resumen_op.ex_fuel_usd_h + fuel_cost_hr
resumen_op = resumen_op.sort_values("costo_total_usd_por_hora_bloque")
print("\nCosto por hora de bloque y handling, por operador:")
print(resumen_op)
resumen_op.to_csv(f"{OUTDIR}/costo_por_operador.csv")

# chequeo cruzado con ops_rules.fuel_capacity
fc = rules["fuel_capacity"]
reserva_gal = fc["reserve_hours"] * fuel_burn
horas_utiles = (fc["max_fuel_at_max_payload_gal"] - reserva_gal) / fuel_burn
print(f"\nChequeo cruzado con ops_rules.fuel_capacity:")
print(f"  reserva = {fc['reserve_hours']} h x {fuel_burn} gal/h = {reserva_gal:.0f} gal")
print(f"  combustible util a payload max = {fc['max_fuel_at_max_payload_gal']} - {reserva_gal:.0f} = "
      f"{fc['max_fuel_at_max_payload_gal']-reserva_gal:.0f} gal")
print(f"  horas de vuelo resultantes = {horas_utiles:.2f} h  "
      f"(ops_rules.max_continuous_block_hours = {rules['max_continuous_block_hours']} h) -> "
      f"{'CONSISTENTE' if abs(horas_utiles-rules['max_continuous_block_hours'])<0.1 else 'REVISAR'}")

fig, axes = plt.subplots(1, 2, figsize=(11, 4))
resumen_op["costo_total_usd_por_hora_bloque"].plot(kind="bar", ax=axes[0], color="#C44E52")
axes[0].set_title("Costo total por hora de bloque (fuel+ex-fuel), por operador")
axes[0].set_ylabel("USD/h")
resumen_op["handling_usd_ton"].plot(kind="bar", ax=axes[1], color="#4C72B0")
axes[1].set_title("Costo de handling por tonelada, por operador")
axes[1].set_ylabel("USD/t")
plt.tight_layout()
plt.savefig(f"{FIGDIR}/01_costos_por_operador.png", dpi=150)
plt.close()

# ---------------------------------------------------------------------------
print("\n" + "=" * 78)
print("2. DEMAND_WEEKLY (57 ODs)")
print("=" * 78)

print(dweek.describe(include="all"))
print("\nODs por region comercial:")
print(dweek.region.value_counts())

dweek["revenue_potencial_usd"] = dweek.tons_week * 1000 * dweek.tariff_usd_per_kg
por_region = dweek.groupby("region").agg(
    n_ods=("origin", "count"),
    tons_week_total=("tons_week", "sum"),
    tariff_prom=("tariff_usd_per_kg", "mean"),
    revenue_potencial_usd=("revenue_potencial_usd", "sum"),
    ods_con_compromiso=("min_weekly_freq", lambda s: (s > 0).sum()),
).sort_values("revenue_potencial_usd", ascending=False)
print("\nResumen por region comercial:")
print(por_region)
por_region.to_csv(f"{OUTDIR}/demanda_por_region.csv")

print(f"\nIngreso potencial total (si se sirve el 100% de la demanda techo): "
      f"${dweek.revenue_potencial_usd.sum():,.0f} USD/semana")
print(f"ODs con compromiso de frecuencia minima (min_weekly_freq>0): "
      f"{(dweek.min_weekly_freq>0).sum()} de {len(dweek)}")

# cruce con legs_catalog: OD con tramo directo vs solo via conexion
directos = set(zip(legs.origin, legs.dest))
dweek["tiene_tramo_directo"] = dweek.apply(lambda r: (r.origin, r.dest) in directos, axis=1)
print(f"\nODs de demanda CON tramo directo en legs_catalog: {dweek.tiene_tramo_directo.sum()}")
print(f"ODs de demanda SIN tramo directo (solo via conexion): {(~dweek.tiene_tramo_directo).sum()}")
sin_directo = dweek[~dweek.tiene_tramo_directo][["origin", "dest", "region", "tons_week", "tariff_usd_per_kg", "min_weekly_freq"]]
print(sin_directo.to_string(index=False))
dweek.to_csv(f"{OUTDIR}/demanda_semanal_enriquecida.csv", index=False)

fig, ax = plt.subplots(figsize=(8, 5))
ax.hist(dweek.tons_week, bins=25, color="#55A868", edgecolor="white")
ax.set_title("Distribucion de tons_week por OD (demanda_weekly)")
ax.set_xlabel("toneladas / semana")
ax.set_ylabel("N de ODs")
plt.tight_layout()
plt.savefig(f"{FIGDIR}/02_demanda_tons_week_hist.png", dpi=150)
plt.close()

fig, ax = plt.subplots(figsize=(7, 5))
colors = {"NB": "#4C72B0", "NAM": "#C44E52", "EUR": "#55A868", "DOM": "#8172B2"}
for reg, sub in dweek.groupby("region"):
    ax.scatter(sub.tons_week, sub.tariff_usd_per_kg, label=reg, alpha=0.75, color=colors.get(reg))
ax.set_xlabel("tons_week")
ax.set_ylabel("tariff_usd_per_kg")
ax.set_title("Volumen vs. tarifa por OD, coloreado por region comercial")
ax.legend(title="region")
plt.tight_layout()
plt.savefig(f"{FIGDIR}/03_tons_vs_tariff.png", dpi=150)
plt.close()

# ---------------------------------------------------------------------------
print("\n" + "=" * 78)
print("3. DEMAND_DAILY")
print("=" * 78)

tot_por_dia = dday[DIAS].sum()
print("Toneladas totales por dia (todas las ODs):")
print(tot_por_dia)

# consistencia con demand_weekly
chk = dday.copy()
chk["suma_diaria"] = chk[DIAS].sum(axis=1)
chk = chk.merge(dweek[["origin", "dest", "tons_week"]], on=["origin", "dest"], how="left")
chk["diff"] = chk.suma_diaria - chk.tons_week
print("\nChequeo suma(mon..sun) vs tons_week (deberia ser ~0):")
print(chk["diff"].describe())
inconsist = chk[chk["diff"].abs() > 0.5]
print(f"\nODs con diferencia > 0.5 t entre suma diaria y tons_week: {len(inconsist)}")
if len(inconsist):
    print(inconsist[["origin", "dest", "suma_diaria", "tons_week", "diff"]].to_string(index=False))
chk.to_csv(f"{OUTDIR}/chequeo_demanda_diaria_vs_semanal.csv", index=False)

# patron semanal: dias con servicio (>0) por OD
dday["dias_activos"] = (dday[DIAS] > 0).sum(axis=1)
print("\nDistribucion de N de dias activos por OD (de 7):")
print(dday.dias_activos.value_counts().sort_index())

fig, ax = plt.subplots(figsize=(7, 4.5))
ax.bar(DIAS, tot_por_dia.values, color="#4C72B0")
ax.set_title("Demanda total por dia de la semana (todas las ODs)")
ax.set_ylabel("toneladas")
plt.tight_layout()
plt.savefig(f"{FIGDIR}/04_demanda_por_dia_semana.png", dpi=150)
plt.close()

fig, ax = plt.subplots(figsize=(7, 4.5))
ax.hist(dday.dias_activos, bins=range(1, 9), align="left", color="#8172B2", edgecolor="white")
ax.set_title("N de dias con demanda > 0, por OD")
ax.set_xlabel("dias activos de 7")
ax.set_ylabel("N de ODs")
plt.tight_layout()
plt.savefig(f"{FIGDIR}/05_dias_activos_hist.png", dpi=150)
plt.close()

# ---------------------------------------------------------------------------
print("\n" + "=" * 78)
print("4. LANDING_FEES")
print("=" * 78)

print(fees.fee_usd.describe())
print("\nMas baratos:")
print(fees.sort_values("fee_usd").head(5).to_string(index=False))
print("\nMas caros:")
print(fees.sort_values("fee_usd", ascending=False).head(5).to_string(index=False))

tech_stops = set(rules["technical_stop_airports"])
fees["es_escala_tecnica"] = fees.airport.isin(tech_stops)
print("\nTarifa promedio: escalas tecnicas vs resto:")
print(fees.groupby("es_escala_tecnica").fee_usd.agg(["mean", "count"]))

fig, ax = plt.subplots(figsize=(11, 4.5))
fees_sorted = fees.sort_values("fee_usd")
colors_fee = ["#C44E52" if t else "#4C72B0" for t in fees_sorted.es_escala_tecnica]
ax.bar(fees_sorted.airport, fees_sorted.fee_usd, color=colors_fee)
ax.set_title("Tasa de aterrizaje por aeropuerto (rojo = escala tecnica)")
ax.set_ylabel("USD")
plt.xticks(rotation=90, fontsize=7)
plt.tight_layout()
plt.savefig(f"{FIGDIR}/06_landing_fees_bar.png", dpi=150)
plt.close()

# ---------------------------------------------------------------------------
print("\n" + "=" * 78)
print("5. INTERCHANGE_AIRPORTS")
print("=" * 78)

ops = ["AND", "BRA", "PAC", "SUR"]
print("Aeropuertos habilitados por operador:")
print(interchange[ops].sum())

interchange["n_operadores_habilitados"] = interchange[ops].sum(axis=1)
print("\nDistribucion de N de operadores habilitados por aeropuerto:")
print(interchange.n_operadores_habilitados.value_counts().sort_index())

# pares de operadores que comparten al menos un aeropuerto de interchange
print("\nN de aeropuertos donde CADA PAR de operadores puede hacer interchange:")
for i, a in enumerate(ops):
    for b in ops[i+1:]:
        n = ((interchange[a] == 1) & (interchange[b] == 1)).sum()
        print(f"  {a}-{b}: {n}")

interchange.to_csv(f"{OUTDIR}/interchange_resumen.csv", index=False)

fig, ax = plt.subplots(figsize=(10, 5))
im = ax.imshow(interchange[ops].T.values, cmap="Greens", aspect="auto", vmin=0, vmax=1)
ax.set_yticks(range(len(ops)))
ax.set_yticklabels(ops)
ax.set_xticks(range(len(interchange)))
ax.set_xticklabels(interchange.airport, rotation=90, fontsize=7)
ax.set_title("Aeropuertos habilitados para interchange, por operador")
plt.tight_layout()
plt.savefig(f"{FIGDIR}/07_interchange_heatmap.png", dpi=150)
plt.close()

print("\nListo. Graficos en ./figuras_economico/  |  tablas en ./outputs_economico/")
