# Сервис учебных задач

Через один адрес `http://localhost:8080` можно создать задачу, получить список и отметить выполненное. Запросы принимает nginx. За ним работают две копии Tasks API, PostgreSQL 16 и Redis 7.

[Описание и схемы C4](architecture.md) · [Схема контейнеров](diagrams/c4-container.png) · [Образ API в Docker Hub](https://hub.docker.com/r/alil1/devops-kt4-api/tags)

## Первый запуск

Нужны Docker с Compose 2.20.2 или новее, Bash, curl и свободный порт 8080. Команды выполняются из корня репозитория.

```bash
git clone https://github.com/alil-sirazhutinov/KT5_DevSecOps.git
cd KT5_DevSecOps
cp -n .env.example .env
chmod 600 .env
```

Заполните пустое поле `DB_PASSWORD` в локальном файле `.env`. Для учебного запуска можно сгенерировать случайное значение одной командой, не выводя его на экран.

```bash
if grep -qx 'DB_PASSWORD=' .env; then
  (umask 077; sed "s/^DB_PASSWORD=$/DB_PASSWORD=$(openssl rand -hex 24)/" .env > .env.tmp && mv .env.tmp .env)
fi
```

Оставьте `DOCKERHUB_USER=alil1`, чтобы скачать опубликованный образ. При повторном запуске используйте тот же пароль, с которым создавали том PostgreSQL.

```bash
docker compose config --quiet
docker compose pull
docker compose up -d --scale api=2
docker compose ps
bash check-arch.sh
```

Шлюз слушает только локальный интерфейс. У реплик API и хранилищ нет опубликованных портов. В столбце PORTS перенаправление со стрелкой есть только у gateway.

## Проверка через шлюз

```bash
curl -i http://localhost:8080/health
for i in 1 2 3 4 5 6; do
  curl -si http://localhost:8080/health | grep -i '^X-Upstream'
done
curl -i http://localhost:8080/admin
docker compose exec -T redis redis-cli ping
```

Два разных адреса в `X-Upstream` показывают, что отвечают обе копии. Для `/admin` ожидается 404, для Redis — PONG. Скрипт проверки отправляет 25 запросов подряд на `/api/health`. После него подождите 3 секунды, чтобы лимит восстановился.

## Пример работы со списком

```bash
url=http://localhost:8080/api/tasks
curl -i "$url" -H 'Content-Type: application/json' -d '{"title":"Сдать отчёт"}'
curl -i "$url"
curl -i "$url"
```

Ответ POST содержит `id`. В следующем примере замените 1 на полученное значение. После записи первый GET списка покажет `X-Cache: MISS`, следующий в течение 30 секунд — `HIT`. Заголовок относится к списку, отдельная задача читается из PostgreSQL.

```bash
id=1
curl -i "$url/$id"
curl -i -X PATCH "$url/$id" -H 'Content-Type: application/json' -d '{"done":true}'
curl -i "$url"
curl -i -X DELETE "$url/$id"
```

При удалении ожидается 204 без тела. Пустое название даёт 422, запрос отсутствующей задачи — 404.

## Остановка и исходники

```bash
docker compose logs --tail 10 gateway
docker compose down
```

Том базы сохраняется. В каталоге [devops-kt4](devops-kt4/) лежит исходный код образа и отдельный Compose для проверки API с базой без шлюза. Для его запуска сначала остановите основной стенд, поскольку оба занимают порт 8080.

```bash
cd devops-kt4
docker compose --env-file ../.env up -d --build
curl http://localhost:8080/health
curl http://localhost:8080/tasks
docker compose --env-file ../.env down
```

У отдельного стенда свой том PostgreSQL. Основной Compose всегда использует образ `alil1/devops-kt4-api:1.0` из реестра.
