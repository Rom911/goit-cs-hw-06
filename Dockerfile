# Dockerfile
FROM python:3.12-slim

# Встановлюємо залежності
RUN pip install --no-cache-dir pymongo

# Створюємо робочу директорію
WORKDIR /app

# Копіюємо проект
COPY . /app

EXPOSE 3000 5000

# Запускаємо застосунок (обидва сервери у одному процесі main.py)
CMD ["python", "main.py"]