from typing import List
from app.models.task import TaskCreate, TaskRead
from app.repositories.task import create_task, delete_task, list_tasks, update_task_name


class Tasks:
    @staticmethod
    def create(payload: TaskCreate, user_id: int) -> TaskRead:
        row = create_task(
            payload.name,
            payload.value,
            payload.scheduled_to,
            payload.executed_at,
            user_id,
        )
        return TaskRead.model_validate(row)

    @staticmethod
    def get_many(user_id: int) -> List[TaskRead]:
        rows = list_tasks(user_id)
        return [TaskRead.model_validate(row) for row in rows]

    @staticmethod
    def update_name(task_id: int, new_name: str, user_id: int) -> TaskRead:
        row = update_task_name(task_id, new_name, user_id)
        if not row:
            raise ValueError("Task not found")
        return TaskRead.model_validate(row)

    @staticmethod
    def delete(task_id: int, user_id: int) -> bool:
        deleted_id = delete_task(task_id, user_id)
        return deleted_id is not None
