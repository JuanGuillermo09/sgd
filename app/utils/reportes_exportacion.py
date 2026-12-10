from copy import copy
from decimal import Decimal, ROUND_DOWN
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    Flowable,
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from slugify import slugify


def _promedio_truncado(valor):
    return Decimal(str(valor)).quantize(Decimal("0.01"), rounding=ROUND_DOWN)


def nombre_archivo_reporte(persona, periodo, extension):
    extension = extension.lower().lstrip(".")
    if extension not in {"pdf", "xlsx"}:
        raise ValueError("Formato de reporte no permitido")

    persona_limpia = slugify(str(persona), separator="_") or "persona"
    periodo_limpio = slugify(str(periodo), separator="_") or "periodo"
    return f"REPORTE_{persona_limpia}_{periodo_limpio}.{extension}"


def nombre_archivo_reporte_global(periodo, filtros, extension):
    extension = extension.lower().lstrip(".")
    if extension not in {"pdf", "xlsx"}:
        raise ValueError("Formato de reporte no permitido")

    componentes = [
        slugify(str(periodo), separator="_") or "periodo",
    ]
    for filtro in ("unidad", "tipo", "categoria"):
        valor = filtros.get(filtro)
        if valor:
            componentes.append(slugify(str(valor), separator="_"))

    return f"REPORTE_GLOBAL_{'_'.join(componentes)}.{extension}"


def nombre_archivo_reporte_especifico(periodo, filtros):
    componentes = [
        slugify(str(periodo), separator="_") or "periodo",
    ]
    for filtro in ("unidad", "tipo", "categoria"):
        valor = filtros.get(filtro)
        if valor:
            componentes.append(slugify(str(valor), separator="_"))

    return f"REPORTE_ESPECIFICO_{'_'.join(componentes)}.xlsx"


def nombre_archivo_reporte_evaluacion_estudiantes(facultad=None):
    if isinstance(facultad, (list, tuple, set)):
        facultad = "_".join(str(valor) for valor in facultad)
    facultad_limpia = (
        slugify(str(facultad), separator="_")
        if facultad
        else "todas_las_facultades"
    )
    return f"REPORTE_EVALUACION_ESTUDIANTES_{facultad_limpia or 'facultad'}.xlsx"


def _validar_datos_tabla(columnas, filas):
    if not columnas:
        raise ValueError("El reporte debe tener al menos una columna")
    if any(len(fila) != len(columnas) for fila in filas):
        raise ValueError("Cada fila debe tener la misma cantidad de columnas")


def _texto(valor):
    return "" if valor is None else str(valor)


# Este Flowable replica los cuatro cuadrantes y resalta el peso elegido.
class _GraficoIluo(Flowable):
    def __init__(self, peso_seleccionado, size=112):
        super().__init__()
        self.peso_seleccionado = peso_seleccionado
        self.width = size
        self.height = size

    def draw(self):
        segmentos = (
            (0.25, 90, 90, "#227bf8", "25%", 0.25, 0.75),
            (0.5, 0, 90, "#054aab", "50%", 0.75, 0.75),
            (1, 180, 90, "#021d43", "100%", 0.25, 0.25),
            (0.75, 270, 90, "#053b88", "75%", 0.75, 0.25),
        )
        canvas = self.canv
        for peso, inicio, barrido, color, texto, x, y in segmentos:
            color_segmento = (
                colors.HexColor("#d46d1e")
                if peso == self.peso_seleccionado
                else colors.HexColor(color)
            )
            canvas.setFillColor(color_segmento)
            canvas.wedge(
                0,
                0,
                self.width,
                self.height,
                inicio,
                barrido,
                stroke=0,
                fill=1,
            )
            canvas.setFillColor(colors.white)
            canvas.setFont("Helvetica-Bold", 8)
            canvas.drawCentredString(
                self.width * x,
                self.height * y - 3,
                texto,
            )


