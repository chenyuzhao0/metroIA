from math import radians, sin, cos, sqrt, atan2

RADIO_TIERRA_KM = 6371.0
VELOCIDAD_COMERCIAL_KMH = 38.0
 # h(n) estima los minutos que faltan hasta el destino para que A* devuelva la ruta óptima.

def distancia_haversine_km(coord1, coord2):   # Distancia entre dos coordenadas en km.
    lat1, lon1, lat2, lon2 = map(radians, [*coord1, *coord2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    a = min(1.0, max(0.0, a))
    c = 2 * atan2(sqrt(a), sqrt(1 - a))
    return RADIO_TIERRA_KM * c


def heuristica_tiempo_min(coord_actual, coord_destino, v_max_kmh=VELOCIDAD_COMERCIAL_KMH):  # Tiempo del tren en linea recta a v_max
    if v_max_kmh <= 0:
        raise ValueError("v_max_kmh debe ser mayor que 0")
    distancia = distancia_haversine_km(coord_actual, coord_destino)
    return (distancia / v_max_kmh) * 60.0


def heuristica_cero(coord_actual, coord_destino):   #Convierte A* en Dijkstra.
    return 0.0