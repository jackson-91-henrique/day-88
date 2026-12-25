"""Configurações do projeto Café & Wi-Fi.

Valores sensíveis podem ser trocados por variáveis de ambiente.
Exemplo no PowerShell:  $env:CAFE_API_KEY = "minha-chave"
"""
import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-troque-esta-chave-em-producao")

    # Caminho relativo: o Flask-SQLAlchemy grava o arquivo em instance/cafes.db
    SQLALCHEMY_DATABASE_URI = "sqlite:///cafes.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Chave exigida para remover cafés pela API (DELETE /report-closed/<id>)
    API_KEY = os.environ.get("CAFE_API_KEY", "TopSecretAPIKey")

    # Usa o Bootstrap que vem com o pacote Bootstrap-Flask (não depende de CDN)
    BOOTSTRAP_SERVE_LOCAL = True

    # Mensagens de validação: usa as traduções do WTForms (sem Flask-Babel)
    WTF_I18N_ENABLED = False

    # Fotos: ao cadastrar um café, o servidor baixa a foto e guarda uma cópia local
    FOTOS_BAIXAR_AO_CADASTRAR = True
    # Só para testes na própria máquina: permite baixar fotos de endereços locais
    FOTOS_PERMITIR_REDE_LOCAL = os.environ.get("FOTOS_PERMITIR_REDE_LOCAL", "0") == "1"
    # Pasta das cópias. None = app/static/fotos
    FOTOS_PASTA = None


class TestConfig(Config):
    TESTING = True
    WTF_CSRF_ENABLED = False
    # Os testes não acessam a internet; os testes de fotos ligam isso de propósito
    FOTOS_BAIXAR_AO_CADASTRAR = False
