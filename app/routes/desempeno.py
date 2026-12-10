from flask import Blueprint, abort, current_app, redirect, render_template, request, send_file, session, flash, url_for
from app.forms.observacion_form import CrearObservacionForm
from app.models.model import Autoevaluacion, EvaluacionEstudiantes, Observaciones, ObservacionEvaluacion, OpcionRespuesta, Unidades, Usuarios, CategoriaEvaluacion, PeriodoEvaluaciones, DimensionEvaluacion, PreguntaEvaluacion, Evaluacion, RespuestaEvaluacion, TipoEvaluaciones
from app.utils.auth import login_required, roles_required
from app.utils.id_utils import decode_id, encode_id
from sqlalchemy.orm import aliased, joinedload, subqueryload
from app.utils.datetime_utils import get_local_datetime
from app.utils.reportes_exportacion import (
    generar_excel_reporte,
    generar_pdf_resultados,
    generar_excel_reporte_global,
    generar_excel_reporte_especifico,
    generar_excel_reporte_evaluacion_estudiantes,
    generar_pdf_reporte_global,
    nombre_archivo_reporte,
    nombre_archivo_reporte_global,
    nombre_archivo_reporte_especifico,
    nombre_archivo_reporte_evaluacion_estudiantes,
)
from datetime import date
from decimal import Decimal
from app import db
from sqlalchemy import func
import random
import os
from werkzeug.utils import safe_join

desempeno_bp = Blueprint('desempeno_bp', __name__, url_prefix='/desempeno')

# El mismo contenido se usa en HTML y PDF; el orden conserva la cuadrícula.
ILUO_NIVELES = [
    {
        'peso': 0.25,
        'titulo': 'Identifica y se apropia',
        'descripcion': (
            'Demuestra un conocimiento básico de la competencia y ejecuta '
            'sus funciones adecuadamente, aún requiere supervisión puntual '
            'en situaciones complejas, lo que le impide desempeñarse de '
            'forma plenamente autónoma.'
        ),
    },
    {
        'peso': 0.5,
        'titulo': 'Lleva a la práctica',
        'descripcion': (
            'Aplica la competencia de manera autónoma e independiente en '
            'sus actividades habituales, pero aún muestra limitaciones para '
            'resolver imprevistos complejos o proponer mejoras, dependiendo '
            'de criterio externo.'
        ),
    },
    {
        'peso': 1,
        'titulo': 'Optimiza y amplia su impacto',
        'descripcion': (
            'Domina la competencia a nivel experto y cuenta con la capacidad '
            'pedagógica para guiar, formar y transferir formalmente este '
            'conocimiento a otros colaboradores.'
        ),
    },
    {
        'peso': 0.75,
        'titulo': 'Usa con autonomía y consistencia',
        'descripcion': (
            'Domina la competencia con excelencia y resuelve imprevistos de '
            'alta complejidad, pero su impacto se limita al desempeño '
            'individual al no contar aún con la metodología estructurada '
            'para enseñar y desarrollar esta competencia en otros.'
        ),
    },
]


def _puede_ver_resultados(usuario, evaluador_id):
    if (session.get('user_rol') or '').upper() == 'ADMINISTRADOR':
        return True

    unidad = Unidades.query.filter_by(codigo=usuario.unidad_id).first()
    return bool(
        usuario.evaluador_id == evaluador_id
        or (unidad and unidad.supervisor_id == evaluador_id)
        or usuario.codigo == evaluador_id
    )


def _origen_resultados():
    # El origen solo cambia los botones; las rutas de descarga autorizan aparte.
    if (
        request.args.get('origen') == 'configuracion'
        and (session.get('user_rol') or '').upper() in {'ADMINISTRADOR', 'RRHH'}
    ):
        return 'configuracion'
    return 'gestion'


def _consultar_respuestas_resultado(usuario, periodo_id):
    return (
        db.session.query(
            RespuestaEvaluacion,
            Evaluacion,
            OpcionRespuesta,
            PreguntaEvaluacion,
            DimensionEvaluacion,
            CategoriaEvaluacion,
        )
        .join(
            Evaluacion,
            RespuestaEvaluacion.evaluacion_id == Evaluacion.id,
        )
        .outerjoin(
            OpcionRespuesta,
            RespuestaEvaluacion.opcion_respuesta_id == OpcionRespuesta.id,
        )
        .outerjoin(
            PreguntaEvaluacion,
            RespuestaEvaluacion.pregunta_evaluacion_id
            == PreguntaEvaluacion.id,
        )
        .outerjoin(
            DimensionEvaluacion,
            PreguntaEvaluacion.dimension_evaluacion_id
            == DimensionEvaluacion.id,
        )
        .outerjoin(
            CategoriaEvaluacion,
            DimensionEvaluacion.categoria_evaluacion_id
            == CategoriaEvaluacion.id,
        )
        .filter(
            Evaluacion.evaluado_id == usuario.codigo,
            Evaluacion.periodo_evaluacion_id == periodo_id,
            Evaluacion.activo.is_(True),
        )
        .order_by(
            CategoriaEvaluacion.nombre,
            DimensionEvaluacion.nombre,
            PreguntaEvaluacion.id,
        )
        .all()
    )


def _tiene_evaluacion_resultado(usuario, periodo_id):
    return Evaluacion.query.filter_by(
        evaluado_id=usuario.codigo,
        periodo_evaluacion_id=periodo_id,
        activo=True,
    ).first() is not None


def _filas_reporte(respuestas):
    filas = []
    for _, _, opcion, pregunta, dimension, categoria in respuestas:
        peso = (
            opcion.peso
            if opcion is not None and opcion.peso is not None
            else ''
        )
        filas.append([
            categoria.nombre if categoria else '',
            dimension.nombre if dimension else '',
            pregunta.texto if pregunta else '',
            opcion.texto if opcion else '',
            peso,
        ])
    return filas or [['Sin respuestas registradas', '', '', '', '']]


def _categorias_pdf(respuestas):
    categorias = {}
    for _, _, opcion, _, dimension, categoria in respuestas:
        if not categoria or not dimension:
            continue

        if categoria.id not in categorias:
            categorias[categoria.id] = {
                'nombre': categoria.nombre,
                'tipo_informe': categoria.tipo_informe,
                'items': [],
            }

        ruta_imagen = None
        if dimension.imagen and current_app.static_folder:
            # Usa únicamente imágenes dentro de static/uploads.
            ruta_imagen = safe_join(
                current_app.static_folder,
                'uploads',
                dimension.imagen,
            )
            if ruta_imagen and not os.path.isfile(ruta_imagen):
                ruta_imagen = None

        categorias[categoria.id]['items'].append({
            'dimension': dimension.nombre,
            'imagen': ruta_imagen,
            'respuesta': opcion.texto if opcion else '',
            'peso': opcion.peso if opcion else None,
        })

    return list(categorias.values())


