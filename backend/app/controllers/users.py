from flask import jsonify, request

from app.repositories.users import get_user
from app.utils.errors import error_response, json_object
from . import api
from app.models.users import UserCreate
from app.services.users import Users

from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required
from app.services.users import authenticate_user


@api.post("/users")
def create_user():
    data = json_object()
    if data is None:
        return error_response("bad_request", "Request body must be JSON", 400)
    payload = UserCreate(**data)
    user = Users.create(payload)
    return jsonify(user.model_dump()), 201


@api.get("/me")
@jwt_required()
def get_current_user():
    current_user_id = int(get_jwt_identity())
    user = get_user(current_user_id)
    if not user:
        return error_response("not_found", "User not found", 404)
    return jsonify(user), 200


@api.post("/login")
def login_user():
    data = json_object()
    if data is None:
        return error_response("bad_request", "Request body must be JSON", 400)

    username = data.get("username")
    password = data.get("password")

    if not username or not password:
        return error_response("bad_request", "Missing username or password", 400)

    user = authenticate_user(username, password)

    if user:
        access_token = create_access_token(identity=str(user["id"]))
        return jsonify(access_token=access_token), 200
    return error_response("unauthorized", "Invalid credentials", 401)
