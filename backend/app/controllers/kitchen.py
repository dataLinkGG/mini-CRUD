from flask import jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.models.kitchen import ConsumeRequest, DietTargets, FridgeCreate
from app.services.kitchen import (
    FridgeItemNotFound,
    Kitchen,
    PortionsNotAvailable,
    SetpointNotFound,
)
from app.utils.errors import error_response, json_object

from . import api


def current_user_id() -> int:
    return int(get_jwt_identity())


@api.get("/kitchen/catalog")
@jwt_required()
def list_catalog():
    entries = Kitchen.list_catalog()
    return jsonify([entry.model_dump() for entry in entries]), 200


@api.get("/kitchen/targets")
@jwt_required()
def get_targets():
    return jsonify(Kitchen.get_targets(current_user_id()).model_dump()), 200


@api.put("/kitchen/targets")
@jwt_required()
def save_targets():
    data = json_object()
    if data is None:
        return error_response("bad_request", "Request body must be JSON", 400)
    payload = DietTargets(**data)
    saved = Kitchen.save_targets(current_user_id(), payload)
    return jsonify(saved.model_dump()), 200


@api.get("/kitchen/fridge")
@jwt_required()
def list_fridge():
    items = Kitchen.list_fridge(current_user_id())
    return jsonify([item.model_dump() for item in items]), 200


@api.post("/kitchen/fridge")
@jwt_required()
def add_fridge_item():
    data = json_object()
    if data is None:
        return error_response("bad_request", "Request body must be JSON", 400)
    payload = FridgeCreate(**data)
    item = Kitchen.add_fridge_item(current_user_id(), payload)
    return jsonify(item.model_dump()), 201


@api.post("/kitchen/fridge/<int:item_id>/consume")
@jwt_required()
def consume_fridge_item(item_id: int):
    data = json_object()
    if data is None:
        return error_response("bad_request", "Request body must be JSON", 400)
    payload = ConsumeRequest(**data)
    try:
        result = Kitchen.consume(current_user_id(), item_id, payload.portions)
    except FridgeItemNotFound:
        return error_response("not_found", "Fridge item not found", 404)
    except PortionsNotAvailable:
        return error_response("bad_request", "Not enough portions in stock", 400)
    return jsonify(result.model_dump()), 200


@api.post("/kitchen/fridge/<int:item_id>/discard")
@jwt_required()
def discard_fridge_item(item_id: int):
    try:
        Kitchen.discard(current_user_id(), item_id)
    except FridgeItemNotFound:
        return error_response("not_found", "Fridge item not found", 404)
    return jsonify({"message": "Item discarded"}), 200


@api.get("/kitchen/candidates")
@jwt_required()
def cook_candidates():
    return jsonify(Kitchen.candidates(current_user_id()).model_dump()), 200


@api.get("/kitchen/notifications")
@jwt_required()
def food_notifications():
    notifications = Kitchen.notifications(current_user_id())
    return jsonify([item.model_dump() for item in notifications]), 200


@api.get("/kitchen/setpoints")
@jwt_required()
def list_setpoints():
    setpoints = Kitchen.list_setpoints(current_user_id())
    return jsonify([item.model_dump() for item in setpoints]), 200


@api.post("/kitchen/setpoints/<int:setpoint_id>/accept")
@jwt_required()
def accept_setpoint(setpoint_id: int):
    return _decide_setpoint(setpoint_id, "accepted")


@api.post("/kitchen/setpoints/<int:setpoint_id>/reject")
@jwt_required()
def reject_setpoint(setpoint_id: int):
    return _decide_setpoint(setpoint_id, "rejected")


def _decide_setpoint(setpoint_id: int, status: str):
    try:
        setpoint = Kitchen.decide_setpoint(current_user_id(), setpoint_id, status)
    except SetpointNotFound:
        return error_response("not_found", "Setpoint not found", 404)
    return jsonify(setpoint.model_dump()), 200


@api.get("/kitchen/shopping-lists/<period>")
@jwt_required()
def shopping_list(period: str):
    if period not in ("weekly", "monthly"):
        return error_response("not_found", "Shopping list not found", 404)
    shopping = Kitchen.shopping(current_user_id(), period)
    return jsonify(shopping.model_dump()), 200
