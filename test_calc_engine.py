"""Pruebas unitarias del motor (alimentan la prueba P10 de la matriz)."""
import unittest
from decimal import Decimal as D

from calc_engine import DEMO_PARAMS, importacion_ecuador, exportacion_eeuu


class ImportacionEcuador(unittest.TestCase):
    def test_ejemplo_del_documento_2_4(self):
        r = importacion_ecuador(10000, 1200, 100, 10, 500, DEMO_PARAMS)
        self.assertEqual(r["cif"], D("11300.00"))
        self.assertEqual(r["ad_valorem"], D("1130.00"))
        self.assertEqual(r["fodinfa"], D("56.50"))
        self.assertEqual(r["base_iva"], D("12486.50"))
        self.assertEqual(r["iva"], D("1872.98"))      # 1872.975 -> half up
        self.assertEqual(r["tributos"], D("3059.48"))
        self.assertEqual(r["costo_destino"], D("14359.48"))
        self.assertEqual(r["costo_unitario"], D("28.72"))

    def test_con_otros_gastos(self):
        r = importacion_ecuador(10000, 1200, 100, 10, 500, DEMO_PARAMS,
                                otros_gastos=300)
        self.assertEqual(r["costo_destino"], D("14659.48"))

    def test_arancel_cero(self):
        r = importacion_ecuador(1000, 0, 0, 0, 10, DEMO_PARAMS)
        self.assertEqual(r["ad_valorem"], D("0.00"))
        self.assertEqual(r["fodinfa"], D("5.00"))
        self.assertEqual(r["iva"], D("150.75"))

    def test_rechaza_negativos_y_unidades_cero(self):
        with self.assertRaises(ValueError):
            importacion_ecuador(-1, 0, 0, 10, 1, DEMO_PARAMS)
        with self.assertRaises(ValueError):
            importacion_ecuador(100, 0, 0, 10, 0, DEMO_PARAMS)


class ExportacionEEUU(unittest.TestCase):
    def test_mpf_dentro_de_rango_y_hmf_maritimo(self):
        r = exportacion_eeuu(10000, 5, True, DEMO_PARAMS)
        self.assertEqual(r["arancel"], D("500.00"))
        self.assertEqual(r["mpf"], D("34.64"))
        self.assertEqual(r["hmf"], D("12.50"))
        self.assertEqual(r["total_cargos"], D("547.14"))
        self.assertEqual(r["costo_total"], D("10547.14"))

    def test_mpf_aplica_minimo(self):
        r = exportacion_eeuu(5000, 0, False, DEMO_PARAMS)
        self.assertEqual(r["mpf"], D("34.58"))
        self.assertEqual(r["hmf"], D("0.00"))     # no maritima

    def test_mpf_aplica_maximo(self):
        r = exportacion_eeuu(300000, 0, False, DEMO_PARAMS)
        self.assertEqual(r["mpf"], D("670.86"))   # 1039.20 acotado

    def test_rechaza_negativos(self):
        with self.assertRaises(ValueError):
            exportacion_eeuu(-5, 0, True, DEMO_PARAMS)


if __name__ == "__main__":
    unittest.main(verbosity=2)
