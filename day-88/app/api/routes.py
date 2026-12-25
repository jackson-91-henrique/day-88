"""API REST do Café & Wi-Fi.

Os endereços são os mesmos ensinados nas aulas do dia 66, para que os
pedidos salvos no Postman continuem funcionando:

    GET    /random                       -> um café aleatório
    GET    /all                          -> todos os cafés
    GET    /search?loc=Peckham           -> cafés de um bairro
    POST   /add                          -> adiciona um café (form ou JSON)
    PATCH  /update-price/<id>?new_price= -> atualiza o preço do café
    DELETE /report-closed/<id>?api-key=  -> remove um café fechado
"""
import hmac

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy.exc import IntegrityError

from .. import services
from ..extensions import db

api_bp = Blueprint("api", __name__)


def _cafe_not_found():
    return jsonify(error={"Not Found": "Sorry a cafe with that id was not found in the database."}), 404


@api_bp.get("/random")
def get_random_cafe():
    cafe = services.get_random_cafe()
    if cafe is None:
        return jsonify(error={"Not Found": "Sorry, there are no cafes in the database yet."}), 404
    return jsonify(cafe=cafe.to_dict())


@api_bp.get("/all")
def get_all_cafes():
    cafes = services.list_all_cafes()
    return jsonify(cafes=[cafe.to_dict() for cafe in cafes])


@api_bp.get("/search")
def get_cafe_at_location():
    location = request.args.get("loc", "").strip()
    if not location:
        return jsonify(error={"Bad Request": "Missing required query parameter: loc"}), 400

    cafes = services.find_by_location(location)
    if not cafes:
        return jsonify(error={"Not Found": "Sorry, we don't have a cafe at that location."}), 404
    return jsonify(cafes=[cafe.to_dict() for cafe in cafes])


@api_bp.post("/add")
def post_new_cafe():
    payload = request.get_json(silent=True)
    source = payload if isinstance(payload, dict) else request.form

    data, error = services.build_cafe_data(source)
    if error:
        return jsonify(error={"Bad Request": error}), 400

    duplicate = {"Conflict": "A cafe with that name already exists."}
    if services.name_exists(data["name"]):
        return jsonify(error=duplicate), 409
    try:
        cafe = services.create_cafe(data)
    except IntegrityError:
        db.session.rollback()
        return jsonify(error=duplicate), 409

    resposta = {"response": {"success": "Successfully added the new cafe."}}
    if current_app.config["FOTOS_BAIXAR_AO_CADASTRAR"]:
        aviso = services.baixar_foto_do_cafe(cafe)
        if aviso:
            resposta["warning"] = {"Photo": aviso}
    return jsonify(resposta)


@api_bp.patch("/update-price/<int:cafe_id>")
def patch_new_price(cafe_id):
    new_price = request.values.get("new_price", "").strip()
    if not new_price:
        return jsonify(error={"Bad Request": "Missing required parameter: new_price"}), 400

    if services.update_coffee_price(cafe_id, new_price) is None:
        return _cafe_not_found()
    return jsonify(response={"success": "Successfully updated the price."}), 200


@api_bp.delete("/report-closed/<int:cafe_id>")
def delete_cafe(cafe_id):
    provided_key = request.values.get("api-key", "")
    expected_key = current_app.config["API_KEY"]
    # compare_digest evita diferenças de tempo que revelariam a chave aos poucos
    if not hmac.compare_digest(provided_key.encode("utf-8"), expected_key.encode("utf-8")):
        return jsonify(error={"Forbidden": "Sorry, that's not allowed. Make sure you have the correct api_key."}), 403

    if not services.delete_cafe(cafe_id):
        return _cafe_not_found()
    return jsonify(response={"success": "Successfully deleted the cafe from the database."}), 200
