$(document).ready(function () {
    // Borrar el historial del usuario al salir del flujo de evaluación de equipo.
    if (document.body.dataset.chatbotEvaluation !== "true") {
        var chatbotUserId = document.body.dataset.chatbotUserId;
        if (chatbotUserId) {
            var chatbotStorageKey = `sgd-chatbot-${chatbotUserId}`;
            var chatbotContextKey = `sgd-chatbot-context-${chatbotUserId}`;
            try {
                Object.keys(localStorage).forEach(function (key) {
                    if (
                        key === chatbotStorageKey ||
                        key.indexOf(`${chatbotStorageKey}-`) === 0 ||
                        key === chatbotContextKey
                    ) {
                        localStorage.removeItem(key);
                    }
                });
            } catch (error) {
                console.error("No se pudo limpiar el historial del chatbot.", error);
            }
        }
    }

    var pageLength = Number($("#dataTable").data("page-length")) || 10;

    $("#dataTable").DataTable({
        'pageLength': pageLength,
        "stateSave": true,
        "stateLoadParams": function (settings, data) {
            var tablePageLength = Number($(settings.nTable).data("page-length"));
            if (tablePageLength) {
                data.length = tablePageLength;
            }
        },
        "language": {
            "lengthMenu": "Mostrar _MENU_",
            "zeroRecords": "No se encontraron resultados en su busqueda",
            "searchPlaceholder": "Buscar registros",
            "info": "Total de registros _TOTAL_",
            "infoEmpty": "No existen registros",
            "infoFiltered": "(filtrado de un total de _MAX_ registros)",
            "search": "Buscar:",
            "paginate": {
                "first": "Primero",
                "last": "Último",
                "next": ">",
                "previous": "<"
            },
        },
        "responsive": true,
        "lengthChange": false,
        "autoWidth": false,
        "buttons": ["copy", "csv", "excel", "pdf", "print"]
    }).buttons().container().appendTo('#dataTable_wrapper .col-md-6:eq(0)');

    $('[data-toggle="tooltip"]').tooltip();

    $('.ir-arriba').click(function () {
        $('body, html').animate({
            scrollTop: '0px'
        }, 300);
    });

    $('.descripcion').richText();

    $('.selectsearch').each(function () {
        var select = $(this);
        var modal = select.closest('.modal');
        select.select2({
            theme: "bootstrap-5",
            width: select.data('width') ? select.data('width') : select.hasClass('w-100') ? '100%' : 'style',
            dropdownParent: modal.length ? modal : $(document.body)
        });
    });

    $(window).scroll(function () {
        if ($(this).scrollTop() > 0) {
            $('.ir-arriba').slideDown(300);
        } else {
            $('.ir-arriba').slideUp(300);
        }
    });
});

const sidebarMenu = document.getElementById('sidebarMenu');
const menuToggle = document.getElementById('menuToggle');
menuToggle.addEventListener('click', () => {
    sidebarMenu.classList.toggle('expanded');
});

function toggleMenu(header) {
    const menuList = header.nextElementSibling;
    if (menuList) {
        menuList.classList.toggle('collapsed');
    }
}

var toastEl = document.getElementById('liveToast');
if (toastEl) {
    var toast = new bootstrap.Toast(toastEl);
    toast.show();
}