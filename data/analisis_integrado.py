"""
Analisis integrado (operacional + economico) 
Cruza los hallazgos
"""

import os, math
import yaml
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

pd.set_option("display.max_columns", None)
pd.set_option("display.width", 140)

FIGDIR = "figuras_integrado"
OUTDIR = "outputs_integrado"
os.makedirs(FIGDIR, exist_ok=True)
os.makedirs(OUTDIR, exist_ok=True)

fleet = pd.read_csv("fleet.csv")
legs = pd.read_csv("legs_catalog.csv")
airports = pd.read_csv("airports.csv")
rights = pd.read_csv("traffic_rights.csv")
maint = pd.read_csv("maintenance.csv", parse_dates=["start_datetime", "end_datetime"])
cost = pd.read_csv("cost_params.csv")
dweek = pd.read_csv("demand_weekly.csv")
dday = pd.read_csv("demand_daily.csv")
fees = pd.read_csv("landing_fees.csv")
interchange = pd.read_csv("interchange_airports.csv")
with open("ops_rules.yaml", "r", encoding="utf-8") as f:
    rules = yaml.safe_load(f)

HUB = rules["hub"]
WEEK_START = pd.Timestamp(rules["week_start"])
MAX_BLOCK = rules["max_continuous_block_hours"]
DIAS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

fuel_burn = cost.loc[cost.param == "fuel_burn_gal_per_hour", "value"].iloc[0]
fuel_price = cost.loc[cost.param == "fuel_price_usd_per_gal", "value"].iloc[0]
fuel_cost_hr = fuel_burn * fuel_price
ex_fuel = cost[cost.param == "ex_fuel_usd_per_block_hour"].set_index("operator").value
handling = cost[cost.param == "handling_usd_per_ton"].set_index("operator").value
costo_hora_op = (ex_fuel + fuel_cost_hr).rename("costo_hora_usd")
payload_prom_op = fleet.groupby("operator").payload_tons.mean().rename("payload_prom")

rights_map = rights.set_index(["operator", "country"]).allowed.to_dict()
apc = airports.set_index("iata")

print("=" * 78)
print("A. RENTABILIDAD PRELIMINAR DE TRAMOS DIRECTOS (demanda x oferta)")
print("=" * 78)
print("""Supuesto (preliminar, para ranking relativo, NO costo real de itinerario):
se asume que se dedica capacidad suficiente para mover toda la tons_week de
la OD en tramos directos, usando el operador FACTIBLE mas barato por hora de
bloque. n_vuelos = techo(tons_week / payload_promedio del operador). No
considera reposicionamiento, ocupacion parcial real ni interchange.
""")

legs_idx = legs.set_index(["origin", "dest"])[["block_hours", "distance_km"]]

filas = []
for r in dweek.itertuples():
    if (r.origin, r.dest) not in legs_idx.index:
        continue  # ya se reporto en notas_datos_economicos.md (sin tramo directo)
    bh = legs_idx.loc[(r.origin, r.dest), "block_hours"]
    pais_o = apc.loc[r.origin, "country"]
    pais_d = apc.loc[r.dest, "country"]
    factibles = [op for op in ["AND", "BRA", "PAC", "SUR"]
                 if rights_map.get((op, pais_o), 0) == 1 and rights_map.get((op, pais_d), 0) == 1]
    if not factibles:
        continue
    op_barato = costo_hora_op.loc[factibles].idxmin()
    n_vuelos = math.ceil(r.tons_week / payload_prom_op.loc[op_barato])
    fee_dest = fees.set_index("airport").loc[r.dest, "fee_usd"]
    costo = n_vuelos * (bh * costo_hora_op.loc[op_barato] + fee_dest) + r.tons_week * handling.loc[op_barato]
    ingreso = r.tons_week * 1000 * r.tariff_usd_per_kg
    margen = ingreso - costo
    filas.append(dict(origin=r.origin, dest=r.dest, region=r.region, tons_week=r.tons_week,
                       block_hours=bh, operador_mas_barato_factible=op_barato, n_vuelos_est=n_vuelos,
                       ingreso_usd=ingreso, costo_usd=costo, margen_usd=margen,
                       margen_pct=100 * margen / ingreso if ingreso else np.nan))

rent = pd.DataFrame(filas).sort_values("margen_usd", ascending=False)
print(f"Tramos directos con demanda evaluados: {len(rent)} de 40")
print("\nTop 8 mas rentables (margen USD/semana estimado):")
print(rent.head(8)[["origin", "dest", "region", "tons_week", "operador_mas_barato_factible",
                     "ingreso_usd", "costo_usd", "margen_usd", "margen_pct"]].to_string(index=False))
print("\nBottom 8 (menor margen, revisar si conviene servir):")
print(rent.tail(8)[["origin", "dest", "region", "tons_week", "operador_mas_barato_factible",
                     "ingreso_usd", "costo_usd", "margen_usd", "margen_pct"]].to_string(index=False))
neg = rent[rent.margen_usd < 0]
print(f"\nRutas con margen ESTIMADO negativo: {len(neg)} de {len(rent)}")
if len(neg):
    print(neg[["origin", "dest", "tons_week", "margen_usd", "margen_pct"]].to_string(index=False))
