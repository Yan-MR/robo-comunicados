"""Envia o e-mail por SMTP ou só salva em arquivo (padrão)."""
import os
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path


def modo():
    escolhido = (os.getenv("MODO_ENVIO") or "arquivo").strip().lower()
    if escolhido not in ("arquivo", "smtp"):
        raise ValueError("MODO_ENVIO precisa ser 'arquivo' ou 'smtp'")
    return escolhido


def enviar(comunicado, assunto, corpo, pasta):
    mensagem = EmailMessage()
    mensagem["From"] = os.getenv("REMETENTE") or "pessoas@auroracafe.example"
    mensagem["To"] = comunicado["email"]
    mensagem["Subject"] = assunto
    mensagem.set_content(corpo)

    if modo() == "arquivo":
        Path(pasta).mkdir(parents=True, exist_ok=True)
        (Path(pasta) / f"{comunicado['id']:04d}.eml").write_bytes(mensagem.as_bytes())
        return

    destino_teste = os.getenv("DESTINO_TESTE", "").strip()
    if destino_teste:
        mensagem.replace_header("To", destino_teste)

    servidor = os.getenv("SMTP_HOST", "").strip()
    if not servidor:
        raise ValueError("preencha SMTP_HOST no arquivo .env")
    with smtplib.SMTP(servidor, int(os.getenv("SMTP_PORT") or 587), timeout=30) as smtp:
        if (os.getenv("SMTP_TLS") or "sim").strip().lower() != "nao":
            smtp.starttls(context=ssl.create_default_context())
        if os.getenv("SMTP_USUARIO"):
            smtp.login(os.environ["SMTP_USUARIO"], os.getenv("SMTP_SENHA", ""))
        smtp.send_message(mensagem)
