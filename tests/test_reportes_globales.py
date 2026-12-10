import unittest
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from flask import Flask
from openpyxl import load_workbook

from app import db
from app.models.model import (
    CategoriaEvaluacion,
    DimensionEvaluacion,
    Evaluacion,
    ObservacionEvaluacion,
    OpcionRespuesta,
    PeriodoEvaluaciones,
    PreguntaEvaluacion,
    RespuestaEvaluacion,
    TipoEvaluaciones,
    Unidades,
    Usuarios,
)
from app.routes.desempeno import (
    _agrupar_resultados_globales,
    _consultar_resultados_globales,
    _consultar_resultados_especificos,
    desempeno_bp,
)
from app.utils.reportes_exportacion import (
    generar_excel_reporte_global,
    generar_pdf_reporte_global,
    nombre_archivo_reporte_global,
)


def _resumen_prueba():
    return {
        "total_usuarios": 2,
        "total_evaluaciones": 3,
        "total_respuestas": 4,
        "categorias": [
            {
                "nombre": "=Categoria",
                "tipo_informe": "ILUO",
                "dimensiones": [
                    {
                        "nombre": "Trabajo en equipo",
                        "total": 4,
                        "opciones": [
                            {
                                "label": "25% - Nivel inicial",
                                "cantidad": 2,
                                "porcentaje": 50.0,
                            },
                            {
                                "label": "50% - Nivel medio",
                                "cantidad": 2,
                                "porcentaje": 50.0,
                            },
                        ],
                    }
                ],
            }
        ],
    }


def _registrar_rutas_de_layout(app):
    endpoints = (
        "inicio_bp.inicio",
        "login_bp.logout",
        "panel_bp.panel",
        "usuario_bp.edit_perfil",
        "usuario_bp.list",
        "unidad_bp.list",
        "periodo_bp.list",
        "evaluacion_bp.list_evaluaciones",
        "chatbot_bp.listar_ayudas",
        "equipo_bp.mi_equipo",
    )
    for index, endpoint in enumerate(endpoints):
        app.add_url_rule(
            f"/test/layout-{index}",
            endpoint=endpoint,
            view_func=lambda: "",
        )