rent.to_csv(f"{OUTDIR}/rentabilidad_preliminar_por_ruta.csv", index=False)

fig, ax = plt.subplots(figsize=(9, 8))
r15 = pd.concat([rent.head(8), rent.tail(7)])
colors = ["#55A868" if v >= 0 else "#C44E52" for v in r15.margen_usd]
labels = r15.origin + "-" + r15.dest
ax.barh(labels[::-1], r15.margen_usd[::-1] / 1000, color=colors[::-1])
ax.axvline(0, color="black", linewidth=0.8)
ax.set_xlabel("margen estimado (miles USD/semana)")
ax.set_title("Margen preliminar estimado por ruta directa (top 8 y bottom 7)")
plt.tight_layout()
plt.savefig(f"{FIGDIR}/01_margen_por_ruta.png", dpi=150)
plt.close()

print("\n" + "=" * 78)
print("B. OPERADOR MAS BARATO (PAC) VS. SU RESTRICCION DE DERECHOS")
print("=" * 78)
paises_restringidos_pac = rights[(rights.operator == "PAC") & (rights.allowed == 0)].country.tolist()
print(f"PAC (mas barato, {costo_hora_op['PAC']:.0f} USD/h) no tiene derechos en: {paises_restringidos_pac}")
ods_afectadas = dweek[dweek.apply(
    lambda r: apc.loc[r.origin, "country"] in paises_restringidos_pac or apc.loc[r.dest, "country"] in paises_restringidos_pac,
    axis=1)]
print(f"\nODs de demanda que tocan esos paises (PAC no puede servirlas): {len(ods_afectadas)}")
print(ods_afectadas[["origin", "dest", "region", "tons_week", "tariff_usd_per_kg"]].to_string(index=False))
print(f"Toneladas/semana de demanda que PAC no puede servir por derechos: {ods_afectadas.tons_week.sum():.1f} t "
      f"({100*ods_afectadas.tons_week.sum()/dweek.tons_week.sum():.1f}% de la demanda total)")

print("\n" + "=" * 78)
print("C. TRAMOS QUE EXCEDEN max_continuous_block_hours vs. DEMANDA DIRECTA")
print("=" * 78)
excede = legs[legs.block_hours > MAX_BLOCK]
demanda_directa_ods = set(zip(dweek.origin, dweek.dest))
for r in excede.itertuples():
    tocado = (r.origin, r.dest) in demanda_directa_ods
    print(f"  {r.origin}-{r.dest} ({r.block_hours} h): "
          f"{'SI tiene demanda directa -> revisar con urgencia' if tocado else 'NO tiene demanda directa -> bajo impacto si se excluye del set programable'}")

print("\n" + "=" * 78)
print("D. MANTENIMIENTO vs. DIA DE MAYOR DEMANDA")
print("=" * 78)
tot_por_dia = dday[DIAS].sum()
dia_pico = tot_por_dia.idxmax()
print(f"Dia de mayor demanda total: {dia_pico} ({tot_por_dia[dia_pico]:.0f} t)")
maint["dow"] = maint.start_datetime.dt.dayofweek  # 0=lunes
dow_map = dict(zip(range(7), DIAS))
maint["dia_semana"] = maint.dow.map(dow_map)
print("\nMantenciones por dia de la semana (dia de INICIO de la ventana):")
print(maint.dia_semana.value_counts().reindex(DIAS).fillna(0).astype(int))
en_pico = maint[maint.dia_semana == dia_pico]
print(f"\nAviones con mantenimiento que INICIA el dia de mayor demanda ({dia_pico}): {len(en_pico)}")
if len(en_pico):
    print(en_pico[["aircraft_id", "airport", "start_datetime", "end_datetime"]].to_string(index=False))

print("\n" + "=" * 78)
print("E. ORDEN DE MAGNITUD: CAPACIDAD DE FLOTA VS. DEMANDA TOTAL")
print("=" * 78)
demanda_total = dweek.tons_week.sum()
payload_total_flota = fleet.payload_tons.sum()
vuelos_prom_necesarios_por_avion = (demanda_total / payload_total_flota) * (1)  # vuelos totales / 19 aviones ya implicito
print(f"Demanda techo total: {demanda_total:.0f} t/semana")
print(f"Payload total de la flota (1 vuelo c/u): {payload_total_flota:.0f} t")
print(f"=> Si se repartiera 1 vez, se necesitarian ~{demanda_total/payload_total_flota:.1f} 'vueltas completas' de "
      f"toda la flota para cubrir el 100% de la demanda techo, o promedio "
      f"~{demanda_total/payload_total_flota:.1f} vuelos con carga plena por avion en la semana.")
print("(Estimacion gruesa, ignora reposicionamiento, ocupacion parcial y conectividad real del grafo; "
      "solo sirve como chequeo de orden de magnitud de si el problema es mas de capacidad o mas de "
      "conectividad/derechos/rotacion).")

print("\nListo. Graficos en ./figuras_integrado/  |  tablas en ./outputs_integrado/")
