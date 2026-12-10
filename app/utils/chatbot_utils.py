"""Búsqueda de ayudas de evaluación y respuestas FAQ del asistente SGD."""

import re
import unicodedata

from sqlalchemy.orm import joinedload

from app.models.model import AyudaPreguntaEvaluacion, PreguntaEvaluacion


MENSAJE_FUERA_DE_ALCANCE = (
    "Lo siento, solo estoy diseñado y autorizado para ayudarte con la evaluación "
    "de esta pregunta."
)


def _normalizar(texto):
    """Uniforma mayúsculas, tildes y signos para comparar preguntas y palabras."""
    texto = unicodedata.normalize("NFD", texto.lower().strip())
    sin_tildes = "".join(
        caracter
        for caracter in texto
        if unicodedata.category(caracter) != "Mn"
    )
    return re.sub(r"[^a-z0-9]+", " ", sin_tildes).strip()


def _buscar_ayuda_por_numero(texto, ayudas):
    """Resuelve expresiones como 'pregunta 12' usando el ID real de la pregunta."""
    coincidencia = re.search(
        r"\bpregunta\s+(?:(?:numero|nro|n)\s*)?#?\s*(\d+)\b",
        texto
    )
    if not coincidencia:
        return None, False

    pregunta_id = int(coincidencia.group(1))
    ayuda = next(
        (
            ayuda
            for ayuda in ayudas
            if ayuda.pregunta_evaluaciones_id == pregunta_id
        ),
        None
    )
    return ayuda, True


def _buscar_ayuda_por_enunciado(texto, ayudas):
    """Reconoce cuando el usuario incluye el enunciado completo de la evaluación."""
    for ayuda in ayudas:
        enunciado = _normalizar(ayuda.pregunta_evaluacion.texto)
        if enunciado and enunciado in texto:
            return ayuda
    return None


def _buscar_ayuda_por_palabras_clave(texto, ayudas):
    """Elige la guía con más palabras clave coincidentes y señala los empates."""
    coincidencias = []
    texto_con_limites = f" {texto} "

    for ayuda in ayudas:
        claves = re.split(r"[;,\n|]+", ayuda.palabras_clave or "")
        claves_encontradas = {
            clave_normalizada
            for clave in claves
            if (clave_normalizada := _normalizar(clave))
            and f" {clave_normalizada} " in texto_con_limites
        }
        if claves_encontradas:
            # Las frases de varias palabras aportan más evidencia que términos genéricos.
            puntuacion = sum(len(clave.split()) for clave in claves_encontradas)
            coincidencias.append((puntuacion, ayuda))

    if not coincidencias:
        return None, False

    mejor_puntuacion = max(puntuacion for puntuacion, _ in coincidencias)
    mejores_ayudas = [
        ayuda
        for puntuacion, ayuda in coincidencias
        if puntuacion == mejor_puntuacion
    ]
    if len(mejores_ayudas) > 1:
        return None, True
    return mejores_ayudas[0], False


def _formatear_ayuda(ayuda):
    """Presenta la explicación editorial junto con la orientación para evaluar."""
    pregunta = ayuda.pregunta_evaluacion
    return (
        f"Pregunta {pregunta.id}: {pregunta.texto}\n\n"
        f"¿Qué significa?: {ayuda.explicacion}\n\n"
        f"¿Qué debe observar el evaluador?: {ayuda.orientacion}"
    )


def _responder_faq(texto):
    """Conserva las respuestas generales para consultas ajenas a las evaluaciones."""
    if any(palabra in texto for palabra in ("evaluacion", "desempeno", "preguntas")):
        return (
            "En Gestión del desempeño puedes iniciar una evaluación disponible. "
            "Solo se permite responder durante las fechas de un periodo activo."
        )

    if any(palabra in texto for palabra in ("equipo", "supervisor", "supervisados")):
        return (
            "En el menú Equipo puedes consultar la información de tu equipo. "
            "Las opciones disponibles dependen de tu rol y de las asignaciones del sistema."
        )

    if any(palabra in texto for palabra in ("periodo", "fechas", "cuando")):
        return (
            "Un periodo define las fechas en que se pueden realizar evaluaciones. "
            "El equipo administrador puede revisarlo en Configuración > Periodos."
        )

    if any(palabra in texto for palabra in ("contrasena", "clave", "ingresar", "login", "acceso")):
        return (
            "Si tienes problemas para ingresar, revisa tu usuario y contraseña. "
            "También puedes usar la opción de recuperación de contraseña en la pantalla de acceso."
        )

    if any(palabra in texto for palabra in ("usuario", "unidad", "configuracion", "administrador")):
        return (
            "Las opciones de configuración, como Usuarios y Unidades, están disponibles "
            "para los roles autorizados desde el menú Configuración."
        )

    return (
        "No encontré una ayuda que coincida. Escribe el número de la pregunta "
        "o copia su enunciado para orientarte mejor."
    )


