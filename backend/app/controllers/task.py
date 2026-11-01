from flask import jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required
from app.utils.errors import error_response, json_object
from . import api
from app.models.task import TaskCreate, TaskUpdate
from app.services.task import Tasks


def current_user_id() -> int:
    return int(get_jwt_identity())


@api.post("/task")
@jwt_required()
def create_task():
    data = json_object()
    if data is None:
        return error_response("bad_request", "Request body must be JSON", 400)
    payload = TaskCreate(**data)
    task = Tasks.create(payload, user_id=current_user_id())
    return jsonify(task.model_dump()), 201


@api.get("/tasks")
@jwt_required()
def list_tasks():
    tasks = Tasks.get_many(current_user_id())
    return jsonify([t.model_dump() for t in tasks]), 200


@api.patch("/task/<int:task_id>")
@jwt_required()
def update_task(task_id: int):
    data = json_object()
    if data is None:
        return error_response("bad_request", "Request body must be JSON", 400)
    payload = TaskUpdate(**data)
    try:
        task = Tasks.update_name(task_id, payload.name, current_user_id())
        return jsonify(task.model_dump()), 200
    except ValueError:
        return error_response("not_found", "Task not found", 404)


@api.delete("/task/<int:task_id>")
@jwt_required()
def delete_task(task_id: int):
    deleted = Tasks.delete(task_id, current_user_id())
    if not deleted:
        return error_response("not_found", "Task not found", 404)
    return jsonify({"message": "Task deleted"}), 200
