import unittest
from datetime import datetime
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from flask import Flask
from openpyxl import load_workbook

from app.models.model import PeriodoEvaluaciones, Unidades, Usuarios
from app.routes.desempeno import _filas_reporte, desempeno_bp
from app.utils.id_utils import encode_id
from app.utils.reportes_exportacion import (
    generar_excel_reporte,
    generar_excel_reporte_especifico,
    generar_pdf_resultados,
    nombre_archivo_reporte,
    nombre_archivo_reporte_especifico,
    _tarjeta_dimension_iluo,
)


class ReportesExportacionTests(unittest.TestCase):
    def test_nombre_archivo_limpia_persona_y_periodo(self):
        nombre = nombre_archivo_reporte(
            "José Pérez",
            "Periodo #1",
            "pdf",
        )

        self.assertEqual(nombre, "REPORTE_jose_perez_periodo_1.pdf")

    def test_nombre_archivo_rechaza_formatos_no_permitidos(self):
        with self.assertRaises(ValueError):
            nombre_archivo_reporte("Ana", "2026", "csv")

    def test_pdf_de_resultados_renderiza_tarjetas_iluo_y_respuestas_normales(self):
        archivo = generar_pdf_resultados(
            "Ana Pérez",
            "2026-1",
            [
                {
                    "nombre": "Competencias",
                    "tipo_informe": "ILUO",
                    "items": [
                        {
                            "dimension": "Trabajo en equipo",
                            "imagen": None,
                            "respuesta": "Autónoma",
                            "peso": 0.75,
                        }
                    ],
                },
                {
                    "nombre": "Conocimientos",
                    "tipo_informe": "TEXTO",
                    "items": [
                        {
                            "dimension": "Comunicación",
                            "imagen": None,
                            "respuesta": "Se comunica claramente",
                            "peso": 0.5,
                        }
                    ],
                },
            ],
            [
                {
                    "peso": 0.25,
                    "titulo": "Identifica y se apropia",
                    "descripcion": "Descripción del nivel inicial.",
                },
                {
                    "peso": 0.5,
                    "titulo": "Lleva a la práctica",
                    "descripcion": "Descripción del nivel práctico.",
                },
                {
                    "peso": 1,
                    "titulo": "Optimiza y amplia su impacto",
                    "descripcion": "Descripción del nivel experto.",
                },
                {
                    "peso": 0.75,
                    "titulo": "Usa con autonomía y consistencia",
                    "descripcion": "Descripción del nivel avanzado.",
                },
            ],
        )

        self.assertTrue(archivo.read().startswith(b"%PDF-"))

    def test_pdf_cabecera_dimension_respeta_padding_de_tarjeta(self):
        ancho_tarjeta = 200
        niveles = [
            {"peso": 0.25, "titulo": "Nivel 1", "descripcion": "Inicial"},
            {"peso": 0.5, "titulo": "Nivel 2", "descripcion": "Medio"},
            {"peso": 0.75, "titulo": "Nivel 3", "descripcion": "Avanzado"},
            {"peso": 1, "titulo": "Nivel 4", "descripcion": "Experto"},
        ]
        tarjeta = _tarjeta_dimension_iluo(
            {
                "dimension": "Compromiso",
                "imagen": None,
                "peso": 0.75,
            },
            ancho_tarjeta,
            niveles,
        )
        cabecera_dimension = tarjeta._cellvalues[0][0]

        self.assertEqual(
            sum(cabecera_dimension._argW),
            ancho_tarjeta - 14,
        )

    def test_excel_incluye_metadatos_y_trata_respuestas_como_texto(self):
        archivo = generar_excel_reporte(
            "Ana Pérez",
            "2026-1",
            ["Pregunta", "Respuesta"],
            [["Pregunta", "=SUM(1,1)"]],
        )
        libro = load_workbook(BytesIO(archivo.getvalue()), data_only=False)
        hoja = libro["Resultados"]

        self.assertEqual(hoja["B1"].value, "Ana Pérez")
        self.assertEqual(hoja["B2"].value, "2026-1")
        self.assertEqual(hoja["B5"].value, "=SUM(1,1)")
        self.assertEqual(hoja["B5"].data_type, "s")
        self.assertEqual(hoja.auto_filter.ref, "A4:B5")

    def test_excel_peso_conserva_valor_numerico_de_base_de_datos(self):
        opcion = SimpleNamespace(peso=0.75, texto="Respuesta")
        filas = _filas_reporte([
            (None, None, opcion, None, None, None),
        ])
        archivo = generar_excel_reporte(
            "Ana Pérez",
            "2026-1",
            ["Categoría", "Dimensión", "Pregunta", "Respuesta", "Peso"],
            filas,
        )
        hoja = load_workbook(BytesIO(archivo.getvalue()))["Resultados"]

        self.assertEqual(filas[0][-1], 0.75)
        self.assertEqual(hoja["E5"].value, 0.75)
        self.assertEqual(hoja["E5"].data_type, "n")

    def test_excel_especifico_exporta_detalles_y_filtros_seleccionados(self):
        resultados = {
            "total_usuarios": 1,
            "total_evaluaciones": 1,
            "total_respuestas": 1,
            "evaluaciones": [
                {
                    "id": 8,
                    "fecha": datetime(2025, 12, 2, 12, 22),
                    "evaluado": {
                        "nombre": "Persona Evaluada",
                        "codigo": "COD-1",
                        "documento": "12345",
                    },
                    "unidad": "Unidad A",
                    "categoria": "Competencias",
                    "evaluador": "Persona Evaluadora",
                    "respuestas": [
                        {
                            "dimension": "Colaboración",
                            "pregunta": "Pregunta de ejemplo",
                            "respuesta": "=1+1",
                            "peso": 0.75,
                        }
                    ],
                    "observaciones": ["=1+1\n\nComentario detallado"],
                    "dimensiones": ["Colaboración"],
                },
                {
                    "id": 9,
                    "fecha": datetime(2025, 12, 3, 10, 5),
                    "evaluado": {
                        "nombre": "Otra Persona",
                        "codigo": "COD-2",
                        "documento": "67890",
                    },
                    "unidad": "Unidad A",
                    "categoria": "Competencias",
                    "evaluador": "Persona Evaluadora",
                    "respuestas": [],
                    "observaciones": ["Sin respuestas cuantitativas"],
                    "dimensiones": ["Colaboración"],
                }
            ],
        }
        filtros = {
            "unidad": "Unidad A",
            "tipo": "Desempeño",
            "categoria": "Competencias",
        }

        archivo = generar_excel_reporte_especifico(
            "2025-2",
            resultados,
        )
        libro = load_workbook(BytesIO(archivo.getvalue()), data_only=False)

        self.assertEqual(set(libro.sheetnames), {"Resultados específicos"})
        hoja = libro["Resultados específicos"]
        self.assertEqual(
            [celda.value for celda in hoja[1]],
            [
                "periodo",
                "categoria",
                "unidad",
                "evaluado_id",
                "documento",
                "evaluado",
                "Colaboración",
                "texto",
                "evaluador",
                "fecha",
            ],
        )
        self.assertEqual(hoja["A2"].value, "Periodo 2025-2")
        self.assertEqual(hoja["D2"].value, "COD-1")
        self.assertEqual(hoja["G2"].value, 0.75)
        self.assertEqual(
            hoja["H2"].value,
            "=1+1 Comentario detallado",
        )
        self.assertEqual(hoja["H2"].data_type, "s")
        self.assertFalse(hoja["H2"].alignment.wrap_text)
        self.assertLessEqual(hoja.column_dimensions["G"].width, 32)
        self.assertIsNone(hoja.row_dimensions[2].height)
        self.assertEqual(hoja["I2"].value, "Persona Evaluadora")
        self.assertEqual(hoja["J2"].value, "2/12/2025 12:22")
        self.assertIsNone(hoja["G3"].value)
        self.assertEqual(hoja["H3"].value, "Sin respuestas cuantitativas")
        self.assertEqual(hoja.auto_filter.ref, "A1:J3")

        self.assertEqual(
            nombre_archivo_reporte_especifico("2025-2", filtros),
            "REPORTE_ESPECIFICO_2025_2_unidad_a_desempeno_competencias.xlsx",
        )

    def test_gestion_no_expone_ruta_excel(self):
        app = Flask(__name__)
        app.secret_key = "test-secret"
        app.register_blueprint(desempeno_bp)
        app.add_url_rule(
            "/inicio",
            endpoint="inicio_bp.inicio",
            view_func=lambda: "",
        )

        respuesta = app.test_client().get(
            "/desempeno/resultados/abc/1/descargar/gestion/excel"
        )

        self.assertEqual(respuesta.status_code, 404)

    def test_usuario_sin_rol_configuracion_no_puede_descargar_excel(self):
        app = Flask(__name__)
        app.secret_key = "test-secret"
        app.register_blueprint(desempeno_bp)
        app.add_url_rule(
            "/inicio",
            endpoint="inicio_bp.inicio",
            view_func=lambda: "",
        )

        cliente = app.test_client()
        with cliente.session_transaction() as sesion:
            sesion.update(user_id=1, user_rol="USUARIO")

        respuesta = cliente.get(
            "/desempeno/resultados/abc/1/descargar/configuracion/xlsx"
        )

        self.assertEqual(respuesta.status_code, 404)

    def test_descarga_excel_configuracion_entrega_archivo(self):
        app = Flask(__name__)
        app.secret_key = "test-secret"
        app.register_blueprint(desempeno_bp)
        usuario = SimpleNamespace(id=12, nombre="Ana Pérez", codigo="ANA")
        periodo = SimpleNamespace(id=3, nombre="2026-1")
        consulta_usuario = SimpleNamespace(
            get_or_404=lambda _: usuario
        )
        consulta_periodo = SimpleNamespace(
            get_or_404=lambda _: periodo
        )

        with (
            app.app_context(),
            patch.object(Usuarios, "query", consulta_usuario),
            patch.object(PeriodoEvaluaciones, "query", consulta_periodo),
            patch(
                "app.routes.desempeno._tiene_evaluacion_resultado",
                return_value=True,
            ),
            patch(
                "app.routes.desempeno._consultar_respuestas_resultado",
                return_value=[],
            ),
        ):
            cliente = app.test_client()
            with cliente.session_transaction() as sesion:
                sesion.update(user_id=1, user_rol="ADMINISTRADOR")

            respuesta = cliente.get(
                "/desempeno/resultados/"
                f"{encode_id(usuario.id)}/{periodo.id}/"
                "descargar/configuracion/xlsx"
            )

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn(
            "REPORTE_ana_perez_2026_1.xlsx",
            respuesta.headers["Content-Disposition"],
        )
        self.assertTrue(respuesta.data.startswith(b"PK"))

    def test_descarga_especifica_aplica_los_filtros_seleccionados(self):
        app = Flask(__name__)
        app.secret_key = "test-secret"
        app.register_blueprint(desempeno_bp)
        periodo = SimpleNamespace(id=3, nombre="2025-2")
        filtros = {
            "unidad_codigo": "UNIDAD-A",
            "tipo_id": 2,
            "categoria_id": 4,
            "unidad": "Unidad A",
            "tipo": "Desempeño",
            "categoria": "Competencias",
        }
        resultados = {
            "total_usuarios": 1,
            "total_evaluaciones": 1,
            "total_respuestas": 1,
            "evaluaciones": [
                {
                    "id": 8,
                    "fecha": datetime(2025, 12, 2, 12, 22),
                    "evaluado": {
                        "nombre": "Persona Evaluada",
                        "codigo": "COD-1",
                        "documento": "12345",
                    },
                    "unidad": "Unidad A",
                    "categoria": "Competencias",
                    "evaluador": "Persona Evaluadora",
                    "respuestas": [
                        {
                            "dimension": "Colaboración",
                            "pregunta": "Pregunta de ejemplo",
                            "respuesta": "Nivel alto",
                            "peso": 0.75,
                        }
                    ],
                    "observaciones": ["Comentario detallado"],
                }
            ],
        }

        with (
            app.app_context(),
            patch.object(
                PeriodoEvaluaciones,
                "query",
                SimpleNamespace(get_or_404=lambda _: periodo),
            ),
            patch(
                "app.routes.desempeno._leer_filtros_globales",
                return_value=filtros,
            ),
            patch(
                "app.routes.desempeno._consultar_resultados_especificos",
                return_value=resultados,
            ) as consultar,
        ):
            cliente = app.test_client()
            with cliente.session_transaction() as sesion:
                sesion.update(user_id=1, user_rol="ADMINISTRADOR")

            respuesta = cliente.get(
                "/desempeno/configuracion/resultados_especificos/3/"
                "descargar/xlsx?unidad_codigo=UNIDAD-A&tipo_id=2&categoria_id=4"
            )

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn(
            "REPORTE_ESPECIFICO_2025_2_unidad_a_desempeno_competencias.xlsx",
            respuesta.headers["Content-Disposition"],
        )
        consultar.assert_called_once_with(3, "UNIDAD-A", 2, 4)
        libro = load_workbook(BytesIO(respuesta.data), data_only=False)
        self.assertEqual(
            libro["Resultados específicos"]["G2"].value,
            0.75,
        )

    def test_descarga_pdf_gestion_respeta_acceso_de_supervisor(self):
        app = Flask(__name__)
        app.secret_key = "test-secret"
        app.register_blueprint(desempeno_bp)
        usuario = SimpleNamespace(
            id=12,
            nombre="Ana Pérez",
            codigo="ANA",
            unidad_id="UNIDAD",
            evaluador_id="OTRO",
        )
        periodo = SimpleNamespace(id=3, nombre="2026-1")
        consulta_usuario = SimpleNamespace(
            get_or_404=lambda _: usuario
        )
        consulta_periodo = SimpleNamespace(
            get_or_404=lambda _: periodo
        )
        consulta_unidad = SimpleNamespace(
            filter_by=lambda **_: SimpleNamespace(
                first=lambda: SimpleNamespace(supervisor_id="SUPERVISOR")
            )
        )

        with (
            app.app_context(),
            patch.object(Usuarios, "query", consulta_usuario),
            patch.object(PeriodoEvaluaciones, "query", consulta_periodo),
            patch.object(Unidades, "query", consulta_unidad),
            patch(
                "app.routes.desempeno._tiene_evaluacion_resultado",
                return_value=True,
            ),
            patch(
                "app.routes.desempeno._consultar_respuestas_resultado",
                return_value=[],
            ),
        ):
            cliente = app.test_client()
            with cliente.session_transaction() as sesion:
                sesion.update(
                    user_id=1,
                    user_rol="USUARIO",
                    user_codigo="SUPERVISOR",
                )

            respuesta = cliente.get(
                "/desempeno/resultados/"
                f"{encode_id(usuario.id)}/{periodo.id}/"
                "descargar/gestion/pdf"
            )

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn(
            "REPORTE_ana_perez_2026_1.pdf",
            respuesta.headers["Content-Disposition"],
        )
        self.assertTrue(respuesta.data.startswith(b"%PDF-"))


if __name__ == "__main__":
    unittest.main()
