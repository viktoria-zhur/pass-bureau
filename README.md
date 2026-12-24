# Бюро пропусков (РГЗ, вариант 7)

![pipeline](https://github.com/viktoria-zhur/pass-bureau/actions/workflows/pipeline.yml/badge.svg?branch=main)

> Замените viktoria-zhur/pass-bureau на свои.

## Запуск

```bash
cp .env.example .env          # задайте POSTGRES_PASSWORD
docker compose up -d --build
curl http://localhost:8000/health
```

Документация API (Swagger): http://localhost:8000/docs

## Проверки

```bash
pip install -r requirements.txt
export POSTGRES_PASSWORD=...   # нужен PostgreSQL 16 на localhost:5432
python -m scripts.create_schema
ruff check .
pytest -v
bash scripts/smoke.sh          # при запущенном приложении
```

## Остановка

```bash
docker compose down        # с сохранением данных
docker compose down -v     # вместе с томом БД
```

## Роли (заголовок X-Role)

`host` — принимающий сотрудник, `bureau` — бюро пропусков, `security` — служба
безопасности, `system` — автоматические действия. Посетитель — внешний участник.
Имя исполнителя передаётся в `X-Actor` (латиницей).


Замер CI после оптимизации.