def _crear_descarga_resultados(usuario, periodo, formato):
    respuestas = _consultar_respuestas_resultado(usuario, periodo.id)
    nombre = nombre_archivo_reporte(
        usuario.nombre,
        periodo.nombre,
        formato,
    )

    if formato == 'pdf':
        archivo = generar_pdf_resultados(
            usuario.nombre,
            periodo.nombre,
            _categorias_pdf(respuestas),
            ILUO_NIVELES,
        )
        mimetype = 'application/pdf'
    elif formato == 'xlsx':
        columnas = [
            'Categoría',
            'Dimensión',
            'Pregunta',
            'Respuesta seleccionada',
            'Peso',
        ]
        filas = _filas_reporte(respuestas)
        archivo = generar_excel_reporte(
            usuario.nombre, periodo.nombre, columnas, filas
        )
        mimetype = (
            'application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.sheet'
        )
    else:
        abort(404)

    return send_file(
        archivo,
        mimetype=mimetype,
        as_attachment=True,
        download_name=nombre,
    )


def _condiciones_resultados_globales(
    periodo_id,
    unidad_codigo=None,
    tipo_id=None,
    categoria_id=None,
):
    condiciones = [
        Evaluacion.periodo_evaluacion_id == periodo_id,
        Evaluacion.activo.is_(True),
    ]
    if unidad_codigo:
        condiciones.append(Usuarios.unidad_id == unidad_codigo)
    if tipo_id:
        condiciones.append(CategoriaEvaluacion.tipo_evaluacion_id == tipo_id)
    if categoria_id:
        condiciones.append(
            Evaluacion.categoria_evaluacion_id == categoria_id
        )
    return condiciones


def _agrupar_resultados_globales(filas):
    categorias = {}
    niveles_ordenados = sorted(ILUO_NIVELES, key=lambda nivel: nivel["peso"])

    for (
        categoria_id,
        categoria_nombre,
        tipo_informe,
        dimension_id,
        dimension_nombre,
        opcion_texto,
        peso,
        cantidad,
    ) in filas:
        categoria = categorias.setdefault(
            categoria_id,
            {
                "nombre": categoria_nombre,
                "tipo_informe": tipo_informe,
                "dimensiones": {},
            },
        )
        dimension = categoria["dimensiones"].setdefault(
            dimension_id,
            {
                "nombre": dimension_nombre,
                "total": 0,
                "opciones": (
                    {
                        ("nivel", round(float(nivel["peso"]), 4)): {
                            "label": (
                                f'{float(nivel["peso"]) * 100:g}% - '
                                f'{nivel["titulo"]}'
                            ),
                            "cantidad": 0,
                            "orden": float(nivel["peso"]),
                        }
                        for nivel in niveles_ordenados
                    }
                    if (tipo_informe or "").upper() == "ILUO"
                    else {}
                ),
            },
        )
        cantidad = int(cantidad or 0)
        dimension["total"] += cantidad

        if (tipo_informe or "").upper() == "ILUO":
            peso_normalizado = (
                round(float(peso), 4) if peso is not None else None
            )
            nivel = next(
                (
                    item
                    for item in niveles_ordenados
                    if round(float(item["peso"]), 4) == peso_normalizado
                ),
                None,
            )
            if nivel:
                clave = ("nivel", peso_normalizado)
                etiqueta = (
                    f'{float(nivel["peso"]) * 100:g}% - {nivel["titulo"]}'
                )
                orden = peso_normalizado
            else:
                clave = ("otro", peso_normalizado, opcion_texto)
                if peso is not None:
                    etiqueta = f"Otro ({float(peso) * 100:g}%)"
                    orden = 2 + peso_normalizado
                else:
                    etiqueta = opcion_texto or "Sin opción"
                    orden = 2
        else:
            etiqueta = opcion_texto or "Sin opción"
            clave = ("opcion", etiqueta)
            orden = etiqueta.casefold()

        opcion = dimension["opciones"].setdefault(
            clave,
            {"label": etiqueta, "cantidad": 0, "orden": orden},
        )
        opcion["cantidad"] += cantidad

    resultado = []
    for categoria in categorias.values():
        dimensiones = []
        for dimension in categoria["dimensiones"].values():
            total = dimension["total"]
            opciones = list(dimension["opciones"].values())
            opciones.sort(key=lambda opcion: opcion["orden"])
            for opcion in opciones:
                opcion["porcentaje"] = (
                    round(opcion["cantidad"] * 100 / total, 1)
                    if total
                    else 0
                )
                del opcion["orden"]
            dimensiones.append({
                "nombre": dimension["nombre"],
                "total": total,
                "opciones": opciones,
            })
        dimensiones.sort(key=lambda dimension: dimension["nombre"])
        categoria["dimensiones"] = dimensiones
        resultado.append(categoria)

    resultado.sort(key=lambda categoria: categoria["nombre"])
    return resultado


def _consultar_resultados_globales(
    periodo_id,
    unidad_codigo=None,
    tipo_id=None,
    categoria_id=None,
):
    condiciones = _condiciones_resultados_globales(
        periodo_id,
        unidad_codigo,
        tipo_id,
        categoria_id,
    )
    consulta_evaluaciones = (
        db.session.query(Evaluacion)
        .join(Usuarios, Usuarios.codigo == Evaluacion.evaluado_id)
        .join(
            CategoriaEvaluacion,
            CategoriaEvaluacion.id == Evaluacion.categoria_evaluacion_id,
        )
        .filter(*condiciones)
    )
    total_evaluaciones, total_usuarios = consulta_evaluaciones.with_entities(
        func.count(func.distinct(Evaluacion.id)),
        func.count(func.distinct(Evaluacion.evaluado_id)),
    ).one()

    filas = (
        db.session.query(
            CategoriaEvaluacion.id,
            CategoriaEvaluacion.nombre,
            CategoriaEvaluacion.tipo_informe,
            DimensionEvaluacion.id,
            DimensionEvaluacion.nombre,
            OpcionRespuesta.texto,
            OpcionRespuesta.peso,
            func.count(RespuestaEvaluacion.id),
        )
        .select_from(RespuestaEvaluacion)
        .join(
            Evaluacion,
            Evaluacion.id == RespuestaEvaluacion.evaluacion_id,
        )
        .join(Usuarios, Usuarios.codigo == Evaluacion.evaluado_id)
        .join(
            CategoriaEvaluacion,
            CategoriaEvaluacion.id == Evaluacion.categoria_evaluacion_id,
        )
        .join(
            PreguntaEvaluacion,
            PreguntaEvaluacion.id
            == RespuestaEvaluacion.pregunta_evaluacion_id,
        )
        .join(
            DimensionEvaluacion,
            DimensionEvaluacion.id
            == PreguntaEvaluacion.dimension_evaluacion_id,
        )
        .outerjoin(
            OpcionRespuesta,
            OpcionRespuesta.id == RespuestaEvaluacion.opcion_respuesta_id,
        )
        .filter(
            *condiciones,
            RespuestaEvaluacion.activo.is_(True),
        )
        .group_by(
            CategoriaEvaluacion.id,
            CategoriaEvaluacion.nombre,
            CategoriaEvaluacion.tipo_informe,
            DimensionEvaluacion.id,
            DimensionEvaluacion.nombre,
            OpcionRespuesta.texto,
            OpcionRespuesta.peso,
        )
        .order_by(
            CategoriaEvaluacion.nombre,
            DimensionEvaluacion.nombre,
            OpcionRespuesta.texto,
        )
        .all()
    )
    categorias = _agrupar_resultados_globales(filas)
    total_respuestas = sum(
        dimension["total"]
        for categoria in categorias
        for dimension in categoria["dimensiones"]
    )
    return {
        "total_evaluaciones": int(total_evaluaciones or 0),
        "total_usuarios": int(total_usuarios or 0),
        "total_respuestas": total_respuestas,
        "categorias": categorias,
    }


