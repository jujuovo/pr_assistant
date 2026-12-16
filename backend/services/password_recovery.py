"""Send codes only to the address already held for an active account."""
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import hmac
import json
import re
import secrets
import smtplib
import ssl

from flask import current_app
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import PasswordReset, User

LIFETIME = timedelta(minutes=10)
RESEND_INTERVAL = timedelta(minutes=1)
MAX_ATTEMPTS = 5


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _digest(user, code, approved_by):
    payload = json.dumps([user.id, user.role, user.password, user.email, code, approved_by])
    return hmac.digest(current_app.secret_key.encode(), payload.encode(), "sha256").hex()


def mail_configured():
    config = current_app.config
    return bool(config.get("RESET_SMTP_HOST") and config.get("RESET_MAIL_FROM")
                and (not config.get("RESET_SMTP_USERNAME") or config.get("RESET_SMTP_PASSWORD")))


def valid_email(address):
    return (isinstance(address, str) and len(address) <= 120
            and bool(re.fullmatch(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", address)))


def send_code(address, code):
    config = current_app.config
    message = EmailMessage()
    message["From"] = config["RESET_MAIL_FROM"]
    message["To"] = address
    message["Subject"] = "推免加分系统密码重置验证"
    message.set_content(f"您的密码重置验证码为 {code}，10 分钟内有效。请勿转告他人。如非本人申请，请忽略。")
    with smtplib.SMTP_SSL(config["RESET_SMTP_HOST"], config["RESET_SMTP_PORT"],
                          timeout=5, context=ssl.create_default_context()) as smtp:
        if config.get("RESET_SMTP_USERNAME"):
            smtp.login(config["RESET_SMTP_USERNAME"], config["RESET_SMTP_PASSWORD"])
        smtp.send_message(message, to_addrs=[address])


def issue_code(user, approver=None):
    if not mail_configured():
        return "邮件服务未配置，请联系系统管理员"
    if not user or user.status != "active" or not valid_email(user.email):
        return "账号不可用或未绑定有效邮箱，请先核验身份并绑定邮箱"
    if approver and (approver.role != "admin" or approver.status != "active" or approver.id == user.id):
        return "必须由其他管理员核验身份"
    if user.role == "admin" and not approver:
        return "管理员找回密码需要其他管理员核验身份"

    now = _now()
    previous = PasswordReset.query.filter_by(user_id=user.id).with_for_update().first()
    if previous and previous.expires_at > now + LIFETIME - RESEND_INTERVAL:
        return "请在一分钟后重新获取验证码"
    code = f"{secrets.randbelow(100_000_000):08d}"
    approved_by = approver.id if approver else None
    digest = _digest(user, code, approved_by)
    address, user_id = user.email, user.id
    reset = previous or PasswordReset(user_id=user_id)
    reset.digest, reset.expires_at = digest, now + LIFETIME
    reset.attempts, reset.approved_by = 0, approved_by
    db.session.add(reset)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return "请在一分钟后重新获取验证码"
    try:
        send_code(address, code)
    except (OSError, ValueError, smtplib.SMTPException):
        PasswordReset.query.filter_by(user_id=user_id, digest=digest).delete()
        db.session.commit()
        current_app.logger.error("密码重置邮件发送失败，账号 ID %d", user_id)
        return "邮件发送失败，请检查邮件服务配置后重试"
    current_app.logger.info("已发出密码重置验证码，账号 ID %d，审批人 ID %s", user_id, approved_by)
    return None


def redeem_code(username, code, password):
    user = User.query.filter_by(username=username, status="active").with_for_update().first()
    if not user:
        return False
    valid = PasswordReset.query.filter(
        PasswordReset.user_id == user.id,
        PasswordReset.expires_at > _now(),
        PasswordReset.attempts < MAX_ATTEMPTS,
    )
    reset = valid.with_for_update().first()
    if not reset:
        return False
    if user.role == "admin":
        reviewer = db.session.get(User, reset.approved_by) if reset.approved_by else None
        if not reviewer or reviewer.id == user.id or reviewer.role != "admin" or reviewer.status != "active":
            return False
    current = valid.filter_by(digest=reset.digest)
    if not hmac.compare_digest(reset.digest, _digest(user, code, reset.approved_by)):
        current.update({PasswordReset.attempts: PasswordReset.attempts + 1}, synchronize_session=False)
        db.session.commit()
        return False
    if current.delete(synchronize_session=False) != 1:
        db.session.rollback()
        return False
    user.set_password(password)
    db.session.commit()
    return True
