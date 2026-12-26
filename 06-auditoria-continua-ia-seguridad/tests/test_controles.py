# ============================================================
# Control con evidencia: un control de la matriz de riesgos no puede
# figurar como "Implementado" si el archivo que lo respalda no existe.
# Solo comprueba que la evidencia exista, no que el control sirva.
# Uso, desde la carpeta del P6:  py -m unittest discover tests
# ============================================================
import re
import unittest
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
MATRIZ = DOCS / "matriz-de-riesgos.md"
ENCABEZADO = ["Riesgo", "Control", "Tipo", "Norma", "Etapa", "Estado", "Evidencia"]
CONTROLES_V1 = 11    # la matriz esta cerrada para la v1: si cambia la cantidad, tiene que ser a proposito


def leer_controles(texto):
    """Devuelve las filas de la tabla de controles, cada una como diccionario.
    Es la ultima tabla del documento: si despues hay una fila mal armada, da error
    en vez de saltearla, porque dejaria controles sin revisar."""
    filas = [[celda.strip() for celda in linea.strip().strip("|").split("|")]
             for linea in texto.splitlines() if "|" in linea]
    if ENCABEZADO not in filas:
        raise ValueError("No se encontro la tabla de controles en la matriz")
    separador, *filas = filas[filas.index(ENCABEZADO) + 1:] or [[]]
    if not re.fullmatch(r"[-: ]+", "".join(separador)):
        raise ValueError("Falta la linea |---| debajo del encabezado de los controles")
    for fila in filas:
        if len(fila) != len(ENCABEZADO):
            raise ValueError(f"Fila mal armada en la tabla de controles: {fila}")
    return [dict(zip(ENCABEZADO, fila)) for fila in filas]


def problemas(texto, carpeta=DOCS):
    """Lista los controles mal declarados. Vacia si esta todo bien."""
    malos = []
    for control in leer_controles(texto):
        nombre, estado = control["Control"], control["Estado"]
        if estado not in ("Pendiente", "Implementado"):
            malos.append(f"{nombre}: estado desconocido ({estado})")
        elif estado == "Implementado":
            enlaces = re.findall(r"\]\(([^)#]+)", control["Evidencia"])
            if not enlaces:
                malos.append(f"{nombre}: no dice cual es la evidencia")
            malos += [f"{nombre}: no existe {enlace}" for enlace in enlaces
                      if not (carpeta / enlace).is_file()]
    return malos


def tabla(estado, evidencia):
    """Una matriz de mentira con un solo control, para probar la prueba."""
    return ("| " + " | ".join(ENCABEZADO) + " |\n" + "|---" * 7 + "|\n"
            f"| R0 | Control de prueba | Detectivo | Norma | 2 | {estado} | {evidencia} |\n")


class MatrizReal(unittest.TestCase):
    def test_los_controles_implementados_tienen_su_evidencia(self):
        texto = MATRIZ.read_text(encoding="utf-8")
        self.assertEqual(len(leer_controles(texto)), CONTROLES_V1)
        self.assertEqual(problemas(texto), [])


class FallasPlantadas(unittest.TestCase):
    def test_detecta_un_archivo_que_no_existe(self):
        self.assertEqual(len(problemas(tabla("Implementado", "[x](no-existe.yml)"))), 1)

    def test_detecta_un_control_sin_evidencia(self):
        self.assertEqual(len(problemas(tabla("Implementado", "—"))), 1)

    def test_detecta_un_estado_inventado(self):
        self.assertEqual(len(problemas(tabla("Casi listo", "—"))), 1)

    def test_detecta_que_falta_la_tabla(self):
        with self.assertRaises(ValueError):
            problemas("# Una matriz sin tabla de controles")

    def test_una_fila_mal_armada_no_oculta_las_siguientes(self):
        mala = "| R0 | Control sin evidencia | Detectivo | Norma | 2 | Implementado | — |"
        for rota in ("| R0 | con | una | columna | de | mas | — | x |", "| R0 | le faltan columnas |"):
            with self.subTest(rota), self.assertRaises(ValueError):
                problemas(tabla("Pendiente", "—") + rota + "\n" + mala)

    def test_lee_las_filas_despues_de_un_corte_o_sin_la_primera_barra(self):
        mala = "R0 | Control sin evidencia | Detectivo | Norma | 2 | Implementado | — |"
        for antes in ("\n| ", "  | ", ""):
            with self.subTest(antes):
                self.assertEqual(len(problemas(tabla("Pendiente", "—") + antes + mala)), 1)

    def test_detecta_que_falta_la_linea_separadora(self):
        with self.assertRaises(ValueError):
            problemas(tabla("Implementado", "—").replace("|---" * 7 + "|\n", ""))

    def test_acepta_un_control_pendiente_y_uno_con_evidencia(self):
        self.assertEqual(problemas(tabla("Pendiente", "—")), [])
        self.assertEqual(problemas(tabla("Implementado", "[x](matriz-de-riesgos.md)")), [])


if __name__ == "__main__":
    unittest.main()
