"""Fotos dos cafés: baixa, confere e guarda uma cópia local.

Por que uma cópia local?
- Os links de foto são de outros sites. Alguns recusam pedidos que vêm de outro
  site (proteção contra "hotlink") e devolvem erro ou uma imagem de aviso.
- Fotos originais do Google pesam vários MB. Enquanto chegam, o navegador mostra
  a imagem pela metade (quadriculada) numa miniatura pequena.
- Uma cópia baixada inteira, conferida e reduzida para 1000 px carrega rápido,
  sempre completa, e não depende do site de origem.

Regra da lista: o site só mostra a cópia local. Sem cópia, mostra o desenho padrão
com o motivo, e nunca o link original (ele pode ser uma imagem de aviso).
"""
from __future__ import annotations

import http.client
import io
import ipaddress
import os
import re
import socket
import uuid
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from PIL import Image, ImageOps

# Cabeçalhos de um navegador comum. O cabeçalho Referer (endereço do nosso site)
# nunca é enviado: sites de foto costumam recusar pedidos vindos de outro site.
CABECALHOS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    # Pedimos JPEG, PNG e WebP (que o Pillow lê). Sem curinga de imagem, para o site não mandar AVIF.
    "Accept": "image/jpeg,image/png,image/webp;q=0.9,*/*;q=0.1",
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
}
TAMANHO_MAXIMO = 15 * 1024 * 1024
LARGURA_MINIMA = 240
LARGURA_MAXIMA = 1000
TEMPO_LIMITE = 12
QUALIDADE_JPEG = 85

# Ícones e avisos (como a imagem "foto indisponível" do Google) têm poucos tons de cinza
# ou quase tudo de uma cor só. Fotos de verdade têm muitos tons: as cópias do projeto
# têm de 181 a 256 tons, e nenhuma passa de 5% de uma só cor. Quem não passa é recusado.
TONS_MINIMOS = 100
DOMINANCIA_MAXIMA = 0.7
_LADO_AMOSTRA = 64
_ERROS_DE_IMAGEM = (OSError, SyntaxError, ValueError, TypeError)

_REDES_PRIVADAS = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
)
_GOOGLE_FOTO = re.compile(r"^lh\d+\.googleusercontent\.com$")


class FotoError(Exception):
    """Motivo, em português, pelo qual a foto não pôde ser usada."""


@dataclass
class FotoSalva:
    arquivo: str  # nome do arquivo dentro de app/static/fotos
    largura: int
    altura: int
    bytes_gravados: int
    formato_original: str


def url_para_download(url: str, largura: int = LARGURA_MAXIMA) -> str:
    """Troca o tamanho das fotos do Google (=s0 é o original) por uma largura controlada.

    O original nem sempre está disponível e pode ser muito grande. O tamanho
    =w1000 é o mesmo que o próprio Google Maps usa para mostrar as fotos.
    """
    partes = urlparse(url)
    eh_foto_google = _GOOGLE_FOTO.match(partes.hostname or "") is not None
    if eh_foto_google and partes.path.startswith(("/p/", "/places/")) and "=" in partes.path:
        caminho = partes.path.rsplit("=", 1)[0] + f"=w{largura}"
        return partes._replace(path=caminho).geturl()
    return url


def candidatos(url: str) -> list[tuple[str, str]]:
    """Endereços testados em ordem: primeiro o tamanho controlado, depois o original."""
    normalizada = url_para_download(url)
    if normalizada == url:
        return [("link original", url)]
    return [("tamanho controlado", normalizada), ("link original", url)]


