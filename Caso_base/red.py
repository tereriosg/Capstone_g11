import networkx as nx
from datos import cargar_datos, filtrar_tramos, tramos_por_operador, agregar_costos

### Este archivo fue creado con uso de Inteligencia Artificial. Nosotros lo fuimos revisando y corrigiendo.

# Tiempo en tierra
def tiempo_tierra(aeropuerto, reglas):
    if aeropuerto in reglas["technical_stop_airports"]:
        return reglas["tat_minutes"]["technical_stop"] / 60      # 50 min en PTY y SID
    return reglas["tat_minutes"]["full_in_full_out"] / 60         # 90 min en el resto


# Mapas para cada operador
def construir_mapas(tramos_op):
    mapas = {}
    for op, grupo in tramos_op.groupby("operador"):
        G = nx.DiGraph()
        for _, t in grupo.iterrows():
            G.add_edge(t["origen"], t["destino"], horas=t["horas"], costo=t["costo"])
        mapas[op] = G
    return mapas


# Si un aeropuerto no tieen vuelta a la base, se saca - Solo hay podas en PAC
def podar(G, base):
    se_llega = nx.descendants(G, base) | {base}
    se_vuelve = nx.ancestors(G, base) | {base}
    return G.subgraph(se_llega & se_vuelve).copy()


# Calcular las horas de regreso a la base para cada aeropuerto por el camino más rápido
def tabla_regreso(G, base, reglas):
    R = G.reverse(copy=True)
    for u, v, datos in R.edges(data=True):
        datos["peso"] = datos["horas"] + tiempo_tierra(u, reglas)
    return nx.single_source_dijkstra_path_length(R, base, weight="peso")


# JUNTAR todo wujuuuu 
def preparar_red():
    d = cargar_datos()
    validos, _ = filtrar_tramos(d)
    tramos_op = agregar_costos(d, tramos_por_operador(d, validos))
    mapas = construir_mapas(tramos_op)

    regreso = {}
    for op in mapas:
        mapas[op] = podar(mapas[op], "MIA")
        regreso[(op, "MIA")] = tabla_regreso(mapas[op], "MIA", d["reglas"])
    regreso[("BRA", "GRU")] = tabla_regreso(mapas["BRA"], "GRU", d["reglas"])
    return d, validos, mapas, regreso


if __name__ == "__main__":
    d, validos, mapas, regreso = preparar_red()

    print("Mapas por operador (después de podar):")
    for op, G in mapas.items():
        print(f"  {op}: {G.number_of_nodes()} aeropuertos, {G.number_of_edges()} flechas")

    print("\nHoras para volver a MIA con SUR:")
    for aeropuerto in ["BOG", "LAX", "SCL", "GRU", "FRA"]:
        print(f"  desde {aeropuerto}: {regreso[('SUR', 'MIA')][aeropuerto]:.2f} h")

    print(f"\nBRA volviendo a GRU desde MIA: {regreso[('BRA', 'GRU')]['MIA']:.2f} h")

    print("\nFlecha SUR MIA→BOG:", mapas["SUR"]["MIA"]["BOG"])