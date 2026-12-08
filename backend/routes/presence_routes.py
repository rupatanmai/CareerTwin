"""
Live Users Real-Time Presence & Activity Routes (/api/presence) + Socket.IO Handlers.
- Public Login Page visitors get read-only access via GET /api/presence/public
  and the read-only Socket.IO `presence_public` room.
- All mutation endpoints require a valid signed session token and derive student_id
  from the authenticated session (preventing arbitrary student impersonation).
"""

from flask import Blueprint, g, jsonify, request
from flask_socketio import join_room

from extensions import socketio
from services.presence_service import PresenceService
from services.session_auth import require_auth, verify_session_token

presence_bp = Blueprint("presence", __name__)

_SOCKET_SESSION_MAP: dict[str, dict] = {}


def _broadcast_presence_update(reason: str):
    """Notify both authenticated listeners and public Login Page listeners."""
    socketio.emit("presence:update", {"reason": reason}, to="presence_live")
    socketio.emit("presence:update", {"reason": reason}, to="presence_public")


@presence_bp.route("/public", methods=["GET"])
def get_public_live_users():
    """Read-only public endpoint for the Login Page (no private fields exposed)."""
    service = PresenceService()
    return jsonify(service.get_public_live_users())


@presence_bp.route("/live", methods=["GET"])
@require_auth
def get_live_users():
    """Return online counts and permitted public student presence list."""
    service = PresenceService()
    return jsonify(service.get_live_users_snapshot(g.authenticated_student_id))


@presence_bp.route("/heartbeat", methods=["POST"])
@require_auth
def post_heartbeat():
    """Refresh session heartbeat for a specific browser tab using server time."""
    data = request.get_json(silent=True) or {}
    tab_id = str(data.get("tab_id") or "default")[:64]
    module = data.get("module")
    activity = data.get("activity")

    service = PresenceService()
    res = service.heartbeat(
        student_id=g.authenticated_student_id,
        session_token_id=g.session_token_id,
        tab_id=tab_id,
        module=module,
        activity=activity,
    )
    _broadcast_presence_update("heartbeat")
    return jsonify(res)


@presence_bp.route("/activity", methods=["POST"])
@require_auth
def post_activity():
    """Update authenticated student's current learning activity."""
    data = request.get_json(silent=True) or {}
    tab_id = str(data.get("tab_id") or "default")[:64]
    module = data.get("module")
    activity = data.get("activity")

    if not isinstance(module, str) or not module.strip():
        return jsonify({"error": "Activity module is required."}), 400

    service = PresenceService()
    res = service.update_activity(
        student_id=g.authenticated_student_id,
        session_token_id=g.session_token_id,
        tab_id=tab_id,
        module=module,
        activity=activity,
    )
    _broadcast_presence_update("activity")
    return jsonify(res)


@presence_bp.route("/offline", methods=["POST"])
@require_auth
def post_offline():
    """Mark a closing browser tab/session offline cleanly."""
    data = request.get_json(silent=True, force=True) or {}
    tab_id = data.get("tab_id") if isinstance(data, dict) else None
    all_tabs = bool(data.get("all_tabs")) if isinstance(data, dict) else False

    service = PresenceService()
    res = service.mark_offline(
        student_id=g.authenticated_student_id,
        session_token_id=g.session_token_id,
        tab_id=None if all_tabs else (str(tab_id)[:64] if tab_id else None),
        all_tabs=all_tabs,
    )
    _broadcast_presence_update("offline")
    return jsonify(res)


@presence_bp.route("/privacy", methods=["GET"])
@require_auth
def get_privacy():
    """Get authenticated student's online visibility preferences."""
    service = PresenceService()
    return jsonify({"success": True, **service.get_privacy(g.authenticated_student_id)})


@presence_bp.route("/privacy", methods=["PUT"])
@require_auth
def put_privacy():
    """Update authenticated student's online visibility preferences."""
    data = request.get_json(silent=True) or {}
    show_online = data.get("show_online_status")
    show_activity = data.get("show_current_activity")

    if show_online is not None and not isinstance(show_online, bool):
        return jsonify({"error": "show_online_status must be a boolean."}), 400
    if show_activity is not None and not isinstance(show_activity, bool):
        return jsonify({"error": "show_current_activity must be a boolean."}), 400

    service = PresenceService()
    res = service.update_privacy(
        student_id=g.authenticated_student_id,
        show_online_status=show_online,
        show_current_activity=show_activity,
    )
    _broadcast_presence_update("privacy")
    return jsonify(res)


# --------------------------------------------------
# FLASK-SOCKETIO REAL-TIME EVENT HANDLERS
# --------------------------------------------------

def register_socket_handlers():
    """Register Socket.IO connection, heartbeat, activity, and disconnect handlers."""

    @socketio.on("connect")
    def handle_connect(auth=None):
        token = ""
        tab_id = "default"
        is_public = False
        if isinstance(auth, dict):
            token = str(auth.get("token") or "")
            tab_id = str(auth.get("tab_id") or "default")[:64]
            is_public = bool(auth.get("public"))

        # Public Login Page read-only visitor mode (no token provided)
        if is_public and not token:
            _SOCKET_SESSION_MAP[request.sid] = {"read_only": True}
            join_room("presence_public")
            return

        session_info = verify_session_token(token)
        if not session_info:
            return False  # Reject forged or invalid tokens

        sid = session_info["student_id"]
        jti = session_info["jti"]
        _SOCKET_SESSION_MAP[request.sid] = {
            "read_only": False,
            "student_id": sid,
            "jti": jti,
            "tab_id": tab_id,
        }
        join_room("presence_live")
        join_room("presence_public")
        PresenceService().heartbeat(
            student_id=sid,
            session_token_id=jti,
            tab_id=tab_id,
            socket_id=request.sid,
        )
        _broadcast_presence_update("connect")

    @socketio.on("presence:heartbeat")
    def handle_socket_heartbeat(data=None):
        info = _SOCKET_SESSION_MAP.get(request.sid)
        if not info or info.get("read_only"):
            return
        payload = data if isinstance(data, dict) else {}
        PresenceService().heartbeat(
            student_id=info["student_id"],
            session_token_id=info["jti"],
            tab_id=str(payload.get("tab_id") or info["tab_id"])[:64],
            socket_id=request.sid,
            module=payload.get("module"),
            activity=payload.get("activity"),
        )
        _broadcast_presence_update("heartbeat")

    @socketio.on("presence:activity")
    def handle_socket_activity(data=None):
        info = _SOCKET_SESSION_MAP.get(request.sid)
        if not info or info.get("read_only") or not isinstance(data, dict):
            return
        module = str(data.get("module") or "dashboard")
        activity = data.get("activity")
        PresenceService().update_activity(
            student_id=info["student_id"],
            session_token_id=info["jti"],
            tab_id=str(data.get("tab_id") or info["tab_id"])[:64],
            module=module,
            activity=activity,
        )
        _broadcast_presence_update("activity")

    @socketio.on("disconnect")
    def handle_disconnect():
        info = _SOCKET_SESSION_MAP.pop(request.sid, None)
        if info and not info.get("read_only"):
            if PresenceService().mark_socket_disconnected(request.sid):
                _broadcast_presence_update("disconnect")