# Flowable permite ajustar la altura de cada tarjeta al texto que se envuelve.
class _TarjetaNivel(Flowable):
    def __init__(self, ancho, titulo, descripcion, seleccionada):
        super().__init__()
        self.width = ancho
        self.seleccionada = seleccionada
        color_texto = colors.white if seleccionada else colors.HexColor("#111111")
        self.titulo = Paragraph(
            escape(str(titulo)),
            ParagraphStyle(
                "IluoTitle",
                fontName="Helvetica-Bold",
                fontSize=8,
                leading=10,
                alignment=TA_CENTER,
                textColor=color_texto,
            ),
        )
        self.descripcion = Paragraph(
            escape(str(descripcion)),
            ParagraphStyle(
                "IluoDescription",
                fontName="Helvetica",
                fontSize=7,
                leading=8.5,
                alignment=TA_JUSTIFY,
                textColor=color_texto,
            ),
        )

    def wrap(self, ancho_disponible, alto_disponible):
        self.width = min(self.width, ancho_disponible)
        ancho_texto = max(1, self.width - 16)
        _, self.alto_titulo = self.titulo.wrap(ancho_texto, alto_disponible)
        _, self.alto_descripcion = self.descripcion.wrap(
            ancho_texto,
            alto_disponible,
        )
        self.height = self.alto_titulo + self.alto_descripcion + 24
        return self.width, self.height

    def draw(self):
        canvas = self.canv
        canvas.saveState()
        canvas.setFillColor(
            colors.HexColor("#d46d1e")
            if self.seleccionada
            else colors.white
        )
        canvas.setStrokeColor(colors.HexColor("#e4e6e9"))
        canvas.roundRect(0, 0, self.width, self.height, 6, fill=1, stroke=1)
        padding = 8
        self.titulo.drawOn(
            canvas,
            padding,
            self.height - padding - self.alto_titulo,
        )
        self.descripcion.drawOn(
            canvas,
            padding,
            self.height - padding - self.alto_titulo - 5
            - self.alto_descripcion,
        )
        canvas.restoreState()


class _BarraPorcentaje(Flowable):
    def __init__(self, porcentaje, ancho=120, alto=10):
        super().__init__()
        self.porcentaje = max(0, min(100, float(porcentaje)))
        self.width = ancho
        self.height = alto

    def draw(self):
        canvas = self.canv
        canvas.setFillColor(colors.HexColor("#e0e5ed"))
        canvas.roundRect(0, 0, self.width, self.height, 4, fill=1, stroke=0)
        if self.porcentaje:
            canvas.setFillColor(colors.HexColor("#2457a7"))
            canvas.roundRect(
                0,
                0,
                self.width * self.porcentaje / 100,
                self.height,
                4,
                fill=1,
                stroke=0,
            )


def _imagen_dimension(ruta):
    if not ruta:
        return ""
    try:
        imagen = Image(ruta, width=38, height=38)
    except (OSError, ValueError):
        return ""
    return imagen


def _tarjeta_dimension_iluo(item, ancho, niveles_ilu):
    estilos = getSampleStyleSheet()
    relleno_horizontal = 7
    ancho_contenido = ancho - 2 * relleno_horizontal
    estilo_nombre = ParagraphStyle(
        "DimensionName",
        parent=estilos["BodyText"],
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=11,
        textColor=colors.white,
    )
    cabecera = Table(
        [[_imagen_dimension(item.get("imagen")), Paragraph(
            escape(str(item["dimension"])), estilo_nombre
        )]],
        colWidths=[46, ancho_contenido - 46],
        rowHeights=[48],
    )
    cabecera.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#173b61")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))

    ancho_nivel = (ancho - 22) / 2
    tarjetas = [
        _TarjetaNivel(
            ancho_nivel,
            nivel["titulo"],
            nivel["descripcion"],
            item.get("peso") == nivel["peso"],
        )
        for nivel in niveles_ilu
    ]
    niveles_tabla = Table(
        [[tarjetas[0], tarjetas[1]], [tarjetas[2], tarjetas[3]]],
        colWidths=[ancho_nivel, ancho_nivel],
        hAlign="CENTER",
    )
    niveles_tabla.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))

    tarjeta = Table(
        [
            [cabecera],
            [_GraficoIluo(item.get("peso"))],
            [niveles_tabla],
        ],
        colWidths=[ancho],
        hAlign="CENTER",
    )
    tarjeta.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#dddddd")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 1), (-1, 1), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), relleno_horizontal),
        ("RIGHTPADDING", (0, 0), (-1, -1), relleno_horizontal),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return tarjeta


