import smtplib
from email.message import EmailMessage

from app.shared.settings import settings


def send_invitation(email: str, token: str) -> None:
    """Deliver a registration link over SMTP; propagate delivery failures."""
    message = EmailMessage()
    message["Subject"] = "Приглашение в TaskFlow"
    message["From"] = settings.SMTP_FROM
    message["To"] = email
    link = f"{settings.FRONTEND_URL.rstrip('/')}/login/invitation?token={token}"
    message.set_content(
        f"Вас пригласили исполнителем задачи в TaskFlow.\n"
        f"Зарегистрируйтесь по ссылке (действует 7 дней):\n{link}\n"
        "Если вы не ожидали приглашение, проигнорируйте это письмо."
    )
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
        if settings.SMTP_STARTTLS:
            smtp.starttls()
        if settings.SMTP_USER:
            smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        smtp.send_message(message)
