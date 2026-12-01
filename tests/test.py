import copy
import heapq
import json
import os
import random
import unittest
from collections import Counter
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QTime
    from PySide6.QtWidgets import QApplication, QMessageBox

    HAY_QT = True
except ImportError:
    HAY_QT = False

from src.algorithm.astar import calcular_ruta_astar
from src.model.grafo import construir_adyacencia, es_estacion_accesible, obtener_vecinos

if HAY_QT:
    from src.ui.main_window import MainWindow

RUTA_DATOS = os.path.join(os.path.dirname(__file__), "..", "data", "estaciones.json")


def _cargar():
    with open(RUTA_DATOS, "r", encoding="utf-8") as f:
        datos = json.load(f)
    for e in datos["estaciones"].values():
        e["cortada"] = False
    for c in datos["conexiones"] + datos["transbordos"]:
        c["cortada"] = False
    return datos


def _params(datos, origen, destino, **extras):
    p = {
        "origen": origen,
        "destino": destino,
        "datos_red": datos,
        "afluencia": "media",
        "movilidad_reducida": False,
        "penalizacion_transbordo": 5.0,
        "tiempo_parada_min": 0.5,
    }
    p.update(extras)
    return p


def _dijkstra(params):
    datos = params["datos_red"]
    est = datos["estaciones"]
    ady = construir_adyacencia(datos)
    o, d = params["origen"], params["destino"]
    dist, cola = {o: 0.0}, [(0.0, o)]
    while cola:
        g, u = heapq.heappop(cola)
        if g > dist.get(u, float("inf")):
            continue
        if u == d:
            return g
        for v, c, _ in obtener_vecinos(est, ady, u, params):
            if g + c < dist.get(v, float("inf")) - 1e-12:
                dist[v] = g + c
                heapq.heappush(cola, (g + c, v))
    return None


def _cortar_tramo(datos, a, b):
    for c in datos["conexiones"]:
        if {c["origen"], c["destino"]} == {a, b}:
            c["cortada"] = True


