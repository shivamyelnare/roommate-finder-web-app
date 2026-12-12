import os

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_socketio import SocketIO, emit, join_room
from werkzeug.exceptions import RequestEntityTooLarge

from config import Config
from models.db import init_db
from routes.auth_routes import auth_bp
from routes.chat_routes import chat_bp
from routes.like_routes import like_bp
from routes.profile_routes import profile_bp

jwt = JWTManager()
socketio = SocketIO(cors_allowed_origins="*", async_mode="threading")


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    CORS(
        app,
        resources={r"/api/*": {"origins": "*"}, r"/socket.io/*": {"origins": "*"}},
        supports_credentials=False,
    )

    jwt.init_app(app)
    socketio.init_app(app)

    init_db()

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(profile_bp, url_prefix="/api/profile")
    app.register_blueprint(like_bp, url_prefix="/api/likes")
    app.register_blueprint(chat_bp, url_prefix="/api/chat")

    @app.get("/api/health")
    def health_check():
        return jsonify({"status": "ok"})

    @app.errorhandler(RequestEntityTooLarge)
    def file_too_large(_error):
        return jsonify({"message": "Image is too large. Please upload a file smaller than 5 MB."}), 413

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        app.logger.exception("Unhandled application error", exc_info=error)
        return jsonify({"message": "Server error while saving your profile. Please try again."}), 500

    @app.get("/uploads/<path:filename>")
    def uploaded_file(filename):
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    return app


app = create_app()


@socketio.on("join")
def handle_join(data):
    user_id = str(data.get("userId", "")).strip()
    if not user_id:
        return

    join_room(f"user:{user_id}")
    emit("joined", {"userId": user_id})


@socketio.on("send_message")
def handle_send_message(data):
    receiver_id = str(data.get("receiverId", "")).strip()
    if receiver_id:
        emit("receive_message", data, room=f"user:{receiver_id}")

    sender_id = str(data.get("senderId", "")).strip()
    if sender_id:
        emit("message_sent", data, room=f"user:{sender_id}")


if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5000, debug=True)
