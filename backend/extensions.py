"""
Shared Flask extensions for CareerTwin.
Holds the Flask-SocketIO instance to avoid circular imports.
"""

from flask_socketio import SocketIO

socketio = SocketIO(async_mode="threading")