def _consultar_resultados_especificos(
    periodo_id,
    unidad_codigo=None,
    tipo_id=None,
    categoria_id=None,
):
    evaluado = aliased(Usuarios)
    evaluador = aliased(Usuarios)
    condiciones = [
        Evaluacion.periodo_evaluacion_id == periodo_id,
        Evaluacion.activo.is_(True),
    ]
    if unidad_codigo:
        condiciones.append(evaluado.unidad_id == unidad_codigo)
    if tipo_id:
        condiciones.append(CategoriaEvaluacion.tipo_evaluacion_id == tipo_id)
    if categoria_id:
        condiciones.append(CategoriaEvaluacion.id == categoria_id)

    filas = (
        db.session.query(
            Evaluacion.id,
            Evaluacion.fecha,
            evaluado.codigo,
            evaluado.nombre,
            evaluado.documento,
            Unidades.nombre,
            CategoriaEvaluacion.id,
            CategoriaEvaluacion.nombre,
            evaluador.nombre,
        )
        .select_from(Evaluacion)
        .join(evaluado, evaluado.codigo == Evaluacion.evaluado_id)
        .join(Unidades, Unidades.codigo == evaluado.unidad_id)
        .join(
            CategoriaEvaluacion,
            CategoriaEvaluacion.id == Evaluacion.categoria_evaluacion_id,
        )
        .outerjoin(evaluador, evaluador.codigo == Evaluacion.evaluador_id)
        .filter(*condiciones)
        .order_by(
            evaluado.nombre,
            CategoriaEvaluacion.nombre,
            Evaluacion.fecha.desc(),
        )
        .all()
    )

    evaluaciones = []
    por_id = {}
    codigos_evaluados = set()
    for (
        evaluacion_id,
        fecha,
        codigo,
        nombre,
        documento,
        unidad,
        categoria_id,
        categoria,
        nombre_evaluador,
    ) in filas:
        resultado = {
            "id": evaluacion_id,
            "fecha": fecha,
            "evaluado": {
                "codigo": codigo,
                "nombre": nombre,
                "documento": documento,
            },
            "unidad": unidad,
            "categoria_id": categoria_id,
            "categoria": categoria,
            "evaluador": nombre_evaluador,
            "dimensiones": [],
            "respuestas": [],
            "observaciones": [],
        }
        evaluaciones.append(resultado)
        por_id[evaluacion_id] = resultado
        codigos_evaluados.add(codigo)

    categoria_ids = {evaluacion["categoria_id"] for evaluacion in evaluaciones}
    if categoria_ids:
        filas_dimensiones = (
            db.session.query(
                DimensionEvaluacion.categoria_evaluacion_id,
                DimensionEvaluacion.nombre,
            )
            .filter(
                DimensionEvaluacion.categoria_evaluacion_id.in_(categoria_ids)
            )
            .order_by(
                DimensionEvaluacion.categoria_evaluacion_id,
                DimensionEvaluacion.id,
            )
            .all()
        )
        dimensiones_por_categoria = {}
        for categoria_id, nombre_dimension in filas_dimensiones:
            dimensiones_por_categoria.setdefault(categoria_id, []).append(
                nombre_dimension
            )
        for evaluacion in evaluaciones:
            evaluacion["dimensiones"] = dimensiones_por_categoria.get(
                evaluacion["categoria_id"],
                [],
            )

    evaluacion_ids = list(por_id)
    total_respuestas = 0
    if evaluacion_ids:
        filas_respuestas = (
            db.session.query(
                RespuestaEvaluacion.evaluacion_id,
                DimensionEvaluacion.nombre,
                PreguntaEvaluacion.texto,
                OpcionRespuesta.texto,
                OpcionRespuesta.peso,
            )
            .join(
                PreguntaEvaluacion,
                PreguntaEvaluacion.id
                == RespuestaEvaluacion.pregunta_evaluacion_id,
            )
            .join(
                DimensionEvaluacion,
                DimensionEvaluacion.id
                == PreguntaEvaluacion.dimension_evaluacion_id,
            )
            .outerjoin(
                OpcionRespuesta,
                OpcionRespuesta.id == RespuestaEvaluacion.opcion_respuesta_id,
            )
            .filter(
                RespuestaEvaluacion.evaluacion_id.in_(evaluacion_ids),
                RespuestaEvaluacion.activo.is_(True),
            )
            .order_by(
                RespuestaEvaluacion.evaluacion_id,
                DimensionEvaluacion.id,
                PreguntaEvaluacion.id,
            )
            .all()
        )
        for (
            evaluacion_id,
            dimension,
            pregunta,
            respuesta,
            peso,
        ) in filas_respuestas:
            por_id[evaluacion_id]["respuestas"].append({
                "dimension": dimension,
                "pregunta": pregunta,
                "respuesta": respuesta or "Sin respuesta",
                "peso": peso,
            })
        total_respuestas = len(filas_respuestas)

        filas_observaciones = (
            ObservacionEvaluacion.query
            .filter(
                ObservacionEvaluacion.evaluacion_id.in_(evaluacion_ids),
                ObservacionEvaluacion.activo.is_(True),
            )
            .order_by(
                ObservacionEvaluacion.evaluacion_id,
                ObservacionEvaluacion.created_date,
                ObservacionEvaluacion.id,
            )
            .all()
        )
        for observacion in filas_observaciones:
            por_id[observacion.evaluacion_id]["observaciones"].append(
                observacion.texto
            )

    return {
        "total_evaluaciones": len(evaluaciones),
        "total_usuarios": len(codigos_evaluados),
        "total_respuestas": total_respuestas,
        "evaluaciones": evaluaciones,
    }


def _leer_filtro_entero(nombre):
    valor = request.args.get(nombre, "").strip()
    if not valor:
        return None
    try:
        return int(valor)
    except ValueError:
        abort(400)


def _leer_filtros_globales():
    unidad_codigo = request.args.get("unidad_codigo", "").strip() or None
    tipo_id = _leer_filtro_entero("tipo_id")
    categoria_id = _leer_filtro_entero("categoria_id")
    unidad = (
        Unidades.query.filter_by(codigo=unidad_codigo).first_or_404()
        if unidad_codigo
        else None
    )
    tipo = (
        TipoEvaluaciones.query.get_or_404(tipo_id)
        if tipo_id is not None
        else None
    )
    categoria = (
        CategoriaEvaluacion.query.get_or_404(categoria_id)
        if categoria_id is not None
        else None
    )
    return {
        "unidad_codigo": unidad.codigo if unidad else None,
        "tipo_id": tipo.id if tipo else None,
        "categoria_id": categoria.id if categoria else None,
        "unidad": unidad.nombre if unidad else None,
        "tipo": tipo.nombre if tipo else None,
        "categoria": categoria.nombre if categoria else None,
    }


# Definir la función para guardar la evaluación
def guardar_evaluacion(usuario_id, categoria_id, evaluador_id):
    # Obtener el periodo activo
    periodo = PeriodoEvaluaciones.query.filter_by(activo=True).first()

    if not periodo:
        return None  # No hay periodo activo

    # Crear un nuevo registro en la tabla `evaluaciones`
    evaluacion = Evaluacion(
        categoria_evaluacion_id=categoria_id,
        periodo_evaluacion_id=periodo.id,
        evaluado_id=usuario_id,
        evaluador_id=evaluador_id,
        fecha=get_local_datetime().strftime('%Y-%m-%d %H:%M:%S'),
        activo=True,
        created_user=session['user_id'],
        created_date=get_local_datetime().strftime('%Y-%m-%d %H:%M:%S'),
        updated_user=session['user_id'],
        updated_date=get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')
    )
    db.session.add(evaluacion)
    db.session.commit()

    return evaluacion

