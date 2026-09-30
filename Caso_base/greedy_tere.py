from red import preparar_red, tiempo_tierra
from datos import ventanas_aviones, demanda_directa, manipulacion
import math
import networkx as nx
import pandas as pd
from pathlib import Path

### Cargar todo lo preparado ###

d, validos, mapas, regreso = preparar_red()
aviones = ventanas_aviones(d)
demanda, tarifa = demanda_directa(d, validos)
manip = manipulacion(d)
reglas = d["reglas"]


### Funciones que voy a necesitar ###

# Obtiene el día de despegue a partir de el tiempo de salida
def dia_despegue(t):                     
    return int(t // 24) % 7


# Obtiene el margen esperado del tramo
def margen_tramo(origen, destino, salida, avion, d_pendiente):     
    operador = avion["operador"]
    ton_esperadas = min(avion["capacidad"], d_pendiente.get((origen, destino, dia_despegue(salida)), 0))
    ingreso = (tarifa.get((origen, destino), 0) - manip[operador]) * ton_esperadas
    return ingreso - mapas[operador][origen][destino]["costo"]


# Formato chileno: punto para miles, coma para decimales (5.037.460 · 78,38 %)
def fmt(x, dec=0):
    return f"{x:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")

def pct(x, dec=2):
    return fmt(100 * x, dec) + " %"


### Desarrollo de la heurística ###

# Fase 1: ruteo #

demanda_pendiente = dict(demanda)
lista_final = []

