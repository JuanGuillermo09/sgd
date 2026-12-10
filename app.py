from app import create_app

# Iniciar la aplicación Flask
if __name__ == "__main__":
    app = create_app()
    try:
        app.run(debug=app.config['DEBUG'])
    except Exception as e:
        print(f"Error al iniciar la aplicación: {e}")