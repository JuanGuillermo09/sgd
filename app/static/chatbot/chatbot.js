// Esperar a que el documento esté listo antes de buscar los elementos del widget.
document.addEventListener("DOMContentLoaded", () => {
    // Obtener los elementos HTML que controlan la conversación.
    const widget = document.getElementById("chatbot-widget");
    const panel = document.getElementById("chatbot-panel");
    const toggleButton = document.getElementById("chatbot-toggle");
    const greeting = document.getElementById("chatbot-greeting");
    const greetingCloseButton = document.getElementById("chatbot-greeting-close");
    const closeButton = document.getElementById("chatbot-close");
    const form = document.getElementById("chatbot-form");
    const input = document.getElementById("chatbot-input");
    const sendButton = document.getElementById("chatbot-send");
    const messages = document.getElementById("chatbot-messages");

    // Si la plantilla no incluyó el widget, no hay nada que inicializar.
    if (
        !widget ||
        !panel ||
        !toggleButton ||
        !greeting ||
        !greetingCloseButton ||
        !closeButton ||
        !form ||
        !input ||
        !sendButton ||
        !messages
    ) {
        return;
    }

    // Guardar el endpoint generado por Flask y el token CSRF del formulario.
    const endpoint = widget.dataset.endpoint;
    const userId = widget.dataset.userId;
    const questionId = Number(widget.dataset.questionId);
    const questionText = widget.dataset.questionText || "";
    const csrfInput = form.querySelector('input[name="csrf_token"]');
    const storageKey = `sgd-chatbot-${userId}`;
    const evaluationContextKey = `sgd-chatbot-context-${userId}`;

    // Distinguir cada evaluación para no mezclar su conversación con la anterior.
    try {
        const evaluationContext = widget.dataset.evaluationContext;
        if (localStorage.getItem(evaluationContextKey) !== evaluationContext) {
            localStorage.removeItem(storageKey);
        }
        localStorage.setItem(evaluationContextKey, evaluationContext);
    } catch (error) {
        console.error("No se pudo preparar el contexto del chatbot.", error);
    }

    // Recuperar conversación y estado abierto del usuario desde el navegador.
    const cargarEstado = () => {
        try {
            const guardado = JSON.parse(localStorage.getItem(storageKey) || "null");
            // Conservar solo los campos permitidos para reconstruir mensajes y sus acciones.
            const mensajesGuardados = guardado && Array.isArray(guardado.mensajes)
                ? guardado.mensajes.filter(
                    (mensaje) =>
                        mensaje &&
                        ["user", "assistant"].includes(mensaje.tipo) &&
                        typeof mensaje.texto === "string"
                ).map((mensaje) => {
                    const mensajeValido = {
                        tipo: mensaje.tipo,
                        texto: mensaje.texto,
                    };
                    if (
                        mensaje.accion === "pregunta_actual" &&
                        Number.isInteger(mensaje.preguntaId) &&
                        mensaje.preguntaId > 0
                    ) {
                        mensajeValido.accion = mensaje.accion;
                        mensajeValido.preguntaId = mensaje.preguntaId;
                        if (["si", "no"].includes(mensaje.seleccion)) {
                            mensajeValido.seleccion = mensaje.seleccion;
                        }
                    }
                    if (
                        mensaje.separador === true &&
                        Number.isInteger(mensaje.preguntaId) &&
                        mensaje.preguntaId > 0
                    ) {
                        mensajeValido.separador = true;
                        mensajeValido.preguntaId = mensaje.preguntaId;
                    }
                    return mensajeValido;
                })
                : [];

            return {
                abierto: Boolean(guardado && guardado.abierto === true),
                saludoOculto: Boolean(guardado && guardado.saludoOculto === true),
                mensajes: mensajesGuardados,
            };
        } catch (error) {
            // Informar el problema y continuar con un chat vacío en esta página.
            console.error("No se pudo recuperar el estado del chatbot.", error);
            return { abierto: false, saludoOculto: false, mensajes: [] };
        }
    };

    // Guardar el estado para que sobreviva al avance entre preguntas.
    let estado = cargarEstado();
    greeting.hidden = estado.saludoOculto;
    const guardarEstado = () => {
        try {
            localStorage.setItem(storageKey, JSON.stringify(estado));
        } catch (error) {
            // Informar si el navegador bloquea el almacenamiento local.
            console.error("No se pudo guardar el estado del chatbot.", error);
        }
    };

    // Ocultar el saludo hasta que termine la evaluación actual.
    const ocultarSaludo = () => {
        greeting.hidden = true;
        estado.saludoOculto = true;
        guardarEstado();
    };

    // Dibujar texto y acciones con nodos seguros, sin interpretar HTML del mensaje.
    const dibujarMensaje = (mensaje) => {
        const burbuja = document.createElement("div");
        burbuja.classList.add("chatbot-message", `chatbot-message-${mensaje.tipo}`);
        const texto = document.createElement("div");
        texto.textContent = mensaje.texto;
        burbuja.appendChild(texto);

        // Las respuestas rápidas solo pertenecen al mensaje que presenta una pregunta.
        if (mensaje.accion === "pregunta_actual" && !mensaje.seleccion) {
            const acciones = document.createElement("div");
            acciones.classList.add("chatbot-question-actions");

            // El único atajo disponible es pedir la explicación de esta pregunta.
            const boton = document.createElement("button");
            boton.type = "button";
            boton.className = "btn btn-sm btn-outline-primary";
            boton.textContent = "Sí, explícame";
            boton.addEventListener("click", () => seleccionarRespuesta(mensaje));
            acciones.appendChild(boton);

            burbuja.appendChild(acciones);
        }

        messages.appendChild(burbuja);
        // Separar visualmente la respuesta que cerró esta pregunta.
        if (mensaje.separador) {
            const separador = document.createElement("hr");
            separador.className = "chatbot-question-separator";
            separador.setAttribute("aria-label", "Fin de la respuesta a esta pregunta");
            messages.appendChild(separador);
        }
        messages.scrollTop = messages.scrollHeight;
    };

    // Volver a dibujar el historial al elegir una respuesta rápida.
    const dibujarConversacion = () => {
        messages.textContent = "";
        estado.mensajes.forEach(dibujarMensaje);
        messages.scrollTop = messages.scrollHeight;
    };

    // Agregar un mensaje y sus metadatos de contexto al historial local.
    const agregarMensaje = (tipo, texto, metadatos) => {
        const mensaje = Object.assign({ tipo, texto }, metadatos || {});
        estado.mensajes.push(mensaje);
        dibujarMensaje(mensaje);
        guardarEstado();
    };

    // Volver a pintar la conversación guardada después de cada carga de página.
    dibujarConversacion();

    // Crear el saludo inicial solo la primera vez, no en cada cambio de módulo.
    if (estado.mensajes.length === 0) {
        agregarMensaje(
            "assistant",
            "¡Hola! Puedo orientarte sobre las preguntas de esta evaluación."
        );
    }

    // Añadir cada pregunta una sola vez; la lista guardada evita duplicarla al recargar.
    const preguntaActualYaMostrada = estado.mensajes.some(
        (mensaje) =>
            mensaje.accion === "pregunta_actual" &&
            mensaje.preguntaId === questionId
    );
    const preguntaActualEsNueva =
        Number.isInteger(questionId) &&
        questionId > 0 &&
        questionText.trim() &&
        !preguntaActualYaMostrada;
    if (preguntaActualEsNueva) {
        agregarMensaje(
            "assistant",
            `Esta es la pregunta que estás evaluando:\n${questionText}\n\n¿Quieres ayuda para entenderla?`,
            { accion: "pregunta_actual", preguntaId: questionId }
        );
    }

    // Centralizar el envío para que el botón rápido y el campo libre usen el mismo contexto.
    let solicitudEnCurso = false;
    const consultarAyuda = async (mensaje, idPregunta) => {
        if (solicitudEnCurso) {
            return;
        }

        if (!csrfInput || !csrfInput.value) {
            agregarMensaje(
                "assistant",
                "No se pudo validar la sesión de seguridad. Recarga la página e inténtalo de nuevo."
            );
            return;
        }

        solicitudEnCurso = true;
        sendButton.disabled = true;
        input.disabled = true;
        // Bloquear otras respuestas rápidas mientras se espera la consulta actual.
        messages.querySelectorAll(".chatbot-question-actions button").forEach((boton) => {
            boton.disabled = true;
        });

        try {
            const respuestaHttp = await fetch(endpoint, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfInput.value,
                },
                body: JSON.stringify({
                    mensaje,
                    pregunta_id: idPregunta,
                }),
            });
            const datos = await respuestaHttp.json();

            if (!respuestaHttp.ok) {
                throw new Error(datos.error || "No se pudo enviar la pregunta.");
            }

            agregarMensaje(
                "assistant",
                datos.respuesta || "No recibí una respuesta. Inténtalo de nuevo.",
                Number.isInteger(idPregunta) &&
                    idPregunta > 0 &&
                    !estado.mensajes.some(
                        (mensaje) =>
                            mensaje.separador === true &&
                            mensaje.preguntaId === idPregunta
                    )
                    ? { separador: true, preguntaId: idPregunta }
                    : undefined
            );
        } catch (error) {
            agregarMensaje(
                "assistant",
                error.message || "No se pudo conectar con el asistente. Inténtalo de nuevo."
            );
        } finally {
            solicitudEnCurso = false;
            sendButton.disabled = false;
            input.disabled = false;
            messages.querySelectorAll(".chatbot-question-actions button").forEach((boton) => {
                boton.disabled = false;
            });
        }
    };

    // Registrar la selección antes de consultar para no ofrecer el botón dos veces.
    const seleccionarRespuesta = async (mensaje) => {
        if (mensaje.seleccion || solicitudEnCurso) {
            return;
        }

        // Marcar antes de redibujar para que el mismo botón no se pueda usar otra vez.
        mensaje.seleccion = "si";
        agregarMensaje("user", "Sí, explícame.");
        dibujarConversacion();

        await consultarAyuda("Explícame esta pregunta.", mensaje.preguntaId);
        input.focus();
    };

    // Mostrar u ocultar el panel y guardar la elección entre páginas.
    const cambiarVisibilidad = (visible) => {
        estado.abierto = visible;
        panel.hidden = !visible;
        panel.setAttribute("aria-hidden", String(!visible));
        toggleButton.setAttribute("aria-expanded", String(visible));
        toggleButton.classList.toggle("is-open", visible);
        if (visible) {
            greeting.hidden = true;
            estado.saludoOculto = true;
        }
        guardarEstado();

        if (visible) {
            // Esperar a que el panel deje de estar oculto para calcular su scroll.
            requestAnimationFrame(() => {
                messages.scrollTop = messages.scrollHeight;
                input.focus({ preventScroll: true });
            });
        }
    };

    // Restaurar el estado abierto o cerrado sin abrirlo automáticamente.
    cambiarVisibilidad(estado.abierto);

    // Abrir o cerrar el panel desde el botón flotante.
    toggleButton.addEventListener("click", () => {
        cambiarVisibilidad(!estado.abierto);
    });

    // Permitir cerrar el mensaje flotante sin abrir la conversación.
    greetingCloseButton.addEventListener("click", ocultarSaludo);

    // Cerrar el panel desde el botón de cerrar.
    closeButton.addEventListener("click", () => {
        cambiarVisibilidad(false);
    });

    // Enviar la pregunta al servidor sin recargar la página.
    form.addEventListener("submit", async (evento) => {
        evento.preventDefault();
        if (solicitudEnCurso) {
            return;
        }

        // Quitar espacios y no enviar mensajes vacíos.
        const pregunta = input.value.trim();
        if (!pregunta) {
            return;
        }

        // Mostrar la pregunta y bloquear envíos repetidos mientras llega la respuesta.
        agregarMensaje("user", pregunta);
        input.value = "";

        // Enviar el texto libre asociado siempre a la pregunta que se está mostrando.
        await consultarAyuda(pregunta, questionId);
        input.focus();
    });
});
