"""Páginas do site: listagem com filtros, cadastro, troca de foto, remoção e documentação da API."""
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

from .. import services
from ..extensions import db
from ..forms import CafeForm, TrocarFotoForm

web_bp = Blueprint("web", __name__)


def _read_filters() -> dict:
    args = request.args
    sort = args.get("sort", "name")
    return {
        "q": args.get("q", "").strip(),
        "loc": args.get("loc", "").strip(),
        "sort": sort if sort in ("name", "work") else "name",
        "wifi": args.get("wifi") == "1",
        "sockets": args.get("sockets") == "1",
        "calls": args.get("calls") == "1",
        "toilet": args.get("toilet") == "1",
    }


def _mensagem_de_erro(form) -> str:
    for campo in form:
        if campo.name != "csrf_token" and campo.errors:
            return f"{campo.label.text}: {campo.errors[0]}"
    return "Sua sessão expirou ou o formulário está inválido. Atualize a página e tente de novo."


@web_bp.get("/")
def home():
    filters = _read_filters()
    return render_template(
        "index.html",
        cafes=services.list_cafes(filters),
        filters=filters,
        locations=services.get_locations(),
        stats=services.get_stats(),
    )


@web_bp.route("/cafes/novo", methods=["GET", "POST"])
def add_cafe():
    form = CafeForm()
    if form.validate_on_submit():
        data = {
            "name": form.name.data.strip(),
            "map_url": form.map_url.data.strip(),
            "img_url": form.img_url.data.strip(),
            "location": form.loc.data.strip(),
            "seats": form.seats.data,
            "coffee_price": (form.coffee_price.data or "").strip() or None,
            "has_sockets": form.sockets.data,
            "has_toilet": form.toilet.data,
            "has_wifi": form.wifi.data,
            "can_take_calls": form.calls.data,
        }
        try:
            cafe = services.create_cafe(data)
        except IntegrityError:
            db.session.rollback()
            form.name.errors.append("Já existe um café com esse nome.")
        else:
            aviso = None
            if current_app.config["FOTOS_BAIXAR_AO_CADASTRAR"]:
                aviso = services.baixar_foto_do_cafe(cafe)
            if aviso:
                flash(
                    f"{cafe.name} foi salvo, mas a foto não foi copiada. Motivo: {aviso} "
                    "O café continua na lista, com o desenho padrão. Use “Trocar a foto” no cartão do café.",
                    "warning",
                )
            else:
                flash(f"{cafe.name} foi adicionado à lista.", "success")
            return redirect(url_for("web.home"))
    return render_template("add.html", form=form)


@web_bp.post("/cafes/<int:cafe_id>/foto")
def trocar_foto(cafe_id: int):
    cafe = services.get_cafe(cafe_id)
    if cafe is None:
        flash("Não encontramos esse café. Ele pode já ter sido removido.", "error")
        return redirect(url_for("web.home"))
    form = TrocarFotoForm()
    if not form.validate_on_submit():
        flash(_mensagem_de_erro(form), "error")
        return redirect(url_for("web.home"))
    motivo = services.trocar_foto_do_cafe(cafe, form.img_url.data.strip())
    if motivo:
        flash(f"A foto de {cafe.name} não foi trocada. Motivo: {motivo} A foto anterior continua.", "warning")
    else:
        flash(f"Foto de {cafe.name} trocada.", "success")
    return redirect(url_for("web.home"))


@web_bp.post("/cafes/<int:cafe_id>/remover")
def remove_cafe(cafe_id: int):
    if services.delete_cafe(cafe_id):
        flash("Café removido da lista.", "success")
    else:
        flash("Não encontramos esse café. Ele pode já ter sido removido.", "error")
    return redirect(url_for("web.home"))


@web_bp.get("/api")
def api_docs():
    return render_template("api_docs.html")
