"""Testes da API e do site.

Rode no PowerShell, com o venv ativado:  python -m unittest -v
Os testes usam um banco temporário, então o instance/cafes.db não é alterado.
"""
import os
import shutil
import tempfile
import unittest

from app import create_app, services
from app.extensions import db
from app.models import Cafe
from config import TestConfig

SAMPLE_CAFES = [
    {
        "name": "Old Spike",
        "map_url": "https://maps.example/old-spike",
        "img_url": "https://img.example/old-spike.jpg",
        "location": "Peckham",
        "seats": "0-10",
        "has_toilet": False,
        "has_wifi": True,
        "has_sockets": True,
        "can_take_calls": False,
        "coffee_price": "£2.80",
    },
    {
        "name": "Science Gallery London",
        "map_url": "https://maps.example/science",
        "img_url": "https://img.example/science.jpg",
        "location": "London Bridge",
        "seats": "50+",
        "has_toilet": True,
        "has_wifi": False,
        "has_sockets": True,
        "can_take_calls": False,
        "coffee_price": "£2.40",
    },
    {
        "name": "Barbican Centre",
        "map_url": "https://maps.example/barbican",
        "img_url": "https://img.example/barbican.jpg",
        "location": "Barbican",
        "seats": "50+",
        "has_toilet": True,
        "has_wifi": True,
        "has_sockets": True,
        "can_take_calls": True,
        "coffee_price": "£3.00",
    },
]

VALID_FORM = {
    "name": "Café Teste",
    "map_url": "https://maps.example/teste",
    "img_url": "https://img.example/teste.jpg",
    "loc": "Hackney",
    "seats": "10-20",
    "coffee_price": "£2.20",
    "sockets": "1",
    "toilet": "0",
    "wifi": "1",
    "calls": "0",
}


class BaseTestCase(unittest.TestCase):
    csrf_enabled = False
    seed = True

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        db_path = os.path.join(self.tmpdir, "teste.db")
        self.app = create_app(
            TestConfig,
            SQLALCHEMY_DATABASE_URI=f"sqlite:///{db_path}",
            WTF_CSRF_ENABLED=self.csrf_enabled,
        )
        self.client = self.app.test_client()
        if self.seed:
            with self.app.app_context():
                for cafe in SAMPLE_CAFES:
                    services.create_cafe(dict(cafe))

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def cafe_names(self):
        with self.app.app_context():
            return [cafe.name for cafe in services.list_all_cafes()]

    def id_of(self, name):
        with self.app.app_context():
            return db.session.execute(db.select(Cafe.id).where(Cafe.name == name)).scalar_one()


