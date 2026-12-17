# Архитектура сервиса учебных задач

Студент записывает, что нужно сдать, и отмечает выполненное. Например, перед защитой он создаёт задачу «Сдать отчёт», открывает список и после сдачи меняет `done` на `true`. У каждой записи есть номер, название и признак выполнения. В учебной версии список один, без разделения по пользователям.

## 1. Context — кто пользуется сервисом

Студент работает через HTTP-клиент, например curl. Для работы со списком сервису не нужны внешние системы. Docker Hub участвует в развёртывании, в обработке запросов он не участвует.

```mermaid
C4Context
  title Учебные задачи · Контекст
  Person(student, "Студент", "Ведёт список дел")
  System(tasks, "Сервис задач", "Хранит задания и их статус")
  Rel(student, tasks, "Задачи и отметки", "HTTP / JSON")
  UpdateRelStyle(student, tasks, $offsetX="-38", $offsetY="-54")
  UpdateLayoutConfig($c4ShapeInRow="2", $c4BoundaryInRow="1")
```

[Открыть Context в PNG](diagrams/c4-context.png)

## 2. Container — из чего состоит система

За одним блоком Tasks API стоят два одинаковых процесса. У них общий набор данных. В `docker compose ps` видно пять контейнеров, хотя сервисов четыре.

```mermaid
C4Container
  title Учебные задачи · Контейнеры
  Person(student, "Студент", "Клиент curl")
  System_Boundary(sys, "Сервис задач") {
    Container(gw, "API Gateway", "nginx", "Маршруты и лимит")
    Container(api, "Tasks API × 2", "FastAPI", "Операции с задачами")
    ContainerDb(db, "PostgreSQL", "PostgreSQL 16", "Таблица tasks")
    ContainerDb(cache, "Redis", "Redis 7", "Копия списка")
  }
  Rel(student, gw, "Задачи", "HTTP :8080")
  UpdateRelStyle(student, gw, $offsetX="12", $offsetY="-39")
  Rel(gw, api, "JSON", "HTTP :8080")
  UpdateRelStyle(gw, api, $offsetX="-32", $offsetY="-34")
  Rel(api, db, "SQL", "TCP :5432")
  UpdateRelStyle(api, db, $offsetX="23", $offsetY="9")
  Rel(api, cache, "GET / SET / DEL", "RESP :6379")
  UpdateRelStyle(api, cache, $offsetX="9", $offsetY="0")
  UpdateElementStyle(gw, $bgColor="#215886", $borderColor="#183C70")
  UpdateElementStyle(api, $bgColor="#215886", $borderColor="#183C70")
  UpdateElementStyle(db, $bgColor="#10756F", $borderColor="#105951")
  UpdateElementStyle(cache, $bgColor="#10756F", $borderColor="#105951")
  UpdateLayoutConfig($c4ShapeInRow="2", $c4BoundaryInRow="1")
```

[Открыть Container в PNG](diagrams/c4-container.png)

## 3. Component — что внутри одной реплики API

Обе реплики запускают один и тот же код. Уровень показывает обработку задач внутри одной из них. Проверку `/health` обработчик выполняет сразу.

```mermaid
C4Component
  title Tasks API · Компоненты
  Container(gw, "API Gateway", "nginx")
  Container_Boundary(app, "Tasks API") {
    Component(routes, "Маршруты", "main.py", "Проверка полей")
    Component(svc, "Сервис задач", "service.py", "Чтение и изменения")
    Component(repo, "Репозиторий", "repository.py", "Запросы к базе")
    Component(store, "Кэш списка", "cache.py", "Чтение и сброс")
  }
  Boundary(storage, "Хранилища", "backend") {
    ContainerDb(db, "PostgreSQL", "PostgreSQL 16")
    ContainerDb(cache, "Redis", "Redis 7")
  }
  Rel(gw, routes, "JSON", "HTTP :8080")
  UpdateRelStyle(gw, routes, $offsetX="12", $offsetY="-40")
  Rel(routes, svc, "Поля задачи", "Python")
  UpdateRelStyle(routes, svc, $offsetX="-35", $offsetY="-34")
  Rel(svc, repo, "Данные задачи", "Python")
  UpdateRelStyle(svc, repo, $offsetX="12", $offsetY="15")
  Rel(svc, store, "Список", "Python")
  UpdateRelStyle(svc, store, $offsetX="12", $offsetY="0")
  Rel(repo, db, "SQL", "TCP :5432")
  UpdateRelStyle(repo, db, $offsetX="9", $offsetY="-46")
  Rel(store, cache, "GET / SET / DEL", "RESP :6379")
  UpdateRelStyle(store, cache, $offsetX="10", $offsetY="-46")
  UpdateElementStyle(routes, $bgColor="#1B6289", $borderColor="#155376")
  UpdateElementStyle(svc, $bgColor="#1B6289", $borderColor="#155376")
  UpdateElementStyle(repo, $bgColor="#1B6289", $borderColor="#155376")
  UpdateElementStyle(store, $bgColor="#1B6289", $borderColor="#155376")
  UpdateLayoutConfig($c4ShapeInRow="2", $c4BoundaryInRow="1")
```

