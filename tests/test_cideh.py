import re
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from app import create_app
from app.models.model import Cideh
from openpyxl import load_workbook


class CidehTests(unittest.TestCase):
    def test_pantalla_agrupa_docentes_y_conserva_sus_salones_repetidos(self):
        registros = [
            SimpleNamespace(
                id=1,
                id_org_aca="MF001",
                facultad="Facultad A",
                id_docente="DOC-1",
                nombre="Docente Uno",
                clase="HUMANÍSTICA I",
                estudiantes_inscritos=18,
                promedio=3.21,
                estudiantes_que_han_evaluado=3,
            ),
            SimpleNamespace(
                id=2,
                id_org_aca="MF001",
                facultad="Facultad A",
                id_docente="DOC-1",
                nombre="Docente Uno",
                clase="HUMANÍSTICA I",
                estudiantes_inscritos=14,
                promedio=2.98,
                estudiantes_que_han_evaluado=1,
            ),
            SimpleNamespace(
                id=3,
                id_org_aca="MF002",
                facultad="Facultad B",
                id_docente="DOC-2",
                nombre="Docente Dos",
                clase="ASIGNATURA II",
                estudiantes_inscritos=10,
                promedio=4.00,
                estudiantes_que_han_evaluado=5,
            ),
        ]
        consulta = SimpleNamespace(order_by=lambda *args: SimpleNamespace(
            all=lambda: registros
        ))
        app = create_app()
        app.config["TESTING"] = True

        with app.app_context(), patch.object(Cideh, "query", consulta):
            cliente = app.test_client()
            with cliente.session_transaction() as sesion:
                sesion.update(user_id=1, user_rol="ADMINISTRADOR")

            respuesta = cliente.get(
                "/desempeno/configuracion/cideh_especificos"
            )
            respuesta_filtrada = cliente.get(
                "/desempeno/configuracion/cideh_especificos",
                query_string={"facultad": "Facultad B"},
            )
            respuesta_excel = cliente.get(
                "/desempeno/configuracion/cideh_especificos/descargar/xlsx",
                query_string={"facultad": "Facultad A"},
            )
            respuesta_excel_completo = cliente.get(
                "/desempeno/configuracion/cideh_especificos/descargar/xlsx"
            )

        self.assertEqual(respuesta.status_code, 200)
        html = respuesta.get_data(as_text=True)
        self.assertIn("Docentes", html)
        self.assertEqual(html.count("HUMANÍSTICA I"), 3)
        self.assertIn("Estudiantes inscritos", html)
        self.assertIn("Estudiantes que evaluaron", html)
        self.assertIn("3.21", html)
        self.assertIn("2.98", html)
        self.assertIn("4.00", html)
        total_rows = re.findall(
            r'<tr class="table-primary fw-semibold">(.*?)</tr>',
            html,
            re.S,
        )
        self.assertEqual(len(total_rows), 2)
        total_text = " ".join(
            re.sub(r"<[^>]+>", " ", total_rows[0]).split()
        )
        self.assertEqual(
            total_text,
            "Total 1 asignatura HUMANÍSTICA I 32 4 3.15",
        )

        self.assertEqual(respuesta_filtrada.status_code, 200)
        html_filtrado = respuesta_filtrada.get_data(as_text=True)
        self.assertEqual(html_filtrado.count('class="docente-fila"'), 1)
        self.assertIn("Docente Dos", html_filtrado)
        self.assertNotIn("HUMANÍSTICA I", html_filtrado)
        self.assertIn('value="Facultad B" selected', html_filtrado)

        self.assertEqual(respuesta_excel.status_code, 200)
        self.assertIn(
            "REPORTE_CIDEH_facultad_a.xlsx",
            respuesta_excel.headers["Content-Disposition"],
        )
        libro = load_workbook(BytesIO(respuesta_excel.data), data_only=False)
        hoja = libro["CIDEH"]
        self.assertEqual(libro.sheetnames, ["CIDEH"])
        self.assertEqual(hoja["A3"].value, "CLASE")
        self.assertEqual(hoja["B3"].value, "FACULTAD")
        self.assertEqual(hoja["C3"].value, "ID DOCENTE")
        self.assertEqual(hoja["D3"].value, "NOMBRE")
        self.assertEqual(hoja["E3"].value, "PROMEDIO DOCENTE")
        self.assertEqual(hoja["B4"].value, "Facultad A")
        self.assertEqual(hoja["C4"].value, "DOC-1")
        self.assertEqual(hoja["D4"].value, "Docente Uno")
        self.assertEqual(hoja["A6"].value, "HUMANÍSTICA I")
        self.assertEqual(hoja["B6"].value, 3.21)
        self.assertEqual(hoja["C6"].value, 3)
        self.assertEqual(hoja["D6"].value, 18)
        self.assertEqual(hoja["A7"].value, "HUMANÍSTICA I")
        self.assertAlmostEqual(hoja["E6"].value, 3.095)
        self.assertEqual(hoja["A8"].value, "TOTAL")
        self.assertAlmostEqual(hoja["B8"].value, 3.095)
        self.assertEqual(hoja["C8"].value, "=SUM(C6:C7)")
        self.assertEqual(hoja["D8"].value, "=SUM(D6:D7)")
        for fila in hoja.iter_rows(min_row=3, max_row=8, min_col=1, max_col=5):
            for celda in fila:
                if celda.value is not None:
                    self.assertEqual(celda.alignment.horizontal, "center")
                    self.assertEqual(celda.alignment.vertical, "center")
        self.assertEqual(
            {str(rango) for rango in hoja.merged_cells.ranges},
            {"A3:A5", "E3:E5", "E6:E7"},
        )
        template_path = (
            Path(__file__).resolve().parent.parent
            / "app"
            / "static"
            / "templates"
            / "cideh_modelo.xlsx"
        )
        modelo = load_workbook(template_path).active
        self.assertEqual(hoja["A3"].fill.fgColor.rgb, modelo["A3"].fill.fgColor.rgb)
        self.assertEqual(hoja["B6"].fill.fgColor.rgb, modelo["B6"].fill.fgColor.rgb)
        self.assertEqual(hoja["B7"].fill.fgColor.rgb, modelo["B7"].fill.fgColor.rgb)
        valores = load_workbook(
            BytesIO(respuesta_excel.data),
            data_only=True,
        )["CIDEH"]
        self.assertAlmostEqual(valores["E6"].value, 3.095)
        self.assertAlmostEqual(valores["B8"].value, 3.095)

        self.assertEqual(respuesta_excel_completo.status_code, 200)
        libro_completo = load_workbook(
            BytesIO(respuesta_excel_completo.data),
            data_only=False,
        )
        hoja_completa = libro_completo["CIDEH"]
        self.assertEqual(hoja_completa["B11"].value, "Facultad B")
        self.assertEqual(hoja_completa["A10"].value, "CLASE")
        self.assertEqual(hoja_completa["A13"].value, "ASIGNATURA II")
        self.assertEqual(hoja_completa["A14"].value, "TOTAL")
        self.assertAlmostEqual(hoja_completa["E13"].value, 4.00)


if __name__ == "__main__":
    unittest.main()
