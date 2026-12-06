# Лабораторная работа 3 — кластер MongoDB из 3 узлов (Replica Set)

Анализ работы репликации MongoDB при падении Primary-узла.

## Как это работает

- `docker-compose.yml` поднимает три `mongod` (MongoDB 7.0) с `--replSet rs0`: `mongo1:27017`, `mongo2:27018`, `mongo3:27019`.
  После healthcheck всех трёх контейнер `mongo-init` выполняет `rs.initiate`: mongo1 с `priority: 2`, mongo2 и mongo3 с `priority: 1`,
  поэтому в норме Primary — mongo1.
- Узлы знают друг друга по именам `mongoN`, и драйвер подключается к адресам из конфигурации набора, поэтому на хосте
  в `/etc/hosts` добавлено `127.0.0.1 mongo1 mongo2 mongo3` (порты проброшены 1:1).
- `check_status.py` — `replSetGetStatus`: роль и здоровье каждого узла.
- `writer.py` — бесконечная вставка документа `{sensor_id, temperature, timestamp}` каждые 0.5 с в `lab_db.sensor_data`
  с `write_concern: majority`; при ошибке ждёт 2 с и продолжает.
- `verify_consistency.py` — число документов на каждом узле и вывод «CONSISTENT/INCONSISTENT».
  Исправлен одной строкой (`replicaSet=rs0` → `directConnection=true`), см. раздел о `verify_consistency.py`.

## Окружение

Arch Linux, Docker 29.9, MongoDB 7.0 (`mongo:7.0`), pymongo 4.20, Python 3.12 (uv, общий проект в корне репозитория).

## Выполненные команды

Из `lab3/`. `timeout -s INT 75` — то же самое, что Ctrl+C через 75 с (`writer.py` ловит `KeyboardInterrupt` и печатает итог).

```bash
echo "127.0.0.1  mongo1 mongo2 mongo3" | sudo tee -a /etc/hosts

docker compose up -d
uv run python check_status.py

# терминал 1
timeout -s INT 75 uv run python -u writer.py > results/writer_stop.log

# терминал 2, через ~15 с после старта записи
mongosh "mongodb://mongo1:27017,mongo2:27018,mongo3:27019/?replicaSet=rs0" --quiet \
  --eval 'db.getSiblingDB("lab_db").sensor_data.countDocuments()'      # до остановки
date +%T.%3N; docker stop mongo1
uv run python check_status.py                                          # несколько раз

# после остановки writer
docker start mongo1
uv run python check_status.py                                          # каждые ~3 с, пока mongo1 не станет PRIMARY
uv run python verify_consistency.py

# проверка по узлам напрямую (см. раздел про verify_consistency)
for n in mongo1:27017 mongo2:27018 mongo3:27019; do
  echo "$n $(docker exec ${n%:*} mongosh --port ${n#*:} --quiet --eval \
    'db.getMongo().setReadPref("secondaryPreferred"); db.getSiblingDB("lab_db").sensor_data.countDocuments()')"
done

# максимальный разрыв между соседними вставками = время недоступности записи
mongosh "mongodb://mongo1:27017,mongo2:27018,mongo3:27019/?replicaSet=rs0" --quiet --eval '
  db.getSiblingDB("lab_db").sensor_data.aggregate([
    {$setWindowFields: {sortBy: {timestamp: 1}, output: {prev: {$shift: {output: "$timestamp", by: -1}}}}},
    {$project: {_id: 0, prev: 1, timestamp: 1, gap_ms: {$subtract: ["$timestamp", "$prev"]}}},
    {$sort: {gap_ms: -1}}, {$limit: 3}]).toArray()'

# события выборов
docker logs mongo1; docker logs mongo2; docker logs mongo3

# эксперимент 2: та же последовательность, но аварийное падение и исправленный verify_consistency.py
timeout -s INT 75 uv run python -u writer.py > results/writer_kill.log
date +%T.%3N; docker kill mongo1
docker start mongo1
uv run python verify_consistency.py
```

## Эксперимент 1: плановая остановка (`docker stop`), вариант A

