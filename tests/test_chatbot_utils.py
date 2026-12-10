import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from flask import Flask, render_template

from app import db
from app.models.model import AyudaPreguntaEvaluacion, PreguntaEvaluacion, Usuarios
from app.routes.chatbot import chatbot_bp
from app.utils.chatbot_utils import MENSAJE_FUERA_DE_ALCANCE, responder_pregunta
from app.utils.id_utils import encode_id


class ResponderPreguntaTests(unittest.TestCase):
    def setUp(self):
        templates = Path(__file__).resolve().parent.parent / "app" / "templates"
        self.app = Flask(__name__, template_folder=str(templates))
        self.app.config.update(
            SQLALCHEMY_DATABASE_URI="sqlite://",
            SQLALCHEMY_TRACK_MODIFICATIONS=False,
            SECRET_KEY="chatbot-test-secret",
            WTF_CSRF_ENABLED=False,
        )
        self.app.jinja_env.globals["csrf_token"] = lambda: "test-csrf-token"
        self.app.register_blueprint(chatbot_bp)

        def render_base():
            return render_template(
                "layout_base.html",
                pregunta=SimpleNamespace(id=1, texto="¿Cómo aporta al equipo?"),
                usuario=SimpleNamespace(id=2),
                categoria=SimpleNamespace(id=3),
            )

        self.app.add_url_rule(
            "/test/team-question",
            endpoint="desempeno_bp.evaluacion",
            view_func=render_base,
        )
        self.app.add_url_rule(
            "/test/self-question",
            endpoint="desempeno_bp.autoevaluacion",
            view_func=render_base,
        )
        self.app.add_url_rule(
            "/test/other-page",
            endpoint="panel_bp.panel",
            view_func=render_base,
        )
        for index, endpoint in enumerate(
            (
                "usuario_bp.edit_perfil",
                "usuario_bp.list",
                "desempeno_bp.tipo_evaluaciones",
                "desempeno_bp.resultados_globales_configuracion",
                "desempeno_bp.resultados_especificos_configuracion",
                "equipo_bp.mi_equipo",
                "unidad_bp.list",
                "periodo_bp.list",
                "evaluacion_bp.list_evaluaciones",
                "login_bp.logout",
            )
        ):
            self.app.add_url_rule(
                f"/test/navigation-{index}",
                endpoint=endpoint,
                view_func=lambda: "",
            )

        db.init_app(self.app)
        self.app_context = self.app.app_context()
        self.app_context.push()
        PreguntaEvaluacion.__table__.create(db.engine)
        AyudaPreguntaEvaluacion.__table__.create(db.engine)
        Usuarios.__table__.create(db.engine)

    def tearDown(self):
        db.session.remove()
        Usuarios.__table__.drop(db.engine)
        AyudaPreguntaEvaluacion.__table__.drop(db.engine)
        PreguntaEvaluacion.__table__.drop(db.engine)
        db.engine.dispose()
        self.app_context.pop()

    def agregar_ayuda(self, pregunta_id, palabras_clave, activo=True, pregunta_activa=True):
        pregunta = PreguntaEvaluacion(
            id=pregunta_id,
            texto=f"Enunciado de evaluación {pregunta_id}",
            peso=1,
            dimension_evaluacion_id=1,
            activo=pregunta_activa,
            created_user=1,
            updated_user=1,
        )
        db.session.add(pregunta)
        db.session.flush()
        db.session.add(
            AyudaPreguntaEvaluacion(
                pregunta_evaluaciones_id=pregunta_id,
                palabras_clave=palabras_clave,
                explicacion=f"Explicación {pregunta_id}",
                orientacion=f"Orientación {pregunta_id}",
                activo=activo,
                created_user=1,
                updated_user=1,
            )
        )
        db.session.commit()

    def test_busca_por_numero_y_devuelve_explicacion_y_orientacion(self):
        self.agregar_ayuda(1, "relaciones académicas")

        respuesta = responder_pregunta("¿Qué significa la pregunta número 1?")

        self.assertIn("Pregunta 1: Enunciado de evaluación 1", respuesta)
        self.assertIn("Explicación 1", respuesta)
        self.assertIn("Orientación 1", respuesta)

    def test_busca_palabras_clave_sin_distinguir_tildes(self):
        self.agregar_ayuda(2, "relaciones académicas; intercambio de saberes")

        respuesta = responder_pregunta("¿Qué evalúa el intercambio de saberes?")

        self.assertIn("Explicación 2", respuesta)

    def test_no_devuelve_ayudas_inactivas(self):
        self.agregar_ayuda(3, "planeación del equipo", activo=False)

        respuesta = responder_pregunta("¿Qué significa la pregunta 3?")

        self.assertIn("No encontré una ayuda activa", respuesta)
        self.assertNotIn("Explicación 3", respuesta)

    def test_no_devuelve_ayuda_de_una_pregunta_inactiva(self):
        self.agregar_ayuda(7, "planeación del equipo", pregunta_activa=False)

        respuesta = responder_pregunta("¿Qué significa la pregunta 7?")

        self.assertIn("No encontré una ayuda activa", respuesta)

    def test_busca_por_enunciado_completo(self):
        self.agregar_ayuda(8, "relaciones académicas")

        respuesta = responder_pregunta("¿Qué significa: Enunciado de evaluación 8?")

        self.assertIn("Explicación 8", respuesta)

    def test_contexto_de_pregunta_visible_tiene_prioridad(self):
        self.agregar_ayuda(9, "relaciones académicas")
        self.agregar_ayuda(10, "planeación del equipo")

        respuesta = responder_pregunta("¿Qué significa esta pregunta?", pregunta_id=10)

        self.assertIn("Explicación 10", respuesta)
        self.assertNotIn("Explicación 9", respuesta)

    def test_contexto_sin_ayuda_no_usa_otra_pregunta(self):
        self.agregar_ayuda(11, "relaciones académicas")

        respuesta = responder_pregunta("¿Qué significa esta pregunta?", pregunta_id=12)

        self.assertIn("No hay una ayuda activa disponible", respuesta)
        self.assertNotIn("Explicación 11", respuesta)

    def test_contexto_rechaza_consultas_ajenas_a_la_evaluacion(self):
        self.agregar_ayuda(13, "relaciones académicas")

        respuesta = responder_pregunta("¿Cómo cambio mi contraseña?", pregunta_id=13)

        self.assertEqual(respuesta, MENSAJE_FUERA_DE_ALCANCE)

    def test_pide_precision_si_hay_empate_de_palabras_clave(self):
        self.agregar_ayuda(4, "colaboración académica")
        self.agregar_ayuda(5, "colaboracion academica")

        respuesta = responder_pregunta("¿Qué evalúa la colaboración académica?")

        self.assertIn("coincide con varias preguntas", respuesta)

    def test_conserva_respuestas_generales_para_otros_temas(self):
        respuesta = responder_pregunta("¿Cómo consulto mi equipo?")

        self.assertIn("menú Equipo", respuesta)

    def test_endpoint_devuelve_la_ayuda_en_json(self):
        self.agregar_ayuda(6, "planeación institucional")
        cliente = self.app.test_client()
        with cliente.session_transaction() as sesion:
            sesion["user_id"] = 1

        respuesta = cliente.post(
            "/chatbot/mensaje",
            json={"mensaje": "¿Qué significa esta pregunta?", "pregunta_id": 6}
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("Explicación 6", respuesta.get_json()["respuesta"])

    def test_endpoint_rechaza_un_id_contextual_invalido(self):
        cliente = self.app.test_client()
        with cliente.session_transaction() as sesion:
            sesion["user_id"] = 1

        respuesta = cliente.post(
            "/chatbot/mensaje",
            json={"mensaje": "¿Qué significa esta pregunta?", "pregunta_id": True}
        )

        self.assertEqual(respuesta.status_code, 400)
        self.assertIn("ID de la pregunta", respuesta.get_json()["error"])

    def test_widget_solo_aparece_en_preguntas_de_evaluacion_de_equipo(self):
        cliente = self.app.test_client()
        with cliente.session_transaction() as sesion:
            sesion.update(
                user_id=1,
                user_rol="USUARIO",
                user_avatar="",
                user_name="Evaluador",
                user_cargo="Docente",
                tipo_id="2",
            )

        respuesta_equipo = cliente.get("/test/team-question")
        self.assertIn(b'id="chatbot-widget"', respuesta_equipo.data)
        self.assertIn(b"Hola, soy tu <strong>Asistente SGD</strong>", respuesta_equipo.data)
        self.assertIn(b'data-question-text="\xc2\xbfC\xc3\xb3mo aporta al equipo?"', respuesta_equipo.data)

        with cliente.session_transaction() as sesion:
            sesion["tipo_id"] = "1"
        respuesta_autoevaluacion = cliente.get("/test/self-question")
        self.assertNotIn(b'id="chatbot-widget"', respuesta_autoevaluacion.data)

        with cliente.session_transaction() as sesion:
            sesion["tipo_id"] = "2"
        respuesta_otra_pagina = cliente.get("/test/other-page")
        self.assertNotIn(b'id="chatbot-widget"', respuesta_otra_pagina.data)

    def test_editar_muestra_y_conserva_los_datos_de_creacion(self):
        self.agregar_ayuda(14, "relaciones académicas")
        db.session.add(
            Usuarios(
                id=123,
                usuario="creador",
                clave="hash",
                imagen="avatar.png",
                codigo="CREADOR",
                documento="123456",
                nombre="Ana Creadora",
                correo="ana@example.com",
                nivel_contribucion_id=1,
                unidad_id="UNIDAD",
                cargo_id="CARGO",
                rol_id=1,
                created_user=123,
                updated_user=123,
            )
        )
        ayuda = AyudaPreguntaEvaluacion.query.filter_by(pregunta_evaluaciones_id=14).one()
        ayuda.created_user = 123
        ayuda.created_date = datetime(2020, 5, 6, 7, 8)
        db.session.commit()

        cliente = self.app.test_client()
        with cliente.session_transaction() as sesion:
            sesion.update(user_id=450, user_rol="ADMINISTRADOR")

        url_edicion = f"/chatbot/ayudas/editar/{encode_id(ayuda.id)}"
        pagina = cliente.get(url_edicion)

        self.assertEqual(pagina.status_code, 200)
        self.assertRegex(
            pagina.get_data(as_text=True),
            r'<input id="created_user"[^>]*value="Ana Creadora"[^>]*disabled>',
        )
        self.assertIn(b'value="06/05/2020 07:08"', pagina.data)

        respuesta = cliente.post(
            url_edicion,
            data={
                "palabras_clave": "nuevas palabras",
                "explicacion": "Explicación modificada",
                "orientacion": "Orientación modificada",
                "activo": "True",
                "created_user": "999",
                "created_date": "01/01/2026 00:00",
            },
        )

        self.assertEqual(respuesta.status_code, 302)
        ayuda_actualizada = db.session.get(AyudaPreguntaEvaluacion, ayuda.id)
        self.assertEqual(ayuda_actualizada.created_user, 123)
        self.assertEqual(ayuda_actualizada.created_date, datetime(2020, 5, 6, 7, 8))
        self.assertEqual(ayuda_actualizada.updated_user, 450)
        self.assertEqual(ayuda_actualizada.explicacion, "Explicación modificada")

    def test_listado_permite_eliminar_una_ayuda_sin_eliminar_su_pregunta(self):
        self.agregar_ayuda(16, "trabajo colaborativo")
        ayuda = AyudaPreguntaEvaluacion.query.filter_by(pregunta_evaluaciones_id=16).one()

        cliente = self.app.test_client()
        with cliente.session_transaction() as sesion:
            sesion.update(
                user_id=450,
                user_rol="ADMINISTRADOR",
                user_avatar="",
                user_name="Administrador",
                user_cargo="Administrador",
            )

        pagina = cliente.get("/chatbot/ayudas")
        self.assertEqual(pagina.status_code, 200)
        self.assertIn(b'data-page-length="7"', pagina.data)
        self.assertIn(b'class="btn-group" role="group"', pagina.data)
        self.assertIn(b'aria-label="Eliminar ayuda"', pagina.data)

        respuesta = cliente.post(f"/chatbot/ayudas/eliminar/{encode_id(ayuda.id)}")

        self.assertEqual(respuesta.status_code, 302)
        self.assertIsNone(db.session.get(AyudaPreguntaEvaluacion, ayuda.id))
        self.assertIsNotNone(db.session.get(PreguntaEvaluacion, 16))


if __name__ == "__main__":
    unittest.main()