[Открыть Component в PNG](diagrams/c4-component.png)

## 4. Путь запроса

Клиент отправляет `GET /api/tasks`. Шлюз проверяет частоту запросов, выбирает реплику по кругу и убирает префикс `/api`. В приложение приходит `GET /tasks`. Кэш получает функцию чтения из репозитория и вызывает её только при необходимости.

```mermaid
sequenceDiagram
    actor S as Студент
    participant G as nginx
    participant A as Tasks API
    participant R as Redis
    participant D as PostgreSQL
    S->>G: GET /api/tasks
    G->>A: GET /tasks
    A->>R: WATCH tasks:version, GET tasks:all
    alt В кэше есть список
        R-->>A: Список в JSON
        A-->>G: 200, X-Cache HIT
    else Ключа нет
        R-->>A: Пустой ответ
        A->>D: SELECT * FROM tasks ORDER BY id
        D-->>A: Строки задач
        A->>R: MULTI, SET tasks:all EX 30, EXEC
        R-->>A: OK
        A-->>G: 200, X-Cache MISS
    end
    G-->>S: JSON, X-Cache, X-Upstream, X-Request-ID
```

[Открыть путь запроса в PNG](diagrams/request-flow.png)

## Роли компонентов

| Сервис | За что отвечает |
| --- | --- |
| gateway · nginx | Принимает HTTP на порту 80 внутри контейнера. На компьютере ему соответствует 127.0.0.1:8080. Распределяет запросы между репликами. |
| api · FastAPI | Принимает название длиной 1–200 символов и логическое поле done. Создаёт, выдаёт, правит и удаляет задачи. Обе копии используют один образ из Docker Hub. |
| db · PostgreSQL 16 | Хранит исходные записи в таблице tasks. Данные остаются в томе db_data после обычного docker compose down. |
| redis · Redis 7 | Хранит общий список tasks:all до 30 секунд. Память ограничена 64 МБ. При нехватке памяти allkeys-lru вытесняет давно не использовавшиеся ключи. |

## Почему Redis

Между двумя изменениями список можно открыть несколько раз. Если хранить его в памяти одной реплики, при следующем запросе другая копия ничего о нём не узнает. С Redis обе читают один ключ. Это видно по переходу `MISS → HIT` при разном `X-Upstream`. Очередь пригодилась бы для фоновой рассылки, но здесь нужно сразу вернуть список.

После успешной записи в PostgreSQL API увеличивает `tasks:version` и удаляет `tasks:all` одной транзакцией Redis. Если параллельное чтение началось раньше записи, `WATCH` обнаружит изменение версии. Реплика повторно прочитает базу и пропустит заполнение кэша. При сбое Redis уже работающий API может прочитать базу напрямую (`BYPASS`). Если сброс не прошёл, старая копия может оставаться до конца TTL.

## Доступ и запуск

- Только gateway подключён к обеим сетям. Внутри `backend` с `internal: true` имена api, db и redis доступны по DNS Docker. Внешних портов у этих трёх сервисов нет.
- nginx ограничивает `/api/` до 5 запросов в секунду с одного IP. Запас `burst=10 nodelay` пропускает короткий всплеск без задержки. При исчерпании запаса клиент получает 429. Отдельный `/health` доступен без лимита.
- На `/admin` и другие неизвестные пути шлюз возвращает 404. Версия nginx скрыта. По `X-Request-ID` можно найти запись в журнале, по `X-Upstream` — адрес ответившей реплики.
- Пароль берётся из локального файла `.env` с правами 600. В Git хранится только шаблон. API ждёт готовности PostgreSQL и Redis, шлюз ждёт обе реплики API.
- Это стенд для localhost. Для доступа через интернет понадобятся TLS, авторизация и разграничение задач. Диагностический заголовок с адресом реплики тогда стоит убрать.
