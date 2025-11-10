
# HTTP + UDP Socket + MongoDB (no frameworks)

This is a minimal Python web app (no frameworks) plus a UDP socket server that stores form submissions into MongoDB.
Everything runs from a single file `main.py` which launches two processes: an HTTP server (port 3000) and a UDP socket server (port 5000).

## What it demonstrates
- Handmade HTTP server with routing for `index.html`, `message.html`, static files (`/static/style.css`, `/static/logo.png`), and `error.html` for 404s.
- Simple UDP-based pipeline from the web app to a socket server.
- MongoDB persistence with a document format:
  ```json
  {"date": "2022-10-29 20:20:58.020261", "username": "krabaton", "message": "First message"}
  ```
- Dockerfile for the app and `docker-compose.yaml` to run the app together with MongoDB.
- Data persisted using Docker Volumes (not inside the container).

## Quick start (Docker Compose)
```bash
# from the project root (where docker-compose.yaml is located)
docker compose up --build
# Open http://localhost:3000 in your browser
```

To stop:
```bash
docker compose down
```

To inspect data in MongoDB (shell inside the mongo container):
```bash
docker exec -it cs_hw06_mongo mongosh
use messages_db
db.messages.find().sort({_id:-1}).limit(5)
```

---

## Manual run (without Docker)
Requirements: Python 3.10+ and a running MongoDB accessible at `MONGO_URL` env var (defaults to `mongodb://mongo:27017`).

```bash
pip install -r requirements.txt
# if your MongoDB is local:
#   set MONGO_URL=mongodb://127.0.0.1:27017  (Windows PowerShell: $env:MONGO_URL="mongodb://127.0.0.1:27017")
python main.py
# Open http://127.0.0.1:3000
```

---

## Project structure
```
.
├─ main.py
├─ docker-compose.yaml
├─ Dockerfile
├─ requirements.txt
├─ templates/
│  ├─ index.html
│  ├─ message.html
│  └─ error.html
└─ static/
   ├─ style.css
   └─ logo.png
```

## Notes
- HTTP server listens on `0.0.0.0:3000` (as required).
- Socket server (UDP) listens on `0.0.0.0:5000`.
- `main.py` runs both servers in separate processes using `multiprocessing`.
- Form on `/message` posts `username` and `message` to `/message`.
- The HTTP handler forwards the raw URL-encoded body over UDP to the socket server, which parses it and inserts into MongoDB with the current datetime.
- 404s return `error.html`.

---

# UA — Інструкція українською

Цей проєкт — мінімалістичний вебдодаток на Python **без фреймворків** плюс **UDP Socket-сервер**, який зберігає повідомлення до **MongoDB**.
Весь застосунок запускається **з одного файлу `main.py`**, який стартує два процеси: **HTTP-сервер (порт 3000)** та **UDP-сервер (порт 5000)**.

## Швидкий старт у Docker
```bash
docker compose up --build
# Відкрийте http://localhost:3000
```

Зупинити:
```bash
docker compose down
```

Перевірити дані в MongoDB:
```bash
docker exec -it cs_hw06_mongo mongosh
use messages_db
db.messages.find().sort({_id:-1}).limit(5)
```

## Ручний запуск без Docker
1. Встановіть Python 3.10+.
2. Запустіть MongoDB локально або вкажіть змінну середовища `MONGO_URL` (наприклад, `mongodb://127.0.0.1:27017`).
3. Встановіть залежності та запустіть застосунок:
   ```bash
   pip install -r requirements.txt
   python main.py
   ```
4. Відкрийте `http://127.0.0.1:3000` у браузері.

## Критерії прийняття — відповідність
- ✅ Один файл `main.py` керує запуском HTTP та Socket-сервера у різних процесах.
- ✅ Dockerfile для застосунку, запуск як контейнера.
- ✅ `docker-compose.yaml` піднімає застосунок і MongoDB.
- ✅ Дані MongoDB зберігаються в volume (`mongo-data`), не всередині контейнера.
- ✅ Обробка статичних ресурсів: `style.css`, `logo.png`.
- ✅ 404 повертає `error.html`.
- ✅ Робота з формою на `message.html` → дані йдуть через UDP до Socket-сервера → збереження у MongoDB.
- ✅ Формат документа відповідає вимогам (ключ `date` = час отримання).

## Де редагувати
- HTML шаблони: `templates/index.html`, `templates/message.html`, `templates/error.html`.
- Статика: `static/style.css`, `static/logo.png`.
- Налаштування БД: змінні `MONGO_URL`, `MONGO_DB`, `MONGO_COLLECTION` у середовищі або в коді.