def guardar_respuestas(evaluacion_id, respuestas):
    for pregunta_id, opcion_respuesta_id in respuestas.items():
        respuesta = RespuestaEvaluacion(
            evaluacion_id=evaluacion_id,
            pregunta_evaluacion_id=pregunta_id,
            opcion_respuesta_id=opcion_respuesta_id,
            activo=True,
            created_user=session['user_id'],
            created_date=get_local_datetime().strftime('%Y-%m-%d %H:%M:%S'),
            updated_user=session['user_id'],
            updated_date=get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')
        )
        db.session.add(respuesta)
    db.session.commit()

@desempeno_bp.route('/tipo_evaluacion')
@login_required
def tipo_evaluaciones():
    session.pop('tipo_id', None)
    evaluador_id = session.get('user_codigo')
    if not evaluador_id:
        session.clear()
        flash("Tu sesión no está completa. Inicia sesión nuevamente.", "warning")
        return redirect(url_for('login_bp.login'))

    tipo_evaluaciones = TipoEvaluaciones.query.filter(
        TipoEvaluaciones.activo == True
    ).order_by(TipoEvaluaciones.nombre).all()

    return render_template(
        'performance/tipo_evaluaciones.html',
        tipo_evaluaciones=tipo_evaluaciones,
    )

@desempeno_bp.route('/listar/<tipo_id>')
@login_required
def listar_evaluados(tipo_id):
    session['tipo_id'] = tipo_id
    try:
        evaluador_id = session.get('user_codigo')
        if not evaluador_id:
            flash("No se encontró el código del supervisor en la sesión.", "danger")
            return redirect(url_for('panel_bp.panel'))
    
        periodo = PeriodoEvaluaciones.query.filter_by(activo=True).first()
        if not periodo:
            flash("No hay un periodo de evaluación activo.", "danger")
            return redirect(url_for('desempeno_bp.tipo_evaluaciones'))

        today = date.today()
        if not (periodo.fecha_inicio <= today <= periodo.fecha_fin):
            flash("La evaluación no puede realizarse fuera del rango del periodo activo.", "danger")
            return redirect(url_for('desempeno_bp.tipo_evaluaciones'))

        if tipo_id == '1':
            return redirect(url_for('desempeno_bp.autoevaluacion', usuario_id=encode_id(session.get('user_id'))))
        
        # Validar si el usuario a editar pertenece a mi unidad o soy su supervisor
        usuario = Usuarios.query.get_or_404(session.get('user_id'))
        supervisor = Usuarios.query.filter_by(codigo=evaluador_id).first()
        unidad = Unidades.query.filter_by(codigo=usuario.unidad_id).first()
        supervisor_unidad = unidad and unidad.supervisor_id == evaluador_id

        if not (supervisor or supervisor_unidad):
            flash("No tienes un equipo asigando para gestioanr.", "danger")
            return redirect(url_for('desempeno_bp.tipo_evaluaciones'))
        
        tipo_evaluacion = TipoEvaluaciones.query.filter(TipoEvaluaciones.id == tipo_id).first()

        # Obtener códigos de las unidades donde soy supervisor principal
        unidad_codigos = [u.codigo for u in Unidades.query.filter(Unidades.supervisor_id == evaluador_id, Unidades.activo ==True).all()]
        # Usuarios cuya unidad tiene como supervisor principal al usuario actual
        usuarios_por_unidad = Usuarios.query.filter(Usuarios.unidad_id.in_(unidad_codigos), Usuarios.codigo != evaluador_id, Usuarios.activo ==True)
        # Usuarios que tienen al usuario actual como supervisor directo
        usuarios_por_codigo = Usuarios.query.filter(Usuarios.evaluador_id == evaluador_id, Usuarios.codigo != evaluador_id, Usuarios.activo ==True)
        # Unir ambos conjuntos sin duplicados
        usuarios = usuarios_por_unidad.union(usuarios_por_codigo).order_by(Usuarios.nombre).all()

        return render_template('performance/listar_evaluados.html', tipo_evaluacion=tipo_evaluacion, usuarios=usuarios)

    except Exception as e:
        flash("Error al obtener el equipo.", "danger")
        return redirect(url_for('panel_bp.panel'))
    
@desempeno_bp.route('/autoevaluacion/<usuario_id>', methods=['GET', 'POST'])
@login_required
def autoevaluacion(usuario_id):
    session.pop('respuestas', None)
    session.pop('pregunta_index', None)
    #evaluador_id = session.get('user_codigo')

    if not session.get('tipo_id'):
        return redirect(url_for('desempeno_bp.tipo_evaluaciones'))
    
    tipo_id = session['tipo_id']
    
    id = decode_id(usuario_id)
    if id is None or id != session['user_id']:
        flash("ID inválido.", "danger")
        return redirect(url_for('desempeno_bp.tipo_evaluaciones'))
    
    periodo = PeriodoEvaluaciones.query.filter_by(activo=True).first()
    if not periodo:
        flash("No hay un periodo de evaluación activo.", "danger")
        return redirect(url_for('desempeno_bp.tipo_evaluaciones'))

    today = date.today()
    if not (periodo.fecha_inicio <= today <= periodo.fecha_fin):
        flash("La evaluación no puede realizarse fuera del rango del periodo activo.", "danger")
        return redirect(url_for('desempeno_bp.tipo_evaluaciones'))
    
    usuario = Usuarios.query.get_or_404(id)
    
    tipo_evaluacion = TipoEvaluaciones.query.filter(TipoEvaluaciones.id == tipo_id).first()

    categorias = CategoriaEvaluacion.query.filter(CategoriaEvaluacion.tipo_evaluacion_id == tipo_id, CategoriaEvaluacion.activo == True).order_by(CategoriaEvaluacion.nombre).all()

    # Render GET con datos precargados
    return render_template('performance/autoevaluacion.html', categorias=categorias, usuario=usuario, tipo_evaluacion=tipo_evaluacion)

