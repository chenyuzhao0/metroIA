import heapq  #Algoritmo A* sobre la red
from src.model.grafo import (
    construir_adyacencia, obtener_coordenadas,
    obtener_vecinos, es_estacion_accesible
) # Devuelve siempre el mismo formato para que la interfaz no tenga que distinguir entre error y éxito
from src.algorithm.heuristica import heuristica_tiempo_min


def calcular_ruta_astar(parametros, heuristica=heuristica_tiempo_min):
    origen = parametros["origen"]    # Ruta de coste mínimo entre parametros
    destino = parametros["destino"]
    datos_red = parametros["datos_red"]
    estaciones = datos_red["estaciones"]
    movilidad_reducida = parametros.get("movilidad_reducida", False)

    for est_id, rol in ((origen, "origen"), (destino, "destino")):
        if est_id not in estaciones:
            return {
                "ruta": [], "tiempo_total": None, "transbordos": [],
                "coste_g": None, "nodos_expandidos": 0,
                "mensaje_error": f"Estación de {rol} desconocida: '{est_id}'."
            }

    adyacencia = construir_adyacencia(datos_red)

    if estaciones[origen].get("cortada", False) or estaciones[destino].get("cortada", False):
        return {
            "ruta": [], "tiempo_total": None, "transbordos": [],
            "coste_g": None, "nodos_expandidos": 0,
            "mensaje_error": "La estación de origen o de destino está cortada."
        }

    # Validación de accesibilidad en origen y destino
    if movilidad_reducida:
        if not es_estacion_accesible(estaciones[origen]):
            return {
                "ruta": [], "tiempo_total": None, "transbordos": [],
                "coste_g": None, "nodos_expandidos": 0,
                "mensaje_error": f"Origen no accesible: '{estaciones[origen]['nombre']}' es subterránea y no tiene ascensor."
            }
        if not es_estacion_accesible(estaciones[destino]):
            return {
                "ruta": [], "tiempo_total": None, "transbordos": [],
                "coste_g": None, "nodos_expandidos": 0,
                "mensaje_error": f"Destino no accesible: '{estaciones[destino]['nombre']}' es subterránea y no tiene ascensor."
            }

    coord_destino = obtener_coordenadas(estaciones, destino)

    abierta = []
    cerrada = set()
    g_score = {origen: 0.0}
    padres = {origen: None}
    contador = 0
    nodos_expandidos = 0
    h_inicial = heuristica(obtener_coordenadas(estaciones, origen), coord_destino)
    heapq.heappush(abierta, (h_inicial, 0.0, contador, origen))

    while abierta:
        f_actual, g_actual, _, actual = heapq.heappop(abierta)
        if actual in cerrada:
            continue
        if actual == destino:
            break
        cerrada.add(actual)
        nodos_expandidos += 1

        for vecino, coste_arista, _ in obtener_vecinos(estaciones, adyacencia, actual, parametros):
            if vecino in cerrada:
                continue
            nuevo_g = g_actual + coste_arista
            if vecino not in g_score or nuevo_g < g_score[vecino]:
                g_score[vecino] = nuevo_g
                padres[vecino] = actual
                h_val = heuristica(obtener_coordenadas(estaciones, vecino), coord_destino)
                contador += 1
                heapq.heappush(abierta, (nuevo_g + h_val, nuevo_g, contador, vecino))

    if destino not in padres:
        motivo = (
            "No existe ninguna ruta accesible (con ascensor o no subterránea) disponible con los cortes actuales."
            if movilidad_reducida
            else "No existe ninguna ruta disponible debido a estaciones o tramos cortados."
        )
        return {
            "ruta": [], "tiempo_total": None, "transbordos": [],
            "coste_g": None, "nodos_expandidos": nodos_expandidos,
            "mensaje_error": motivo
        }
     # origen (cuyo padre es None) y se invierte.
    ruta = []
    nodo = destino
    while nodo is not None:
        ruta.append(nodo)
        nodo = padres[nodo]
    ruta.reverse()
 # Un transbordo es cualquier arista entre nodos de distinta línea
    transbordos = []
    for i in range(len(ruta) - 1):
        u = ruta[i]
        v = ruta[i + 1]
        if estaciones[u]["linea"] != estaciones[v]["linea"]:
            transbordos.append(
                f"{estaciones[u]['nombre']} (L{estaciones[u]['linea']} -> L{estaciones[v]['linea']})"
            )

    return {
        "ruta": ruta,
        "tiempo_total": g_score[destino],
        "transbordos": transbordos,
        "coste_g": g_score[destino],
        "nodos_expandidos": nodos_expandidos,
        "mensaje_error": None
    }