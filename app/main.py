from app.services import PlannerService
from app.exceptions import StorageError
from app.cli import show_menu, get_command, add, show, find, remove, done, stats, search, add_tags
from app.storage import JsonStorage, MemoryStorage
from app.core.config import load_settings

from contextlib import contextmanager, nullcontext
from app.DBase.repositories import SqlTaskRepository

@contextmanager
def sql_service_context(session_factory):
    session = session_factory()
    try:
        yield build_service(
            repository=SqlTaskRepository(session), 
            write_scope=session.begin
        )
    finally:
        session.close()


def build_service(
        storage=None, 
        settings=None, 
        repository=None, 
        write_scope=nullcontext
    ):

    if repository is not None:
        return PlannerService(repository=repository, write_scope=write_scope)

    if storage is not None:
        return PlannerService(storage, write_scope=write_scope)

    if settings is None:
        settings = load_settings()

    return PlannerService(JsonStorage(settings.json_path), write_scope=write_scope)


def run(context_factory=None):

    services = build_service()

    while True:
        show_menu()
                        
        command = get_command()

        if command == '9':
            break

        try:
            services.list_tasks()
        except StorageError as e:
            print(e)
            break        

        if context_factory is None:
            scope = nullcontext(services)
        else:
            scope = context_factory()

        with scope as command_session:
            if command == '1':
                res = add(command_session)
                if res[0]:
                    print(res[1])
                    continue
                print(res[1])
                continue

            if not command_session.list_tasks():
                print("\nСпсиок задач - пуст\n")
                continue

            if command == '2':
                show(command_session)
                continue

            if command == '3':
                res = find(command_session)
                if res[0]:
                    print(res[1])
                    continue
                print(res[1])
                continue

            if command == '4':
                res = search(command_session)
                if not res[0]:
                    print(res[1])
                    continue
                continue

            if command == '5':
                res = remove(command_session)
                if res[0]:
                    print(res[1])
                    continue
                print(res[1])
                continue

            if command == '6':
                res = done(command_session)
                if res[0]:
                    print(res[1])
                    continue
                print(res[1])
                continue

            if command == '7':
                print(stats(command_session))
                continue

            if command == '8':
                res = add_tags(command_session)
                if res[0]:
                    print(res[1])
                    continue
                print(res[1])
                continue

        print(command)

if __name__ == '__main__':
    run()