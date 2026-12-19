from app.exceptions import TaskNotFoundError
from app.models import Task
from app.storage import JsonTaskRepository
from contextlib import nullcontext

class PlannerService:
    def __init__(self, storage=None, repository=None, write_scope=nullcontext):
        self.storage = storage
        self.write_scope = write_scope

        if repository is None:
            repository = JsonTaskRepository(storage)

        self.repository = repository

    def add_task(self, title, priority, tags = None):
        with self.write_scope():
            tags = list(tags or [])
            
            task = self.repository.create(title=title, priority=priority, tags=tags)

            return task
    

    def get_task(self, task_id: int) -> Task:
        if not isinstance(task_id, int) or task_id <= 0:
            raise ValueError(
                "ID должен быть положительным числом"
            )

        task = self.repository.get(task_id)
        if task is None:
            raise TaskNotFoundError()
        return task

    def _find_task(self, task_id: int, tasks: list[Task]) -> Task:
        
        for task in tasks:
            if task.id == task_id:
                return task
        raise TaskNotFoundError()

    def search_task(self, title):
        with self.write_scope():
            if not isinstance(title, str):
                return []
            return self.repository.search(title)

    def mark_done_tasks(self, task_id):
        with self.write_scope():
            old_task = self.repository.get(task_id)
            if old_task is None:
                raise TaskNotFoundError()

            if old_task.is_done:
                return "Задача уже выполнена"
            
            old_task.mark_done()
            self.repository.mark_done(old_task.id)
            return "Отмечена как выполненная"

    def get_stats(self):
        with self.write_scope():
            return self.repository.static()

    def list_tasks(self):
        with self.write_scope():
            return self.repository.list()

    def remove_task(self, task_id):
        with self.write_scope():
            if task_id <= 0:
                raise ValueError
            old_task = self.repository.get(task_id)
            if old_task is None:
                raise TaskNotFoundError()
            
            self.repository.delete(old_task.id)

            return f"Задача: {old_task} - удалена"

    def add_tags(self, task_id, tags):
        old_task = self.repository.get(task_id)
        if old_task is None:
            raise TaskNotFoundError()
        
        return self.repository.add_tags(old_task.id, tags)

    def select_tasks(self,
                    is_done: bool | None = None,
                    sort_desc=False,
                    limit=10
                ) -> list[Task]:
        with self.write_scope():
            return self.repository.select(
                is_done=is_done,
                sort_desc=sort_desc,
                limit=limit
            )

    def replace_task(self, task_id, title, priority, is_done):
        with self.write_scope():
            old_task = self.repository.get(task_id)
            if old_task is None:
                raise TaskNotFoundError()
            
            updated_task = Task(
                id=task_id,
                title=title,
                priority=priority,
                is_done=is_done,
                tags=old_task.tags
            )
            
            return self.repository.replace(task_id, updated_task)

    def patch_task(self, task_id, title=None, priority=None, is_done=None):
        with self.write_scope():
            old_task = self.repository.get(task_id)
            if old_task is None:
                raise TaskNotFoundError()

            if title is None and priority is None and is_done is None:
                return old_task

            updated_task = Task(
                old_task.id,
                old_task.title if title is None else title,
                old_task.priority if priority is None else priority,
                old_task.is_done if is_done is None else is_done,
                old_task.tags.copy(),
            )

            return self.repository.update(task_id, updated_task)