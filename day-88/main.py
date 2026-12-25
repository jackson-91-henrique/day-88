"""Ponto de entrada do projeto. Para rodar:  python main.py"""
from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