def _tarjeta_dimension_simple(item, ancho):
    estilos = getSampleStyleSheet()
    contenido = Table(
        [[Paragraph(
            f"<b>{escape(str(item['dimension']))}</b><br/>"
            f"({escape(str(item.get('respuesta') or ''))})",
            estilos["BodyText"],
        )]],
        colWidths=[ancho],
    )
    contenido.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f1f4f8")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#dddddd")),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    return contenido


# Renderiza la misma jerarquía visual del acordeón, sin depender del DOM HTML.
def generar_pdf_resultados(persona, periodo, categorias, niveles_ilu):
    buffer = BytesIO()
    estilos = getSampleStyleSheet()
    documento = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=28,
        rightMargin=28,
        topMargin=28,
        bottomMargin=28,
    )
    estilo_categoria = ParagraphStyle(
        "CategoryHeading",
        parent=estilos["Heading2"],
        fontSize=12,
        leading=15,
        textColor=colors.white,
    )
    contenido = [
        Paragraph(escape(str(persona)), estilos["Title"]),
        Paragraph("Resultados", estilos["Heading2"]),
        Paragraph(f"Periodo: {escape(str(periodo))}", estilos["Normal"]),
        Spacer(1, 14),
    ]

    # Las tarjetas se acomodan de dos en dos como en la vista HTML expandida.
    ancho_tarjeta = (documento.width - 18) / 2
    for categoria in categorias:
        cabecera_categoria = Table(
            [[Paragraph(
                escape(str(categoria["nombre"])),
                estilo_categoria,
            )]],
            colWidths=[documento.width],
        )
        cabecera_categoria.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#173b61")),
            ("LEFTPADDING", (0, 0), (-1, -1), 9),
            ("RIGHTPADDING", (0, 0), (-1, -1), 9),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))
        contenido.extend([cabecera_categoria, Spacer(1, 8)])

        if categoria["tipo_informe"] == "ILUO":
            tarjetas = [
                _tarjeta_dimension_iluo(item, ancho_tarjeta, niveles_ilu)
                for item in categoria["items"]
            ]
        else:
            tarjetas = [
                _tarjeta_dimension_simple(item, ancho_tarjeta)
                for item in categoria["items"]
            ]

        if tarjetas:
            filas_tarjetas = [
                tarjetas[indice:indice + 2]
                for indice in range(0, len(tarjetas), 2)
            ]
            if len(filas_tarjetas[-1]) == 1:
                filas_tarjetas[-1].append("")
            tabla_tarjetas = Table(
                filas_tarjetas,
                colWidths=[ancho_tarjeta, ancho_tarjeta],
                hAlign="CENTER",
                splitByRow=1,
            )
            tabla_tarjetas.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            contenido.extend([tabla_tarjetas, Spacer(1, 12)])

    if not categorias:
        contenido.append(
            Paragraph("Sin respuestas registradas", estilos["BodyText"])
        )

    documento.build(contenido)
    buffer.seek(0)
    return buffer


def _escribir_fila_texto(hoja, numero_fila, valores):
    for numero_columna, valor in enumerate(valores, start=1):
        celda = hoja.cell(
            row=numero_fila,
            column=numero_columna,
            value=(
                valor
                if isinstance(valor, (int, float))
                and not isinstance(valor, bool)
                else _texto(valor)
            ),
        )
        if not isinstance(valor, (int, float)) or isinstance(valor, bool):
            celda.data_type = "s"


def generar_excel_reporte(persona, periodo, columnas, filas):
    _validar_datos_tabla(columnas, filas)

    libro = Workbook()
    hoja = libro.active
    hoja.title = "Resultados"
    _escribir_fila_texto(hoja, 1, ["Persona", persona])
    _escribir_fila_texto(hoja, 2, ["Periodo", periodo])
    _escribir_fila_texto(hoja, 4, columnas)

    for numero_fila, fila in enumerate(filas, start=5):
        _escribir_fila_texto(hoja, numero_fila, fila)

    for celda in hoja[4]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="2457A7")

    hoja.freeze_panes = "A5"
    ultima_columna = get_column_letter(len(columnas))
    hoja.auto_filter.ref = f"A4:{ultima_columna}{max(4, hoja.max_row)}"
    for columna in hoja.columns:
        ancho = max(len(_texto(celda.value)) for celda in columna)
        hoja.column_dimensions[columna[0].column_letter].width = min(
            ancho + 2,
            60,
        )

    buffer = BytesIO()
    libro.save(buffer)
    buffer.seek(0)
    return buffer


