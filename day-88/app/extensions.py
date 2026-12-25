"""Extensões do Flask criadas aqui e iniciadas na fábrica (create_app)."""
from flask_bootstrap import Bootstrap5
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)
bootstrap = Bootstrap5()
csrf = CSRFProtect()
