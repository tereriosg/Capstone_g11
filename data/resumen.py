
import csv
import pandas as pd


# Archivo Flota

fleet = pd.read_csv('data/fleet.csv')

# Contar cantidad de aviones por operador
aviones_por_operador = fleet.groupby('operator').size().reset_index(name='Cantidad')
print("Cantidad de aviones por operador:")
print(aviones_por_operador)
print()

# Contar cantidad de aviones por capacidad de tonelaje
aviones_por_tonelaje = fleet.groupby('payload_tons').size().reset_index(name='Cantidad')
print("Cantidad de aviones por capacidad de tonelaje:")
print(aviones_por_tonelaje)
print()

# Contar cantidad de aviones por operador y por capacidad de tonelaje
aviones_por_operador_tonelaje = fleet.groupby(['operator', 'payload_tons']).size().reset_index(name='Cantidad')
print("Cantidad de aviones por operador y capacidad de tonelaje:")
print(aviones_por_operador_tonelaje)