def _estilo_encabezado(
    hoja,
    numero_fila,
    cantidad_columnas,
    estilos_columnas=None,
):
    for numero_columna in range(1, cantidad_columnas + 1):
        celda = hoja.cell(row=numero_fila, column=numero_columna)
        if estilos_columnas:
            celda._style = copy(
                estilos_columnas[
                    min(numero_columna - 1, len(estilos_columnas) - 1)
                ]
            )
        else:
            celda.font = Font(bold=True, color="FFFFFF")
            celda.fill = PatternFill("solid", fgColor="2457A7")


def _ajustar_anchos_columnas(hoja):
    for columna in hoja.columns:
        ancho = max(len(_texto(celda.value)) for celda in columna)
        hoja.column_dimensions[columna[0].column_letter].width = min(
            ancho + 2,
            60,
        )


def _escribir_fila_global(hoja, numero_fila, valores):
    for numero_columna, valor in enumerate(valores, start=1):
        celda = hoja.cell(row=numero_fila, column=numero_columna)
        if isinstance(valor, (int, float)) and not isinstance(valor, bool):
            celda.value = valor
        else:
            celda.value = _texto(valor)
            celda.data_type = "s"


def generar_excel_reporte_evaluacion_estudiantes(
    docentes,
    observaciones=None,
    autoevaluaciones=None,
):
    if not docentes:
        raise ValueError("No hay resultados de evaluación de estudiantes para exportar")

    ruta_plantilla = (
        Path(__file__).resolve().parents[1]
        / "static"
        / "templates"
        / "evaluacion_estudiantes_modelo.xlsx"
    )
    libro = load_workbook(ruta_plantilla)
    modelo = libro.active
    estilos = {
        numero_fila: [
            copy(modelo.cell(numero_fila, columna)._style)
            for columna in range(1, 6)
        ]
        for numero_fila in (3, 4, 5, 6, 7, 11, 12)
    }
    alturas = {
        numero_fila: modelo.row_dimensions[numero_fila].height
        for numero_fila in range(3, 13)
    }
    anchos = {
        columna: dimension.width
        for columna, dimension in modelo.column_dimensions.items()
        if dimension.width
    }
    encabezado = [modelo.cell(3, columna).value for columna in range(1, 6)]
    subencabezado = [
        modelo.cell(5, columna).value for columna in range(1, 6)
    ]

    organizaciones = {}
    for docente in docentes:
        for salon in docente["salones"]:
            organizacion = (salon.id_org_aca, docente["facultad"])
            docentes_organizacion = organizaciones.setdefault(
                organizacion,
                {},
            )
            persona = docentes_organizacion.setdefault(
                docente["id_docente"],
                {
                    "id_docente": docente["id_docente"],
                    "nombre": docente["nombre"],
                    "facultad": docente["facultad"],
                    "salones": [],
                },
            )
            persona["salones"].append(salon)

    def escribir_celda(hoja, fila, columna, valor, estilo):
        celda = hoja.cell(fila, columna)
        celda._style = copy(estilo)
        celda.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=celda.alignment.wrap_text,
        )
        if valor is None:
            celda.value = None
        elif isinstance(valor, (int, float)) and not isinstance(valor, bool):
            celda.value = valor
        else:
            celda.value = str(valor)
            celda.data_type = "s"

    def escribir_fila(hoja, numero_fila, fila_modelo, valores, estilo_e=None):
        altura = alturas.get(fila_modelo)
        if altura is not None:
            hoja.row_dimensions[numero_fila].height = altura
        for columna, valor in enumerate(valores, start=1):
            fila_estilo = (
                estilo_e
                if columna == 5 and estilo_e is not None
                else fila_modelo
            )
            escribir_celda(
                hoja,
                numero_fila,
                columna,
                valor,
                estilos[fila_estilo][columna - 1],
            )

    hoja = libro.create_sheet("Evaluaciones")
    hoja.sheet_view.showGridLines = modelo.sheet_view.showGridLines
    for columna, ancho in anchos.items():
        hoja.column_dimensions[columna].width = ancho

    organizaciones_ordenadas = sorted(
        organizaciones.items(),
        key=lambda item: (
            str(item[0][1]).casefold(),
            str(item[0][0]).casefold(),
        ),
    )
    inicio_organizacion = 1
    for numero_organizacion, (organizacion, docentes_organizacion) in enumerate(
        organizaciones_ordenadas,
        start=1,
    ):
        id_org_aca, facultad = organizacion
        hoja.row_dimensions[inicio_organizacion].height = alturas[3]
        hoja.row_dimensions[inicio_organizacion + 1].height = alturas[4]
        escribir_celda(hoja, inicio_organizacion, 1, "ID ORG ACA", estilos[3][1])
        escribir_celda(hoja, inicio_organizacion, 2, "FACULTAD", estilos[3][1])
        escribir_celda(hoja, inicio_organizacion + 1, 1, id_org_aca, estilos[4][1])
        escribir_celda(hoja, inicio_organizacion + 1, 2, facultad, estilos[4][1])

        inicio = inicio_organizacion + 3
        docentes_ordenados = sorted(
            docentes_organizacion.values(),
            key=lambda docente: (
                docente["nombre"].casefold(),
                docente["id_docente"],
            ),
        )
        for docente in docentes_ordenados:
            salones = sorted(
                docente["salones"],
                key=lambda salon: (
                    salon.clase.casefold(),
                    salon.id,
                ),
            )
            grupos_clase = []
            for salon in salones:
                clave_clase = salon.clase.casefold()
                if (
                    not grupos_clase
                    or grupos_clase[-1]["clave"] != clave_clase
                ):
                    grupos_clase.append(
                        {
                            "clave": clave_clase,
                            "nombre": salon.clase,
                            "salones": [],
                        }
                    )
                grupos_clase[-1]["salones"].append(salon)

            inicio_detalle = inicio + 3
            fila_actual = inicio_detalle
            promedios_clase = []
            promedios_salones = []                      # <-- CAMBIO 1
            indice_salon = 0
            for grupo in grupos_clase:
                inicio_grupo = fila_actual
                salones_grupo = grupo["salones"]
                promedio_clase = (
                    sum(
                        (
                            Decimal(str(salon.promedio))
                            for salon in salones_grupo
                        ),
                        Decimal("0"),
                    )
                    / len(salones_grupo)
                )
                promedios_clase.append(promedio_clase)

                for indice_grupo, salon in enumerate(salones_grupo):
                    promedios_salones.append(           # <-- CAMBIO 2
                        Decimal(str(salon.promedio))
                    )
                    fila_modelo = 6 if indice_salon % 2 == 0 else 7
                    estilo_e = (
                        6
                        if indice_grupo == 0
                        else 11
                        if indice_grupo == len(salones_grupo) - 1
                        else 7
                    )
                    escribir_fila(
                        hoja,
                        fila_actual,
                        fila_modelo,
                        [
                            salon.clase,
                            float(_promedio_truncado(salon.promedio)),
                            salon.estudiantes_que_han_evaluado,
                            salon.estudiantes_inscritos,
                            None,
                        ],
                        estilo_e=estilo_e,
                    )
                    fila_actual += 1
                    indice_salon += 1

                fin_grupo = fila_actual - 1
                if fin_grupo > inicio_grupo:
                    hoja.merge_cells(
                        start_row=inicio_grupo,
                        start_column=5,
                        end_row=fin_grupo,
                        end_column=5,
                    )
                hoja.cell(inicio_grupo, 5).value = float(
                    _promedio_truncado(promedio_clase)
                )

            fin_detalle = fila_actual - 1
            fila_total = fila_actual
            escribir_fila(
                hoja,
                inicio,
                3,
                encabezado,
            )
            escribir_fila(
                hoja,
                inicio + 1,
                4,
                [
                    None,
                    docente["facultad"],
                    docente["id_docente"],
                    docente["nombre"],
                    None,
                ],
            )
            escribir_fila(
                hoja,
                inicio + 2,
                5,
                subencabezado,
            )
            escribir_fila(
                hoja,
                fila_total,
                12,
                ["TOTAL", None, None, None, None],
            )

            hoja.merge_cells(
                start_row=inicio,
                start_column=1,
                end_row=inicio + 2,
                end_column=1,
            )
            hoja.merge_cells(
                start_row=inicio,
                start_column=5,
                end_row=inicio + 2,
                end_column=5,
            )

            # <-- CAMBIO 3: reemplaza el bloque anterior de promedio_total
            promedio_docente = (
                sum(promedios_clase, Decimal("0"))
                / len(promedios_clase)
            )
            promedio_general = (
                sum(promedios_salones, Decimal("0"))
                / len(promedios_salones)
            )
            hoja.cell(fila_total, 2).value = float(
                _promedio_truncado(promedio_general)
            )
            hoja.cell(fila_total, 5).value = float(
                _promedio_truncado(promedio_docente)
            )
            hoja.cell(fila_total, 3).value = (
                f"=SUM(C{inicio_detalle}:C{fin_detalle})"
            )
            hoja.cell(fila_total, 4).value = (
                f"=SUM(D{inicio_detalle}:D{fin_detalle})"
            )
            inicio = fila_total + 2

        inicio_organizacion = inicio + 1

    hoja_observaciones = libro.create_sheet("Observaciones")
    columnas_observaciones = [
        "ID ORG ACA",
        "FACULTAD",
        "ID DOCENTE",
        "NOMBRE DOCENTE",
        "OBSERVACIÓN",
    ]
    _escribir_fila_global(hoja_observaciones, 1, columnas_observaciones)
    _estilo_encabezado(
        hoja_observaciones,
        1,
        len(columnas_observaciones),
        estilos[3],
    )
    hoja_observaciones.freeze_panes = "A2"
    hoja_observaciones.auto_filter.ref = (
        f"A1:E{max(1, len(observaciones or []) + 1)}"
    )

    filas_observaciones = []
    observaciones_vistas = set()
    for registro in observaciones or []:
        valores = (
            registro.id_org_aca,
            registro.facultad,
            registro.id_docente,
            registro.nombre,
            registro.observaciones or "Sin observación",
        )
        if valores in observaciones_vistas:
            continue
        observaciones_vistas.add(valores)
        filas_observaciones.append(valores)

    for numero_fila, valores in enumerate(filas_observaciones, start=2):
        _escribir_fila_global(hoja_observaciones, numero_fila, valores)
    _ajustar_anchos_columnas(hoja_observaciones)

    hoja_autoevaluaciones = libro.create_sheet("Autoevaluaciones")
    columnas_autoevaluaciones = [
        "ID ORG ACA",
        "FACULTAD",
        "ID DOCENTE",
        "NOMBRE DOCENTE",
        "PROMEDIO AUTOEVALUACIÓN",
    ]
    _escribir_fila_global(
        hoja_autoevaluaciones,
        1,
        columnas_autoevaluaciones,
    )
    _estilo_encabezado(
        hoja_autoevaluaciones,
        1,
        len(columnas_autoevaluaciones),
        estilos[3],
    )
    hoja_autoevaluaciones.freeze_panes = "A2"

    filas_autoevaluaciones = []
    autoevaluaciones_vistas = set()
    for registro in autoevaluaciones or []:
        valores = (
            registro.id_org_aca,
            registro.facultad,
            registro.id_docente,
            registro.nombre,
            float(_promedio_truncado(registro.promedio_eval)),
        )
        if valores in autoevaluaciones_vistas:
            continue
        autoevaluaciones_vistas.add(valores)
        filas_autoevaluaciones.append(valores)

    hoja_autoevaluaciones.auto_filter.ref = (
        f"A1:E{max(1, len(filas_autoevaluaciones) + 1)}"
    )
    for numero_fila, valores in enumerate(
        filas_autoevaluaciones,
        start=2,
    ):
        _escribir_fila_global(hoja_autoevaluaciones, numero_fila, valores)
    _ajustar_anchos_columnas(hoja_autoevaluaciones)

    libro.remove(modelo)
    libro.active = 0
    libro.calculation.fullCalcOnLoad = True
    libro.calculation.forceFullCalc = True
    libro.calculation.calcMode = "auto"

    buffer = BytesIO()
    libro.save(buffer)
    buffer.seek(0)
    return buffer


