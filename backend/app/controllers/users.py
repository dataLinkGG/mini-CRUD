from flask import jsonify

from app.utils.errors import error_response, json_object
from . import api
from app.models.users import LoginRequest, UserCreate
from app.services.users import Users, authenticate_user

from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required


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
    user = Users.get(int(get_jwt_identity()))
    if user is None:
        return error_response("not_found", "User not found", 404)
    return jsonify(user.model_dump()), 200


@api.post("/login")
def login_user():
    data = json_object()
    if data is None:
        return error_response("bad_request", "Request body must be JSON", 400)

    payload = LoginRequest(**data)
    user_id = authenticate_user(payload.email, payload.password)
    if user_id is None:
        return error_response("unauthorized", "Invalid credentials", 401)

    access_token = create_access_token(identity=str(user_id))
    return jsonify(access_token=access_token), 200
