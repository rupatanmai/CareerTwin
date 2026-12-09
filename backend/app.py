"""
Main Flask Application Factory for CareerTwin.
Runs on port 5000 by default and wires together the shared SQLite3 database,
Learner Behaviour Analysis central module, Agent Coordinator, Socket.IO real-time
presence, and REST API routes.
"""

import re
import time
from flask import Flask, Response, g, jsonify, request
from flask_cors import CORS

from config import Config
from database.db import close_db, init_db
from database.seed import seed_initial_data
from extensions import socketio
from routes.auth_routes import auth_bp
from routes.behaviour_routes import behaviour_bp
from routes.learning_routes import learning_bp
from routes.assessment_routes import assessment_bp
from routes.companion_routes import companion_bp
from routes.career_routes import career_bp
from routes.presence_routes import presence_bp, register_socket_handlers


def create_app():
    """Create and configure the Flask + SocketIO application."""

    app = Flask(__name__)
    app.config.from_object(Config)

    allowed_origins = list(
        dict.fromkeys(
            Config.CORS_ORIGINS
            + [
                "http://localhost:5173",
                "http://localhost:5174",
            ]
        )
    ) + [
        re.compile(r"^https://[a-zA-Z0-9-]+\.(onrender\.com|vercel\.app)$")
    ]

    CORS(
        app,
        resources={
            r"/api/.*": {
                "origins": allowed_origins
            }
        },
        supports_credentials=True,
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    with app.app_context():
        init_db()
        seed_initial_data()

    app.teardown_appcontext(close_db)

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(behaviour_bp, url_prefix="/api/behaviour")
    app.register_blueprint(learning_bp, url_prefix="/api/learning")
    app.register_blueprint(assessment_bp, url_prefix="/api/assessments")
    app.register_blueprint(companion_bp, url_prefix="/api/companion")
    app.register_blueprint(career_bp, url_prefix="/api/career")
    app.register_blueprint(presence_bp, url_prefix="/api/presence")

    socketio.init_app(
        app,
        cors_allowed_origins="*",
        async_mode="threading",
        ping_timeout=25,
        ping_interval=20,
    )
    register_socket_handlers()

    @app.before_request
    def _metrics_before():
        g._req_started_at = time.perf_counter()

    @app.after_request
    def _metrics_after(response):
        started = getattr(g, "_req_started_at", None)
        if started is not None and request.path != "/metrics":
            try:
                from monitoring.metrics import observe_http_request

                observe_http_request(
                    request.method,
                    request.path,
                    response.status_code,
                    time.perf_counter() - started,
                )
            except Exception:
                pass
        return response

    @app.route("/metrics", methods=["GET"])
    def prometheus_metrics():
        from monitoring.metrics import render_prometheus_metrics

        payload, content_type = render_prometheus_metrics()
        return Response(payload, mimetype=content_type)

    @app.route("/health", methods=["GET"])
    @app.route("/api/health", methods=["GET"])
    def health_check():
        return jsonify(
            {
                "status": "ok",
                "service": "CareerTwin Backend API",
                "phase": "Full Integrated Platform",
                "database": "SQLite3 (careertwin.db)",
                "port": app.config["FLASK_PORT"],
                "realtime": "Flask-SocketIO + REST Presence",
                "features": [
                    "Learner Behaviour Analysis (Central)",
                    "Adaptive Learning Routine",
                    "Smart Weakness Detector",
                    "Daily Mission and Motivation System",
                    "AI Learning Companion",
                    "Practical Skill Assessment",
                    "Smart Study Consistency Monitor",
                    "Knowledge Retention Tracker",
                    "Career & Placement Assistance",
                    "Live Users & Activity Tracking",
                ],
            }
        )

    return app


if __name__ == "__main__":
    application = create_app()
    socketio.run(
        application,
        host=Config.FLASK_HOST,
        port=Config.FLASK_PORT,
        debug=Config.FLASK_DEBUG,
        allow_unsafe_werkzeug=True,
    )