def generar_excel_reporte_global(periodo, filtros, resumen):
    libro = Workbook()
    hoja_resumen = libro.active
    hoja_resumen.title = "Resumen"
    columnas = [
        "Categoría",
        "Dimensión",
        "Nivel u opción",
        "Respuestas",
        "Total dimensión",
        "Porcentaje",
    ]
    _escribir_fila_global(hoja_resumen, 1, columnas)
    _estilo_encabezado(hoja_resumen, 1, len(columnas))

    numero_fila = 2
    for categoria in resumen["categorias"]:
        for dimension in categoria["dimensiones"]:
            for opcion in dimension["opciones"]:
                _escribir_fila_global(
                    hoja_resumen,
                    numero_fila,
                    [
                        categoria["nombre"],
                        dimension["nombre"],
                        opcion["label"],
                        opcion["cantidad"],
                        dimension["total"],
                        opcion["porcentaje"],
                    ],
                )
                numero_fila += 1

    hoja_resumen.freeze_panes = "A2"
    hoja_resumen.auto_filter.ref = (
        f"A1:F{max(1, hoja_resumen.max_row)}"
    )
    _ajustar_anchos_columnas(hoja_resumen)

    hoja_filtros = libro.create_sheet("Filtros")
    _escribir_fila_global(hoja_filtros, 1, ["Criterio", "Valor"])
    _estilo_encabezado(hoja_filtros, 1, 2)
    metadatos = [
        ("Periodo", periodo),
        ("Unidad", filtros.get("unidad") or "Todas"),
        ("Tipo de evaluación", filtros.get("tipo") or "Todos"),
        ("Categoría", filtros.get("categoria") or "Todas"),
        ("Usuarios evaluados", resumen["total_usuarios"]),
        ("Evaluaciones", resumen["total_evaluaciones"]),
        ("Respuestas incluidas", resumen["total_respuestas"]),
    ]
    for numero_fila, valores in enumerate(metadatos, start=2):
        _escribir_fila_global(hoja_filtros, numero_fila, valores)
    hoja_filtros.freeze_panes = "A2"
    _ajustar_anchos_columnas(hoja_filtros)

    buffer = BytesIO()
    libro.save(buffer)
    buffer.seek(0)
    return buffer


