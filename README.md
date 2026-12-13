# Автоматизация API тестирования на Python и Java

Учебный проект по теме «Исследование и автоматизация процесса тестирования программного обеспечения». Один каталог из 15 кейсов реализован процедурно на Python и средствами ООП на Java. Из-за двух вариантов TC-001 каждый язык выполняет 16 тестов и 18 HTTP-запросов. Результаты сохраняются в JSON и PostgreSQL.

Материалы по пунктам **16, 17, 18, 25, 26 и 27** собраны в [описании выполненного этапа](docs/practice_points_16_27.md).

## Быстрый запуск в Docker

Нужен работающий Docker Desktop с Linux-контейнерами. PowerShell-команды выполняются из корня проекта.

```powershell
.\scripts\run_docker_checks.ps1
```

Сценарий собирает образы, поднимает PostgreSQL и ожидает готовности, последовательно запускает Python и Java, проверяет аудит и БД, выполняет статический анализ, собирает покрытие и сверяет реальные строки БД. Ошибка любой стадии останавливает сценарий. Для повторного запуска без изменения образов доступен `-SkipBuild`.

Проверенный итог 19 октября 2026 года:

- Python: 16 API-выполнений успешно.
- Java: 16 API-выполнений успешно.
- Python-аудит/БД: 25 проверок успешно.
- Java-аудит/БД: 11 проверок успешно.
- Сопоставлены 16 пар результатов и все 18 нормализованных HTTP-обменов на реализацию.

Каждый полный эксперимент получает новый comparison_id. API-наборы создают по одному синтетическому пользователю на язык с уникальными email/username и isSubscribed=false. Пользователи остаются во внешнем сервисе; автоматическое удаление не включено. Два негативных POST на язык ожидают 422. В Compose контейнеризованы БД и обе тестовые реализации; Futurama API остаётся внешним проверяемым сервисом.

## Отдельные команды

```powershell
docker compose build
docker compose up -d --wait db
$env:COMPARISON_ID = 'my-unique-experiment'
docker compose run --rm python-tests
docker compose run --rm java-tests
docker compose run --rm python-tests python scripts/verify_database.py
```

Для сравнения нужна ровно одна API-сессия каждого языка с данным comparison_id. Диагностические прогоны отбираются отдельно по kind=diagnostic. API-тесты не запускаются параллельно, чтобы уменьшить влияние взаимной нагрузки.

Контейнеры тестов являются одноразовыми заданиями и завершаются после прогона. PostgreSQL остаётся активным для просмотра:

```powershell
docker compose exec -T db psql -U practice -d practice -c "SELECT * FROM audit.run_summary WHERE kind = 'api' ORDER BY started_at;"
docker compose down
```

Down останавливает проект и сохраняет том pgdata. Порт БД на хост не публикуется. Исходные Docker-проекты других учебных работ не затрагиваются.

## Документация

- [Каталог тест-кейсов](docs/test_cases.md): аргументы, шаги, ожидания, предусловия и поля аудита.
- [Машиночитаемый каталог](docs/test_cases.json) и [снимок OpenAPI](docs/reference/futurama-openapi.json).
- [Java и UML](docs/java_design.md): классы, наследование, интерфейсы и принципы ООП.
- [Физическая модель PostgreSQL](docs/database_design.md): поля, связи, ограничения, индексы, импорт и запросы.
- [Сопоставление реализаций](docs/implementation_comparison.md).
- [Тестирование и качество](docs/verification_and_quality.md): методика, дефекты, исправления, покрытие и ограничения.
- [Ранний локальный прогон Python](docs/test_run_report.md): историческая проверка до Docker-этапа.

Свежие измерения находятся в [сравнении из БД](artifacts/comparison.md), [отчёте качества](artifacts/quality.md) и соответствующих JSON. Файлы artifacts игнорируются Git: для передачи руководителю их нужно приложить отдельно либо повторно получить запуском сценария.

## Архитектура результатов

Python использует функции, модули, словари, pytest-фикстуры и хуки; собственных классов в src/api нет. Java использует иерархию API-клиентов, модели прогона/выполнения, JUnit-адаптеры и интерфейс ResultsRepository с файловой и JDBC-реализациями.

Обе реализации сначала сохраняют JSON, затем транзакционно вызывают `audit.import_document(JSONB)`. Повтор идентичного run_id не создаёт дубли; изменённый документ с прежним ID отвергается. Ошибка БД оставляет JSON и ненулевой код 3. В БД поступает завершённый документ; промежуточный файловый снимок Python может иметь RUNNING. Java записывает файл по завершении сессии.

