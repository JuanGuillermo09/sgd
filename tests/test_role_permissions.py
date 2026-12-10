import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from flask import Flask, render_template, url_for

from app import db
from app.models.model import (
    AyudaPreguntaEvaluacion,
    CategoriaEvaluacion,
    PeriodoEvaluaciones,
    PreguntaEvaluacion,
    TipoEvaluaciones,
    Unidades,
    Usuarios,
)
from app.routes.chatbot import chatbot_bp
from app.routes.desempeno import desempeno_bp
from app.routes.equipo import equipo_bp
from app.routes.evaluacion import evaluacion_bp
from app.routes.usuario import usuario_bp


class RolePermissionTests(unittest.TestCase):
    def setUp(self):
        templates = Path(__file__).resolve().parent.parent / "app" / "templates"
        self.app = Flask(__name__, template_folder=str(templates))
        self.app.config.update(
            SECRET_KEY="role-permissions-test",
            WTF_CSRF_ENABLED=False,
            SQLALCHEMY_DATABASE_URI="sqlite://",
            SQLALCHEMY_TRACK_MODIFICATIONS=False,
        )
        db.init_app(self.app)
        self.app.jinja_env.globals["csrf_token"] = lambda: "test-csrf-token"
        self.app.register_blueprint(usuario_bp)
        self.app.register_blueprint(equipo_bp)
        self.app.register_blueprint(desempeno_bp)
        self.app.register_blueprint(evaluacion_bp)
        self.app.register_blueprint(chatbot_bp)
        self.app.add_url_rule(
            "/inicio",
            endpoint="inicio_bp.inicio",
            view_func=lambda: "inicio",
        )
        self.app.add_url_rule(
            "/login",
            endpoint="login_bp.login",
            view_func=lambda: "login",
        )
        self.app.add_url_rule(
            "/logout",
            endpoint="login_bp.logout",
            view_func=lambda: "logout",
        )
        for index, endpoint in enumerate(
            (
                "panel_bp.panel",
                "unidad_bp.list",
                "periodo_bp.list",
            )
        ):
            self.app.add_url_rule(
                f"/navigation/{index}",
                endpoint=endpoint,
                view_func=lambda: "",
            )
        self.app.add_url_rule(
            "/menu",
            endpoint="test_menu",
            view_func=lambda: render_template("layout_base.html"),
        )
        self.app.register_error_handler(
            404,
            lambda error: (render_template("errors/404.html"), 404),
        )
        self.client = self.app.test_client()
        self.app_context = self.app.app_context()
        self.app_context.push()

    def tearDown(self):
        db.session.remove()
        self.app_context.pop()

    def set_role(self, role):
        with self.client.session_transaction() as session:
            session.update(
                user_id=1,
                user_rol=role,
                user_avatar="",
                user_name="Usuario de prueba",
                user_cargo="Cargo de prueba",
            )

    def endpoint_url(self, endpoint):
        with self.app.test_request_context():
            return url_for(endpoint)

    def test_gestion_menu_only_shows_evaluaciones_and_chatbot_in_configuracion(self):
        self.set_role("GESTION")

        response = self.client.get("/menu")

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            self.endpoint_url("evaluacion_bp.list_evaluaciones").encode(),
            response.data,
        )
        self.assertIn(
            self.endpoint_url("chatbot_bp.listar_ayudas").encode(),
            response.data,
        )
        self.assertNotIn(self.endpoint_url("usuario_bp.list").encode(), response.data)
        self.assertNotIn(self.endpoint_url("unidad_bp.list").encode(), response.data)
        self.assertNotIn(self.endpoint_url("periodo_bp.list").encode(), response.data)
        self.assertNotIn(
            self.endpoint_url(
                "desempeno_bp.resultados_globales_configuracion"
            ).encode(),
            response.data,
        )
        self.assertNotIn(
            self.endpoint_url(
                "desempeno_bp.resultados_especificos_configuracion"
            ).encode(),
            response.data,
        )

    def test_administrador_y_rrhh_ven_toda_configuracion(self):
        configuration_endpoints = (
            "usuario_bp.list",
            "unidad_bp.list",
            "periodo_bp.list",
            "evaluacion_bp.list_evaluaciones",
            "chatbot_bp.listar_ayudas",
            "desempeno_bp.resultados_globales_configuracion",
            "desempeno_bp.resultados_especificos_configuracion",
        )
        for role in ("ADMINISTRADOR", "RRHH"):
            with self.subTest(role=role):
                self.set_role(role)
                response = self.client.get("/menu")

                self.assertEqual(response.status_code, 200)
                for endpoint in configuration_endpoints:
                    self.assertIn(self.endpoint_url(endpoint).encode(), response.data)

    def test_estudiante_no_ve_equipo_y_no_puede_abrir_sus_rutas_directamente(self):
        self.set_role("ESTUDIANTE")

        menu_response = self.client.get("/menu")
        equipo_response = self.client.get("/mi_equipo")
        edit_response = self.client.get("/editar_equipo/id-invalido")

        self.assertNotIn(
            self.endpoint_url("equipo_bp.mi_equipo").encode(),
            menu_response.data,
        )
        self.assertEqual(equipo_response.status_code, 404)
        self.assertIn(b"la p\xc3\xa1gina no est\xc3\xa1 disponible", equipo_response.data.lower())
        self.assertEqual(edit_response.status_code, 404)
        self.assertIn(b"la p\xc3\xa1gina no est\xc3\xa1 disponible", edit_response.data.lower())

    def test_rrhh_can_access_user_configuration_but_gestion_cannot(self):
        users_query = MagicMock()
        users_query.order_by.return_value.all.return_value = []
        with (
            patch.object(Usuarios, "query", users_query),
            patch("app.routes.usuario.render_template", return_value="users"),
        ):
            self.set_role("RRHH")
            allowed = self.client.get("/usuarios/listar-usuarios")
            self.set_role("GESTION")
            denied = self.client.get("/usuarios/listar-usuarios")

        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(denied.status_code, 404)
        self.assertIn(b"la p\xc3\xa1gina no est\xc3\xa1 disponible", denied.data.lower())

    def test_gestion_no_puede_abrir_resultados_de_configuracion_por_url(self):
        self.set_role("GESTION")

        response = self.client.get(
            self.endpoint_url("desempeno_bp.resultados_globales_configuracion")
        )

        self.assertEqual(response.status_code, 404)
        self.assertIn(b"la p\xc3\xa1gina no est\xc3\xa1 disponible", response.data.lower())

    def test_rrhh_puede_ver_resultados_individuales_desde_usuarios(self):
        usuario = SimpleNamespace(
            id=1,
            codigo="USUARIO-1",
            unidad_id="UNIDAD-1",
            evaluador_id="OTRO-USUARIO",
        )
        usuarios_query = MagicMock()
        usuarios_query.get_or_404.return_value = usuario
        periodos_query = MagicMock()
        periodos_query.outerjoin.return_value.filter.return_value.distinct.return_value.all.return_value = []
        unidades_query = MagicMock()
        unidades_query.filter_by.return_value.first.return_value = None

        with (
            patch.object(Usuarios, "query", usuarios_query),
            patch.object(PeriodoEvaluaciones, "query", MagicMock()),
            patch.object(Unidades, "query", unidades_query),
            patch(
                "app.routes.desempeno.db.session.query",
                return_value=periodos_query,
            ),
            patch("app.routes.desempeno.decode_id", return_value=1),
            patch(
                "app.routes.desempeno._consultar_respuestas_resultado",
                return_value=[],
            ),
            patch("app.routes.desempeno.render_template", return_value="results"),
        ):
            self.set_role("RRHH")
            with self.client.session_transaction() as session:
                session["user_codigo"] = "VISOR"

            listado = self.client.get(
                "/desempeno/resultados/id-usuario?origen=configuracion"
            )
            detalle = self.client.get(
                "/desempeno/resultado/id-usuario/perido/1?origen=configuracion"
            )
            fuera_de_configuracion = self.client.get(
                "/desempeno/resultados/id-usuario?origen=gestion"
            )

        self.assertEqual(listado.status_code, 200)
        self.assertEqual(detalle.status_code, 200)
        self.assertEqual(fuera_de_configuracion.status_code, 404)

    def test_gestion_can_access_evaluations_and_chatbot_administration(self):
        categories_query = MagicMock()
        categories_query.order_by.return_value.all.return_value = []
        types_query = MagicMock()
        types_query.filter.return_value.order_by.return_value.all.return_value = []
        questions_query = MagicMock()
        questions_query.outerjoin.return_value.filter.return_value.order_by.return_value.all.return_value = []
        help_query = MagicMock()
        help_query.join.return_value.order_by.return_value.all.return_value = []

        with (
            patch.object(CategoriaEvaluacion, "query", categories_query),
            patch.object(TipoEvaluaciones, "query", types_query),
            patch.object(PreguntaEvaluacion, "query", questions_query),
            patch.object(AyudaPreguntaEvaluacion, "query", help_query),
            patch("app.routes.evaluacion.render_template", return_value="evaluations"),
            patch("app.routes.chatbot.render_template", return_value="chatbot"),
        ):
            self.set_role("GESTION")
            evaluations = self.client.get("/evaluacion/listar-evaluaciones")
            chatbot = self.client.get("/chatbot/ayudas")

        self.assertEqual(evaluations.status_code, 200)
        self.assertEqual(chatbot.status_code, 200)


if __name__ == "__main__":
    unittest.main()