def generar_excel_reporte_especifico(periodo, resultados):
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Resultados específicos"
    dimensiones = []
    dimensiones_vistas = set()
    for evaluacion in resultados["evaluaciones"]:
        dimensiones_evaluacion = evaluacion.get("dimensiones") or [
            respuesta["dimension"]
            for respuesta in evaluacion["respuestas"]
        ]
        for dimension in dimensiones_evaluacion:
            if dimension not in dimensiones_vistas:
                dimensiones.append(dimension)
                dimensiones_vistas.add(dimension)

    columnas = [
        "periodo",
        "categoria",
        "unidad",
        "evaluado_id",
        "documento",
        "evaluado",
        *dimensiones,
        "Observaciones",
        "evaluador",
        "fecha",
    ]
    _escribir_fila_global(hoja, 1, columnas)
    _estilo_encabezado(hoja, 1, len(columnas))

    periodo_texto = str(periodo)
    if not periodo_texto.casefold().startswith("periodo "):
        periodo_texto = f"Periodo {periodo_texto}"

    for evaluacion in resultados["evaluaciones"]:
        fecha = evaluacion["fecha"]
        fecha_texto = (
            f"{fecha.day}/{fecha.month}/{fecha.year} "
            f"{fecha.hour}:{fecha.minute:02d}"
            if fecha
            else ""
        )
        observaciones = " | ".join(
            " ".join(observacion.split())
            for observacion in evaluacion["observaciones"]
            if observacion and observacion.strip()
        )
        evaluado = evaluacion["evaluado"]
        valores_por_dimension = {}
        for respuesta in evaluacion["respuestas"]:
            valor = (
                respuesta["peso"]
                if respuesta["peso"] is not None
                else respuesta["respuesta"]
            )
            valores_por_dimension.setdefault(
                respuesta["dimension"],
                [],
            ).append(valor)

        valores_dimension = []
        for dimension in dimensiones:
            valores = valores_por_dimension.get(dimension, [])
            if len(valores) == 1:
                valores_dimension.append(valores[0])
            elif valores:
                valores_dimension.append(
                    "; ".join(_texto(valor) for valor in valores)
                )
            else:
                valores_dimension.append(None)

        _escribir_fila_global(
            hoja,
            hoja.max_row + 1,
            [
                periodo_texto,
                evaluacion["categoria"],
                evaluacion["unidad"],
                evaluado["codigo"],
                evaluado["documento"],
                evaluado["nombre"],
                *valores_dimension,
                observaciones,
                evaluacion["evaluador"],
                fecha_texto,
            ],
        )

    hoja.freeze_panes = "A2"
    ultima_columna = get_column_letter(len(columnas))
    hoja.auto_filter.ref = f"A1:{ultima_columna}{max(1, hoja.max_row)}"
    _ajustar_anchos_columnas(hoja)
    for columna in hoja.column_dimensions.values():
        if columna.width is not None:
            columna.width = min(columna.width, 32)

    buffer = BytesIO()
    libro.save(buffer)
    buffer.seek(0)
    return buffer


