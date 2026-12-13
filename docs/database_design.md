# Физическая модель и хранение результатов

Пункт 25 плана реализован в PostgreSQL 17. Реальная схема audit создаётся SQL-скриптом `database/001_schema.sql` при первой инициализации отдельного Docker-тома. Три основные сущности согласованы с ранее принятым каталогом: test_cases, test_runs и test_results. Дополнительная schema_migrations хранит версию DDL.

## Связи

```mermaid
erDiagram
    TEST_CASES ||--o{ TEST_RESULTS : "case_id and case_version"
    TEST_RUNS ||--o{ TEST_RESULTS : "run_id"
    TEST_CASES {
        text case_id PK
        text case_version PK
        text title
        text requirement_id
        text component
        text test_type
        text priority
        jsonb definition
    }
    TEST_RUNS {
        uuid run_id PK
        text comparison_id
        text kind
        text implementation
        text status
        timestamptz started_at
        timestamptz finished_at
        jsonb metadata
        text document_sha256
    }
    TEST_RESULTS {
        uuid execution_id PK
        uuid run_id FK
        text case_id FK
        text case_version FK
        text variant_id
        integer attempt
        numeric duration_ms
        text status
        jsonb parameters
        jsonb phases
        jsonb requests
    }
```

Составной внешний ключ результата ссылается именно на версию кейса. Один прогон имеет много результатов; один кейс с конкретной версией участвует во многих прогонах. Два набора параметров TC-001 создают две строки результата, а два запроса внутри TC-005 остаются одним выполнением с двумя HTTP-обменами.

## Поля и физические типы

| Таблица | Реализованные поля |
|---|---|
| audit.test_cases | case_id TEXT, case_version TEXT, title TEXT, requirement_id TEXT, component TEXT, test_type TEXT, priority TEXT, definition JSONB |
| audit.test_runs | run_id UUID, comparison_id TEXT NULL, kind TEXT, implementation TEXT, framework TEXT, framework_version TEXT, runtime_version TEXT, base_url TEXT, timeout_seconds NUMERIC, catalogue_version TEXT, schema_version TEXT, started_at/finished_at TIMESTAMPTZ, status TEXT, exit_code INTEGER, metadata JSONB, document_sha256 TEXT |
| audit.test_results | execution_id UUID, run_id UUID, case_id/case_version/variant_id TEXT, attempt INTEGER, node_id TEXT, parameters JSONB, started_at/finished_at TIMESTAMPTZ, duration_ms NUMERIC(16,3), status TEXT, error_message TEXT NULL, phases JSONB, requests JSONB |

В definition сохраняются все согласованные поля определения, включая цель, обоснование, предусловия, аргументы, шаги, ожидаемые результаты, варианты и ссылки на OpenAPI. Часто используемые атрибуты дополнительно вынесены в типизированные колонки. Это не потеря полей каталога: переменные списки и вложенные аргументы представлены JSONB. При дальнейшем развитии HTTP-обмены и фазы можно нормализовать в отдельные дочерние таблицы.

metadata содержит сведения исходной реализации, включая python_version или java_version, данные Git при наличии и состояние сохранения. runtime_version унифицирует версию среды для выборок. comparison_id объединяет сопоставляемые API-прогоны; kind=diagnostic отделяет синтетические проверки от реальных API-результатов.

## Ограничения и индексы

- PK на версии кейса, UUID прогона и UUID выполнения.
- FK результата на прогон и составной FK на версию кейса.
- UNIQUE `(run_id, case_id, case_version, variant_id, attempt)`.
- NOT NULL на обязательных данных; допустимые статусы и виды реализаций ограничены CHECK.
- attempt не меньше 1; duration_ms неотрицательна и конечна в выбранном диапазоне; тайм-аут положителен и меньше суток.
- finished_at не предшествует started_at; успешный прогон имеет код 0, неуспешный — ненулевой.
- Проверяются типы JSONB: определения/параметры/фазы — объекты, HTTP-обмены — массивы.
- Индексы: `(comparison_id, implementation)`, started_at DESC, `(case_id, variant_id, started_at DESC)`, `(run_id, status)`; дополнительно индексы PK/UNIQUE.

Проверка неизменяемости версии выполняется функцией импорта: тот же case_id/case_version с другим definition отклоняется. Она не является запретом любых прямых SQL-изменений для владельца БД. Текущий проект использует одну учебную роль; разграничение прав промышленной системы не реализовано.

## Транзакционный импорт

Обе реализации вызывают одну функцию `audit.import_document(JSONB)` параметризованным запросом. Python использует psycopg, Java — PreparedStatement. Значения JSON не подставляются в текст SQL.

В одной транзакции выполняются регистрация прогона, проверка/добавление версий кейсов, вставка выполнений и сверка сводки. Любое нарушение откатывает весь импорт, включая созданный прогон и новую версию кейса. Это проверено на отрицательной длительности, неизвестном внешнем ключе, дубле варианта и неверной сводке.

Функция вычисляет SHA-256 представления входного JSONB. Повтор идентичного документа с тем же run_id возвращает false без дополнительных строк. Тот же run_id с другим документом отклоняется. true означает новый импорт. Импорт является терминальным: промежуточные RUNNING-снимки остаются в JSON, а в БД поступает завершённый прогон.

Перед обращением к БД сохраняется JSON. При отказе подключения результат прогона становится ERROR с кодом 3, исходы API-проверок остаются доступными, а файл сохраняется для восстановления. Исторический инфраструктурный отказ при последующем импорте не переписывается задним числом в успешный прогон.

Запись только в JSON остаётся доступна вне Docker, если DATABASE_URL/JDBC_URL не заданы. В Docker обе реализации настроены на PostgreSQL.

## Выборки и проверка

`audit.run_summary` строит сводку по фактическим строкам; `audit.case_history` соединяет выполнения с реализацией, группой сравнения и видом прогона. Примеры истории, сводок и сопоставления находятся в `database/queries.sql`.

```powershell
docker compose exec -T db psql -U practice -d practice -c "SELECT * FROM audit.run_summary WHERE kind = 'api' ORDER BY started_at;"
```

`scripts/verify_database.py` дополнительно сверяет именно записи БД: 16 результатов/15 кейсов/18 обменов каждого языка, совпадение вариантов, параметров, методов, путей, HTTP-статусов и нормализованных аргументов.

Успешный итоговый эксперимент описан в `artifacts/comparison.md`; JSON-выгрузка находится в `artifacts/comparison.json`. Диагностические прогоны сохраняются отдельно и в это сравнение не включаются.

## Docker и сохранность данных

PostgreSQL работает в сервисе db и доступен другим сервисам по имени db:5432. Порт наружу не публикуется. Данные находятся в именованном томе pgdata. Проверка готовности использует pg_isready; Python/Java зависят от service_healthy.

```powershell
docker compose up -d --wait db
docker compose down
```

Команда down останавливает проект и сохраняет том. Удалять том для обычного повторного запуска не требуется. Начальные SQL-скрипты выполняются только для нового тома; дальнейшее изменение модели потребует отдельной миграции. Пользователь и пароль Compose предназначены для этой локальной учебной БД.

Основания решений: [ограничения PostgreSQL 17](https://www.postgresql.org/docs/17/ddl-constraints.html), [транзакции psycopg](https://www.psycopg.org/psycopg3/docs/basic/transactions.html), [ожидание готовности в Compose](https://docs.docker.com/compose/how-tos/startup-order/).
