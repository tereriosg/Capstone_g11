## Importar los datos 

from pathlib import Path
import pandas as pd
import yaml

CARPETA_DATOS = Path(__file__).resolve().parent.parent / "data"

## funión para cargar los datos de un archivo CSV

def cargar_datos():
    d = {}
    d["aeropuertos"]    = pd.read_csv(CARPETA_DATOS / "airports.csv")
    d["flota"]          = pd.read_csv(CARPETA_DATOS / "fleet.csv")
    d["tramos"]         = pd.read_csv(CARPETA_DATOS / "legs_catalog.csv")
    d["derechos"]       = pd.read_csv(CARPETA_DATOS / "traffic_rights.csv")
    d["costos"]         = pd.read_csv(CARPETA_DATOS / "cost_params.csv")
    d["tasas"]          = pd.read_csv(CARPETA_DATOS / "landing_fees.csv")
    d["mantencion"]     = pd.read_csv(CARPETA_DATOS / "maintenance.csv",
                                      parse_dates=["start_datetime", "end_datetime"])
    d["demanda_sem"]    = pd.read_csv(CARPETA_DATOS / "demand_weekly.csv")
    d["demanda_dia"]    = pd.read_csv(CARPETA_DATOS / "demand_daily.csv")

    with open(CARPETA_DATOS / "ops_rules.yaml") as f:
        d["reglas"] = yaml.safe_load(f)
    return d



# sacar las anomalías

#no mas de 9 horas de vuelo continuo
def filtrar_tramos(d, tolerancia_h=0.0):
    limite = d["reglas"]["max_continuous_block_hours"]
    tramos = d["tramos"]
    validos = tramos[tramos["block_hours"] <= limite + tolerancia_h].copy()
    excluidos = tramos[tramos["block_hours"] > limite + tolerancia_h]
    return validos, excluidos


# Tramos por operador (no considera cambios por simplificación del caso base :)

def tramos_por_operador(d, validos):
    # 1) Traductor aeropuerto -> país
    pais = dict(zip(d["aeropuertos"]["iata"], d["aeropuertos"]["country"]))

    # 2) Tabla de permisos: (operador, país) -> True/False
    der = d["derechos"]
    permitido = {}
    for op, p, a in zip(der["operator"], der["country"], der["allowed"]):
        permitido[(op, p)] = (a == 1)

    # 3) Revisar cada tramo para cada operador
    filas = []
    operadores = sorted(d["flota"]["operator"].unique())
    for op in operadores:
        for _, t in validos.iterrows():
            p_orig = pais[t["origin"]]
            p_dest = pais[t["dest"]]
            if permitido.get((op, p_orig), False) and permitido.get((op, p_dest), False):
                filas.append({
                    "operador": op,
                    "origen": t["origin"],
                    "destino": t["dest"],
                    "horas": t["block_hours"],
                })
    return pd.DataFrame(filas)



### revisar que cargo bien los datos ###
if __name__ == "__main__":
    d = cargar_datos()
    for nombre, tabla in d.items():
        if nombre != "reglas":
            print(f"{nombre:12s} {tabla.shape[0]:4d} filas  columnas: {list(tabla.columns)}")
    print(d["reglas"]["max_continuous_block_hours"], d["reglas"]["tat_minutes"])

    validos, excluidos = filtrar_tramos(d)
    print("\nTramos válidos:", len(validos))
    print("Tramos excluidos:")
    print(excluidos[["origin", "dest", "block_hours"]])

    validos_tol, _ = filtrar_tramos(d, tolerancia_h=0.1)
    print("Con tolerancia 0.1 h:", len(validos_tol))