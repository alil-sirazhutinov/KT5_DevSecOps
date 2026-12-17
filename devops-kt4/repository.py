import os

import psycopg
from psycopg.rows import dict_row


def connect():
    return psycopg.connect(host="db", dbname="app", user="tasks",
                           password=os.environ["DB_PASSWORD"], connect_timeout=3,
                           row_factory=dict_row)


def init():
    with connect() as db:
        # При первом запуске обе копии могут одновременно создать таблицу.
        db.execute("SELECT pg_advisory_xact_lock(405)")
        db.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                title varchar(200) NOT NULL CHECK (btrim(title) <> ''),
                done boolean NOT NULL DEFAULT false
            )
        """)


def list_tasks():
    with connect() as db:
        return db.execute("SELECT * FROM tasks ORDER BY id").fetchall()


def find(task_id):
    with connect() as db:
        return db.execute("SELECT * FROM tasks WHERE id = %s", (task_id,)).fetchone()


def create(title, done):
    with connect() as db:
        return db.execute("INSERT INTO tasks(title, done) VALUES (%s, %s) RETURNING *",
                          (title, done)).fetchone()


def update(task_id, title, done):
    with connect() as db:
        return db.execute("""
            UPDATE tasks SET title = COALESCE(%s, title), done = COALESCE(%s, done)
            WHERE id = %s RETURNING *
        """, (title, done, task_id)).fetchone()


def delete(task_id):
    with connect() as db:
        return db.execute("DELETE FROM tasks WHERE id = %s RETURNING id", (task_id,)).fetchone()