@desempeno_bp.route('/evaluado/<usuario_id>', methods=['GET', 'POST'])
@login_required
def evaluado(usuario_id):
    session.pop('respuestas', None)
    session.pop('pregunta_index', None)
    evaluador_id = session.get('user_codigo')

    if not session.get('tipo_id'):
        return redirect(url_for('desempeno_bp.tipo_evaluaciones'))
    
    tipo_id = session['tipo_id']
    
    id = decode_id(usuario_id)
    if id is None:
        flash("ID inválido.", "danger")
        return redirect(url_for('desempeno_bp.tipo_evaluaciones'))
    
    periodo = PeriodoEvaluaciones.query.filter_by(activo=True).first()
    if not periodo:
        flash("No hay un periodo de evaluación activo.", "warning")
        return redirect(url_for('desempeno_bp.listar_evaluados', tipo_id=tipo_id))

    today = date.today()
    if not (periodo.fecha_inicio <= today <= periodo.fecha_fin):
        flash("La evaluación no puede realizarse fuera del rango del periodo activo.", "danger")
        return redirect(url_for('desempeno_bp.listar_evaluados', tipo_id=tipo_id))
    
    if tipo_id == '1':
            return redirect(url_for('desempeno_bp.autoevaluacion', usuario_id=encode_id(session.get('user_id'))))
    
    usuario = Usuarios.query.get_or_404(id)

    # Validar si el usuario a editar pertenece a mi unidad o soy su supervisor
    supervisor = usuario.evaluador_id == evaluador_id
    unidad = Unidades.query.filter_by(codigo=usuario.unidad_id).first()
    supervisor_unidad = unidad and unidad.supervisor_id == evaluador_id

    if not (supervisor or supervisor_unidad):
        flash("No tienes permiso para gestionar este usuario.", "danger")
        return redirect(url_for('desempeno_bp.tipo_evaluaciones'))
    
    tipo_evaluacion = TipoEvaluaciones.query.filter(TipoEvaluaciones.id == tipo_id).first()

    categorias = CategoriaEvaluacion.query.filter(CategoriaEvaluacion.tipo_evaluacion_id == tipo_id, CategoriaEvaluacion.activo == True).order_by(CategoriaEvaluacion.nombre).all()

    # Render GET con datos precargados
    return render_template('performance/evaluado.html', categorias=categorias, usuario=usuario, tipo_evaluacion=tipo_evaluacion)

@desempeno_bp.route('/evaluacion/<usuario_id>/categoria/<categoria_id>', methods=['GET', 'POST'])
@login_required
def evaluacion(usuario_id, categoria_id):
    evaluador_id = session.get('user_codigo')

    if not session.get('tipo_id'):
        return redirect(url_for('desempeno_bp.tipo_evaluaciones'))
    
    tipo_id = session['tipo_id']

    id = decode_id(usuario_id)
    if id is None:
        flash("ID inválido.", "danger")
        return redirect(url_for('desempeno_bp.tipo_evaluaciones'))
    
    periodo = PeriodoEvaluaciones.query.filter_by(activo=True).first()
    if not periodo:
        flash("No hay un periodo de evaluación activo.", "danger")
        return redirect(url_for('desempeno_bp.listar_evaluados', tipo_id=tipo_id))

    today = date.today()
    if not (periodo.fecha_inicio <= today <= periodo.fecha_fin):
        flash("La evaluación no puede realizarse fuera del rango del periodo activo.", "danger")
        return redirect(url_for('desempeno_bp.listar_evaluados', tipo_id=tipo_id))
    
    usuario = Usuarios.query.get_or_404(id)
    nivel_contribucion_id = usuario.nivel_contribucion_id

    if not nivel_contribucion_id:
        flash("El usurio no cuenta con un nivel de contribución.", "danger")
        return redirect(url_for('desempeno_bp.listar_evaluados', tipo_id=tipo_id))

    pregunta_index = request.args.get('i', session.get('pregunta_index', 0), type=int)

    # Validar si el usuario a editar pertenece a mi unidad o soy su supervisor
    supervisor = usuario.evaluador_id == evaluador_id
    unidad = Unidades.query.filter_by(codigo=usuario.unidad_id).first()
    supervisor_unidad = unidad and unidad.supervisor_id == evaluador_id
    
    if tipo_id != '1':
        if not (supervisor or supervisor_unidad):
            flash("No tienes permiso para gestionar este usuario.", "danger")
            return redirect(url_for('desempeno_bp.listar_evaluados', tipo_id=tipo_id))

    # Obtener las evaluaciones realizadas por el usuario
    evaluaciones = Evaluacion.query.filter_by(evaluado_id=usuario.codigo, categoria_evaluacion_id=categoria_id, periodo_evaluacion_id=periodo.id, activo=True).first()
    if evaluaciones:
        flash("Ya tiene una evaluacion registrada para esta categoria en el periodo activo.", "warning")
        return redirect(url_for('desempeno_bp.evaluado', usuario_id=usuario_id, tipo_id=tipo_id))
    
    # Obtener preguntas agrupadas por categoría y dimensión
    categoria = CategoriaEvaluacion.query.options(
        joinedload(CategoriaEvaluacion.dimensiones)
        .joinedload(DimensionEvaluacion.preguntas)
        .joinedload(PreguntaEvaluacion.opciones_respuesta)
    ).filter_by(id=categoria_id, tipo_evaluacion_id=tipo_id).first_or_404()
    
    if not categoria.dimensiones:
        flash("No hay evaluación para esta categoria.", "danger")
        return redirect(url_for('desempeno_bp.evaluado', usuario_id=usuario_id, tipo_id=tipo_id))
    
    # Filtrar dimensiones activas
    categoria.dimensiones = [d for d in categoria.dimensiones if d.activo]
    
    preguntas = []
    for dimension in categoria.dimensiones:
        preguntas_filtradas = [
            p for p in dimension.preguntas
            if (p.nivel_contribucion_id is None or p.nivel_contribucion_id == int(nivel_contribucion_id)) and p.activo
        ]
        for pregunta in preguntas_filtradas:
            # Filtrar las opciones de respuesta activas
            opciones_respuesta_filtradas = [opcion for opcion in pregunta.opciones_respuesta if opcion.activo]
            
            # Reemplazamos las opciones de respuesta originales con las filtradas
            pregunta.opciones_respuesta = opciones_respuesta_filtradas
            random.shuffle(pregunta.opciones_respuesta) # Barajar opciones
            pregunta.dimension = dimension # Adjuntar dimensión para mostrar en template
            preguntas.append(pregunta)

    if not preguntas:
        flash("No hay preguntas disponibles con ese nivel de contribución.", "danger")
        return redirect(url_for('desempeno_bp.evaluado', usuario_id=usuario_id, tipo_id=tipo_id))

    # Si se pasaron todas las preguntas
    if pregunta_index >= len(preguntas):
        evaluacion = guardar_evaluacion(usuario.codigo, categoria_id, evaluador_id)
        if evaluacion:
            guardar_respuestas(evaluacion.id, session.get('respuestas', {}))
        session.pop('respuestas', None)
        session.pop('pregunta_index', None)
        flash("Evaluación completada con éxito.", "success")
        #return redirect(url_for('desempeno_bp.evaluado', usuario_id=usuario_id, tipo_id=tipo_id))
        return redirect(url_for('desempeno_bp.observacion', usuario_id=usuario_id, evaluacion_id=evaluacion.id))

    pregunta_actual = preguntas[pregunta_index]

    if request.method == 'POST':
        if 'respuestas' not in session:
            session['respuestas'] = {}
        respuesta_id = request.form.get(f'pregunta_{pregunta_actual.id}')
        if respuesta_id:
            session['respuestas'][str(pregunta_actual.id)] = respuesta_id
            session.modified = True
        session['pregunta_index'] = pregunta_index + 1
        # Ir a la siguiente pregunta
        return redirect(url_for(
            'desempeno_bp.evaluacion',
            usuario_id=usuario_id,
            categoria_id=categoria_id,
            i=pregunta_index + 1,
            nivel=nivel_contribucion_id
            )
        )
    
    # Obtener respuesta previa si existe
    respuesta_guardada = session.get('respuestas', {}).get(str(pregunta_actual.id))

    # Render GET con datos precargados
    #return render_template('performance/evaluacion.html', categoria=categoria, usuario=usuario, pregunta=pregunta)
    return render_template(
        'performance/evaluacion.html',
        pregunta=pregunta_actual,
        index=pregunta_index,
        total=len(preguntas),
        usuario=usuario,
        categoria=categoria,
        respuesta_guardada=respuesta_guardada,
        nivel=nivel_contribucion_id
    )