def generar_pdf_reporte_global(periodo, filtros, resumen):
    buffer = BytesIO()
    estilos = getSampleStyleSheet()
    documento = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=32,
        rightMargin=32,
        topMargin=30,
        bottomMargin=30,
    )
    estilo_categoria = ParagraphStyle(
        "GlobalCategoryHeading",
        parent=estilos["Heading2"],
        textColor=colors.white,
        fontSize=12,
        leading=15,
    )
    estilo_dimension = ParagraphStyle(
        "GlobalDimensionHeading",
        parent=estilos["Heading3"],
        textColor=colors.HexColor("#173b61"),
    )
    contenido = [
        Paragraph("Informe global de resultados", estilos["Title"]),
        Paragraph(f"Periodo: {escape(str(periodo))}", estilos["Heading2"]),
    ]

    filtros_texto = (
        f"Unidad: {escape(str(filtros.get('unidad') or 'Todas'))} | "
        f"Tipo: {escape(str(filtros.get('tipo') or 'Todos'))} | "
        f"Categoría: {escape(str(filtros.get('categoria') or 'Todas'))}"
    )
    contenido.extend([
        Paragraph(filtros_texto, estilos["Normal"]),
        Spacer(1, 10),
    ])

    indicadores = [
        ["Usuarios evaluados", "Evaluaciones", "Respuestas incluidas"],
        [
            str(resumen["total_usuarios"]),
            str(resumen["total_evaluaciones"]),
            str(resumen["total_respuestas"]),
        ],
    ]
    tabla_indicadores = Table(
        indicadores,
        colWidths=[documento.width / 3] * 3,
    )
    tabla_indicadores.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#173b61")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#d5dbe3")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d5dbe3")),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    contenido.extend([tabla_indicadores, Spacer(1, 14)])

    for categoria in resumen["categorias"]:
        cabecera = Table(
            [[Paragraph(escape(str(categoria["nombre"])), estilo_categoria)]],
            colWidths=[documento.width],
        )
        cabecera.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#173b61")),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        contenido.extend([cabecera, Spacer(1, 6)])

        for dimension in categoria["dimensiones"]:
            contenido.extend([
                Paragraph(
                    (
                        f'{escape(str(dimension["nombre"]))} '
                        f'({dimension["total"]} respuestas)'
                    ),
                    estilo_dimension,
                ),
                Spacer(1, 3),
            ])
            filas = [[
                "Nivel u opción",
                "Respuestas",
                "Porcentaje",
                "Distribución",
            ]]
            filas.extend([
                [
                    Paragraph(escape(str(opcion["label"])), estilos["BodyText"]),
                    str(opcion["cantidad"]),
                    f'{opcion["porcentaje"]:.1f}%',
                    _BarraPorcentaje(opcion["porcentaje"]),
                ]
                for opcion in dimension["opciones"]
            ])
            tabla = Table(
                filas,
                colWidths=[
                    documento.width * 0.42,
                    documento.width * 0.12,
                    documento.width * 0.13,
                    documento.width * 0.28,
                ],
                repeatRows=1,
            )
            tabla.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e0e5ed")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 1), (2, -1), "CENTER"),
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#d5dbe3")),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]))
            contenido.extend([tabla, Spacer(1, 8)])

    if not resumen["categorias"]:
        contenido.append(
            Paragraph("Sin respuestas registradas", estilos["BodyText"])
        )

    contenido.append(Spacer(1, 8))
    contenido.append(Paragraph(
        "Los porcentajes se calculan sobre las respuestas incluidas en cada "
        "dimensión. Este informe presenta resultados agregados y no incluye "
        "datos personales.",
        estilos["Italic"],
    ))
    documento.build(contenido)
    buffer.seek(0)
    return buffer
