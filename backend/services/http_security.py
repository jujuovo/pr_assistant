"""Browser transport policy for the same-origin UI and explicitly trusted readers."""
from urllib.parse import urlsplit

from flask import current_app, jsonify, request, session

from extensions import db
from models import User
from services.actors import actor, password_stamp


def _check_origin():
    if not request.path.startswith(("/api/", "/uploads/")):
        return
    origin = request.headers.get("Origin")
    allowed = current_app.config["TRUSTED_ORIGINS"]
    if request.method == "OPTIONS" and "Access-Control-Request-Method" in request.headers:
        if origin not in allowed or request.headers["Access-Control-Request-Method"] != "GET":
            return jsonify(error="不允许该跨域请求"), 403
        return "", 204

    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        # CORS alone cannot stop simple form submissions. Check before any writes.
        if origin is None and request.referrer:
            try:
                referrer = urlsplit(request.referrer)
            except ValueError:
                return jsonify(error="请求来源无效"), 403
            origin = f"{referrer.scheme}://{referrer.netloc}"
        if ((origin is not None and origin not in allowed)
                or (origin is None and request.headers.get("Sec-Fetch-Site") in {"cross-site", "same-site"})):
            return jsonify(error="请求来源不受信任"), 403


def _check_session():
    if "logged_in" in session or "password_stamp" in session:
        user = db.session.get(User, session["user_id"]) if session.get("user_id") else None
        if (not session.get("logged_in") or not user or user.status != "active"
                or session.get("password_stamp") != password_stamp(user)):
            session.clear()
    # The old tables have been retired. Preserve the 401 boundary without
    # registering historical write endpoints or querying archived records.
    if request.endpoint is None and request.path in ("/api/applications", "/api/applications/pending"):
        actor()
        return jsonify(error="旧申请入口已下线，请使用材料管理"), 410


def _secure_response(response):
    if request.path.startswith(("/api/", "/uploads/")):
        response.headers["Cache-Control"] = "private, no-store"
        response.vary.add("Origin")
        origin = request.headers.get("Origin")
        if (origin in current_app.config["TRUSTED_ORIGINS"]
                and request.method in {"GET", "HEAD", "OPTIONS"}):
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            if request.method == "OPTIONS" and response.status_code == 204:
                response.headers["Access-Control-Allow-Methods"] = "GET"
                response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


def install_http_security(app):
    app.before_request(_check_origin)
    app.before_request(_check_session)
    app.after_request(_secure_response)

    def api_error(error):
        return jsonify(error=error.description), error.code

    for code in (400, 401, 403):
        app.register_error_handler(code, api_error)