@desempeno_bp.route('/observacion/<usuario_id>/e/<evaluacion_id>', methods=['GET', 'POST'])
@login_required
def observacion(usuario_id, evaluacion_id):
    session.pop('respuestas', None)
    session.pop('pregunta_index', None)

    id = decode_id(usuario_id)
    if id is None:
        flash("ID inválido.", "danger")
        return redirect(url_for('desempeno_bp.tipo_evaluaciones'))
    
    periodo = PeriodoEvaluaciones.query.filter_by(activo=True).first()
    if not periodo:
        flash("No hay un periodo de evaluación activo.", "warning")
        return redirect(url_for('desempeno_bp.tipo_evaluaciones'))

    today = date.today()
    if not (periodo.fecha_inicio <= today <= periodo.fecha_fin):
        flash("La evaluación no puede realizarse fuera del rango del periodo activo.", "danger")
        return redirect(url_for('desempeno_bp.tipo_evaluaciones'))

    usuario = Usuarios.query.get_or_404(id)
    
    evaluacion = Evaluacion.query.filter_by(evaluado_id=usuario.codigo, id=evaluacion_id, periodo_evaluacion_id=periodo.id).first()
    if not evaluacion:
        flash("No cuentas con una evaluacion registrada para esta categoria en el periodo activo.", "warning")
        return redirect(url_for('desempeno_bp.tipo_evaluaciones'))
    
    observacion = ObservacionEvaluacion.query.filter_by(evaluacion_id=evaluacion_id).first()
    if observacion:
        flash("Ya cuentas con una observación registrada para esta categoria en el periodo activo.", "warning")
        return redirect(url_for('desempeno_bp.tipo_evaluaciones'))
    
    # Instanciamos el formulario
    form = CrearObservacionForm()

    # Verifica si el formulario es válido
    if form.validate_on_submit():
        try:
            # Obtener las dos observaciones
            observacion_1 = form.texto.data.strip()
            observacion_2 = (form.texto_adicional.data or "").strip()

            # Concatenar las observaciones en un solo campo
            texto_completo = f"Observación 1:\n{observacion_1}"

            if observacion_2:
                texto_completo += f"\n\nObservación 2:\n{observacion_2}"

            # Crear el registro
            # Creamos el nuevo registro 
            nuevo_comentario= ObservacionEvaluacion(
                evaluacion_id = evaluacion_id,
                texto = texto_completo,
                activo = True,
                created_user = session['user_id'],
                created_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S'),
                updated_user = session['user_id'],
                updated_date = get_local_datetime().strftime('%Y-%m-%d %H:%M:%S')
            )
            db.session.add(nuevo_comentario)
            db.session.commit()

            flash("Registro creado correctamente.", "success")
            return redirect(url_for('desempeno_bp.evaluado', usuario_id=encode_id(usuario.id)))
        except Exception as e:
            db.session.rollback()
            #current_app.logger.error(f"Error al crear el usuario: {e}")
            flash(f"Ocurrió un error al procesar la solicitud", "danger")
        
    # Render GET con datos precargados
    return render_template('performance/observacion.html', form=form, usuario=usuario)

@desempeno_bp.route('/resultados/<usuario_id>', methods=['GET'])
@login_required
def listar_resultados(usuario_id):
    evaluador_id = session.get('user_codigo')
    id = decode_id(usuario_id)
    if id is None:
        abort(404)

    usuario = Usuarios.query.get_or_404(id)

    origen = _origen_resultados()
    if origen != 'configuracion' and not _puede_ver_resultados(usuario, evaluador_id):
        abort(404)
        
    # Obtener las evaluaciones realizadas por el usuario
    periodos = db.session.query(PeriodoEvaluaciones.id, PeriodoEvaluaciones.nombre).outerjoin(Evaluacion, Evaluacion.periodo_evaluacion_id == PeriodoEvaluaciones.id).filter(Evaluacion.evaluado_id == usuario.codigo, Evaluacion.activo==True).distinct().all()

    # Renderizar la vista de resultados
    return render_template(
        'performance/listar_resultados.html', 
        usuario=usuario,
        periodos=periodos,
        origen=origen,
    )

@desempeno_bp.route('/resultado/<usuario_id>/perido/<periodo_id>', methods=['GET'])
@login_required
def mostrar_resultados(usuario_id, periodo_id):
    evaluador_id = session.get('user_codigo')
    id = decode_id(usuario_id)
    if id is None:
        abort(404)

    usuario = Usuarios.query.get_or_404(id)

    origen = _origen_resultados()
    if origen != 'configuracion' and not _puede_ver_resultados(usuario, evaluador_id):
        abort(404)

    periodo = PeriodoEvaluaciones.query.get_or_404(periodo_id)
    respuestas = _consultar_respuestas_resultado(usuario, periodo.id)

    # Agrupar las respuestas por CategoriaEvaluacion.nombre
    respuestas_agrupadas = {}
    for respuesta, evaluacion, opcion_respuesta, pregunta_evaluacion, dimension_evaluacion, categoria_evaluacion in respuestas:
        categoria = categoria_evaluacion.nombre if categoria_evaluacion else ''
        if categoria not in respuestas_agrupadas:
            respuestas_agrupadas[categoria] = []
        respuestas_agrupadas[categoria].append((respuesta, evaluacion, opcion_respuesta, pregunta_evaluacion, dimension_evaluacion, categoria_evaluacion))

    # Renderizar la vista de resultados
    return render_template(
        'performance/mostrar_resultados.html', 
        usuario=usuario,
        respuestas=respuestas,
        respuestas_agrupadas=respuestas_agrupadas,
        niveles_ilu=ILUO_NIVELES,
        periodo=periodo,
        origen=origen,
    )


@desempeno_bp.route(
    '/resultados/<usuario_id>/<int:periodo_id>/descargar/configuracion/<formato>',
    methods=['GET'],
)
@login_required
@roles_required('ADMINISTRADOR', 'RRHH')
def descargar_resultados_configuracion(usuario_id, periodo_id, formato):
    # Esta ruta de Configuración está disponible para ADMINISTRADOR y RRHH.
    if formato not in {'pdf', 'xlsx'}:
        abort(404)

    id = decode_id(usuario_id)
    if id is None:
        abort(404)

    usuario = Usuarios.query.get_or_404(id)
    periodo = PeriodoEvaluaciones.query.get_or_404(periodo_id)
    if not _tiene_evaluacion_resultado(usuario, periodo.id):
        abort(404)
    return _crear_descarga_resultados(usuario, periodo, formato)


@desempeno_bp.route(
    '/resultados/<usuario_id>/<int:periodo_id>/descargar/gestion/pdf',
    methods=['GET'],
)
@login_required
def descargar_resultados_gestion_pdf(usuario_id, periodo_id):
    # Gestión solo tiene endpoint PDF; además valida el acceso al evaluado.
    id = decode_id(usuario_id)
    if id is None:
        abort(404)

    usuario = Usuarios.query.get_or_404(id)
    if not _puede_ver_resultados(usuario, session.get('user_codigo')):
        abort(404)

    periodo = PeriodoEvaluaciones.query.get_or_404(periodo_id)
    if not _tiene_evaluacion_resultado(usuario, periodo.id):
        abort(404)

    return _crear_descarga_resultados(usuario, periodo, 'pdf')


