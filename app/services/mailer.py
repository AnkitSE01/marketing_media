import smtplib
from dataclasses import dataclass
from email.message import EmailMessage

from app.core.config import Settings, get_settings
from app.services.encryption import decrypt_secret


@dataclass
class SmtpConfig:
    host: str
    port: int
    username: str
    password: str
    use_tls: bool
    from_email: str
    from_name: str | None


def platform_smtp_config(settings: Settings) -> SmtpConfig | None:
    if not settings.platform_smtp_host or not settings.platform_smtp_from_email:
        return None
    return SmtpConfig(
        host=settings.platform_smtp_host,
        port=settings.platform_smtp_port,
        username=settings.platform_smtp_user,
        password=settings.platform_smtp_password,
        use_tls=settings.platform_smtp_use_tls,
        from_email=settings.platform_smtp_from_email,
        from_name=settings.platform_smtp_from_name or None,
    )


def send_email_sync(
    cfg: SmtpConfig,
    to_email: str,
    subject: str,
    body_html: str,
    body_text: str | None = None,
    *,
    settings: Settings | None = None,
) -> None:
    settings = settings or get_settings()
    envelope_to = to_email
    if settings.is_test_mode:
        envelope_to = settings.test_mail_sink.strip()

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{cfg.from_name} <{cfg.from_email}>" if cfg.from_name else cfg.from_email
    msg["To"] = envelope_to
    if settings.is_test_mode and envelope_to.lower() != to_email.lower():
        msg["X-Original-To"] = to_email
        msg["X-App-Mode"] = "test"
    if body_text:
        msg.set_content(body_text)
        msg.add_alternative(body_html, subtype="html")
    else:
        msg.set_content(body_html, subtype="html")

    with smtplib.SMTP(cfg.host, cfg.port, timeout=45) as smtp:
        if cfg.use_tls:
            smtp.starttls()
        if cfg.username:
            smtp.login(cfg.username, cfg.password)
        smtp.send_message(msg)


def user_smtp_to_config(row, secret_key: str) -> SmtpConfig:
    return SmtpConfig(
        host=row.host,
        port=row.port,
        username=row.username,
        password=decrypt_secret(row.password_encrypted, secret_key),
        use_tls=row.use_tls,
        from_email=row.from_email,
        from_name=row.from_name,
    )