class ReportesGlobalesTests(unittest.TestCase):
    def test_iluo_y_opciones_agrupan_cantidad_y_porcentaje_por_dimension(self):
        filas = [
            (1, "Competencias", "ILUO", 10, "Liderazgo", "", 0.25, 2),
            (1, "Competencias", "ILUO", 10, "Liderazgo", "", 0.5, 1),
            (2, "Conocimientos", "TEXTO", 20, "Comunicación", "Alto", None, 3),
            (2, "Conocimientos", "TEXTO", 20, "Comunicación", "Medio", None, 1),
        ]

        categorias = _agrupar_resultados_globales(filas)
        iluo = next(item for item in categorias if item["nombre"] == "Competencias")
        dimension_ilu = iluo["dimensiones"][0]

        self.assertEqual(dimension_ilu["total"], 3)
        self.assertEqual(
            [opcion["label"].split("%", 1)[0] for opcion in dimension_ilu["opciones"]],
            ["25", "50", "75", "100"],
        )
        self.assertEqual(
            [opcion["cantidad"] for opcion in dimension_ilu["opciones"]],
            [2, 1, 0, 0],
        )
        self.assertEqual(
            [opcion["porcentaje"] for opcion in dimension_ilu["opciones"]],
            [66.7, 33.3, 0, 0],
        )

        texto = next(item for item in categorias if item["nombre"] == "Conocimientos")
        opciones_texto = texto["dimensiones"][0]["opciones"]
        self.assertEqual(
            [(opcion["label"], opcion["porcentaje"]) for opcion in opciones_texto],
            [("Alto", 75.0), ("Medio", 25.0)],
        )

    def test_archivo_global_sanea_nombre_y_rechaza_formato_no_permitido(self):
        nombre = nombre_archivo_reporte_global(
            "Periodo #1",
            {"unidad": "Talento Humano", "tipo": None, "categoria": "ILUO"},
            "pdf",
        )

        self.assertEqual(
            nombre,
            "REPORTE_GLOBAL_periodo_1_talento_humano_iluo.pdf",
        )
        with self.assertRaises(ValueError):
            nombre_archivo_reporte_global("2026", {}, "csv")

    def test_pdf_y_excel_globales_son_agregados_y_excel_guarda_texto_seguro(self):
        resumen = _resumen_prueba()
        filtros = {"unidad": None, "tipo": "Competencias", "categoria": None}

        pdf = generar_pdf_reporte_global("2026-1", filtros, resumen)
        excel = generar_excel_reporte_global("2026-1", filtros, resumen)

        self.assertTrue(pdf.read().startswith(b"%PDF-"))
        libro = load_workbook(excel, data_only=False)
        self.assertEqual(set(libro.sheetnames), {"Resumen", "Filtros"})
        hoja = libro["Resumen"]
        self.assertEqual(hoja["A2"].value, "=Categoria")
        self.assertEqual(hoja["A2"].data_type, "s")
        self.assertEqual(hoja["D2"].value, 2)
        self.assertEqual(hoja["F2"].value, 50)
        valores = [
            celda.value
            for hoja_actual in libro.worksheets
            for fila in hoja_actual.iter_rows()
            for celda in fila
        ]
        self.assertNotIn("Ana Pérez", valores)

    def test_menu_global_se_renderiza_para_administrador_y_exige_periodo(self):
        templates = (
            Path(__file__).resolve().parent.parent
            / "app"
            / "templates"
        )
        app = Flask(__name__, template_folder=str(templates))
        app.secret_key = "test-secret"
        app.register_blueprint(desempeno_bp)
        _registrar_rutas_de_layout(app)
        consulta_vacia = SimpleNamespace(
            order_by=lambda *_: consulta_vacia,
            all=lambda: [],
        )

        with (
            app.app_context(),
            patch.object(PeriodoEvaluaciones, "query", consulta_vacia),
            patch.object(Unidades, "query", consulta_vacia),
            patch.object(TipoEvaluaciones, "query", consulta_vacia),
            patch.object(CategoriaEvaluacion, "query", consulta_vacia),
        ):
            cliente = app.test_client()
            with cliente.session_transaction() as sesion:
                sesion.update(
                    user_id=1,
                    user_rol="ADMINISTRADOR",
                    user_avatar="",
                    user_name="Administrador",
                    user_cargo="Administrador",
                )

            respuesta = cliente.get("/desempeno/configuracion/resultados")

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn(b"RESULTADOS GLOBALES", respuesta.data)
        self.assertIn(b"Seleccione un periodo", respuesta.data)
        self.assertIn(b"Configuraci\xc3\xb3n", respuesta.data)

    def test_porcentaje_se_renderiza_en_el_ancho_de_la_barra(self):
        templates = (
            Path(__file__).resolve().parent.parent
            / "app"
            / "templates"
        )
        app = Flask(__name__, template_folder=str(templates))
        app.secret_key = "test-secret"
        app.register_blueprint(desempeno_bp)
        _registrar_rutas_de_layout(app)
        periodo = SimpleNamespace(id=5, nombre="2026-1")

        class ConsultaPeriodos:
            def order_by(self, *_):
                return self

            def all(self):
                return [periodo]

            def get_or_404(self, _):
                return periodo

        consulta_vacia = SimpleNamespace(
            order_by=lambda *_: consulta_vacia,
            all=lambda: [],
        )
        filtros = {
            "unidad_codigo": None,
            "tipo_id": None,
            "categoria_id": None,
            "unidad": None,
            "tipo": None,
            "categoria": None,
        }

        with (
            app.app_context(),
            patch.object(PeriodoEvaluaciones, "query", ConsultaPeriodos()),
            patch.object(Unidades, "query", consulta_vacia),
            patch.object(TipoEvaluaciones, "query", consulta_vacia),
            patch.object(CategoriaEvaluacion, "query", consulta_vacia),
            patch(
                "app.routes.desempeno._leer_filtros_globales",
                return_value=filtros,
            ),
            patch(
                "app.routes.desempeno._consultar_resultados_globales",
                return_value=_resumen_prueba(),
            ),
        ):
            cliente = app.test_client()
            with cliente.session_transaction() as sesion:
                sesion.update(
                    user_id=1,
                    user_rol="ADMINISTRADOR",
                    user_avatar="",
                    user_name="Administrador",
                    user_cargo="Administrador",
                )

            respuesta = cliente.get(
                "/desempeno/configuracion/resultados?periodo_id=5"
            )

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn(b'style="width: 50.0%"', respuesta.data)

    def test_resultados_especificos_renderiza_detalle_individual(self):
        templates = (
            Path(__file__).resolve().parent.parent
            / "app"
            / "templates"
        )
        app = Flask(__name__, template_folder=str(templates))
        app.secret_key = "test-secret"
        app.register_blueprint(desempeno_bp)
        _registrar_rutas_de_layout(app)
        periodo = SimpleNamespace(id=5, nombre="2025-2")

        class ConsultaPeriodos:
            def order_by(self, *_):
                return self

            def all(self):
                return [periodo]

            def get_or_404(self, _):
                return periodo

        consulta_vacia = SimpleNamespace(
            order_by=lambda *_: consulta_vacia,
            all=lambda: [],
        )
        filtros = {
            "unidad_codigo": "UNIDAD-A",
            "tipo_id": 2,
            "categoria_id": 3,
            "unidad": "Unidad A",
            "tipo": "Desempeño",
            "categoria": "Competencias",
        }
        resultados = {
            "total_evaluaciones": 1,
            "total_usuarios": 1,
            "total_respuestas": 1,
            "evaluaciones": [
                {
                    "id": 10,
                    "fecha": datetime(2025, 12, 2, 12, 22),
                    "evaluado": {
                        "nombre": "Persona Evaluada",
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
                    "observaciones": ["Comentario de ejemplo"],
                }
            ],
        }

        with (
            app.app_context(),
            patch.object(PeriodoEvaluaciones, "query", ConsultaPeriodos()),
            patch.object(Unidades, "query", consulta_vacia),
            patch.object(TipoEvaluaciones, "query", consulta_vacia),
            patch.object(CategoriaEvaluacion, "query", consulta_vacia),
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
                sesion.update(
                    user_id=1,
                    user_rol="ADMINISTRADOR",
                    user_avatar="",
                    user_name="Administrador",
                    user_cargo="Administrador",
                )

            respuesta = cliente.get(
                "/desempeno/configuracion/resultados_especificos?periodo_id=5"
            )

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn(b"Persona Evaluada", respuesta.data)
        self.assertIn(b"Persona Evaluadora", respuesta.data)
        self.assertIn(b">Peso<", respuesta.data)
        self.assertIn(b"0.75", respuesta.data)
        self.assertNotIn(b"75%</td>", respuesta.data)
        self.assertIn(b"Comentario de ejemplo", respuesta.data)
        self.assertIn(b"Descargar Excel", respuesta.data)
        self.assertIn(
            b"/desempeno/configuracion/resultados_especificos/5/"
            b"descargar/xlsx?unidad_codigo=UNIDAD-A&amp;tipo_id=2"
            b"&amp;categoria_id=3",
            respuesta.data,
        )
        consultar.assert_called_once_with(5, "UNIDAD-A", 2, 3)

    def test_rrhh_puede_descargar_excel_global_sin_datos_personales(self):
        app = Flask(__name__)
        app.secret_key = "test-secret"
        app.register_blueprint(desempeno_bp)
        periodo = SimpleNamespace(id=4, nombre="2026-1")
        consulta_periodo = SimpleNamespace(
            get_or_404=lambda _: periodo
        )
        filtros = {
            "unidad_codigo": None,
            "tipo_id": None,
            "categoria_id": None,
            "unidad": None,
            "tipo": None,
            "categoria": None,
        }

        with (
            app.app_context(),
            patch.object(PeriodoEvaluaciones, "query", consulta_periodo),
            patch(
                "app.routes.desempeno._leer_filtros_globales",
                return_value=filtros,
            ),
            patch(
                "app.routes.desempeno._consultar_resultados_globales",
                return_value=_resumen_prueba(),
            ),
        ):
            cliente = app.test_client()
            with cliente.session_transaction() as sesion:
                sesion.update(user_id=1, user_rol="RRHH")

            respuesta = cliente.get(
                "/desempeno/configuracion/resultados/4/descargar/xlsx"
            )

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn(
            "REPORTE_GLOBAL_2026_1.xlsx",
            respuesta.headers["Content-Disposition"],
        )
        libro = load_workbook(BytesIO(respuesta.data), data_only=False)
        self.assertEqual(libro["Filtros"]["B2"].value, "2026-1")

    def test_usuario_sin_rol_autorizado_no_accede_al_informe(self):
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

        respuesta = cliente.get("/desempeno/configuracion/resultados_globales")

        self.assertEqual(respuesta.status_code, 404)

    def test_consulta_sql_consolida_un_periodo_y_excluye_registros_inactivos(self):
        app = Flask(__name__)
        app.config.update(
            SQLALCHEMY_DATABASE_URI="sqlite://",
            SQLALCHEMY_TRACK_MODIFICATIONS=False,
        )
        db.init_app(app)

        with app.app_context():
            db.create_all()
            try:
                db.session.add(TipoEvaluaciones(
                    id=1,
                    nombre="Desempeño",
                    imagen="tipo.png",
                    fondo="#ffffff",
                    activo=True,
                    created_user=1,
                    updated_user=1,
                ))
                db.session.add(PeriodoEvaluaciones(
                    id=1,
                    nombre="2026-1",
                    fecha_inicio=date(2026, 1, 1),
                    fecha_fin=date(2026, 6, 30),
                    activo=True,
                    created_user=1,
                    updated_user=1,
                ))
                db.session.add(CategoriaEvaluacion(
                    id=1,
                    nombre="Competencias",
                    imagen="categoria.png",
                    fondo="#ffffff",
                    tipo_informe="ILUO",
                    tipo_evaluacion_id=1,
                    activo=True,
                    created_user=1,
                    updated_user=1,
                ))
                db.session.add_all([
                    Usuarios(
                        id=index,
                        usuario=f"usuario{index}",
                        clave="hash",
                        imagen="avatar.png",
                        codigo=f"U{index}",
                        documento=f"D{index}",
                        nombre=f"Persona {index}",
                        correo=f"persona{index}@example.com",
                        nivel_contribucion_id=1,
                        unidad_id="UNIDAD-A" if index == 1 else "UNIDAD-B",
                        cargo_id="CARGO",
                        rol_id=1,
                        created_user=1,
                        updated_user=1,
                    )
                    for index in range(1, 4)
                ])
                db.session.flush()
                db.session.add_all([
                    Unidades(
                        codigo="UNIDAD-A",
                        nombre="Unidad A",
                        supervisor_id="U1",
                        activo=True,
                        created_user=1,
                        updated_user=1,
                    ),
                    Unidades(
                        codigo="UNIDAD-B",
                        nombre="Unidad B",
                        supervisor_id="U1",
                        activo=True,
                        created_user=1,
                        updated_user=1,
                    ),
                ])
                db.session.add(DimensionEvaluacion(
                    id=1,
                    nombre="Liderazgo",
                    imagen="dimension.png",
                    fondo="#ffffff",
                    categoria_evaluacion_id=1,
                    activo=True,
                    created_user=1,
                    updated_user=1,
                ))
                db.session.add(PreguntaEvaluacion(
                    id=1,
                    texto="Pregunta",
                    peso=1,
                    dimension_evaluacion_id=1,
                    activo=True,
                    created_user=1,
                    updated_user=1,
                ))
                db.session.add_all([
                    OpcionRespuesta(
                        id=index,
                        texto=f"Nivel {index}",
                        peso=peso,
                        pregunta_evaluacion_id=1,
                        activo=True,
                        created_user=1,
                        updated_user=1,
                    )
                    for index, peso in ((1, 0.25), (2, 0.5), (3, 1))
                ])
                db.session.flush()
                db.session.add_all([
                    Evaluacion(
                        id=index,
                        categoria_evaluacion_id=1,
                        periodo_evaluacion_id=1,
                        evaluado_id=f"U{index}",
                        evaluador_id="U3",
                        fecha=datetime(2026, 3, 1),
                        activo=index != 3,
                        created_user=1,
                        updated_user=1,
                    )
                    for index in range(1, 4)
                ])
                db.session.flush()
                db.session.add_all([
                    RespuestaEvaluacion(
                        id=1,
                        evaluacion_id=1,
                        pregunta_evaluacion_id=1,
                        opcion_respuesta_id=1,
                        activo=True,
                        created_user=1,
                        updated_user=1,
                    ),
                    RespuestaEvaluacion(
                        id=2,
                        evaluacion_id=2,
                        pregunta_evaluacion_id=1,
                        opcion_respuesta_id=2,
                        activo=True,
                        created_user=1,
                        updated_user=1,
                    ),
                    RespuestaEvaluacion(
                        id=3,
                        evaluacion_id=1,
                        pregunta_evaluacion_id=1,
                        opcion_respuesta_id=3,
                        activo=False,
                        created_user=1,
                        updated_user=1,
                    ),
                    ObservacionEvaluacion(
                        id=1,
                        evaluacion_id=1,
                        texto="Comentario de prueba",
                        activo=True,
                        created_user=1,
                        created_date=datetime(2026, 3, 1),
                        updated_user=1,
                        updated_date=datetime(2026, 3, 1),
                    ),
                ])
                db.session.commit()

                todos = _consultar_resultados_globales(1)
                unidad_a = _consultar_resultados_globales(
                    1,
                    unidad_codigo="UNIDAD-A",
                )
                resultados_especificos = _consultar_resultados_especificos(
                    1,
                    unidad_codigo="UNIDAD-A",
                    tipo_id=1,
                    categoria_id=1,
                )

                self.assertEqual(todos["total_usuarios"], 2)
                self.assertEqual(todos["total_evaluaciones"], 2)
                self.assertEqual(todos["total_respuestas"], 2)
                niveles = todos["categorias"][0]["dimensiones"][0]["opciones"]
                self.assertEqual(
                    [nivel["cantidad"] for nivel in niveles],
                    [1, 1, 0, 0],
                )
                self.assertEqual(unidad_a["total_usuarios"], 1)
                self.assertEqual(unidad_a["total_respuestas"], 1)
                self.assertEqual(
                    resultados_especificos["total_evaluaciones"],
                    1,
                )
                self.assertEqual(
                    resultados_especificos["total_usuarios"],
                    1,
                )
                self.assertEqual(
                    resultados_especificos["total_respuestas"],
                    1,
                )
                resultado = resultados_especificos["evaluaciones"][0]
                self.assertEqual(resultado["evaluado"]["nombre"], "Persona 1")
                self.assertEqual(resultado["evaluador"], "Persona 3")
                self.assertEqual(resultado["dimensiones"], ["Liderazgo"])
                self.assertEqual(
                    resultado["respuestas"][0]["peso"],
                    0.25,
                )
                self.assertEqual(
                    resultado["observaciones"],
                    ["Comentario de prueba"],
                )
            finally:
                db.session.remove()
                db.engine.dispose()


if __name__ == "__main__":
    unittest.main()