@desempeno_bp.route(
    '/configuracion/resultados_globales',
    methods=['GET'],
)
@login_required
@roles_required('ADMINISTRADOR', 'RRHH')
def resultados_globales_configuracion():
    periodos = PeriodoEvaluaciones.query.order_by(
        PeriodoEvaluaciones.fecha_inicio.desc()
    ).all()
    unidades = Unidades.query.order_by(Unidades.nombre).all()
    tipos = TipoEvaluaciones.query.order_by(TipoEvaluaciones.nombre).all()
    categorias = CategoriaEvaluacion.query.order_by(
        CategoriaEvaluacion.nombre
    ).all()

    periodo_id = _leer_filtro_entero("periodo_id")
    periodo = (
        PeriodoEvaluaciones.query.get_or_404(periodo_id)
        if periodo_id is not None
        else None
    )
    filtros = _leer_filtros_globales()
    resultados = (
        _consultar_resultados_globales(
            periodo.id,
            filtros["unidad_codigo"],
            filtros["tipo_id"],
            filtros["categoria_id"],
        )
        if periodo
        else None
    )

    return render_template(
        "performance/resultados_globales.html",
        periodos=periodos,
        unidades=unidades,
        tipos=tipos,
        categorias=categorias,
        periodo=periodo,
        filtros=filtros,
        resultados=resultados,
    )



def _consultar_docentes_filtro(modelo=EvaluacionEstudiantes):
    return (
        db.session.query(
            modelo.instructor_id.label('id_docente'),
            modelo.name.label('nombre'),
        )
        .distinct()
        .order_by(
            modelo.name,
            modelo.instructor_id,
        )
        .all()
    )


def _consultar_datos_evaluacion_estudiantes(
    facultades_seleccionadas=None,
):
    registros = EvaluacionEstudiantes.query.order_by(
        EvaluacionEstudiantes.descr_acad_org,
        EvaluacionEstudiantes.name,
        EvaluacionEstudiantes.instructor_id,
        EvaluacionEstudiantes.id,
    ).all()
    facultades = sorted({registro.descr_acad_org for registro in registros if registro.descr_acad_org})
    facultades_seleccionadas = facultades_seleccionadas or []
    organizaciones_invalidas = set(facultades_seleccionadas) - set(facultades)
    if organizaciones_invalidas:
        abort(400, description='Una organización académica seleccionada no existe.')
    if facultades_seleccionadas:
        registros = [
            registro
            for registro in registros
            if registro.descr_acad_org in facultades_seleccionadas
        ]

    docentes_por_codigo = {}
    for registro in registros:
        docente = docentes_por_codigo.get(registro.id_docente)
        if docente is None:
            docente = {
                'id_docente': registro.id_docente,
                'nombre': registro.nombre,
                'facultad': registro.facultad,
                'salones': [],
            }
            docentes_por_codigo[registro.id_docente] = docente
        docente['salones'].append(registro)

    docentes = list(docentes_por_codigo.values())
    for docente in docentes:
        salones = docente['salones']
        docente['asignaturas'] = list(dict.fromkeys(
            salon.clase for salon in salones
        ))
        docente['total_estudiantes_inscritos'] = sum(
            salon.estudiantes_inscritos for salon in salones
        )
        docente['total_estudiantes_que_han_evaluado'] = sum(
            salon.estudiantes_que_han_evaluado for salon in salones
        )
        if docente['total_estudiantes_que_han_evaluado']:
            suma_ponderada = sum(
                (
                    Decimal(str(salon.promedio))
                    * salon.estudiantes_que_han_evaluado
                    for salon in salones
                ),
                Decimal('0'),
            )
            docente['promedio_general'] = (
                suma_ponderada
                / docente['total_estudiantes_que_han_evaluado']
            )
        else:
            docente['promedio_general'] = None

    return {
        'docentes': docentes,
        'facultades': facultades,
        'total_registros': len(registros),
    }


@desempeno_bp.route(
    '/configuracion/evaluacion_estudiantes_especificos',
    methods=['GET'],
)
@login_required
@roles_required('ADMINISTRADOR', 'RRHH')
def evaluacion_estudiantes_especificos_configuracion():
    facultades_seleccionadas = [
        valor.strip()
        for valor in request.args.getlist('facultad')
        if valor.strip()
    ]
    resultados = _consultar_datos_evaluacion_estudiantes(
        facultades_seleccionadas,
    )

    return render_template(
        'evaluacion_estudiantes/evaluacion_estudiantes.html',
        docentes=resultados['docentes'],
        facultades=resultados['facultades'],
        facultades_seleccionadas=facultades_seleccionadas,
        total_docentes=len(resultados['docentes']),
        total_registros=resultados['total_registros'],
    )


def _consultar_observaciones_evaluacion_estudiantes(
    facultades_seleccionadas=None,
):
    facultades_seleccionadas = facultades_seleccionadas or []
    consulta = Observaciones.query.order_by(
        Observaciones.descr,
        Observaciones.name,
        Observaciones.instructor_id,
        Observaciones.id,
    )
    if facultades_seleccionadas:
        consulta = consulta.filter(Observaciones.descr.in_(facultades_seleccionadas))

    registros = consulta.all()
    facultades = [
        facultad
        for facultad, in db.session.query(
            Observaciones.descr
        ).filter(Observaciones.descr.isnot(None)).distinct().order_by(Observaciones.descr).all()
    ]

    return registros, facultades


def _agrupar_observaciones_por_docente(registros):
    docentes_por_codigo = {}
    observaciones_vistas = set()

    for registro in registros:
        docente = docentes_por_codigo.setdefault(
            registro.id_docente,
            {
                'id_org_aca': registro.id_org_aca,
                'facultad': registro.facultad,
                'id_docente': registro.id_docente,
                'nombre': registro.nombre,
                'observaciones': [],
            },
        )
        observacion_id = registro.id
        if observacion_id is None:
            continue

        clave_observacion = (registro.id_docente, observacion_id)
        if clave_observacion in observaciones_vistas:
            continue
        observaciones_vistas.add(clave_observacion)
        docente['observaciones'].append({
            'id': observacion_id,
            'texto': registro.observaciones,
        })

    return list(docentes_por_codigo.values())


@desempeno_bp.route(
    '/configuracion/observaciones',
    methods=['GET'],
)
@login_required
@roles_required('ADMINISTRADOR', 'RRHH')
def observacion_configuracion():
    facultades_seleccionadas = [
        valor.strip()
        for valor in request.args.getlist('facultad')
        if valor.strip()
    ]
    registros, facultades = _consultar_observaciones_evaluacion_estudiantes(
        facultades_seleccionadas,
    )
    docentes = _agrupar_observaciones_por_docente(registros)

    return render_template(
        'evaluacion_estudiantes/observacion.html',
        docentes=docentes,
        facultades=facultades,
        facultades_seleccionadas=facultades_seleccionadas,
        total_registros=sum(
            len(docente['observaciones']) for docente in docentes
        ),
    )


