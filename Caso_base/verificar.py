"""Verificación independiente de una solución (R12).

Revisa un archivo de vuelos contra los datos originales de la carpeta data/,
sin usar la lógica con la que se construyó la solución. Sirve para el caso base
y para la solución del modelo, siempre que tenga estas columnas:

    avion, operador, capacidad, origen, destino, salida, llegada, horas, carga

`salida` y `llegada` van en horas desde el inicio de la semana (week_start en
ops_rules.yaml). El día de cada vuelo se calcula como int(salida // 24) % 7.

Uso:
    python verificar.py                                  # caso base
    python verificar.py ruta/a/vuelos.csv                # otra solución
    python verificar.py ruta/a/vuelos.csv --interchange  # no exige operador fijo
"""

import argparse
from pathlib import Path

import pandas as pd

from datos import cargar_datos

TOL = 1e-6
DIAS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
POR_DEFECTO = Path(__file__).resolve().parent / "resultados" / "fase2_vuelos_con_carga.csv"


def ventanas(d):
    """Ventana de cada avión: desde el fin de su mantención hasta el inicio de la siguiente (+168 h)."""
    inicio = pd.Timestamp(d["reglas"]["week_start"])
    m = d["mantencion"].copy()
    m["ini_mant"] = (m["start_datetime"] - inicio).dt.total_seconds() / 3600
    m["fin_mant"] = (m["end_datetime"] - inicio).dt.total_seconds() / 3600
    m = m.merge(d["flota"], on="aircraft_id")
    return {r.aircraft_id: {"operador": r.operator, "capacidad": r.payload_tons, "base": r.airport,
                            "ini": r.fin_mant, "fin": r.ini_mant + 168}
            for r in m.itertuples()}


def verificar(vuelos, d, interchange=False):
    reglas = d["reglas"]
    max_h = reglas["max_continuous_block_hours"]
    escalas = set(reglas["technical_stop_airports"])
    tat = lambda a: reglas["tat_minutes"]["technical_stop" if a in escalas else "full_in_full_out"] / 60

    horas_cat = d["tramos"].set_index(["origin", "dest"])["block_hours"]
    pais = d["aeropuertos"].set_index("iata")["country"]
    der = d["derechos"]
    derechos = set(zip(der.loc[der["allowed"] == 1, "operator"], der.loc[der["allowed"] == 1, "country"]))
    dem = d["demanda_dia"].melt(id_vars=["origin", "dest"], value_vars=DIAS, var_name="d", value_name="t")
    dem["dia"] = dem["d"].map(DIAS.index)
    dem = dem.set_index(["origin", "dest", "dia"])["t"]
    av = ventanas(d)

    chequeos = ["Tramo existe en el catálogo", "Horas del tramo = catálogo", f"Tramo ≤ {max_h} h",
                "Derechos de tráfico en origen y destino", "Operador del vuelo = operador del avión",
                "Capacidad del vuelo = capacidad del avión", "Continuidad (sale de donde llegó)",
                "Tiempo en tierra entre vuelos", "Parte en su base, dentro de la ventana",
                "Vuelve a su base antes del fin de la ventana", "Carga ≤ capacidad",
                "Carga por ruta-día ≤ demanda diaria"]
    malos = {c: [] for c in chequeos}

    for a, g in vuelos.sort_values("salida").groupby("avion"):
        r = av[a]
        g = g.reset_index(drop=True)
        if g.loc[0, "origen"] != r["base"] or g.loc[0, "salida"] < r["ini"] - TOL:
            malos["Parte en su base, dentro de la ventana"].append(f"{a}")
        if g["destino"].iloc[-1] != r["base"] or g["llegada"].iloc[-1] > r["fin"] + TOL:
            malos["Vuelve a su base antes del fin de la ventana"].append(f"{a}")

        for i, x in g.iterrows():
            v = f"{a} {x.origen}→{x.destino} t={x.salida:.2f}"
            if (x.origen, x.destino) not in horas_cat.index:
                malos["Tramo existe en el catálogo"].append(v)
                continue
            h = horas_cat[(x.origen, x.destino)]
            if abs(h - x.horas) > TOL or abs(x.llegada - x.salida - h) > TOL:
                malos["Horas del tramo = catálogo"].append(v)
            if h > max_h + TOL:
                malos[f"Tramo ≤ {max_h} h"].append(v)
            if (x.operador, pais[x.origen]) not in derechos or (x.operador, pais[x.destino]) not in derechos:
                malos["Derechos de tráfico en origen y destino"].append(v)
            if not interchange and x.operador != r["operador"]:
                malos["Operador del vuelo = operador del avión"].append(v)
            if x.capacidad != r["capacidad"]:
                malos["Capacidad del vuelo = capacidad del avión"].append(v)
            if x.carga > x.capacidad + TOL:
                malos["Carga ≤ capacidad"].append(v)
            if i > 0:
                p = g.loc[i - 1]
                if p.destino != x.origen:
                    malos["Continuidad (sale de donde llegó)"].append(v)
                if x.salida < p.llegada + tat(x.origen) - TOL:
                    malos["Tiempo en tierra entre vuelos"].append(v)

    vuelos = vuelos.assign(dia=(vuelos["salida"] // 24).astype(int) % 7)
    for (o, x, dia), c in vuelos.groupby(["origen", "destino", "dia"])["carga"].sum().items():
        if c > dem.get((o, x, dia), 0) + TOL:
            malos["Carga por ruta-día ≤ demanda diaria"].append(f"{o}→{x} día {dia}: {c:.1f} t")

    aviones_sin_ventana = set(vuelos["avion"]) - set(av)
    if aviones_sin_ventana:
        raise ValueError(f"Aviones que no están en fleet/maintenance: {aviones_sin_ventana}")
    return malos


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("archivo", nargs="?", default=POR_DEFECTO, type=Path)
    p.add_argument("--interchange", action="store_true", help="permite que el operador cambie en el avión")
    args = p.parse_args()

    vuelos = pd.read_csv(args.archivo)
    malos = verificar(vuelos, cargar_datos(), args.interchange)

    print(f"Verificación de {args.archivo.name}: {len(vuelos)} vuelos, {vuelos['avion'].nunique()} aviones\n")
    ancho = max(map(len, malos))
    for chequeo, lista in malos.items():
        print(f"  {chequeo:<{ancho}}  {len(lista):>4} violaciones")
        for m in lista[:5]:
            print(f"      {m}")
    total = sum(map(len, malos.values()))
    print(f"\nTotal: {total} violaciones" + (" ✓" if total == 0 else ""))
    tabla = pd.DataFrame([(c, len(l)) for c, l in malos.items()], columns=["Chequeo", "Violaciones"])
    salida = args.archivo.with_name(args.archivo.stem + "_verificacion.csv")
    tabla.to_csv(salida, index=False)
    print(f"Tabla guardada en {salida.name}")


if __name__ == "__main__":
    main()