Время локальное (UTC+1); в логах mongod — UTC.

| Время | Событие |
|---|---|
| 21:31:14.3 | старт `writer.py`, Primary — mongo1 |
| 21:31:30.585 | `docker stop mongo1`; в БД 31 документ |
| 21:31:30.618 | mongo1 получил SIGTERM → `Stepping down the ReplicationCoordinator for shutdown` → `Handing off election {target: mongo2:27018}` → quiesce mode (15 с) |
| 21:31:30.621 | mongo2: `Starting an election due to step up request` → голос mongo3 → `Election succeeded` (term 2) |
| 21:31:30.625 | mongo2: `Transition to primary complete; database writes are now permitted` |
| 21:31:40.7 | Docker по таймауту 10 с добивает mongo1 SIGKILL (quiesce не успел закончиться) — единственная пауза записи 0.9 с |
| 21:32:29.7 | `docker start mongo1`; `Detected unclean shutdown` → восстановление, `Starting replication …` → **SECONDARY** |
| 21:32:41.552 | mongo1 догнал oplog → `Starting an election for a priority takeover` → голоса mongo2, mongo3 → **PRIMARY** (term 3), mongo2 → SECONDARY |

`check_status.py` после остановки и после возврата:

```
  mongo1:27017         | (not reachable/healthy) | unhealthy
  mongo2:27018         | PRIMARY      | healthy
  mongo3:27019         | SECONDARY    | healthy
--- через ~4 с после docker start
  mongo1:27017         | SECONDARY    | healthy
  mongo2:27018         | PRIMARY      | healthy
--- через ~15 с
  mongo1:27017         | PRIMARY      | healthy
  mongo2:27018         | SECONDARY    | healthy
```

Writer: `Stopped. Total inserts: 148`, **ни одной ошибки** (лог — `results/writer_stop.log`).
Самые большие разрывы между соседними вставками: 904, 529, 510 мс (обычный интервал ≈ 0.5 с + время вставки).

`verify_consistency.py` и прямая проверка узлов:

```
  mongo1     | mongo1:27017         | documents: 148
  mongo2     | mongo2:27018         | documents: 148
  mongo3     | mongo3:27019         | documents: 148
CONSISTENT: All nodes have 148 documents.

mongo1:27017 148      # docker exec … mongosh напрямую
mongo2:27018 148
mongo3:27019 148
```

## Эксперимент 2: аварийное падение (`docker kill`), вариант B

Тот же сценарий, но `docker kill` (SIGKILL) — Primary не успевает сделать step down, как при крахе сервера.

| Время | Событие |
|---|---|
| 21:34:51.1 | старт `writer.py` (в коллекции уже 148 документов из эксперимента 1), Primary — mongo1 |
| 21:35:07.304 | `docker kill mongo1`; в БД 179 документов |
| 21:35:07.343 | mongo2/mongo3: `Member is now in state DOWN` |
| 21:35:07–17 | Primary нет: writer ждёт `serverSelectionTimeoutMS` 5 с → `ERROR: No primary available for writes` → пауза 2 с → новая попытка |
| 21:35:17.374 | mongo2: `Starting an election, since we've seen no PRIMARY in election timeout period {electionTimeoutPeriodMillis: 10000}` → голос mongo3 → `Election succeeded` (term 4) |
| 21:35:18.451 | mongo2: `Transition to primary complete; database writes are now permitted` — ожидавшая вставка проходит |
| 21:36:06.5 | `docker start mongo1` → `Detected unclean shutdown` → **SECONDARY** |
| 21:36:17.205 | priority takeover → mongo1 снова **PRIMARY** (term 5) |

Writer: `Stopped. Total inserts: 127`, одна ошибка (лог — `results/writer_kill.log`):

```
[32] Inserted: sensor=10 | temp=27.57°C
[32] ERROR: No primary available for writes, Timeout: 5.0s, Topology Description: <… ReplicaSetNoPrimary …>
Waiting for new primary...
[33] Inserted: sensor=6 | temp=22.83°C
```

