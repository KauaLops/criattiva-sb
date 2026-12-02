"""Envio dos códigos por e-mail (confirmação de cadastro e redefinição de senha) via SMTP.

A configuração vem das variáveis SMTP_HOST, SMTP_PORT, SMTP_SECURE, SMTP_USER, SMTP_PASS e SMTP_FROM.
"""
import os
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage

from ..core.errors import DomainError


@dataclass(frozen=True)
class SmtpSettings:
    host: str
    port: int
    secure: bool
    user: str
    password: str
    sender: str


def smtp_settings() -> SmtpSettings:
    """Lê a configuração do SMTP. Sem ela, nenhum código pode ser enviado (HTTP 503)."""
    host = os.getenv("SMTP_HOST", "").strip()
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASS", "")
    if not host or not user or not password:
        raise DomainError("O envio de códigos por e-mail ainda não foi configurado.", 503)
    try:
        port = int(os.getenv("SMTP_PORT", "587"))
    except ValueError as exc:
        raise DomainError("A configuração do e-mail está inválida.", 503) from exc
    # SMTP_FROM vazio no .env usa o próprio SMTP_USER como remetente.
    return SmtpSettings(host, port, os.getenv("SMTP_SECURE", "false").lower() == "true", user, password, os.getenv("SMTP_FROM", "").strip() or user)


def send_verification_code(email: str, name: str, code: str) -> None:
    _send(
        email,
        "Confirme seu e-mail — Criattiva.sb",
        f"Olá, {name}!\n\nSeu código para confirmar o e-mail da Criattiva.sb é: {code}\n\n"
        "Ele expira em 15 minutos. Se você não criou esta conta, ignore esta mensagem.",
    )


def send_password_reset_code(email: str, name: str, code: str) -> None:
    _send(
        email,
        "Redefina sua senha — Criattiva.sb",
        f"Olá, {name}!\n\nSeu código para redefinir a senha da conta Criattiva.sb é: {code}\n\n"
        "Ele expira em 15 minutos. Se você não pediu a redefinição, ignore esta mensagem.",
    )


def _send(to: str, subject: str, text: str) -> None:
    settings = smtp_settings()
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.sender
    message["To"] = to
    message.set_content(text)
    try:
        if settings.secure:
            with smtplib.SMTP_SSL(settings.host, settings.port, timeout=12) as server:
                server.login(settings.user, settings.password)
                server.send_message(message)
        else:
            with smtplib.SMTP(settings.host, settings.port, timeout=12) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(settings.user, settings.password)
                server.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise DomainError("Não foi possível enviar o código agora. Confira o SMTP e tente novamente.", 503) from exc
