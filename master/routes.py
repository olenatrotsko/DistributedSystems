import logging

from flask import Blueprint, current_app, request, jsonify
from werkzeug.local import LocalProxy

logger = logging.getLogger("flask.server")

bp = Blueprint("messages", __name__, url_prefix="/messages")

master = LocalProxy(lambda: current_app.extensions["master"])


@bp.get("")
def list_messages():
    return jsonify({"list": master.list_messages()}), 200


@bp.post("")
def append_message():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Invalid or missing JSON"}), 400
    if "message" not in data:
        return jsonify({"error": "message is required"}), 400
    if "write_concern" not in data:
        return jsonify({"error": "write_concern is required"}), 400
    if not isinstance(data["write_concern"], int):
        return jsonify({"error": "write_concern should be type int"}), 400
    if data["write_concern"] <= 0:
            return jsonify({"error": "write_concern cannot be less than 1"}), 400

    if master.append_message(data["message"], data["write_concern"]):
        return jsonify({"message": f"Message was appended successfully: {data['message']}"}), 201

    return jsonify({"error": "Communication with one or more nodes failed"}), 502