class TestAlgoritmo(unittest.TestCase):
    def setUp(self):
        self.datos = _cargar()

    def test_ids_invalidos_devuelven_error(self):
        for o, d in [("No_existe", "Talleres_L1"), ("Talleres_L1", "No_existe"), (None, "Talleres_L1"), ("", "")]:
            with self.subTest(origen=o, destino=d):
                res = calcular_ruta_astar(_params(self.datos, o, d))
                self.assertEqual(res["ruta"], [])
                self.assertIsNone(res["coste_g"])
                self.assertTrue(res["mensaje_error"])

    def test_tramo_cortado_sin_alternativa(self):
        d = copy.deepcopy(self.datos)
        _cortar_tramo(d, "Hospital_L1", "Edison_L1")
        res = calcular_ruta_astar(_params(d, "Talleres_L1", "Exposicion_L1"))
        self.assertEqual(res["ruta"], [])

    def test_tramo_cortado_con_desvio(self):
        d = copy.deepcopy(self.datos)
        _cortar_tramo(d, "Cuauhtemoc_L1", "Del_Golfo_L1")
        res = calcular_ruta_astar(_params(d, "Central_L1", "Del_Golfo_L1"))
        self.assertIn("Zaragoza_L2", res["ruta"])
        self.assertGreaterEqual(len(res["transbordos"]), 2)

    def test_origen_o_destino_cortado(self):
        for cortada in ("Talleres_L1", "Exposicion_L1"):
            d = copy.deepcopy(self.datos)
            d["estaciones"][cortada]["cortada"] = True
            res = calcular_ruta_astar(_params(d, "Talleres_L1", "Exposicion_L1"))
            self.assertEqual(res["ruta"], [], cortada)

    def test_movilidad_reducida_rodea_ascensor_averiado(self):
        d = copy.deepcopy(self.datos)
        for t in d["transbordos"]:
            if t["origen"] == "Zaragoza_L2":
                t["ascensor"] = False
        res = calcular_ruta_astar(_params(d, "Sendero_L2", "Hospital_Metropolitano_L3", movilidad_reducida=True))
        self.assertNotIn("Zaragoza_L3", res["ruta"])
        self.assertIn("Felix_U_Gomez_L3", res["ruta"])

    def test_movilidad_reducida_sin_ascensores_no_cambia_de_linea(self):
        d = copy.deepcopy(self.datos)
        for t in d["transbordos"]:
            t["ascensor"] = False
        res = calcular_ruta_astar(_params(d, "Sendero_L2", "Hospital_Metropolitano_L3", movilidad_reducida=True))
        self.assertEqual(res["ruta"], [])
        self.assertTrue(calcular_ruta_astar(_params(d, "Sendero_L2", "Hospital_Metropolitano_L3"))["ruta"])

    def test_estaciones_inaccesibles_con_movilidad_reducida(self):
        est = self.datos["estaciones"]
        for i in [i for i, e in est.items() if not es_estacion_accesible(e)]:
            for o, d in ((i, "Talleres_L1"), ("Talleres_L1", i)):
                res = calcular_ruta_astar(_params(self.datos, o, d, movilidad_reducida=True))
                self.assertEqual(res["ruta"], [], (o, d))
                self.assertIn(est[i]["nombre"], res["mensaje_error"])

    def test_penalizacion_de_transbordo(self):
        c0 = calcular_ruta_astar(_params(self.datos, "Talleres_L1", "Hospital_Metropolitano_L3", penalizacion_transbordo=0))["coste_g"]
        c15 = calcular_ruta_astar(_params(self.datos, "Talleres_L1", "Hospital_Metropolitano_L3", penalizacion_transbordo=15))["coste_g"]
        self.assertAlmostEqual(c15 - c0, 15.0, places=6)

    def test_mas_afluencia_nunca_es_mas_barato(self):
        costes = [
            calcular_ruta_astar(_params(self.datos, "Sendero_L2", "Hospital_Metropolitano_L3", afluencia=a))["coste_g"]
            for a in ("baja", "media", "alta")
        ]
        self.assertEqual(costes, sorted(costes))

    def test_parametros_minimos(self):
        res = calcular_ruta_astar({"origen": "Talleres_L1", "destino": "Exposicion_L1", "datos_red": self.datos})
        self.assertTrue(res["ruta"])

    def test_no_modifica_los_datos(self):
        antes = copy.deepcopy(self.datos)
        calcular_ruta_astar(_params(self.datos, "Sendero_L2", "Hospital_Metropolitano_L3", movilidad_reducida=True))
        self.assertEqual(self.datos, antes)

    def test_toda_pareja_tiene_ruta_valida(self):
        est = self.datos["estaciones"]
        for o in est:
            for d in est:
                ruta = calcular_ruta_astar(_params(self.datos, o, d))["ruta"]
                self.assertEqual((ruta[0], ruta[-1]), (o, d))
                self.assertEqual(len(set(ruta)), len(ruta))

    def test_igual_que_dijkstra_con_cortes_aleatorios(self):
        rng = random.Random(2026)
        ids = list(self.datos["estaciones"])
        comprobados = 0
        for _ in range(40):
            d = copy.deepcopy(self.datos)
            for i in rng.sample(ids, rng.choice([0, 1, 2, 3])):
                d["estaciones"][i]["cortada"] = True
            for c in rng.sample(d["conexiones"], rng.choice([0, 1, 2])):
                c["cortada"] = True
            opts = {
                "afluencia": rng.choice(["baja", "media", "alta"]),
                "movilidad_reducida": rng.random() < 0.5,
                "penalizacion_transbordo": rng.choice([0, 5, 15]),
            }
            for _ in range(15):
                o, dst = rng.choice(ids), rng.choice(ids)
                eo, ed = d["estaciones"][o], d["estaciones"][dst]
                if eo["cortada"] or ed["cortada"]:
                    continue
                if opts["movilidad_reducida"] and not (es_estacion_accesible(eo) and es_estacion_accesible(ed)):
                    continue
                p = _params(d, o, dst, **opts)
                res, ref = calcular_ruta_astar(p), _dijkstra(p)
                comprobados += 1
                if ref is None:
                    self.assertEqual(res["ruta"], [])
                else:
                    self.assertAlmostEqual(res["coste_g"], ref, places=6, msg=(o, dst, opts))
        self.assertGreater(comprobados, 200)


