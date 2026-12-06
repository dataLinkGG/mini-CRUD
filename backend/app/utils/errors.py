import json
import logging

from flask import jsonify, request
from pydantic import ValidationError


class EmailAlreadyUsed(Exception):
    pass


class JsonRequestFormatter(logging.Formatter):
    def format(self, record):
        base = {
            "level": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
        }
        if record.exc_info:
            base["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(base, ensure_ascii=False)


def error_response(error: str, message: str, status: int):
    return jsonify(error=error, message=message), status


def json_object():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None
    return data


def register_error_handlers(app):
    @app.errorhandler(ValidationError)
    def validation_error(exc):
        details = [
            {
                "field": ".".join(str(part) for part in err["loc"]),
                "message": err["msg"],
            }
            for err in exc.errors()
        ]
        response = jsonify(
            error="validation_error",
            message="Invalid request",
            details=details,
        )
        return response, 422

    @app.errorhandler(EmailAlreadyUsed)
    def email_used(exc):
        return error_response("conflict", "Email already registered", 409)

    @app.errorhandler(400)
    def bad_request(exc):
        return error_response("bad_request", "Bad request", 400)

    @app.errorhandler(404)
    def not_found(exc):
        return error_response("not_found", "Not found", 404)

    @app.errorhandler(413)
    def too_large(exc):
        return error_response("payload_too_large", "Request body is too large", 413)

    @app.errorhandler(500)
    def server_error(exc):
        app.logger.exception("Unhandled error")
        return error_response("server_error", "Internal server error", 500)