Статусы выполнения: PASSED/FAILED/ERROR/SKIPPED. setup/teardown-ошибки имеют приоритет; параметры TC-001 различаются variant_id. Пароли и токены в структурированных аргументах/ответах маскируются. Время задаётся UTC-началом и монотонной дельтой; длительности — в миллисекундах.

API_TIMEOUT по умолчанию равен 10 секундам. Это сетевой лимит, а не тайм-аут всей сессии. HTTP-клиенты и JDBC/psycopg-соединения закрываются. Параллелизм, произвольные повторы, xfail/xpass и отключённые через @Disabled кейсы требуют расширения сборщиков и не используются в проверенном эксперименте.

## Проверки инфраструктуры и отчёты

```powershell
docker compose run --rm python-tests ruff check src quality scripts
docker compose run --rm python-tests coverage run --append --branch --source=src/api -m pytest quality -q --junitxml=/artifacts/python/quality.xml
docker compose run --rm -e AUDIT_KIND=diagnostic python-tests python scripts/verify_result_pipeline.py
```

Java-проверки и JaCoCo:

```powershell
docker compose run --rm java-tests mvn -B -ntp -Djacoco.destFile=/artifacts/java/coverage.exec -Djacoco.dataFile=/artifacts/java/coverage.exec verify
```

Сам API-набор Java запускается Runner, а Maven verify выполняет 11 unit/integration-тестов, включая синтетический запуск JUnit. Полный PowerShell-сценарий дополнительно копирует XML/HTML-отчёты из одноразового контейнера в artifacts и формирует сводку.

- `artifacts/python/`: UUID JSON прогонов, junit.xml, quality.xml, coverage.xml.
- `artifacts/java/`: UUID JSON прогонов, coverage.exec, quality/TEST-*.xml, quality/jacoco/index.html.
- `artifacts/comparison.json` и comparison.md: данные SQL-сравнения.
- `artifacts/quality.json` и quality.md: измеренное покрытие с обозначенной областью.
- `artifacts/docker-*.log`: полный журнал сценария.

Повторный импорт сохранённого корректного файла без повторения API-запросов:

```powershell
docker compose run --rm python-tests python scripts/import_results.py /artifacts/python/FILE_UUID.json
```

Вместо FILE_UUID указывается имя реального файла. Прежний отказ с отрицательным временным интервалом не становится корректным от повторного импорта; его нужно оставить как диагностику и использовать новый исправленный прогон.

## Настройки и зависимости

В Docker закреплены Python 3.12 и минимальные прямые зависимости из requirements-container.txt; в проверенном контейнере Python 3.12.15, pytest 8.3.5. Java: JDK 21, JUnit 5.11.4, Maven 3.9.9, Jackson 2.18.2, JDBC 42.7.5. PostgreSQL — 17-alpine. Фактические версии среды записываются в результаты. Теги базовых образов и транзитивные зависимости могут обновляться; для строгой архивной репликации нужны фиксация digest и полный dependency lock.

Основные Maven Central endpoints в использованном окружении возвращали 403. java/settings.xml настраивает доступное зеркало Maven Central у Google. Зависимости предварительно загружаются при сборке; код и версии библиотек закреплены в pom.xml.

Исходный requirements.txt сохранён как перечень локальной Windows-среды, переведён из UTF-16 в UTF-8 и дополнен драйвером psycopg. Ранее локально использовались Python 3.14.5 и pytest 9.1.1; итоговый сравниваемый эксперимент выполнен в описанных Docker-средах.

Вне Docker можно запускать Python с JSON-аудитом: установить requirements.txt, создать .env по .env.example и выполнить `python -m pytest -v`. Не перезаписывайте существующие .venv/.env без необходимости. При отсутствии DATABASE_URL файл сохраняется без обращения к БД. Для работы с БД вне Compose нужно самостоятельно обеспечить доступный PostgreSQL с этой схемой.

## Обновление каталога

```powershell
.\.venv\Scripts\python.exe scripts/generate_test_cases.py
```

Источником Markdown является docs/test_cases.json. При изменении ожиданий увеличивается case_version: функция импорта не позволяет изменить прежнее определение без новой версии. Java-привязки методов описаны в java_design.md; идентификаторы кейсов и вариантов сохраняются между языками.

.gitignore исключает новые артефакты, окружение и локальные настройки. Ранее проиндексированные пользовательские файлы не удалялись из индекса; состояние Git не сбрасывалось.