class TestDatos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.datos = _cargar()
        cls.est = cls.datos["estaciones"]

    def test_aristas_validas(self):
        for a in self.datos["conexiones"] + self.datos["transbordos"]:
            self.assertIn(a["origen"], self.est)
            self.assertIn(a["destino"], self.est)

    def test_cada_linea_es_un_camino(self):
        for linea, n in ((1, 19), (2, 13), (3, 9)):
            ids = [i for i, e in self.est.items() if e["linea"] == linea]
            grado = Counter()
            for c in self.datos["conexiones"]:
                if self.est[c["origen"]]["linea"] == linea and self.est[c["destino"]]["linea"] == linea:
                    grado[c["origen"]] += 1
                    grado[c["destino"]] += 1
            self.assertEqual(len(ids), n)
            self.assertEqual(sorted(grado[i] for i in ids), [1, 1] + [2] * (n - 2), f"L{linea}")

    def test_transbordos_del_enunciado(self):
        pares = {frozenset((t["origen"], t["destino"])) for t in self.datos["transbordos"]}
        self.assertEqual(pares, {
            frozenset(("Cuauhtemoc_L1", "Cuauhtemoc_L2")),
            frozenset(("Zaragoza_L2", "Zaragoza_L3")),
            frozenset(("Felix_U_Gomez_L1", "Felix_U_Gomez_L3")),
        })
        for t in self.datos["transbordos"]:
            self.assertEqual(self.est[t["origen"]]["nombre"], self.est[t["destino"]]["nombre"])


@unittest.skipUnless(HAY_QT, "PySide6 no está instalado")
class TestVentana(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.llamadas = []

        def callback(parametros):
            cls.llamadas.append(parametros)
            return calcular_ruta_astar(parametros)

        cls.w = MainWindow(callback_calcular_ruta=callback)

    def setUp(self):
        for e in self.w.estaciones.values():
            e["cortada"] = False
        self.llamadas.clear()
        self.w.btn_movilidad.setChecked(False)
        self.w.time_salida.setTime(QTime(12, 0))
        self.ir("Talleres_L1", "Hospital_Metropolitano_L3")
        self.w._limpiar_todo()
        patcher = mock.patch.object(QMessageBox, "warning", return_value=None)
        self.aviso = patcher.start()
        self.addCleanup(patcher.stop)

    def ir(self, origen, destino):
        self.w._seleccionar_id_en_combo(self.w.combo_origen, origen)
        self.w._seleccionar_id_en_combo(self.w.combo_destino, destino)

    def test_horario_y_afluencia(self):
        casos = [
            (1, 30, True, "baja"), (1, 31, False, "cerrado"), (5, 0, True, "baja"),
            (7, 0, True, "alta"), (10, 0, True, "media"), (17, 0, True, "alta"), (23, 0, True, "baja"),
        ]
        for h, m, abierto, afluencia in casos:
            with self.subTest(hora=f"{h:02d}:{m:02d}"):
                self.w.time_salida.setTime(QTime(h, m))
                self.assertEqual(self.w.metro_abierto, abierto)
                self.assertEqual(self.w.nivel_afluencia_actual, afluencia)
                self.assertEqual(self.w.btn_calcular.isEnabled(), abierto)

    def test_metro_cerrado_no_calcula(self):
        self.w.time_salida.setTime(QTime(3, 0))
        self.w._ejecutar_calculo()
        self.assertEqual(self.llamadas, [])

    def test_paradas_cuentan_estaciones_fisicas(self):
        self.w._ejecutar_calculo()
        self.assertEqual(self.w.val_paradas.text(), "19")
        self.assertEqual(self.w.val_transbordos.text(), "1")

    def test_llegada_cruza_medianoche(self):
        self.w.time_salida.setTime(QTime(23, 50))
        self.ir("Talleres_L1", "Exposicion_L1")
        self.w._ejecutar_calculo()
        self.assertTrue(self.w.val_llegada.text().startswith("00:"))

    def test_sin_ruta_avisa(self):
        self.w.estaciones["Central_L1"]["cortada"] = True
        self.ir("Talleres_L1", "Exposicion_L1")
        self.w._ejecutar_calculo()
        self.assertEqual(self.aviso.call_count, 1)
        self.assertEqual(self.w.val_tiempo.text(), "—")

    def test_recalcular_no_acumula_dibujos(self):
        self.w._ejecutar_calculo()
        n = len(self.w.mapa_view.scene.items())
        for _ in range(5):
            self.w._ejecutar_calculo()
        self.assertEqual(len(self.w.mapa_view.scene.items()), n)
        self.w._limpiar_todo()
        self.assertEqual(self.w.mapa_view.items_ruta, [])


if __name__ == "__main__":
    unittest.main()