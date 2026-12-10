import unittest
from unittest.mock import Mock, patch

from flask import Flask

from app.models.model import TipoEvaluaciones
from app.routes.desempeno import desempeno_bp
from app.routes.panel import panel_bp


class DesempenoSessionTests(unittest.TestCase):
    def test_sesion_incompleta_no_crea_bucle_de_redirecciones(self):
        app = Flask(__name__)
        app.secret_key = "test-secret"
        app.register_blueprint(panel_bp)
        app.register_blueprint(desempeno_bp)
        app.add_url_rule(
            "/login",
            endpoint="login_bp.login",
            view_func=lambda: "login",
        )

        cliente = app.test_client()
        with cliente.session_transaction() as sesion:
            sesion["user_id"] = 1

        respuesta = cliente.get("/panel", follow_redirects=True)

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.request.path, "/login")
        self.assertEqual(len(respuesta.history), 2)
        with cliente.session_transaction() as sesion:
            self.assertNotIn("user_id", sesion)

    def test_error_al_cargar_tipos_devuelve_500_sin_redirigir_al_panel(self):
        app = Flask(__name__)
        app.secret_key = "test-secret"
        app.config["PROPAGATE_EXCEPTIONS"] = False
        app.register_blueprint(panel_bp)
        app.register_blueprint(desempeno_bp)
        consulta = Mock()
        consulta.filter.side_effect = RuntimeError("Fallo de consulta")

        with (
            app.app_context(),
            patch.object(TipoEvaluaciones, "query", consulta),
        ):
            cliente = app.test_client()
            with cliente.session_transaction() as sesion:
                sesion.update(user_id=1, user_codigo="USR-1")

            respuesta = cliente.get("/panel", follow_redirects=True)

        self.assertEqual(respuesta.status_code, 500)
        self.assertEqual(len(respuesta.history), 1)


if __name__ == "__main__":
    unittest.main()
