from app.DBase.models import TaskRow, task_from_row
from app.models import Task

from sqlalchemy import func
from sqlalchemy import select, case, text

class SqlTaskRepository:
    def __init__(self, session):
        self.session = session


    def list(self) -> list[Task]:
        statement = select(TaskRow).order_by(TaskRow.id)
        rows = self.session.scalars(statement).all()
        return [task_from_row(row) for row in rows]


    def get(self, task_id) -> Task:
        for _, name, path in self.session.execute(text("PRAGMA database_list")):
            if name == "main":
                print(path)
        row = self.session.get(TaskRow, task_id)
        if row is None:
            return None
        return task_from_row(row)


    def create(self, title, priority, tags) -> Task:
        task = TaskRow(
            title=title.strip(), 
            priority=priority,
            is_done=False,
            tags=tags,
            title_normalized=title.strip().lower(),
        )

        self.session.add(task)
        self.session.flush()

        return task_from_row(task)


    def replace(self, task_id, task) -> Task:
        old_task = self.session.get(TaskRow, task_id) 
        if old_task is None: # Такая же проверка есть и в service.py, нужна ли эта? Где правильно будет оставить её, а где удалить?
            return None

        old_task.title = task.title.strip()
        old_task.priority = task.priority
        old_task.is_done = task.is_done
        old_task.title_normalized = task.title.strip().lower()

        self.session.flush()
        
        return task_from_row(old_task)


    def update(self, task_id, task) -> Task:
        return self.replace(task_id, task)


    def mark_done(self, task_id) -> Task: 
        old_task = self.session.get(TaskRow, task_id) 
        if old_task is None: # Такая же проверка есть и в service.py, нужна ли эта? Где правильно будет оставить её, а где удалить?
            return None

        if old_task.is_done:
            return None

        old_task.is_done = True

        self.session.flush()

        return task_from_row(old_task)


    def delete(self, task_id):
        old_task = self.session.get(TaskRow, task_id)
        if old_task is None:
            return None

        deleted_task = task_from_row(old_task)

        self.session.delete(old_task)
        
        return deleted_task


    def select(self, is_done=None, sort_desc=False, limit=None):

        tasks = select(TaskRow)
       
        if is_done is not None:
            tasks = tasks.where(TaskRow.is_done == is_done)

        if sort_desc:
            tasks = tasks.order_by(TaskRow.id.desc())
        else:
            tasks = tasks.order_by(TaskRow.id.asc())

        if limit is not None:
            tasks = tasks.limit(limit)
        
        tasks = self.session.scalars(tasks).all()

        return [task_from_row(task) for task in tasks]


    def search(self, query) :

        word = query.strip().lower()

        if not word:
            return []
        
        position = func.instr(TaskRow.title_normalized, word)
        
        tasks = select(TaskRow).where(position > 0).order_by(TaskRow.id.asc())

        tasks = self.session.scalars(tasks).all()

        return [task_from_row(task) for task in tasks]


    def static(self) -> dict[str, int]:
        case_closed_tasks = case((TaskRow.is_done == True, TaskRow.id), else_=None)
        case_open_tasks = case((TaskRow.is_done == False, TaskRow.id), else_=None)

        statement = select(
            func.count(TaskRow.id).label("all"),
            func.count(case_open_tasks).label("open"),
            func.count(case_closed_tasks).label("done"),
        )

        row = self.session.execute(statement).mappings().one()
        return dict(row)