def responder_pregunta(pregunta, pregunta_id=None):
    """Busca la ayuda activa contextual o textual y luego responde la FAQ general."""
    texto = _normalizar(pregunta)
    # Cuando el widget envía el ID actual, primero impedir consultas fuera de su propósito.
    if pregunta_id is not None and not _es_consulta_sobre_evaluacion(texto):
        return MENSAJE_FUERA_DE_ALCANCE

    # Excluir preguntas y guías inactivas; cargar la relación en la misma consulta evita
    # consultas adicionales al revisar los enunciados de las guías.
    ayudas = (
        AyudaPreguntaEvaluacion.query
        .join(PreguntaEvaluacion)
        .options(joinedload(AyudaPreguntaEvaluacion.pregunta_evaluacion))
        .filter(
            AyudaPreguntaEvaluacion.activo.is_(True),
            PreguntaEvaluacion.activo.is_(True)
        )
        .all()
    )

    # En la pantalla de evaluación, la pregunta visible determina la guía a devolver.
    if pregunta_id is not None:
        ayuda = next(
            (
                ayuda
                for ayuda in ayudas
                if ayuda.pregunta_evaluaciones_id == pregunta_id
            ),
            None
        )
        if ayuda is None:
            return "No hay una ayuda activa disponible para la pregunta actual."
        return _formatear_ayuda(ayuda)

    # Sin contexto del formulario, intentar coincidencias más precisas antes de palabras clave.
    ayuda, numero_solicitado = _buscar_ayuda_por_numero(texto, ayudas)
    if numero_solicitado and ayuda is None:
        return (
            "No encontré una ayuda activa para esa pregunta. "
            "Verifica el número o copia el enunciado completo."
        )

    if ayuda is None:
        ayuda = _buscar_ayuda_por_enunciado(texto, ayudas)
    if ayuda is None:
        ayuda, ambiguo = _buscar_ayuda_por_palabras_clave(texto, ayudas)
        if ambiguo:
            return (
                "Tu mensaje coincide con varias preguntas. "
                "Escribe el número de la pregunta o copia el enunciado completo."
            )

    if ayuda is not None:
        return _formatear_ayuda(ayuda)

    if "pregunta" in texto.split():
        return (
            "No encontré una ayuda que coincida. Escribe el número de la pregunta "
            "o copia su enunciado para orientarte mejor."
        )

    return _responder_faq(texto)


def _es_consulta_sobre_evaluacion(texto):
    """Reconoce solicitudes habituales de explicación u orientación evaluativa."""
    # Los temas conocidos ajenos al formulario se rechazan antes de evaluar términos positivos.
    terminos_fuera_de_alcance = (
        "contrasena",
        "clave",
        "login",
        "iniciar sesion",
        "acceso",
        "periodo",
        "fechas",
        "configuracion",
        "menu",
        "restablecer",
        "recuperar",
    )
    texto_con_limites = f" {texto} "
    if any(
        f" {termino} " in texto_con_limites
        for termino in terminos_fuera_de_alcance
    ):
        return False

    # Aceptar palabras completas evita que coincidencias parciales autoricen otra intención.
    terminos_relacionados = (
        "pregunta",
        "enunciado",
        "criterio",
        "explica",
        "explicame",
        "explicar",
        "significa",
        "quiere decir",
        "interpreta",
        "interpretar",
        "interpretacion",
        "entender",
        "entiendo",
        "comprender",
        "evaluar",
        "evalua",
        "mide",
        "observar",
        "observa",
        "conducta",
        "conductas",
        "evidencia",
        "ejemplo",
        "ejemplos",
        "responder",
        "respuesta",
        "explicacion",
        "que debo observar",
        "que debe observar",
        "que evalua",
        "que mide",
    )
    return any(
        f" {termino} " in texto_con_limites
        for termino in terminos_relacionados
    )