def _rede_interna(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if ip.is_loopback or ip.is_link_local or ip.is_unspecified or ip.is_multicast:
        return True
    if ip.version == 4:
        return any(ip in rede for rede in _REDES_PRIVADAS)
    return ip.is_private


def _verificar_endereco(url: str, permitir_rede_local: bool) -> None:
    partes = urlparse(url)
    if partes.scheme not in ("http", "https") or not partes.hostname:
        raise FotoError("O link da foto precisa começar com http:// ou https://.")
    if permitir_rede_local:
        return
    porta = partes.port or (443 if partes.scheme == "https" else 80)
    try:
        enderecos = socket.getaddrinfo(partes.hostname, porta, type=socket.SOCK_STREAM)
    except socket.gaierror as erro:
        raise FotoError("Não encontrei o site da foto. Confira o endereço e a internet.") from erro
    for *_, sockaddr in enderecos:
        ip = ipaddress.ip_address(sockaddr[0].split("%")[0])
        if _rede_interna(ip):
            raise FotoError("Esse endereço aponta para a rede interna e não é permitido para fotos.")


class _RedirecionamentoVerificado(HTTPRedirectHandler):
    """Confere cada redirecionamento: um site não pode nos levar para a rede interna."""

    def __init__(self, permitir_rede_local: bool):
        self.permitir_rede_local = permitir_rede_local

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _verificar_endereco(newurl, self.permitir_rede_local)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _baixar_bytes(url: str, permitir_rede_local: bool) -> tuple[bytes, str]:
    try:
        _verificar_endereco(url, permitir_rede_local)
        pedido = Request(url, headers=CABECALHOS)
        abridor = build_opener(_RedirecionamentoVerificado(permitir_rede_local))
        with abridor.open(pedido, timeout=TEMPO_LIMITE) as resposta:
            tipo = resposta.headers.get_content_type()
            dados = resposta.read(TAMANHO_MAXIMO + 1)
    except FotoError:
        raise
    except HTTPError as erro:
        codigo = erro.code
        erro.close()  # libera a conexão da resposta de erro
        raise FotoError(
            f"O site da foto respondeu com erro {codigo}. "
            "Ele pode estar bloqueando downloads automáticos."
        ) from erro
    except (URLError, TimeoutError, ConnectionError) as erro:
        motivo = getattr(erro, "reason", erro)
        raise FotoError(f"Não consegui baixar a foto ({motivo}). Verifique a internet e o endereço.") from erro
    except ValueError as erro:
        raise FotoError("O endereço da foto tem caracteres inválidos.") from erro
    except (OSError, http.client.HTTPException) as erro:
        raise FotoError(f"A conexão caiu durante o download da foto ({erro}). Tente de novo.") from erro
    if len(dados) > TAMANHO_MAXIMO:
        raise FotoError("A foto tem mais de 15 MB. Use um link com uma imagem menor.")
    return dados, tipo


def _abrir(dados: bytes, tipo: str) -> tuple[Image.Image, str]:
    try:
        imagem = Image.open(io.BytesIO(dados))
        formato = imagem.format or "desconhecido"
    except (*_ERROS_DE_IMAGEM, Image.DecompressionBombError) as erro:
        if tipo.startswith("image/"):
            # O site disse que é imagem, mas o formato não é lido aqui (ex.: AVIF)
            raise FotoError(
                f"Não consegui ler esta imagem (formato {tipo}). "
                "Use outro link, de preferência de uma foto em JPEG ou PNG."
            ) from erro
        raise FotoError(
            "O link não aponta para uma imagem. Abra o link no navegador: se aparecer uma página "
            "(e não só a foto), copie o endereço direto da imagem."
        ) from erro
    try:
        imagem.load()  # decodifica tudo: pega imagens cortadas no meio
    except (*_ERROS_DE_IMAGEM, Image.DecompressionBombError) as erro:
        raise FotoError(
            "A imagem chegou incompleta ou corrompida (o download foi interrompido). "
            "Tente de novo ou use outro link."
        ) from erro
    return imagem, formato


def _para_rgb(imagem: Image.Image) -> Image.Image:
    if imagem.mode == "RGB":
        return imagem
    if imagem.mode in ("RGBA", "LA", "P", "PA"):
        com_alfa = imagem.convert("RGBA")
        fundo = Image.new("RGB", com_alfa.size, (255, 255, 255))
        fundo.paste(com_alfa, mask=com_alfa.getchannel("A"))
        return fundo
    return imagem.convert("RGB")


def _parece_aviso_ou_icone(imagem: Image.Image) -> bool:
    """Confere se a imagem tem variação de tons suficiente para ser uma foto."""
    amostra = imagem.convert("L").resize((_LADO_AMOSTRA, _LADO_AMOSTRA), Image.Resampling.BOX)
    total = _LADO_AMOSTRA * _LADO_AMOSTRA
    contagem = amostra.getcolors(total) or []
    if len(contagem) < TONS_MINIMOS:
        return True
    return max(quantidade for quantidade, _ in contagem) / total >= DOMINANCIA_MAXIMA


def _validar(imagem: Image.Image) -> Image.Image:
    """Confere se a imagem serve para a lista e devolve a versão RGB, já na orientação certa."""
    imagem = ImageOps.exif_transpose(imagem)  # corrige fotos de celular que vêm deitadas
    if imagem.width < LARGURA_MINIMA:
        raise FotoError(
            f"A foto é muito pequena ({imagem.width} x {imagem.height} px). Use uma imagem com pelo menos "
            f"{LARGURA_MINIMA} px de largura: fotos pequenas ficam quadriculadas quando são esticadas."
        )
    imagem = _para_rgb(imagem)
    if _parece_aviso_ou_icone(imagem):
        raise FotoError(
            "A imagem quase não tem variação de cor e parece um aviso ou um ícone, não uma foto. "
            "O link pode não ter mais a foto: use outra foto desse café."
        )
    return imagem


def _conferir(imagem: Image.Image) -> Image.Image:
    try:
        return _validar(imagem)
    except _ERROS_DE_IMAGEM as erro:
        raise FotoError("Não consegui preparar esta imagem. Use outra foto desse café.") from erro


def _reduzir(imagem: Image.Image) -> Image.Image:
    if imagem.width > LARGURA_MAXIMA:
        altura = round(imagem.height * LARGURA_MAXIMA / imagem.width)
        imagem = imagem.resize((LARGURA_MAXIMA, altura), Image.Resampling.LANCZOS)
    return imagem


def _apagar_silencioso(caminho: str) -> None:
    try:
        os.remove(caminho)
    except OSError:
        pass


def _guardar(imagem: Image.Image, formato: str, pasta: str) -> FotoSalva:
    nome = f"{uuid.uuid4().hex}.jpg"
    caminho = os.path.join(pasta, nome)
    try:
        os.makedirs(pasta, exist_ok=True)
        imagem.save(caminho, "JPEG", quality=QUALIDADE_JPEG, optimize=True)
    except OSError as erro:
        _apagar_silencioso(caminho)
        raise FotoError(
            f"Não consegui guardar a cópia da foto no computador ({erro.strerror or erro})."
        ) from erro
    return FotoSalva(nome, imagem.width, imagem.height, os.path.getsize(caminho), formato)


def baixar_foto(url: str, pasta: str, permitir_rede_local: bool = False) -> FotoSalva:
    """Baixa, confere e guarda uma cópia JPEG em `pasta`. Lança FotoError se não der certo."""
    erro_final: FotoError | None = None
    for _, endereco in candidatos(url):
        try:
            dados, tipo = _baixar_bytes(endereco, permitir_rede_local)
            imagem, formato = _abrir(dados, tipo)
            imagem = _reduzir(_conferir(imagem))
        except FotoError as erro:
            erro_final = erro
            continue
        return _guardar(imagem, formato, pasta)
    raise erro_final or FotoError("Não consegui usar a foto.")


def inspecionar_foto(url: str, permitir_rede_local: bool = False) -> dict:
    """Testa um endereço sem salvar nada (usado pelo comando verificar-fotos)."""
    dados, tipo = _baixar_bytes(url, permitir_rede_local)
    imagem, formato = _abrir(dados, tipo)
    imagem = _conferir(imagem)
    return {
        "formato": formato,
        "largura": imagem.width,
        "altura": imagem.height,
        "tamanho_kb": round(len(dados) / 1024),
    }


def apagar_foto(pasta: str, nome: str | None) -> None:
    """Remove a cópia local (só dentro da pasta de fotos)."""
    if not nome:
        return
    caminho = os.path.join(pasta, os.path.basename(nome))
    if os.path.isfile(caminho):
        os.remove(caminho)
