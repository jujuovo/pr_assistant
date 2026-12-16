"""Application deadlines are stored as Shanghai wall time in system_settings."""
from datetime import datetime

from flask import abort
import pytz

from models import SystemSettings


SHANGHAI = pytz.timezone("Asia/Shanghai")


def local_time(value):
    if value is None or value.tzinfo is None:
        return value
    return value.astimezone(SHANGHAI).replace(tzinfo=None)


def application_state(settings):
    if not settings:
        return "unconfigured"
    if settings.system_status not in ("online", "正常"):
        return "maintenance"
    start = local_time(settings.application_start)
    end = local_time(settings.application_end)
    if not start or not end or start >= end:
        return "unconfigured"
    now = local_time(datetime.now(SHANGHAI))
    if now < start:
        return "upcoming"
    if now > end:
        return "closed"
    return "open"


def require_application_period():
    state = application_state(SystemSettings.query.order_by(SystemSettings.id).first())
    if state != "open":
        abort(409, description={
            "maintenance": "系统维护中，暂时无法提交申请",
            "unconfigured": "申请时间尚未配置完整，请联系管理员",
            "upcoming": "申请尚未开始，请在开放时间内提交",
            "closed": "申请已结束，无法继续提交",
        }[state])
