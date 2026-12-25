r"""Comandos de terminal para fotos e banco de dados.

Rode dentro da pasta do projeto, com o venv:
    .\venv\Scripts\python.exe -m flask --app main verificar-banco
    .\venv\Scripts\python.exe -m flask --app main verificar-fotos
    .\venv\Scripts\python.exe -m flask --app main baixar-fotos
    .\venv\Scripts\python.exe -m flask --app main trocar-foto ID "LINK"
"""
import click
from flask import current_app
from sqlalchemy import text

from . import fotos, services
from .extensions import db


def registrar_comandos(app) -> None:
    @app.cli.command("verificar-banco")
    def verificar_banco():
        """Confere se o arquivo do banco está íntegro e mostra quantos cafés existem."""
        with db.engine.connect() as conexao:
            integridade = conexao.execute(text("PRAGMA integrity_check")).scalar()
            total = conexao.execute(text("SELECT COUNT(*) FROM cafe")).scalar()
            sem_foto = conexao.execute(
                text("SELECT COUNT(*) FROM cafe WHERE foto_local IS NULL OR foto_local = ''")
            ).scalar()
            colunas = [linha[1] for linha in conexao.execute(text("PRAGMA table_info(cafe)"))]
        click.echo(f"Arquivo: {db.engine.url.database}")
        click.echo(f"Integridade: {integridade}")
        click.echo(f"Cafés: {total}")
        click.echo(f"Cafés sem foto copiada: {sem_foto}")
        click.echo(f"Colunas: {', '.join(colunas)}")

    @app.cli.command("verificar-fotos")
    def verificar_fotos():
        """Testa o link de cada café (sem salvar nada) e mostra o que o site da foto respondeu."""
        permitir = current_app.config["FOTOS_PERMITIR_REDE_LOCAL"]
        for cafe in services.list_all_cafes():
            click.echo(f"#{cafe.id} {cafe.name}")
            for rotulo, endereco in fotos.candidatos(cafe.img_url):
                try:
                    info = fotos.inspecionar_foto(endereco, permitir)
                except fotos.FotoError as erro:
                    click.secho(f"   {rotulo}: ERRO - {erro}", fg="red")
                    continue
                click.secho(
                    f"   {rotulo}: OK {info['largura']} x {info['altura']} px, "
                    f"{info['formato']}, {info['tamanho_kb']} KB",
                    fg="green",
                )
            if cafe.foto_local:
                click.echo(f"   cópia local: fotos/{cafe.foto_local}")
            else:
                click.secho("   sem cópia local (o cartão mostra o desenho padrão)", fg="yellow")

    @app.cli.command("baixar-fotos")
    @click.option("--todas", is_flag=True, help="Baixa de novo as fotos que já têm cópia local.")
    def baixar_fotos(todas):
        """Baixa, confere e guarda uma cópia local da foto de cada café."""
        salvas = erros = ja_tinham = 0
        for cafe in services.list_all_cafes():
            if cafe.foto_local and not todas:
                ja_tinham += 1
                continue
            aviso = services.baixar_foto_do_cafe(cafe)
            if aviso:
                erros += 1
                click.secho(f"ERRO  #{cafe.id} {cafe.name}: {aviso}", fg="red")
            else:
                salvas += 1
                click.secho(f"OK    #{cafe.id} {cafe.name} -> fotos/{cafe.foto_local}", fg="green")
        click.echo(f"Resumo: {salvas} salvas, {erros} com erro, {ja_tinham} já tinham cópia.")

    @app.cli.command("trocar-foto")
    @click.argument("cafe_id", type=int)
    @click.argument("link")
    def trocar_foto(cafe_id, link):
        """Troca o link da foto de um café. A troca só acontece se a foto nova for copiada."""
        cafe = services.get_cafe(cafe_id)
        if cafe is None:
            raise click.ClickException(f"Não encontrei o café #{cafe_id}. Veja os ids com verificar-fotos.")
        motivo = services.trocar_foto_do_cafe(cafe, link.strip())
        if motivo:
            raise click.ClickException(f"A foto de {cafe.name} não foi trocada. Motivo: {motivo}")
        click.secho(f"OK    #{cafe.id} {cafe.name} -> nova foto: fotos/{cafe.foto_local}", fg="green")