for avion in aviones:
    operador = avion["operador"]
    mapa = mapas[operador]
    regreso_base = regreso[(operador, avion["base"])]
    aeropuerto, h_salida = avion["base"], avion["ini"]

    # Revisar: 
    # print(avion["id"], operador, aeropuerto, round(h_salida, 2), "→ fin", round(avion["fin"], 2))
    
    while True:
        opciones = []

        for destino in mapa.successors(aeropuerto):

            # Primero para un tramo simple
            llegada = h_salida + mapa[aeropuerto][destino]["horas"]
            # Aca la regla 4 
            if llegada + tiempo_tierra(destino, reglas) + regreso_base.get(destino, math.inf) > avion["fin"]:
                # El punto get ve que no vaya a aeropuertos sin vuelta
                continue
            # R5 con la funcion de antes
            margen = margen_tramo(aeropuerto, destino, h_salida, avion, demanda_pendiente)
            # Acá va incluido el criterio de desempate
            opciones.append(([(aeropuerto, destino, h_salida, llegada)], margen, llegada - h_salida))

            #Ahora para un tramo doble
            salida2 = llegada + tiempo_tierra(destino, reglas)

            #Todas las opciones
            for destino2 in mapa.successors(destino):
                llegada2 = salida2 + mapa[destino][destino2]["horas"]
                if llegada2 + tiempo_tierra(destino2, reglas) + regreso_base.get(destino2, math.inf) > avion["fin"]:
                    continue
                margen2 = margen_tramo(destino, destino2, salida2, avion, demanda_pendiente)
                opciones.append(([(aeropuerto, destino, h_salida, llegada), (destino, destino2, salida2, llegada2)],
                                 margen + margen2, llegada2 - h_salida))

        # R9 
        if not opciones:
            break

        # R6 elegir el mejor puntaje
        tramos, puntaje, duracion = max(opciones, key=lambda o: (o[1], -o[2]))

        # R8: si nada es rentable, esperar en la base o acercarse a ella
        if puntaje <= 0:
            if aeropuerto == avion["base"]:
                h_salida = (h_salida // 24 + 1) * 24
                if h_salida > avion["fin"]:
                    break
                continue
            camino = nx.shortest_path(mapa, aeropuerto, avion["base"], weight="horas")
            siguiente = camino[1]
            tramos = [(aeropuerto, siguiente, h_salida, h_salida + mapa[aeropuerto][siguiente]["horas"])]

        # R7 volar y actualizar la demanda pendiente
        for (ori, des, sal, lleg) in tramos:
            lista_final.append({"avion": avion["id"], "origen": ori, "destino": des,
                                "salida": sal, "llegada": lleg})
            clave = (ori, des, dia_despegue(sal))
            if clave in demanda_pendiente:
                demanda_pendiente[clave] = max(0, demanda_pendiente[clave] - avion["capacidad"])

        # Actualizar el estado del avión: dónde queda y cuándo está listo de nuevo
        aeropuerto = tramos[-1][1]
        h_salida = tramos[-1][3] + tiempo_tierra(aeropuerto, reglas)

    # R9: cierre, si el avión no quedó en su base, vuelve por el camino más corto
    if aeropuerto != avion["base"]:
        camino = nx.shortest_path(mapa, aeropuerto, avion["base"], weight="horas")
        for ori, des in zip(camino[:-1], camino[1:]):
            lleg = h_salida + mapa[ori][des]["horas"]
            lista_final.append({"avion": avion["id"], "origen": ori, "destino": des,
                                "salida": h_salida, "llegada": lleg})
            h_salida = lleg + tiempo_tierra(des, reglas)

# Resultado de la Fase 1: itinerario de cada avión (una fila por vuelo)
info = {a["id"]: a for a in aviones}
itinerarios = pd.DataFrame(lista_final)
itinerarios["operador"] = itinerarios["avion"].map(lambda a: info[a]["operador"])
itinerarios["capacidad"] = itinerarios["avion"].map(lambda a: info[a]["capacidad"])
itinerarios["horas"] = itinerarios["llegada"] - itinerarios["salida"]
itinerarios["dia"] = itinerarios["salida"].map(dia_despegue)
itinerarios = itinerarios[["avion", "operador", "capacidad", "origen", "destino",
                           "salida", "llegada", "horas", "dia"]]

carpeta = Path(__file__).resolve().parent / "resultados"
carpeta.mkdir(exist_ok=True)
itinerarios.to_csv(carpeta / "fase1_itinerarios.csv", index=False)


# Fase 2: carga #

# demanda real, empieza completa
demanda_real = dict(demanda)
# R10: orden de salida
vuelos = itinerarios.sort_values("salida").reset_index(drop=True)

# R11: cada vuelo lleva lo que puede de la demanda real pendiente de su ruta ese día
cargas = []
for _, v in vuelos.iterrows():
    clave = (v["origen"], v["destino"], v["dia"])
    carga = min(v["capacidad"], demanda_real.get(clave, 0))
    if clave in demanda_real:
        demanda_real[clave] -= carga
    cargas.append(carga)
vuelos["carga"] = cargas

# Economía de cada vuelo (mismos componentes que margen_tramo, ahora con la carga real)
vuelos["ingreso"] = [tarifa.get((o, x), 0) * c
                     for o, x, c in zip(vuelos["origen"], vuelos["destino"], vuelos["carga"])]
vuelos["costo_manip"] = [manip[op] * c for op, c in zip(vuelos["operador"], vuelos["carga"])]
vuelos["costo_vuelo"] = [mapas[op][o][x]["costo"]
                         for op, o, x in zip(vuelos["operador"], vuelos["origen"], vuelos["destino"])]
vuelos["margen"] = vuelos["ingreso"] - vuelos["costo_manip"] - vuelos["costo_vuelo"]

vuelos.to_csv(carpeta / "fase2_vuelos_con_carga.csv", index=False)


### Comprobación ###

if __name__ == "__main__":

    # Fase 1: rutas
    sin_vuelos = [a["id"] for a in aviones if a["id"] not in set(itinerarios["avion"])]
    print(f"FASE 1: {len(itinerarios)} vuelos en {itinerarios['avion'].nunique()} aviones")
    print("Aviones sin vuelos:", ", ".join(sin_vuelos) or "ninguno")

    resumen = itinerarios.groupby("avion", sort=False).agg(
        vuelos=("horas", "size"),
        horas_vuelo=("horas", "sum"),
        termina_en=("destino", "last"),
        llegada_final=("llegada", "last"),
    )
    resumen["fin_ventana"] = resumen.index.map(lambda a: info[a]["fin"])
    resumen["ok"] = [(t == info[a]["base"]) and (l <= f)
                     for a, t, l, f in zip(resumen.index, resumen["termina_en"],
                                           resumen["llegada_final"], resumen["fin_ventana"])]
    print(resumen.to_string(float_format=lambda x: fmt(x, 1)))
    print("Todos vuelven a su base a tiempo:", resumen["ok"].all())

    # Fase 2: KPIs (mismo orden que la tabla del grupo; ↳ = variante o descomposición)
    sem = d["demanda_sem"]
    t_total = sem["tons_week"].sum()                                    # todas las rutas
    t_directa = sum(demanda.values())                                   # rutas con tramo directo
    usd_total = (sem["tons_week"] * sem["tariff_usd_per_kg"] * 1000).sum()
    usd_directa = sum(t * tarifa[(o, x)] for (o, x, _), t in demanda.items())
    carga = vuelos["carga"].sum()
    ingreso = vuelos["ingreso"].sum()
    horas = vuelos["horas"].sum()
    repos = vuelos[vuelos["carga"] == 0]

    frec = sem[sem["min_weekly_freq"] > 0]
    n_vuelos_ruta = vuelos.groupby(["origen", "destino"]).size()
    volados = [n_vuelos_ruta.get((o, x), 0) for o, x in zip(frec["origin"], frec["dest"])]
    rutas_ok = sum(n >= m for n, m in zip(volados, frec["min_weekly_freq"]))
    vuelos_cubiertos = sum(min(n, m) for n, m in zip(volados, frec["min_weekly_freq"]))
    h_disponibles = sum(a["fin"] - a["ini"] for a in aviones)

    kpis = [
        ("Margen neto semanal", f"USD {fmt(vuelos['margen'].sum())}"),
        ("↳ Ingreso", f"USD {fmt(ingreso)}"),
        ("↳ Costo de manipulación", f"USD {fmt(vuelos['costo_manip'].sum())}"),
        ("↳ Costo de vuelos (horas + tasas)", f"USD {fmt(vuelos['costo_vuelo'].sum())}"),
        (f"Demanda atendida (t, sobre total {fmt(t_total, 1)} t)", f"{pct(carga / t_total)}"),
        (f"↳ sobre demanda directa ({fmt(t_directa, 1)} t)", f"{pct(carga / t_directa)}"),
        ("↳ en USD, sobre ingreso potencial total", f"{pct(ingreso / usd_total)}"),
        ("↳ en USD, sobre ingreso potencial directo", f"{pct(ingreso / usd_directa)}"),
        ("↳ Toneladas transportadas", f"{fmt(carga, 1)} t"),
        ("↳ Demanda directa no atendida", f"{fmt(t_directa - carga, 1)} t"),
        ("↳ Demanda sin vuelo directo (excluida)", f"{fmt(t_total - t_directa, 1)} t"),
        ("Factor de ocupación (t / capacidad)", f"{pct(carga / vuelos['capacidad'].sum())}"),
        ("↳ ponderado por horas", f"{pct((vuelos['carga'] * vuelos['horas']).sum() / (vuelos['capacidad'] * vuelos['horas']).sum())}"),
        ("↳ solo vuelos con carga", f"{pct(carga / vuelos.loc[vuelos['carga'] > 0, 'capacidad'].sum())}"),
        ("Vuelos totales", f"{len(vuelos)}"),
        ("Vuelos de reposicionamiento (0 t)", f"{len(repos)}"),
        ("↳ en tramos sin demanda directa", f"{sum((o, x) not in tarifa for o, x in zip(repos['origen'], repos['destino']))}"),
        ("↳ tramo más repetido", "{}→{} ({})".format(*repos.groupby(["origen", "destino"]).size().idxmax(),
                                                     repos.groupby(["origen", "destino"]).size().max())),
        ("Proporción de reposicionamiento (vuelos)", f"{pct(len(repos) / len(vuelos))}"),
        ("↳ en horas de vuelo", f"{pct(repos['horas'].sum() / horas)}"),
        (f"Cumplimiento de frecuencias (rutas, {rutas_ok} de {len(frec)})", f"{pct(rutas_ok / len(frec))}"),
        (f"↳ vuelos cubiertos ({vuelos_cubiertos} de {frec['min_weekly_freq'].sum()})", f"{pct(vuelos_cubiertos / frec['min_weekly_freq'].sum())}"),
        (f"Utilización de flota (horas / {len(aviones)} × 168)", f"{pct(horas / (len(aviones) * 168))}"),
        (f"↳ sobre horas disponibles ({fmt(h_disponibles)} h)", f"{pct(horas / h_disponibles)}"),
        ("↳ Aviones que vuelan", f"{vuelos['avion'].nunique()} de {len(aviones)}"),
    ]
    tabla_kpis = pd.DataFrame(kpis, columns=["Indicador", "Resultado"])
    tabla_kpis.to_csv(carpeta / "kpis_caso_base.csv", index=False)
    print("\nFASE 2: KPIs")
    ancho = tabla_kpis["Indicador"].str.len().max()
    for ind, res in kpis:
        print(f"  {ind:<{ancho}}  {res:>18}")


    # Coherencia: nunca sobre la capacidad ni sobre la demanda
    print()
    print("Carga ≤ capacidad en todos los vuelos:", (vuelos["carga"] <= vuelos["capacidad"]).all())
    print("Demanda pendiente nunca negativa:", min(demanda_real.values()) >= 0)
    print("Balance carga + pendiente = demanda:",
          abs(carga + sum(demanda_real.values()) - t_directa) < 1e-6)
