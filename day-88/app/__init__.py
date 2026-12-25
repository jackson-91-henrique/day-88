"""Fábrica da aplicação Flask (application factory)."""
from flask import Flask, render_template
from sqlalchemy import inspect, text

from config import Config

from .extensions import bootstrap, csrf, db

# Colunas acrescentadas depois da primeira versão do banco: (nome, tipo)
COLUNAS_NOVAS_DA_TABELA_CAFE = (
    ("foto_local", "VARCHAR(250)"),
    ("foto_erro", "VARCHAR(500)"),
)


def create_app(config_class=Config, **overrides):
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.config.update(overrides)

    db.init_app(app)
    bootstrap.init_app(app)
    csrf.init_app(app)

    from . import models  # noqa: F401  registra a tabela cafe
    from .api.routes import api_bp
    from .cli import registrar_comandos
    from .web.routes import web_bp

    # A API responde em JSON (Postman e outros programas), então não usa token CSRF
    csrf.exempt(api_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(web_bp)
    registrar_comandos(app)

    with app.app_context():
        db.create_all()
        _atualizar_tabela_cafe()

    @app.errorhandler(404)
    def page_not_found(error):
        return render_template("404.html"), 404

    return app


def _atualizar_tabela_cafe() -> None:
    """Acrescenta colunas novas em bancos de versões anteriores, sem apagar os cafés."""
    colunas = {coluna["name"] for coluna in inspect(db.engine).get_columns("cafe")}
    alterou = False
    for nome, tipo in COLUNAS_NOVAS_DA_TABELA_CAFE:
        if nome not in colunas:
            db.session.execute(text(f"ALTER TABLE cafe ADD COLUMN {nome} {tipo}"))
            alterou = True
    if alterou:
        db.session.commit()
