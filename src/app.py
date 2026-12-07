"""视图层（Flask）：只负责参数校验、Cookie、页面与 JSON 接口。

视图层不直接调用 Redis 或 MySQL，所有读写都经过 services 层。
"""
import logging

import redis
from flask import Flask, jsonify, make_response, redirect, render_template, request

from src import __version__, cache
from src.services import persistence
from src.config import (
    COOKIE_NAME,
    COOKIE_SECURE,
    FIRST_SCREEN,
    MAX_CONTENT_LENGTH,
    MESSAGE_MAX,
    NICK_MAX,
    PAGE_SIZE,
    SECRET_KEY,
    SESSION_TTL,
    TRUST_PROXY_HEADERS,
)
from src.services import realtime


def _client_ip():
    # 只有明确部署在可信代理后面才采信转发头，避免客户端伪造审计 IP
    if TRUST_PROXY_HEADERS:
        forwarded = request.headers.get("X-Forwarded-For", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.remote_addr or "-"


def _current_user():
    return realtime.check_token(request.cookies.get(COOKIE_NAME))


def _json_error(message, status=400, **extra):
    payload = {"ok": False, "error": message}
    payload.update(extra)
    return jsonify(payload), status


def create_app():
    app = Flask(__name__, template_folder="../templates", static_folder="../static")
    app.secret_key = SECRET_KEY
    app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH

    @app.after_request
    def _security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        return response

    @app.errorhandler(413)
    def _payload_too_large(_error):
        if request.path.startswith("/api/"):
            return _json_error("请求体过大", 413)
        return "请求体过大", 413

    @app.get("/")
    def index():
        if _current_user():
            return redirect("/chat")
        return redirect("/login")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "GET":
            if _current_user():
                return redirect("/chat")
            return render_template("login.html", nick_max=NICK_MAX)

        ok, error, nickname = realtime.validate_nickname(request.form.get("nickname"))
        if not ok:
            return render_template("login.html", error=error, nickname=nickname,
                                   nick_max=NICK_MAX), 400
        try:
            success, result = realtime.login(nickname, _client_ip())
        except redis.RedisError:
            return render_template("login.html", error="缓存服务不可用，请稍后再试",
                                   nickname=nickname, nick_max=NICK_MAX), 503
        if not success:
            return render_template("login.html", error=result, nickname=nickname,
                                   nick_max=NICK_MAX), 409

        response = make_response(redirect("/chat"))
        response.set_cookie(
            COOKIE_NAME, result, max_age=SESSION_TTL, httponly=True,
            samesite="Lax", secure=COOKIE_SECURE,
        )
        return response

    @app.post("/logout")
    def logout():
        nickname = _current_user()
        if nickname:
            realtime.logout(nickname, request.cookies.get(COOKIE_NAME))
        response = make_response(redirect("/login"))
        response.delete_cookie(COOKIE_NAME)
        return response

    @app.get("/chat")
    def chat():
        nickname = _current_user()
        if not nickname:
            return redirect("/login")
        return render_template(
            "chat.html",
            nickname=nickname,
            message_max=MESSAGE_MAX,
            page_size=PAGE_SIZE,
            degraded=persistence.db_is_down(),
        )

    @app.get("/api/messages")
    def api_messages():
        nickname = _current_user()
        if not nickname:
            return _json_error("未登录", 401)
        try:
            messages = realtime.read_hot(FIRST_SCREEN)
            online = realtime.list_online()
        except redis.RedisError:
            return _json_error("缓存服务不可用", 503, degraded=True)
        return jsonify({
            "ok": True,
            "nickname": nickname,
            "messages": messages,
            "online_count": len(online),
            "online_users": online,
            "degraded": persistence.db_is_down(),
        })

    @app.post("/api/send")
    def api_send():
        nickname = _current_user()
        if not nickname:
            return _json_error("未登录", 401)
        data = request.get_json(silent=True) or request.form
        ok, error, content = realtime.validate_content(data.get("content"))
        if not ok:
            return _json_error(error, 400)
        try:
            success, result = realtime.send_message(nickname, content)
        except redis.RedisError:
            return _json_error("缓存服务不可用，消息未发送", 503, degraded=True)
        if not success:
            return _json_error(
                "内容与最近 120 秒内发送的相同，请 %d 秒后再试" % result["retry_after"],
                429,
                retry_after=result["retry_after"],
            )
        return jsonify({
            "ok": True,
            "message": result["message"],
            "degraded": persistence.db_is_down(),
        })

    @app.get("/api/history")
    def api_history():
        nickname = _current_user()
        if not nickname:
            return _json_error("未登录", 401)
        before_id = request.args.get("before_id", type=int)
        result = persistence.history(before_id, PAGE_SIZE)
        if result is None:
            return _json_error("历史消息暂时不可用（MySQL 连接失败）", 503, degraded=True)
        items, has_more = result
        next_before_id = items[-1]["id"] if items else None
        return jsonify({
            "ok": True,
            "items": items,
            "has_more": has_more,
            "next_before_id": next_before_id,
            "page_size": PAGE_SIZE,
        })

    @app.get("/api/online")
    def api_online():
        nickname = _current_user()
        if not nickname:
            return _json_error("未登录", 401)
        try:
            users = realtime.list_online()
        except redis.RedisError:
            return _json_error("缓存服务不可用", 503)
        return jsonify({"ok": True, "count": len(users), "users": users})

    @app.get("/api/me")
    def api_me():
        nickname = _current_user()
        if not nickname:
            return _json_error("未登录", 401)
        return jsonify({"ok": True, "nickname": nickname})

    @app.get("/healthz")
    def healthz():
        """部署探活：任一依赖不可用即返回 503，方便外部监控。"""
        redis_ok = True
        try:
            cache.r.ping()
        except redis.RedisError:
            redis_ok = False
        mysql_ok = persistence.healthcheck()
        ok = redis_ok and mysql_ok
        return jsonify({
            "ok": ok,
            "version": __version__,
            "redis": redis_ok,
            "mysql": mysql_ok,
        }), 200 if ok else 503

    return app
