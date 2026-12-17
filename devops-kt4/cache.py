import json
import logging
import os

from redis import Redis
from redis.exceptions import RedisError, WatchError

KEY = "tasks:all"
VERSION = "tasks:version"
host = os.getenv("REDIS_HOST")
client = Redis(host=host, socket_connect_timeout=0.4, socket_timeout=0.4) if host else None


def read_list(load):
    if client is None:
        return load(), "BYPASS"
    rows = None
    try:
        with client.pipeline() as pipe:
            # Если другая реплика изменила задачу во время SELECT,
            # Redis отменит запись устаревшего списка.
            pipe.watch(VERSION)
            data = pipe.get(KEY)
            if data is not None:
                return json.loads(data), "HIT"
            rows = load()
            pipe.multi()
            pipe.set(KEY, json.dumps(rows, ensure_ascii=False), ex=30)
            pipe.execute()
            return rows, "MISS"
    except WatchError:
        return load(), "BYPASS"
    except RedisError:
        return (rows if rows is not None else load()), "BYPASS"


def invalidate():
    if client is not None:
        try:
            with client.pipeline() as pipe:
                pipe.incr(VERSION).delete(KEY).execute()
        except RedisError:
            logging.warning("Не удалось сбросить кэш списка задач")
