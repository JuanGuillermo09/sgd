# from waitress import serve
# from app import create_app

# # Iniciar la aplicación Flask
# if __name__ == "__main__":
#     app = create_app()
#     serve(app, host='192.168.1.54', port=8000)

from waitress import serve
from app import create_app

if __name__ == "__main__":
    print("Iniciando aplicación...")
    
    app = create_app()

    print("Aplicación creada correctamente")
    print(app)

    serve(app, host='192.168.1.54', port=8000)