Самый большой разрыв между вставками — 7989 мс (документ с меткой 21:35:14.85 создан до вставки,
которая ждала Primary и прошла в ~21:35:18.45). Итог: 148 + 127 = **275** на каждом узле:

```
  mongo1     | mongo1:27017         | documents: 275
  mongo2     | mongo2:27018         | documents: 275
  mongo3     | mongo3:27019         | documents: 275
CONSISTENT: All nodes have 275 documents.
```

Прямая проверка `docker exec … mongosh` — тоже 275/275/275.

## О `verify_consistency.py`

### Вариант A: скрипт без изменений

Скрипт подключается к каждому узлу строкой `mongodb://<host>/?replicaSet=rs0` с `readPreference=secondaryPreferred`.
С параметром `replicaSet` драйвер воспринимает адрес лишь как **seed**: он обнаруживает весь набор и отправляет чтение
на **любой** secondary. Поэтому строка «mongo1» не обязательно считает документы на mongo1.

Проверка (одноразовый скрипт вне репозитория логировал через `pymongo.monitoring`, какой сервер реально выполнил `count`,
по 10 подключений на узел):

| Пауза перед `count` | строка «mongo1» | «mongo2» | «mongo3» |
|---|---|---|---|
| 0 (как в скрипте) | mongo1 ×10 | mongo2 ×10 | mongo3 ×10 |
| 1 с | mongo3 ×6, mongo2 ×4 | mongo2 ×8, mongo3 ×2 | mongo3 ×6, mongo2 ×4 |

Скрипт показывает счётчики «по узлам» только благодаря гонке: первый запрос уходит раньше, чем драйвер узнает
об остальных членах, и выполняется на seed-узле. Стоит обнаружению завершиться — чтение уходит на случайный secondary,
а сам mongo1 (когда он Primary) не проверяется вообще. Поэтому результат эксперимента 1 подтверждён прямыми запросами
`docker exec mongoN mongosh …` — они совпали: 148/148/148.

### Вариант B: исправление

```diff
-            f"mongodb://{host}/?replicaSet=rs0",
+            f"mongodb://{host}/?directConnection=true",
```

`directConnection=true` отключает обнаружение топологии: все операции идут только на указанный узел, а
`readPreference=secondaryPreferred` разрешает читать с secondary. Тот же тест с паузой 1 с:

| Пауза перед `count` | строка «mongo1» | «mongo2» | «mongo3» |
|---|---|---|---|
| 1 с | mongo1 ×10 | mongo2 ×10 | mongo3 ×10 |

Результат эксперимента 2 (275/275/275) получен исправленным скриптом и совпал с прямой проверкой.

## Ответы на вопросы

### Failover

- **Сколько времени занял failover (от `docker stop mongo1` до первой успешной записи)?**
  - `docker stop`: **≈40 мс** (остановка в 30.585, mongo2 принимает записи в 30.625); клиент не получил ни одной ошибки,
    разрыв между вставками ≤ 0.9 с. Это **плановая** остановка: по SIGTERM Primary сам делает step down и передаёт
    выборы (`Handing off election`) актуальному secondary — без ожидания таймаута.
  - `docker kill`: **≈11.1 с** (kill в 07.304, записи разрешены в 18.451). Secondary ждут `electionTimeoutMillis` = 10 с
    без Primary, затем ~1 с на выборы и переход в Primary. Клиент получил одну ошибку.
- **Какая нода стала новой Primary? Почему именно она?** В обоих экспериментах — **mongo2**. У mongo2 и mongo3 одинаковый
  приоритет 1 и одинаковый optime (с `w: majority` оба получают каждую запись), так что голосовать «против» друг друга им не за что:
  - при `docker stop` уходящий Primary сам назначил кандидата (`Handing off election {target: mongo2:27018}`) — из
    равноценных актуальных secondary он выбрал mongo2;
  - при `docker kill` выборы начинает тот, у кого первым истёк таймаут выборов (10 с + случайная добавка);
    это оказался mongo2, mongo3 проголосовал за него. С тем же успехом мог победить mongo3.

  Общее правило: Primary становится узел, получивший большинство голосов (2 из 3); голос дают только кандидату,
  чей oplog не старее своего, а узел с большим приоритетом может потом отобрать роль (priority takeover).

