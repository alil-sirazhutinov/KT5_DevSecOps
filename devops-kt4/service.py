import cache
import repository


class TaskNotFound(Exception):
    pass


def tasks():
    return cache.read_list(repository.list_tasks)


def get(task_id):
    row = repository.find(task_id)
    if row is None:
        raise TaskNotFound
    return row


def changed(row):
    if row is None:
        raise TaskNotFound
    cache.invalidate()
    return row


def add(title, done):
    return changed(repository.create(title, done))


def edit(task_id, title, done):
    if title is None and done is None:
        raise ValueError("Укажите title или done")
    return changed(repository.update(task_id, title, done))


def remove(task_id):
    changed(repository.delete(task_id))
