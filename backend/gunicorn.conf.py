"""
Gunicorn Configuration for CareerTwin (auto-loaded by `gunicorn wsgi:app`).
Uses threaded `gthread` workers so Flask-SocketIO (`async_mode="threading"`)
and concurrent REST API requests never block each other.
"""

import os

bind = f"0.0.0.0:{os.getenv('PORT', os.getenv('FLASK_PORT', '5000'))}"
workers = int(os.getenv("GUNICORN_WORKERS", "1"))
worker_class = "gthread"
threads = int(os.getenv("GUNICORN_THREADS", "16"))
timeout = int(os.getenv("GUNICORN_TIMEOUT", "120"))
graceful_timeout = 30
keepalive = 5
accesslog = "-"
errorlog = "-"
