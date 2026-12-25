"""Regras de negócio compartilhadas pela API (JSON), pelo site (HTML) e pelos comandos."""
import os
from urllib.parse import urlparse

from flask import current_app
from sqlalchemy import case, func, or_

from . import fotos
from .extensions import db
from .models import Cafe

TRUE_VALUES = {"1", "true", "on", "yes", "sim"}
REQUIRED_FIELDS = ("name", "map_url", "img_url", "loc", "seats")
MAX_LENGTHS = {"name": 250, "map_url": 500, "img_url": 500, "loc": 250, "seats": 250, "coffee_price": 250}


def parse_bool(value) -> bool:
    """Aceita 1/0, true/false, on/off e sim. Campo ausente vira False."""
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in TRUE_VALUES


def _is_http_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def build_cafe_data(source):
    """Valida os campos recebidos pela API.

    Devolve (dados, None) quando está tudo certo, ou (None, mensagem) quando há erro.
    """
    text = {key: str(source.get(key) or "").strip() for key in MAX_LENGTHS}

    missing = [key for key in REQUIRED_FIELDS if not text[key]]
    if missing:
        return None, "Missing required fields: " + ", ".join(missing)
    for key in ("map_url", "img_url"):
        if not _is_http_url(text[key]):
            return None, f"{key} must start with http:// or https://"
    for key, limit in MAX_LENGTHS.items():
        if len(text[key]) > limit:
            return None, f"{key} must have at most {limit} characters"

    data = {
        "name": text["name"],
        "map_url": text["map_url"],
        "img_url": text["img_url"],
        "location": text["loc"],
        "seats": text["seats"],
        "coffee_price": text["coffee_price"] or None,
        "has_sockets": parse_bool(source.get("sockets")),
        "has_toilet": parse_bool(source.get("toilet")),
        "has_wifi": parse_bool(source.get("wifi")),
        "can_take_calls": parse_bool(source.get("calls")),
    }
    return data, None


def pasta_fotos() -> str:
    """Pasta das cópias das fotos (app/static/fotos, salvo se estiver configurada de outro jeito)."""
    return current_app.config.get("FOTOS_PASTA") or os.path.join(current_app.static_folder, "fotos")


def _permitir_rede_local() -> bool:
    return bool(current_app.config.get("FOTOS_PERMITIR_REDE_LOCAL", False))


def _remote_score_expression():
    return (
        case((Cafe.has_wifi.is_(True), 1), else_=0)
        + case((Cafe.has_sockets.is_(True), 1), else_=0)
        + case((Cafe.can_take_calls.is_(True), 1), else_=0)
    )


def get_cafe(cafe_id: int) -> Cafe | None:
    return db.session.get(Cafe, cafe_id)


def list_all_cafes():
    return db.session.execute(db.select(Cafe).order_by(Cafe.name)).scalars().all()


def list_cafes(filters: dict):
    """Lista cafés aplicando os filtros do site (busca, bairro, comodidades e ordem)."""
    query = db.select(Cafe)

    search = filters.get("q")
    if search:
        query = query.where(or_(
            Cafe.name.icontains(search, autoescape=True),
            Cafe.location.icontains(search, autoescape=True),
        ))
    if filters.get("loc"):
        query = query.where(Cafe.location == filters["loc"])

    amenity_columns = (
        ("wifi", Cafe.has_wifi),
        ("sockets", Cafe.has_sockets),
        ("calls", Cafe.can_take_calls),
        ("toilet", Cafe.has_toilet),
    )
    for key, column in amenity_columns:
        if filters.get(key):
            query = query.where(column.is_(True))

    if filters.get("sort") == "work":
        query = query.order_by(_remote_score_expression().desc(), Cafe.name)
    else:
        query = query.order_by(Cafe.name)

    return db.session.execute(query).scalars().all()


def find_by_location(location: str):
    query = (
        db.select(Cafe)
        .where(func.lower(Cafe.location) == location.strip().lower())
        .order_by(Cafe.name)
    )
    return db.session.execute(query).scalars().all()


def get_random_cafe():
    query = db.select(Cafe).order_by(func.random()).limit(1)
    return db.session.execute(query).scalar_one_or_none()


def get_locations():
    query = db.select(Cafe.location).distinct().order_by(Cafe.location)
    return list(db.session.execute(query).scalars().all())


def get_stats() -> dict:
    def count(*conditions):
        query = db.select(func.count(Cafe.id))
        if conditions:
            query = query.where(*conditions)
        return db.session.execute(query).scalar_one()

    return {
        "total": count(),
        "wifi": count(Cafe.has_wifi.is_(True)),
        "sockets": count(Cafe.has_sockets.is_(True)),
        "calls": count(Cafe.can_take_calls.is_(True)),
    }


def name_exists(name: str) -> bool:
    query = db.select(Cafe.id).where(func.lower(Cafe.name) == name.strip().lower()).limit(1)
    return db.session.execute(query).first() is not None


def create_cafe(data: dict) -> Cafe:
    cafe = Cafe(**data)
    db.session.add(cafe)
    db.session.commit()
    return cafe


def _aplicar_copia(cafe: Cafe, salva: fotos.FotoSalva) -> None:
    """Guarda a nova cópia no café e apaga a cópia anterior, se houver."""
    anterior = cafe.foto_local
    cafe.foto_local = salva.arquivo
    cafe.foto_erro = None
    db.session.commit()
    if anterior and anterior != salva.arquivo:
        fotos.apagar_foto(pasta_fotos(), anterior)


def baixar_foto_do_cafe(cafe: Cafe) -> str | None:
    """Baixa a foto do link atual do café e guarda a cópia local.

    Devolve None se deu certo, ou o motivo (texto em português) se não deu. Enquanto o
    café não tiver cópia, o motivo fica guardado em foto_erro para aparecer no cartão.
    """
    try:
        salva = fotos.baixar_foto(cafe.img_url, pasta_fotos(), _permitir_rede_local())
    except fotos.FotoError as erro:
        motivo = str(erro)
        if not cafe.foto_local:
            cafe.foto_erro = motivo[:500]
            db.session.commit()
        return motivo
    _aplicar_copia(cafe, salva)
    return None


def trocar_foto_do_cafe(cafe: Cafe, novo_link: str) -> str | None:
    """Troca o link da foto do café e copia a nova foto.

    A troca só acontece se a foto nova for copiada. Se der erro, o link e a cópia
    antigos continuam. Devolve None se deu certo, ou o motivo em português.
    """
    if len(novo_link) > MAX_LENGTHS["img_url"]:
        return f"O link tem mais de {MAX_LENGTHS['img_url']} caracteres."
    try:
        salva = fotos.baixar_foto(novo_link, pasta_fotos(), _permitir_rede_local())
    except fotos.FotoError as erro:
        return str(erro)
    cafe.img_url = novo_link
    _aplicar_copia(cafe, salva)
    return None


def update_coffee_price(cafe_id: int, new_price: str):
    cafe = db.session.get(Cafe, cafe_id)
    if cafe is None:
        return None
    cafe.coffee_price = new_price
    db.session.commit()
    return cafe


def delete_cafe(cafe_id: int) -> bool:
    cafe = db.session.get(Cafe, cafe_id)
    if cafe is None:
        return False
    arquivo = cafe.foto_local
    db.session.delete(cafe)
    db.session.commit()
    fotos.apagar_foto(pasta_fotos(), arquivo)
    return True
