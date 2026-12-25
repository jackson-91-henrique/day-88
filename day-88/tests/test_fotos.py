"""Testes das fotos: download, conferência, cópia local, troca de foto, migração e comandos.

Usa um servidor de teste em 127.0.0.1, então não acessa a internet.
"""
import io
import os
import random
import shutil
import sqlite3
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PIL import Image, ImageDraw, ImageFilter

from app import create_app, fotos, services
from app.extensions import db
from app.models import Cafe
from config import TestConfig

SERVIDOR = None
URL_BASE = ""


def _foto(largura, altura, semente=1, cinza=False):
    """Imagem com muitos tons, como uma foto de verdade: retângulos coloridos aleatórios."""
    rnd = random.Random(semente)
    imagem = Image.new("RGB", (largura, altura))
    desenho = ImageDraw.Draw(imagem)
    for _ in range(300):
        x0 = rnd.randrange(largura)
        y0 = rnd.randrange(altura)
        x1 = min(largura, x0 + rnd.randrange(10, max(11, largura // 3)))
        y1 = min(altura, y0 + rnd.randrange(10, max(11, altura // 3)))
        desenho.rectangle([x0, y0, x1, y1], fill=(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)))
    return imagem.convert("L").convert("RGB") if cinza else imagem


def _bytes(imagem, formato):
    saida = io.BytesIO()
    imagem.save(saida, formato)
    return saida.getvalue()


def _aviso():
    """Imagem de aviso: fundo cinza liso com um triângulo, como a foto 'indisponível' do Google."""
    imagem = Image.new("RGB", (800, 600), (236, 236, 236))
    desenho = ImageDraw.Draw(imagem)
    desenho.polygon([(400, 120), (680, 480), (120, 480)], fill=(130, 130, 130))
    desenho.rectangle([376, 240, 424, 372], fill=(255, 255, 255))
    desenho.ellipse([376, 396, 424, 444], fill=(255, 255, 255))
    return imagem.filter(ImageFilter.GaussianBlur(0.8))


def _jpeg_cortado():
    dados = _bytes(_foto(800, 600, semente=3), "JPEG")
    return dados[: len(dados) // 2]  # simula um download interrompido no meio


class _ServidorDeFotos(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.pedidos.append(self.headers)
        rotas = {
            "/grande.png": (200, "image/png", self.server.fotos["grande"]),
            "/muito-grande.png": (200, "image/png", self.server.fotos["muito_grande"]),
            "/pequena.png": (200, "image/png", self.server.fotos["pequena"]),
            "/cinza.png": (200, "image/png", self.server.fotos["cinza"]),
            "/aviso.png": (200, "image/png", self.server.fotos["aviso"]),
            "/incompleta.jpg": (200, "image/jpeg", self.server.fotos["incompleta"]),
            "/pagina": (200, "text/html", b"<html><body>Pagina do site</body></html>"),
            "/bloqueada": (403, "text/plain", b"Forbidden"),
            "/formato-estranho.avif": (200, "image/avif", b"nao-e-uma-imagem-avif-de-verdade"),
        }
        status, tipo, corpo = rotas.get(self.path, (404, "text/plain", b"Not found"))
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, formato, *args):
        pass  # silencia o log do servidor de teste


def setUpModule():
    global SERVIDOR, URL_BASE
    SERVIDOR = ThreadingHTTPServer(("127.0.0.1", 0), _ServidorDeFotos)
    SERVIDOR.pedidos = []
    SERVIDOR.fotos = {
        "grande": _bytes(_foto(800, 600, 1), "PNG"),
        "muito_grande": _bytes(_foto(2000, 1500, 2), "PNG"),
        "pequena": _bytes(_foto(100, 80, 4), "PNG"),
        "cinza": _bytes(_foto(800, 600, 5, cinza=True), "PNG"),
        "aviso": _bytes(_aviso(), "PNG"),
        "incompleta": _jpeg_cortado(),
    }
    threading.Thread(target=SERVIDOR.serve_forever, daemon=True).start()
    URL_BASE = f"http://127.0.0.1:{SERVIDOR.server_address[1]}"


def tearDownModule():
    SERVIDOR.shutdown()
    SERVIDOR.server_close()


def _dados_cafe(nome, img_url, **extra):
    dados = {
        "name": nome,
        "map_url": "https://maps.example/cafe",
        "img_url": img_url,
        "location": "Peckham",
        "seats": "10-20",
        "coffee_price": "£2.50",
        "has_sockets": True,
        "has_toilet": False,
        "has_wifi": True,
        "can_take_calls": False,
    }
    dados.update(extra)
    return dados


class FotosTestCase(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.pasta_fotos = os.path.join(self.tmpdir, "fotos")
        self.apps = []
        SERVIDOR.pedidos.clear()

    def tearDown(self):
        for app in self.apps:
            with app.app_context():
                db.session.remove()
                db.engine.dispose()
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def criar_app(self, **extra):
        banco = os.path.join(self.tmpdir, "teste.db")
        app = create_app(
            TestConfig,
            SQLALCHEMY_DATABASE_URI=f"sqlite:///{banco}",
            FOTOS_BAIXAR_AO_CADASTRAR=True,
            FOTOS_PERMITIR_REDE_LOCAL=True,
            FOTOS_PASTA=self.pasta_fotos,
            **extra,
        )
        self.apps.append(app)
        return app

    def cafe_no_banco(self, app, nome):
        with app.app_context():
            return db.session.execute(db.select(Cafe).where(Cafe.name == nome)).scalar_one()

    def dados_do_cafe(self, app, nome):
        """Lê id, cópia e link do café dentro de um contexto (evita objetos desligados da sessão)."""
        with app.app_context():
            cafe = db.session.execute(db.select(Cafe).where(Cafe.name == nome)).scalar_one()
            return {"id": cafe.id, "foto_local": cafe.foto_local, "img_url": cafe.img_url, "foto_erro": cafe.foto_erro}


class UrlTests(unittest.TestCase):
    def test_google_original_vira_tamanho_controlado(self):
        url = "https://lh3.googleusercontent.com/p/AF1QipABC=s0"
        self.assertEqual(fotos.url_para_download(url), "https://lh3.googleusercontent.com/p/AF1QipABC=w1000")

    def test_google_com_miniatura_tambem_vira_tamanho_controlado(self):
        url = "https://lh3.googleusercontent.com/p/AF1QipABC=w50-h50-k-no"
        self.assertEqual(fotos.url_para_download(url), "https://lh3.googleusercontent.com/p/AF1QipABC=w1000")

    def test_outros_sites_nao_mudam(self):
        url = "https://www.nhm.ac.uk/content/dam/nhmwww/foto.jpg"
        self.assertEqual(fotos.url_para_download(url), url)

    def test_candidatos_testa_tamanho_controlado_e_depois_o_original(self):
        url = "https://lh3.googleusercontent.com/p/AF1QipABC=s0"
        self.assertEqual([rotulo for rotulo, _ in fotos.candidatos(url)], ["tamanho controlado", "link original"])

    def test_link_de_outro_site_tem_so_o_original(self):
        url = "https://www.nhm.ac.uk/foto.jpg"
        self.assertEqual(fotos.candidatos(url), [("link original", url)])


class DownloadTests(FotosTestCase):
    def test_baixa_e_guarda_copia_jpeg(self):
        salva = fotos.baixar_foto(URL_BASE + "/grande.png", self.pasta_fotos, permitir_rede_local=True)
        caminho = os.path.join(self.pasta_fotos, salva.arquivo)
        self.assertTrue(os.path.isfile(caminho))
        with Image.open(caminho) as imagem:
            self.assertEqual(imagem.format, "JPEG")
            self.assertEqual((imagem.width, imagem.height), (800, 600))
        self.assertEqual(salva.formato_original, "PNG")

    def test_reduz_foto_muito_grande_para_1000_px(self):
        salva = fotos.baixar_foto(URL_BASE + "/muito-grande.png", self.pasta_fotos, True)
        self.assertEqual(salva.largura, 1000)
        self.assertEqual(salva.altura, 750)

    def test_aceita_foto_em_preto_e_branco(self):
        salva = fotos.baixar_foto(URL_BASE + "/cinza.png", self.pasta_fotos, True)
        self.assertEqual(salva.largura, 800)

    def test_rejeita_imagem_pequena(self):
        with self.assertRaises(fotos.FotoError) as contexto:
            fotos.baixar_foto(URL_BASE + "/pequena.png", self.pasta_fotos, True)
        self.assertIn("muito pequena", str(contexto.exception))

    def test_rejeita_imagem_de_aviso_sem_variacao_de_cor(self):
        with self.assertRaises(fotos.FotoError) as contexto:
            fotos.baixar_foto(URL_BASE + "/aviso.png", self.pasta_fotos, True)
        self.assertIn("quase não tem variação de cor", str(contexto.exception))
        self.assertFalse(os.path.isdir(self.pasta_fotos) and os.listdir(self.pasta_fotos))

    def test_rejeita_pagina_que_nao_e_imagem(self):
        with self.assertRaises(fotos.FotoError) as contexto:
            fotos.baixar_foto(URL_BASE + "/pagina", self.pasta_fotos, True)
        self.assertIn("não aponta para uma imagem", str(contexto.exception))

    def test_mostra_o_codigo_de_bloqueio(self):
        with self.assertRaises(fotos.FotoError) as contexto:
            fotos.baixar_foto(URL_BASE + "/bloqueada", self.pasta_fotos, True)
        self.assertIn("erro 403", str(contexto.exception))

    def test_formato_que_nao_e_lido_tem_mensagem_propria(self):
        with self.assertRaises(fotos.FotoError) as contexto:
            fotos.baixar_foto(URL_BASE + "/formato-estranho.avif", self.pasta_fotos, True)
        self.assertIn("formato image/avif", str(contexto.exception))

    def test_detecta_foto_cortada_no_meio(self):
        with self.assertRaises(fotos.FotoError) as contexto:
            fotos.baixar_foto(URL_BASE + "/incompleta.jpg", self.pasta_fotos, True)
        self.assertIn("incompleta", str(contexto.exception))

    def test_nunca_envia_o_cabecalho_referer(self):
        fotos.baixar_foto(URL_BASE + "/grande.png", self.pasta_fotos, True)
        pedido = SERVIDOR.pedidos[-1]
        self.assertIsNone(pedido.get("Referer"))
        self.assertIn("Mozilla", pedido.get("User-Agent", ""))

    def test_bloqueia_rede_interna_por_padrao(self):
        with self.assertRaises(fotos.FotoError) as contexto:
            fotos.baixar_foto(URL_BASE + "/grande.png", self.pasta_fotos, permitir_rede_local=False)
        self.assertIn("rede interna", str(contexto.exception))

    def test_rejeita_endereco_que_nao_e_http(self):
        with self.assertRaises(fotos.FotoError):
            fotos.baixar_foto("ftp://exemplo.com/foto.jpg", self.pasta_fotos, True)

    def test_erro_ao_guardar_no_disco_vira_motivo_em_portugues(self):
        arquivo_no_lugar_da_pasta = os.path.join(self.tmpdir, "nao-e-pasta")
        with open(arquivo_no_lugar_da_pasta, "w", encoding="utf-8") as destino:
            destino.write("ocupado")
        with self.assertRaises(fotos.FotoError) as contexto:
            fotos.baixar_foto(URL_BASE + "/grande.png", arquivo_no_lugar_da_pasta, True)
        self.assertIn("guardar a cópia", str(contexto.exception))


class IntegracaoTests(FotosTestCase):
    def test_cadastro_pela_api_guarda_copia_local(self):
        app = self.criar_app()
        resposta = app.test_client().post("/add", data={
            "name": "Café Foto", "map_url": "https://maps.example/x",
            "img_url": URL_BASE + "/grande.png", "loc": "Hackney", "seats": "10-20",
        })
        self.assertEqual(resposta.status_code, 200)
        self.assertNotIn("warning", resposta.json)
        dados = self.dados_do_cafe(app, "Café Foto")
        self.assertIsNotNone(dados["foto_local"])
        self.assertIsNone(dados["foto_erro"])
        self.assertTrue(os.path.isfile(os.path.join(self.pasta_fotos, dados["foto_local"])))

    def test_cadastro_pelo_site_guarda_copia_local_sem_precisar_de_comando(self):
        app = self.criar_app()
        resposta = app.test_client().post("/cafes/novo", data={
            "name": "Café do Site", "map_url": "https://maps.example/x",
            "img_url": URL_BASE + "/grande.png", "loc": "Hackney", "seats": "10-20",
        })
        self.assertEqual(resposta.status_code, 302)
        self.assertIsNotNone(self.dados_do_cafe(app, "Café do Site")["foto_local"])

    def test_foto_ruim_gera_aviso_guarda_o_motivo_e_salva_o_cafe(self):
        app = self.criar_app()
        resposta = app.test_client().post("/add", data={
            "name": "Café Pequeno", "map_url": "https://maps.example/x",
            "img_url": URL_BASE + "/pequena.png", "loc": "Hackney", "seats": "10-20",
        })
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("muito pequena", resposta.json["warning"]["Photo"])
        dados = self.dados_do_cafe(app, "Café Pequeno")
        self.assertIsNone(dados["foto_local"])
        self.assertIn("muito pequena", dados["foto_erro"])

    def test_remover_apaga_a_copia_local(self):
        app = self.criar_app()
        cliente = app.test_client()
        cliente.post("/add", data={
            "name": "Café Sumiço", "map_url": "https://maps.example/x",
            "img_url": URL_BASE + "/grande.png", "loc": "Hackney", "seats": "10-20",
        })
        dados = self.dados_do_cafe(app, "Café Sumiço")
        arquivo = dados["foto_local"]
        self.assertTrue(os.path.isfile(os.path.join(self.pasta_fotos, arquivo)))
        cliente.delete(f"/report-closed/{dados['id']}?api-key=TopSecretAPIKey")
        self.assertFalse(os.path.exists(os.path.join(self.pasta_fotos, arquivo)))

    def test_pagina_usa_copia_local_e_nao_envia_referer(self):
        app = self.criar_app()
        cliente = app.test_client()
        cliente.post("/add", data={
            "name": "Café Página", "map_url": "https://maps.example/x",
            "img_url": URL_BASE + "/grande.png", "loc": "Hackney", "seats": "10-20",
        })
        arquivo = self.dados_do_cafe(app, "Café Página")["foto_local"]
        html = cliente.get("/").get_data(as_text=True)
        self.assertIn(f"/static/fotos/{arquivo}", html)
        self.assertIn('referrerpolicy="no-referrer"', html)

    def test_pagina_sem_copia_mostra_desenho_padrao_e_nunca_o_link(self):
        app = self.criar_app()
        with app.app_context():
            services.create_cafe(_dados_cafe("Sem Cópia", "https://lh3.googleusercontent.com/p/AF1QipXYZ=s0"))
        html = app.test_client().get("/").get_data(as_text=True)
        self.assertNotIn("lh3.googleusercontent.com", html)
        self.assertIn("is-placeholder", html)
        self.assertIn("cafe-placeholder.svg", html)
        self.assertIn("Foto ainda não copiada.", html)

    def test_pagina_mostra_o_motivo_quando_a_foto_nao_foi_copiada(self):
        app = self.criar_app()
        app.test_client().post("/add", data={
            "name": "Café Motivo", "map_url": "https://maps.example/x",
            "img_url": URL_BASE + "/pequena.png", "loc": "Hackney", "seats": "10-20",
        })
        html = app.test_client().get("/").get_data(as_text=True)
        self.assertIn("muito pequena", html)
        self.assertIn("Trocar a foto", html)

    def test_trocar_foto_pela_pagina_troca_o_link_e_limpa_o_erro(self):
        app = self.criar_app()
        cliente = app.test_client()
        cliente.post("/add", data={
            "name": "Café Trocado", "map_url": "https://maps.example/x",
            "img_url": URL_BASE + "/pequena.png", "loc": "Hackney", "seats": "10-20",
        })
        cafe_id = self.dados_do_cafe(app, "Café Trocado")["id"]
        resposta = cliente.post(f"/cafes/{cafe_id}/foto", data={"img_url": URL_BASE + "/grande.png"})
        self.assertEqual(resposta.status_code, 302)
        dados = self.dados_do_cafe(app, "Café Trocado")
        self.assertEqual(dados["img_url"], URL_BASE + "/grande.png")
        self.assertIsNotNone(dados["foto_local"])
        self.assertIsNone(dados["foto_erro"])
        self.assertTrue(os.path.isfile(os.path.join(self.pasta_fotos, dados["foto_local"])))

    def test_trocar_foto_que_falha_mantem_o_link_e_a_copia_antigos(self):
        app = self.criar_app()
        cliente = app.test_client()
        cliente.post("/add", data={
            "name": "Café Fiel", "map_url": "https://maps.example/x",
            "img_url": URL_BASE + "/grande.png", "loc": "Hackney", "seats": "10-20",
        })
        antes = self.dados_do_cafe(app, "Café Fiel")
        resposta = cliente.post(f"/cafes/{antes['id']}/foto", data={"img_url": URL_BASE + "/bloqueada"},
                                follow_redirects=True)
        self.assertIn("não foi trocada", resposta.get_data(as_text=True))
        depois = self.dados_do_cafe(app, "Café Fiel")
        self.assertEqual(depois["img_url"], antes["img_url"])
        self.assertEqual(depois["foto_local"], antes["foto_local"])
        self.assertTrue(os.path.isfile(os.path.join(self.pasta_fotos, antes["foto_local"])))

    def test_trocar_foto_rejeita_endereco_que_nao_e_web(self):
        app = self.criar_app()
        cliente = app.test_client()
        cliente.post("/add", data={
            "name": "Café Endereço", "map_url": "https://maps.example/x",
            "img_url": URL_BASE + "/grande.png", "loc": "Hackney", "seats": "10-20",
        })
        antes = self.dados_do_cafe(app, "Café Endereço")
        resposta = cliente.post(f"/cafes/{antes['id']}/foto", data={"img_url": "ftp://exemplo.com/a.jpg"},
                                follow_redirects=True)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(self.dados_do_cafe(app, "Café Endereço")["img_url"], antes["img_url"])

    def test_trocar_foto_de_cafe_inexistente_mostra_aviso(self):
        app = self.criar_app()
        resposta = app.test_client().post("/cafes/9999/foto", data={"img_url": URL_BASE + "/grande.png"},
                                          follow_redirects=True)
        self.assertIn("Não encontramos esse café", resposta.get_data(as_text=True))

    def test_migracao_adiciona_colunas_sem_perder_cafes(self):
        banco = os.path.join(self.tmpdir, "antigo.db")
        conexao = sqlite3.connect(banco)
        conexao.execute(
            "CREATE TABLE cafe (id INTEGER PRIMARY KEY, name VARCHAR(250) NOT NULL UNIQUE, "
            "map_url VARCHAR(500) NOT NULL, img_url VARCHAR(500) NOT NULL, location VARCHAR(250) NOT NULL, "
            "has_sockets BOOLEAN NOT NULL, has_toilet BOOLEAN NOT NULL, has_wifi BOOLEAN NOT NULL, "
            "can_take_calls BOOLEAN NOT NULL, seats VARCHAR(250), coffee_price VARCHAR(250))"
        )
        conexao.execute(
            "INSERT INTO cafe (name, map_url, img_url, location, has_sockets, has_toilet, has_wifi, "
            "can_take_calls, seats, coffee_price) VALUES ('Antigo', 'https://m.example', "
            "'https://i.example/x.jpg', 'Peckham', 1, 0, 1, 0, '0-10', '£2.00')"
        )
        conexao.commit()
        conexao.close()

        app = create_app(TestConfig, SQLALCHEMY_DATABASE_URI=f"sqlite:///{banco}", FOTOS_PASTA=self.pasta_fotos)
        self.apps.append(app)
        conexao = sqlite3.connect(banco)
        colunas = [linha[1] for linha in conexao.execute("PRAGMA table_info(cafe)")]
        nomes = [linha[0] for linha in conexao.execute("SELECT name FROM cafe")]
        conexao.close()
        self.assertIn("foto_local", colunas)
        self.assertIn("foto_erro", colunas)
        self.assertEqual(nomes, ["Antigo"])


class ComandosTests(FotosTestCase):
    def test_verificar_banco(self):
        app = self.criar_app()
        resultado = app.test_cli_runner().invoke(args=["verificar-banco"])
        self.assertEqual(resultado.exit_code, 0)
        self.assertIn("Integridade: ok", resultado.output)
        self.assertIn("foto_local", resultado.output)
        self.assertIn("Cafés sem foto copiada", resultado.output)

    def test_verificar_fotos_mostra_ok_e_erro(self):
        app = self.criar_app()
        with app.app_context():
            services.create_cafe(_dados_cafe("Foto Boa", URL_BASE + "/grande.png"))
            services.create_cafe(_dados_cafe("Foto Bloqueada", URL_BASE + "/bloqueada"))
        resultado = app.test_cli_runner().invoke(args=["verificar-fotos"])
        self.assertEqual(resultado.exit_code, 0)
        self.assertIn("OK 800 x 600 px", resultado.output)
        self.assertIn("erro 403", resultado.output)

    def test_baixar_fotos_guarda_copias_mostra_resumo_e_grava_o_motivo(self):
        app = self.criar_app()
        with app.app_context():
            services.create_cafe(_dados_cafe("Foto Boa", URL_BASE + "/grande.png"))
            services.create_cafe(_dados_cafe("Foto Bloqueada", URL_BASE + "/bloqueada"))
        cli = app.test_cli_runner()
        resultado = cli.invoke(args=["baixar-fotos"])
        self.assertIn("Resumo: 1 salvas, 1 com erro, 0 já tinham cópia.", resultado.output)
        resultado = cli.invoke(args=["baixar-fotos"])
        self.assertIn("Resumo: 0 salvas, 1 com erro, 1 já tinham cópia.", resultado.output)
        self.assertIn("erro 403", self.dados_do_cafe(app, "Foto Bloqueada")["foto_erro"])

    def test_trocar_foto_pelo_comando_troca_o_link(self):
        app = self.criar_app()
        with app.app_context():
            services.create_cafe(_dados_cafe("Foto Comando", URL_BASE + "/pequena.png"))
        cafe_id = self.dados_do_cafe(app, "Foto Comando")["id"]
        resultado = app.test_cli_runner().invoke(args=["trocar-foto", str(cafe_id), URL_BASE + "/grande.png"])
        self.assertEqual(resultado.exit_code, 0, resultado.output)
        self.assertIn("OK", resultado.output)
        dados = self.dados_do_cafe(app, "Foto Comando")
        self.assertEqual(dados["img_url"], URL_BASE + "/grande.png")
        self.assertIsNotNone(dados["foto_local"])

    def test_trocar_foto_pelo_comando_com_erro_nao_troca_nada(self):
        app = self.criar_app()
        with app.app_context():
            services.create_cafe(_dados_cafe("Foto Comando Ruim", URL_BASE + "/pequena.png"))
        cafe_id = self.dados_do_cafe(app, "Foto Comando Ruim")["id"]
        resultado = app.test_cli_runner().invoke(args=["trocar-foto", str(cafe_id), URL_BASE + "/bloqueada"])
        self.assertNotEqual(resultado.exit_code, 0)
        self.assertIn("erro 403", resultado.output)
        self.assertEqual(self.dados_do_cafe(app, "Foto Comando Ruim")["img_url"], URL_BASE + "/pequena.png")

    def test_trocar_foto_pelo_comando_com_id_inexistente(self):
        app = self.criar_app()
        resultado = app.test_cli_runner().invoke(args=["trocar-foto", "9999", URL_BASE + "/grande.png"])
        self.assertNotEqual(resultado.exit_code, 0)
        self.assertIn("Não encontrei o café #9999", resultado.output)


if __name__ == "__main__":
    unittest.main()
