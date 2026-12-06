# Лабораторная работа 1 — MongoDB vs PostgreSQL: скорость вставки

Сравнение скорости вставки в PostgreSQL (реляционная) и MongoDB (документная) на наборе из 100 000 записей
(5 000 customers + 5 000 products + 90 000 orders). Используется проект
[mongo-vs-postgres](https://github.com/hassancs91/mongo-vs-postgres) (сабмодуль `mongo-vs-postgres/`)
и исправленный бенчмарк `benchmark_new.py`.

## Как это работает

- `data_generator.py` (Faker) генерирует JSON: клиенты, товары и заказы с вложенными объектами (адрес, позиции, оплата).
- `benchmark_new.py` при подключении сам создаёт схему: в PostgreSQL — таблицы (вложенные поля в `JSONB`, массивы в `TEXT[]`),
  индексы по `orders.customer_id`/`order_date` и функцию `clear_all_tables()`; в MongoDB — аналогичные индексы.
  Отличие от исходного `benchmark.py` — именно создание схемы (в оригинале её нет, и бенчмарк падает).
- Для каждой СУБД выполняются три вида тестов, между группами данные очищаются:
  - **single** — по одной записи (`insert_one` / `INSERT` на строку);
  - **batch** — пачками 1/100/1000/10000 (`insert_many` / `execute_values`);
  - **concurrent** — 1/2/4 потока, пачки 1 и 1000.
- Метрика — записей в секунду; CPU и память снимаются `psutil` с процесса **клиента** (Python), а не СУБД.
- `report_generator.py` строит графики и отчёт `results/case_study_report.md`.

## Окружение

| | |
|---|---|
| ОС | Arch Linux (вместо ВМ — локальная машина), Docker 29.9 |
| CPU / RAM | 8 ядер / 23 GB |
| MongoDB | `mongo:latest` → 9.0.8 |
| PostgreSQL | `postgres:latest` → 19.0 |
| Python | 3.12 (uv) |

## Выполненные команды

Из корня репозитория (зависимости всех лаб в общем `pyproject.toml`):

```bash
uv add -r lab1/mongo-vs-postgres/requirements.txt -r lab2/requirements.txt -r lab3/requirements.txt

docker run -d --name mongo -p 27017:27017 mongo
docker run -d --name postgres -e POSTGRES_PASSWORD=postgres -p 5432:5432 postgres
docker exec postgres psql -U postgres -c "CREATE DATABASE performance_test;"

cd lab1
uv run python mongo-vs-postgres/data_generator.py --customers 5000 --products 5000 --orders 90000 --output data
uv run python benchmark_new.py --data-dir data --output-dir results \
  --postgres-host localhost --postgres-port 5432 \
  --postgres-user postgres --postgres-password postgres --postgres-db performance_test
uv run python mongo-vs-postgres/report_generator.py --results-dir results \
  --output-file results/case_study_report.md --charts-dir results/charts

docker rm -f mongo postgres
```

Скрипты запускаются из `lab1/`, чтобы данные и результаты не попадали в сабмодуль.
`--charts-dir results/charts` (а не `results`, как в листинге): отчёт ссылается на `./charts/*.png`, иначе картинки в нём не открываются.
Весь прогон занял ~3 минуты, лог — `benchmark.log`.

## Результаты

Записей в секунду (полный отчёт — [results/case_study_report.md](results/case_study_report.md), сырые данные — `results/*_results.json`):

| Тест | MongoDB | PostgreSQL | Mongo / PG |
|---|---|---|---|
| single, customers | 5271 | 10709 | 0.49 |
| single, orders | 6970 | 8308 | 0.84 |
| batch 100, orders | 37580 | 21603 | 1.74 |
| batch 1000, customers | 80659 | 35238 | 2.29 |
| batch 1000, orders | 45995 | 23545 | 1.95 |
| batch 10000, orders | 47486 | 24306 | 1.95 |
| 4 потока × 1, orders | 6032 | 9146 | 0.66 |
| 1 поток × 1000, orders | 46440 | 24499 | 1.90 |
| 2 потока × 1000, orders | 65409 | 28253 | 2.32 |
| 4 потока × 1000, orders | 84838 | 28983 | 2.93 |

В среднем по всем тестам: MongoDB 48255 зап/с, PostgreSQL 21866 зап/с (≈2.2×).

![Общая производительность](results/charts/overall_performance.png)
![Пакетная вставка — orders](results/charts/batch_performance_orders.png)
![Параллельная вставка — orders](results/charts/concurrency_performance_orders.png)

## Анализ

1. **Одиночная вставка — быстрее PostgreSQL (в 1.2–2 раза).** Оба делают по одному сетевому запросу на запись,
   но в бенчмарке PostgreSQL выполняет все `INSERT` в **одной транзакции** с одним `COMMIT` в конце, а каждый
   `insert_one` в MongoDB — отдельная подтверждённая операция (генерация `_id`, сериализация в BSON, обновление индексов).
   То есть тест не совсем равный: при `COMMIT` на каждую строку PostgreSQL был бы заметно медленнее.
2. **Пакетная вставка — быстрее MongoDB (≈1.7× на пачке 100, 2–2.7× на 1000–10000).** `insert_many` отправляет
   пачку одной командой в бинарном BSON, а документ хранится как есть. PostgreSQL парсит большой SQL-текст
   от `execute_values`, приводит типы, на каждой строке сериализует вложенные поля в `JSONB` (`json.dumps` на клиенте + разбор на сервере)
   и пишет WAL. Выше ~1000 прирост у обоих выходит на плато — сетевые накладные расходы уже амортизированы.
3. **Параллельная вставка — MongoDB масштабируется (orders: 46k → 85k при 1 → 4 потоках), PostgreSQL почти нет (24k → 29k).**
   Причина в основном в коде бенчмарка: для PostgreSQL все потоки используют **одно** соединение `self.connection`,
   а psycopg2 сериализует запросы на соединении — реальной параллельности нет. `MongoClient` же имеет пул соединений.
   Вывод генератора отчёта «Best for Concurrent: PostgreSQL» — артефакт усреднения вместе с тестами по одной записи, и он неверен.
4. **Orders медленнее customers/products** у обоих: документы крупнее (вложенные позиции, адрес, оплата) и на таблице два доп. индекса.
5. **CPU/память** в отчёте — это потребление Python-клиента, а не СУБД, поэтому для сравнения баз они малоинформативны.

**Вывод:** для массовой записи пачками и с параллельными клиентами MongoDB быстрее в 2–4 раза — схема не проверяется,
вложенные данные пишутся как есть. PostgreSQL конкурентоспособен на одиночных вставках в транзакции и даёт строгую
схему, ограничения и ACID, но для максимальной скорости ему нужны большие пачки (или `COPY`) и отдельное соединение на поток.

Графики `results/*.png` верхнего уровня строит сам `benchmark_new.py`; в многопанельных из них сохраняется только
последняя панель (баг вызова `pandas.plot`), поэтому в отчёте используются графики из `results/charts/`.