class ApiTests(BaseTestCase):
    def test_random_returns_one_cafe(self):
        response = self.client.get("/random")
        self.assertEqual(response.status_code, 200)
        self.assertIn(response.json["cafe"]["name"], [c["name"] for c in SAMPLE_CAFES])

    def test_all_returns_cafes_sorted_by_name(self):
        response = self.client.get("/all")
        names = [c["name"] for c in response.json["cafes"]]
        self.assertEqual(len(names), 3)
        self.assertEqual(names, sorted(names))

    def test_search_requires_loc(self):
        self.assertEqual(self.client.get("/search").status_code, 400)

    def test_search_ignores_case(self):
        response = self.client.get("/search?loc=peckham")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([c["name"] for c in response.json["cafes"]], ["Old Spike"])

    def test_search_unknown_location_returns_404(self):
        response = self.client.get("/search?loc=Nowhere")
        self.assertEqual(response.status_code, 404)
        self.assertIn("Not Found", response.json["error"])

    def test_add_creates_cafe(self):
        response = self.client.post("/add", data=VALID_FORM)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"response": {"success": "Successfully added the new cafe."}})
        self.assertIn("Café Teste", self.cafe_names())

    def test_add_accepts_json_body(self):
        response = self.client.post("/add", json=dict(VALID_FORM, name="Café JSON"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("Café JSON", self.cafe_names())

    def test_add_rejects_missing_fields(self):
        response = self.client.post("/add", data={"name": "Só o nome"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("loc", response.json["error"]["Bad Request"])

    def test_add_rejects_url_without_scheme(self):
        response = self.client.post("/add", data=dict(VALID_FORM, map_url="maps.example/teste"))
        self.assertEqual(response.status_code, 400)

    def test_add_rejects_duplicate_name(self):
        response = self.client.post("/add", data=dict(VALID_FORM, name="old spike"))
        self.assertEqual(response.status_code, 409)

    def test_update_price_changes_only_the_price(self):
        cafe_id = self.id_of("Old Spike")
        response = self.client.patch(f"/update-price/{cafe_id}?new_price=3.50")
        self.assertEqual(response.status_code, 200)
        with self.app.app_context():
            cafe = db.session.get(Cafe, cafe_id)
            self.assertEqual(cafe.coffee_price, "3.50")
            self.assertEqual(cafe.location, "Peckham")

    def test_update_price_accepts_form_body(self):
        cafe_id = self.id_of("Old Spike")
        response = self.client.patch(f"/update-price/{cafe_id}", data={"new_price": "3.80"})
        self.assertEqual(response.status_code, 200)

    def test_update_price_requires_value(self):
        cafe_id = self.id_of("Old Spike")
        self.assertEqual(self.client.patch(f"/update-price/{cafe_id}").status_code, 400)

    def test_update_price_unknown_id_returns_404(self):
        self.assertEqual(self.client.patch("/update-price/9999?new_price=3.50").status_code, 404)

    def test_delete_without_key_is_forbidden(self):
        cafe_id = self.id_of("Old Spike")
        self.assertEqual(self.client.delete(f"/report-closed/{cafe_id}").status_code, 403)
        self.assertEqual(self.client.delete(f"/report-closed/{cafe_id}?api-key=errada").status_code, 403)
        self.assertIn("Old Spike", self.cafe_names())

    def test_delete_with_key_removes_cafe(self):
        cafe_id = self.id_of("Old Spike")
        response = self.client.delete(f"/report-closed/{cafe_id}?api-key=TopSecretAPIKey")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Old Spike", self.cafe_names())

    def test_delete_unknown_id_with_key_returns_404(self):
        response = self.client.delete("/report-closed/9999?api-key=TopSecretAPIKey")
        self.assertEqual(response.status_code, 404)


class EmptyDatabaseTests(BaseTestCase):
    seed = False

    def test_random_without_cafes_returns_404(self):
        self.assertEqual(self.client.get("/random").status_code, 404)

    def test_all_without_cafes_returns_empty_list(self):
        self.assertEqual(self.client.get("/all").json, {"cafes": []})


class WebTests(BaseTestCase):
    def test_home_lists_all_cafes(self):
        body = self.client.get("/").get_data(as_text=True)
        for cafe in SAMPLE_CAFES:
            self.assertIn(cafe["name"], body)

    def test_wifi_filter_hides_cafes_without_wifi(self):
        body = self.client.get("/?wifi=1").get_data(as_text=True)
        self.assertIn("Old Spike", body)
        self.assertNotIn("Science Gallery London", body)

    def test_empty_result_shows_message(self):
        body = self.client.get("/?q=zzz-nao-existe").get_data(as_text=True)
        self.assertIn("Nenhum café com esses filtros", body)

    def test_sort_by_work_puts_fullest_first(self):
        body = self.client.get("/?sort=work").get_data(as_text=True)
        self.assertLess(body.index("Barbican Centre"), body.index("Old Spike"))

    def test_api_docs_page(self):
        response = self.client.get("/api")
        self.assertEqual(response.status_code, 200)
        self.assertIn("/random", response.get_data(as_text=True))

    def test_unknown_page_uses_portuguese_404(self):
        response = self.client.get("/nao-existe")
        self.assertEqual(response.status_code, 404)
        self.assertIn("Página não encontrada", response.get_data(as_text=True))

    def test_add_form_creates_cafe(self):
        response = self.client.post("/cafes/novo", data=VALID_FORM)
        self.assertEqual(response.status_code, 302)
        self.assertIn("Café Teste", self.cafe_names())

    def test_add_form_rejects_duplicate_name(self):
        response = self.client.post("/cafes/novo", data=dict(VALID_FORM, name="Old Spike"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("Já existe um café com esse nome.", response.get_data(as_text=True))

    def test_add_form_shows_required_field_error(self):
        response = self.client.post("/cafes/novo", data={"name": ""})
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        self.assertIn("Campo obrigatório.", body)
        self.assertNotIn("This field is required.", body)

    def test_remove_from_site(self):
        cafe_id = self.id_of("Old Spike")
        response = self.client.post(f"/cafes/{cafe_id}/remover")
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("Old Spike", self.cafe_names())

    def test_remove_unknown_cafe_shows_error(self):
        response = self.client.post("/cafes/9999/remover", follow_redirects=True)
        self.assertIn("Não encontramos esse café", response.get_data(as_text=True))


    def test_add_form_lists_seat_options(self):
        body = self.client.get("/cafes/novo").get_data(as_text=True)
        self.assertIn("0 a 10 lugares", body)
        self.assertIn("Mais de 50 lugares", body)
        self.assertIn('value="20-30"', body)

    def test_cards_without_photo_copy_show_default_image(self):
        body = self.client.get("/").get_data(as_text=True)
        self.assertEqual(body.count("is-placeholder"), len(SAMPLE_CAFES))
        self.assertIn("Foto indisponível de Old Spike", body)
        self.assertIn("Use “Trocar a foto” abaixo.", body)


class CsrfTests(BaseTestCase):
    csrf_enabled = True

    def test_api_post_does_not_need_csrf_token(self):
        response = self.client.post("/add", data=VALID_FORM)
        self.assertEqual(response.status_code, 200)

    def test_web_form_needs_csrf_token(self):
        response = self.client.post("/cafes/novo", data=VALID_FORM)
        self.assertEqual(response.status_code, 400)

    def test_remove_button_sends_csrf_token(self):
        body = self.client.get("/").get_data(as_text=True)
        self.assertIn('name="csrf_token"', body)


if __name__ == "__main__":
    unittest.main()
