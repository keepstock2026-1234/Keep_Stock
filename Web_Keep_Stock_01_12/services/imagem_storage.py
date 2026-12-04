import base64
import hashlib
import io
import mimetypes
import os
from pathlib import Path

from cryptography.fernet import Fernet
from PIL import Image, ImageOps


KEY_BASE = os.getenv("IMAGE_ENCRYPT_KEY", "KeepStock-2026-Imagem-Segura-Key")
FERNET_KEY = base64.urlsafe_b64encode(hashlib.sha256(KEY_BASE.encode("utf-8")).digest())
FERNET = Fernet(FERNET_KEY)

EXTENSOES_PERMITIDAS = {".jpg", ".jpeg", ".png", ".webp"}
TAMANHO_MAXIMO_IMAGEM = 5 * 1024 * 1024
LADO_MAXIMO_IMAGEM = 800


def reduzir_imagem(dados):
    # Diminui a imagem para caber no banco sem perder qualidade na tela
    try:
        imagem = Image.open(io.BytesIO(dados))
        imagem = ImageOps.exif_transpose(imagem)
    except Exception:
        raise ValueError("O arquivo enviado não é uma imagem válida.")

    imagem.thumbnail((LADO_MAXIMO_IMAGEM, LADO_MAXIMO_IMAGEM))
    saida = io.BytesIO()
    if imagem.mode in ("RGBA", "LA", "P"):
        imagem.save(saida, format="PNG", optimize=True)
        return saida.getvalue(), ".png"
    imagem.convert("RGB").save(saida, format="JPEG", quality=85)
    return saida.getvalue(), ".jpg"


def imagem_para_banco(dados, extensao):
    extensao = str(extensao or "").lower()
    if not extensao.startswith("."):
        extensao = f".{extensao}"

    if extensao not in EXTENSOES_PERMITIDAS:
        raise ValueError("Formato de imagem não permitido. Use JPEG, PNG ou WEBP.")
    if not dados:
        raise ValueError("Nenhuma imagem foi enviada.")
    if len(dados) > TAMANHO_MAXIMO_IMAGEM:
        raise ValueError("A imagem deve ter no máximo 5 MB.")

    dados, extensao = reduzir_imagem(dados)
    payload_criptografado = FERNET.encrypt(dados)
    return f"enc_img:{extensao}:{base64.b64encode(payload_criptografado).decode('ascii')}"


def upload_imagem(arquivo, bucket="Produtos"):
    if not arquivo or not arquivo.filename:
        return None

    extensao = os.path.splitext(arquivo.filename)[1].lower()
    arquivo.seek(0)
    return imagem_para_banco(arquivo.read(), extensao)


def deletar_imagem(url, bucket="Produtos"):
    return None


def imagem_do_banco(valor):
    # Devolve os bytes e o tipo da imagem salva no banco
    if not valor or not str(valor).startswith("enc_img:"):
        return None, None

    try:
        _, extensao, base64_payload = str(valor).split(":", 2)
        dados = FERNET.decrypt(base64.b64decode(base64_payload))
    except Exception:
        return None, None

    mime, _ = mimetypes.guess_type(f"arquivo{extensao}")
    return dados, mime or "application/octet-stream"


def data_url_para_banco(valor):
    # Imagem enviada pelo aplicativo no formato data:image/...;base64,...
    cabecalho, conteudo = str(valor).split(",", 1)
    mime = cabecalho.split(";")[0].replace("data:", "")
    extensao = mimetypes.guess_extension(mime) or ""
    if extensao == ".jpe":
        extensao = ".jpg"
    return imagem_para_banco(base64.b64decode(conteudo), extensao)


def transformar_imagem_em_data_url(valor):
    if not valor:
        return None

    if isinstance(valor, (bytes, bytearray)):
        valor = valor.decode("utf-8", errors="ignore")

    if str(valor).startswith("data:"):
        return valor

    if str(valor).startswith("/static/") or str(valor).startswith("static/"):
        caminho = Path(str(valor).lstrip("/"))
        if caminho.exists():
            with open(caminho, "rb") as arquivo:
                dados = arquivo.read()
            mime, _ = mimetypes.guess_type(str(caminho))
            mime = mime or "application/octet-stream"
            return f"data:{mime};base64,{base64.b64encode(dados).decode('ascii')}"
        return valor

    if not str(valor).startswith("enc_img:"):
        return valor

    dados, mime = imagem_do_banco(valor)
    if dados is None:
        return None
    return f"data:{mime};base64,{base64.b64encode(dados).decode('ascii')}"