### Данные

- **Потерялись ли данные?** **Нет.** Эксперимент 1: до остановки 31 документ, writer подтвердил 148 вставок, после
  восстановления на каждом узле 148. Эксперимент 2: до kill 179, writer подтвердил 127, итог 148 + 127 = 275 на каждом узле. Каждая запись подтверждалась большинством (`w: majority`), то есть уже была
  на mongo2/mongo3 в момент остановки mongo1, а новый Primary избирается только из узлов с самыми свежими данными.
- **Что произошло с упавшей нодой после восстановления?** В обоих экспериментах одинаково: mongo1 восстановился после
  «грязного» завершения (`Detected unclean shutdown`), вернулся в набор как **SECONDARY**, догнал пропущенные записи по oplog с текущего Primary,
  а затем, имея `priority: 2`, через ~11 с инициировал **priority takeover** — новые выборы (term 3) — и снова стал PRIMARY;
  mongo2 вернулся в SECONDARY. Отката (rollback) не было: у mongo1 не было записей, не подтверждённых большинством.

### Репликация

- **Почему скрипт записи не упал, когда Primary стала недоступна?**
  1. Клиент подключён ко **всему набору** (`replicaSet=rs0`, три seed-адреса): драйвер следит за топологией и сам
     находит нового Primary (`serverSelectionTimeoutMS=5000` — сколько он готов ждать).
  2. В pymongo 4 по умолчанию включены **retryable writes**: вставка, получившая `NotWritablePrimary`/`ShutdownInProgress`,
     автоматически повторяется один раз на новом Primary, без дублей (по `lsid` + `txnNumber`).
  3. Если и повтор не удался, `writer.py` ловит исключение, ждёт 2 с и продолжает цикл.
  При `docker stop` хватило п. 1–2, ошибок не было. При `docker kill` Primary не было ~11 с — дольше, чем
  5 с ожидания драйвера, поэтому сработал п. 3: одна ошибка, пауза, следующая вставка прошла на mongo2.
- **Что такое `write_concern: majority`? Зачем он нужен?** Primary отвечает клиенту «успешно» только после того,
  как запись применена большинством голосующих узлов (2 из 3). Такая запись гарантированно переживёт выборы и не будет
  откачена (rollback): новый Primary избирается большинством, а значит хотя бы один голосующий имеет эту запись,
  и узел без неё выиграть не может. С `w: 1` подтверждённая запись, не успевшая реплицироваться, при падении Primary
  теряется. Цена — задержка записи (ожидание репликации) и недоступность записи, если большинство недоступно.

### Теория

- **Как PACELC объясняет поведение MongoDB в этом сценарии?** PACELC: при разделении (**P**) — выбор между
  доступностью (**A**) и согласованностью (**C**); иначе (**E**) — между задержкой (**L**) и согласованностью (**C**).
  MongoDB с `w/readConcern: majority` — **PC/EC**:
  - **P → C:** записи принимает только Primary, поддерживаемый большинством. Пока его нет (выборы), запись недоступна;
    узел в меньшинстве сам уходит в SECONDARY. Здесь окно недоступности было ≈40 мс (handoff) и ≈11 с (авария).
  - **E → C:** в нормальном режиме каждая запись ждёт подтверждения от большинства — платим задержкой за то,
    что подтверждённые данные не потеряются. (С `w: 1` и чтением с secondary MongoDB можно сдвинуть к EL.)
- **Почему MongoDB — это CP-система?** В любой момент максимум один Primary, и он должен видеть большинство узлов.
  При сетевом разделении сторона в меньшинстве не может выбрать Primary и не принимает записи, т.е. система
  жертвует доступностью ради согласованности, а не допускает две «ветки» данных (split-brain).
  Записи с `w: majority` не откатываются. Строгая CP-семантика при этом зависит от настроек клиента:
  с `w: 1` или чтением с secondary возможны откаты и устаревшие чтения.