def _consultar_autoevaluaciones_evaluacion_estudiantes(
    facultades_seleccionadas=None,
):
    facultades_seleccionadas = facultades_seleccionadas or []
    consulta = Autoevaluacion.query.order_by(
        Autoevaluacion.descr,
        Autoevaluacion.name,
        Autoevaluacion.instructor_id,
        Autoevaluacion.id,
    )
    if facultades_seleccionadas:
        consulta = consulta.filter(Autoevaluacion.descr.in_(facultades_seleccionadas))

    registros = consulta.all()
    facultades = [
        facultad
        for facultad, in db.session.query(
            Autoevaluacion.descr
        ).filter(Autoevaluacion.descr.isnot(None)).distinct().order_by(Autoevaluacion.descr).all()
    ]

    return registros, facultades


@desempeno_bp.route(
    '/configuracion/autoevaluacion',
    methods=['GET'],
)
@login_required
@roles_required('ADMINISTRADOR', 'RRHH')
def autoevaluacion_configuracion():
    facultades_seleccionadas = [
        valor.strip()
        for valor in request.args.getlist('facultad')
        if valor.strip()
    ]
    registros, facultades = _consultar_autoevaluaciones_evaluacion_estudiantes(
        facultades_seleccionadas,
    )

    return render_template(
        'evaluacion_estudiantes/autoevaluacion.html',
        registros=registros,
        facultades=facultades,
        facultades_seleccionadas=facultades_seleccionadas,
        total_registros=len(registros),
    )


@desempeno_bp.route(
    '/configuracion/evaluacion_estudiantes_especificos/descargar/xlsx',
    methods=['GET'],
)
@login_required
@roles_required('ADMINISTRADOR', 'RRHH')
def descargar_evaluacion_estudiantes_especificos():
    facultades_seleccionadas = [
        valor.strip()
        for valor in request.args.getlist('facultad')
        if valor.strip()
    ]
    resultados = _consultar_datos_evaluacion_estudiantes(
        facultades_seleccionadas,
    )
    if not resultados['docentes']:
        flash(
            'No hay resultados de evaluación de estudiantes para generar el archivo Excel.',
            'warning',
        )
        return redirect(url_for(
            'desempeno_bp.evaluacion_estudiantes_especificos_configuracion',
            facultad=facultades_seleccionadas,
        ))

    observaciones, _ = _consultar_observaciones_evaluacion_estudiantes(
        facultades_seleccionadas,
    )
    autoevaluaciones, _ = _consultar_autoevaluaciones_evaluacion_estudiantes(
        facultades_seleccionadas,
    )
    archivo = generar_excel_reporte_evaluacion_estudiantes(
        resultados['docentes'],
        observaciones=observaciones,
        autoevaluaciones=autoevaluaciones,
    )
    return send_file(
        archivo,
        mimetype=(
            'application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.sheet'
        ),
        as_attachment=True,
        download_name=nombre_archivo_reporte_evaluacion_estudiantes(
            facultades_seleccionadas
        ),
    )


@desempeno_bp.route(
    '/configuracion/resultados_especificos',
    methods=['GET'],
)
@login_required
@roles_required('ADMINISTRADOR', 'RRHH')
def resultados_especificos_configuracion():
    periodos = PeriodoEvaluaciones.query.order_by(
        PeriodoEvaluaciones.fecha_inicio.desc()
    ).all()
    unidades = Unidades.query.order_by(Unidades.nombre).all()
    tipos = TipoEvaluaciones.query.order_by(TipoEvaluaciones.nombre).all()
    categorias = CategoriaEvaluacion.query.order_by(
        CategoriaEvaluacion.nombre
    ).all()

    periodo_id = _leer_filtro_entero("periodo_id")
    periodo = (
        PeriodoEvaluaciones.query.get_or_404(periodo_id)
        if periodo_id is not None
        else None
    )
    filtros = _leer_filtros_globales()
    resultados = (
        _consultar_resultados_especificos(
            periodo.id,
            filtros["unidad_codigo"],
            filtros["tipo_id"],
            filtros["categoria_id"],
        )
        if periodo
        else None
    )

    return render_template(
        "performance/resultados_especificos.html",
        periodos=periodos,
        unidades=unidades,
        tipos=tipos,
        categorias=categorias,
        periodo=periodo,
        filtros=filtros,
        resultados=resultados,
    )


@desempeno_bp.route(
    '/configuracion/resultados_especificos/<int:periodo_id>/descargar/xlsx',
    methods=['GET'],
)
@login_required
@roles_required('ADMINISTRADOR', 'RRHH')
def descargar_resultados_especificos(periodo_id):
    periodo = PeriodoEvaluaciones.query.get_or_404(periodo_id)
    filtros = _leer_filtros_globales()
    resultados = _consultar_resultados_especificos(
        periodo.id,
        filtros["unidad_codigo"],
        filtros["tipo_id"],
        filtros["categoria_id"],
    )
    if not resultados["total_evaluaciones"]:
        flash(
            "No hay evaluaciones para generar el informe con estos filtros.",
            "warning",
        )
        return redirect(url_for(
            "desempeno_bp.resultados_especificos_configuracion",
            periodo_id=periodo.id,
            unidad_codigo=filtros["unidad_codigo"],
            tipo_id=filtros["tipo_id"],
            categoria_id=filtros["categoria_id"],
        ))

    filtros_nombre = {
        nombre: filtros[nombre]
        for nombre in ("unidad", "tipo", "categoria")
    }
    archivo = generar_excel_reporte_especifico(
        periodo.nombre,
        resultados,
    )
    return send_file(
        archivo,
        mimetype=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        as_attachment=True,
        download_name=nombre_archivo_reporte_especifico(
            periodo.nombre,
            filtros_nombre,
        ),
    )


@desempeno_bp.route(
    '/configuracion/resultados/<int:periodo_id>/descargar/<formato>',
    methods=['GET'],
)
@login_required
@roles_required('ADMINISTRADOR', 'RRHH')
def descargar_resultados_globales(periodo_id, formato):
    if formato not in {'pdf', 'xlsx'}:
        abort(404)

    periodo = PeriodoEvaluaciones.query.get_or_404(periodo_id)
    filtros = _leer_filtros_globales()
    resultados = _consultar_resultados_globales(
        periodo.id,
        filtros["unidad_codigo"],
        filtros["tipo_id"],
        filtros["categoria_id"],
    )
    if not resultados["total_respuestas"]:
        flash(
            "No hay respuestas para generar el informe con estos filtros.",
            "warning",
        )
        return redirect(url_for(
            "desempeno_bp.resultados_globales_configuracion",
            periodo_id=periodo.id,
            unidad_codigo=filtros["unidad_codigo"],
            tipo_id=filtros["tipo_id"],
            categoria_id=filtros["categoria_id"],
        ))

    filtros_nombre = {
        nombre: filtros[nombre]
        for nombre in ("unidad", "tipo", "categoria")
    }
    if formato == "pdf":
        archivo = generar_pdf_reporte_global(
            periodo.nombre,
            filtros_nombre,
            resultados,
        )
        mimetype = "application/pdf"
    else:
        archivo = generar_excel_reporte_global(
            periodo.nombre,
            filtros_nombre,
            resultados,
        )
        mimetype = (
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        )

    return send_file(
        archivo,
        mimetype=mimetype,
        as_attachment=True,
        download_name=nombre_archivo_reporte_global(
            periodo.nombre,
            filtros_nombre,
            formato,
        ),
    )
