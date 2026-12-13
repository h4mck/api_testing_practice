# Каталог тестовых сценариев Futurama API

Документ описывает функциональное тестирование REST API в рамках работы «Исследование и автоматизация процесса тестирования программного обеспечения». Каталог включает пять исходных кейсов и десять новых. Это 15 логических кейсов и 16 выполнений в каждой реализации: TC-001 имеет два варианта входных данных. Реализованы процедурный вариант Python и вариант Java с ООП; оба сохраняют результаты в PostgreSQL в Docker Compose.

Машиночитаемый источник — `docs/test_cases.json`. После его изменения документ обновляется командой `python scripts/generate_test_cases.py`. Идентификаторы кейсов независимы от Python и должны сохраняться в Java-версии. При изменении требований или ожидаемых результатов увеличивается `case_version`; при изменении набора — `catalogue_version`.

## Источник требований и границы проверки

Swagger: <https://futuramaapi.com/swagger>. OpenAPI: <https://futuramaapi.com/openapi.json>. В репозитории сохранён снимок `docs/reference/futurama-openapi.json`; версия и SHA-256 приведены ниже. Пути `spec_refs` — JSON Pointer в этом снимке. Интерпретация бизнес-поведения, например согласованность страниц, дополнительно объяснена в обосновании каждого кейса.

Имена персонажей для ID 1 и 16 и отсутствие ID 0 — предусловия эталонных данных, а не гарантии схемы OpenAPI. Точный текст `Character not found` сохранён из исходного кейса и проверен на сервисе. При изменении эталонных данных такие кейсы пересматриваются, а не объявляются автоматически дефектами API.

Проверяется выбранный фрагмент API: получение персонажей, пагинация, сортировка, два фильтра, случайный персонаж, создание/поиск пользователя и часть валидации. Это не полное покрытие всех операций Swagger и не процент покрытия исходного кода сервера. Модели схем проверяются выбранными явными утверждениями, полноценного JSON Schema-валидатора в проекте нет.

## Общие условия и аргументы

- Базовый адрес: `BASE_URL`, образец `https://futuramaapi.com/`.
- Сетевой тайм-аут каждой операции соединения/чтения/записи/ожидания пула: `API_TIMEOUT`, по умолчанию 10 секунд. Это не общий лимит длительности всего прогона.
- Авторизация в выбранных запросах не используется. В POST клиент задаёт `Content-Type: application/json`.
- Параметры сортировки на HTTP-уровне — `orderBy` и `orderByDirection`. Аргументы Python `order_by` и `order_by_direction` переводятся в эти имена клиентской функцией.
- `gender=female` и `species=robot` передаются в нижнем регистре; значения полей ответа — `FEMALE` и `ROBOT`.
- Параметры страницы: `page >= 1`, `1 <= size <= 100`; по умолчанию `page=1`, `size=50`.
- UUID_EMAIL и UUID_USERNAME — независимые UUID4 в формате 32 шестнадцатеричных символов. Их реальные значения сохраняются в результате соответствующего HTTP-запроса; между прогонами они различаются.
- Пароли в примерах являются синтетическими тестовыми значениями. В JSON-аудите значения полей password и токенов заменяются на `[REDACTED]`, включая input в ошибке валидации пароля. HTTP-заголовки в аудит не записываются.
- Один успешный полный прогон оставляет одного синтетического пользователя с `isSubscribed=false`. Политика удаления описана в TC-005; безусловного DELETE в этой версии нет.
- Тесты независимы друг от друга. Зависимости между запросами допускаются только внутри одного кейса. Повторы pytest-rerunfailures автоматически не включаются.

## Общие проверки ответов

**CHAR-RESPONSE.** Объект содержит `id`, `name`, `gender`, `status`, `species`, `createdAt`. ID — integer, имя — string; gender принадлежит MALE/FEMALE/UNKNOWN; status — ALIVE/DEAD/UNKNOWN; species — HUMAN/ROBOT/HEAD/ALIEN/MUTANT/MONSTER/UNKNOWN. createdAt разбирается как ISO date-time. Необязательное image может быть null; для строкового HTTP-адреса проверяется префикс http:// или https://. Проверки полного синтаксиса URI и всех аспектов формата date-time не заявляются.

**PAGE-RESPONSE.** Объект содержит items, total, page, size, pages. items — массив; total и pages — неотрицательные integer; page и size совпадают с запросом. `pages = ceil(total / size)`. Число элементов равно `min(size, max(total - (page - 1) * size, 0))`. Внутри страницы ID не повторяются. Если указано в кейсе, каждый элемент дополнительно проверяется по CHAR-RESPONSE.

**VALIDATION-RESPONSE.** HTTP 422, Content-Type application/json; detail — непустой массив. В нём присутствует ошибка с точным loc, указанным в кейсе. У такой ошибки msg и type — непустые строки. Полный английский текст ошибки и внутренний код Pydantic не фиксируются, чтобы кейс не зависел от косметического изменения диагностики.

**HTTP-JSON.** Для каждого ответа дополнительно проверяется ожидаемый HTTP-статус и media type application/json; затем выполняется разбор JSON. Для неуспешного ответа успешного сценария ожидание не ослабляется до «любого допустимого кода».

## Поля документации и будущей БД

Постоянное определение кейса отделяется от факта его выполнения. Реализованы три основные сущности; вложенные HTTP-обмены и фазы представлены JSONB. Физическая схема audit создаётся database/001_schema.sql и описана в docs/database_design.md. Приведённый ниже словарь относится к логическому JSON-контракту: часть его полей хранится в definition/metadata JSONB, а не в отдельных колонках.

| Сущность | Ключ и поля | Назначение |
|---|---|---|
| test_cases | составной PK `(case_id, case_version)` | История определений сценариев |
| test_runs | PK `run_id` UUID | Одна сессия pytest или JUnit |
| test_results | PK `execution_id` UUID; FK run_id и `(case_id, case_version)` | Один вариант одного кейса в конкретном прогоне |

### Определение кейса test_cases

| Поле JSON | Логический тип | Содержание |
|---|---|---|
| case_id | TEXT | Стабильный ID TC-001 … TC-015 |
| case_version | TEXT | Версия определения, сейчас 1.0 |
| title, objective, rationale | TEXT | Название, цель и обоснование |
| origin | TEXT | existing — исходный кейс; new — новый |
| requirement_id | TEXT | Трассировка выбранного требования REQ-001 … REQ-015 |
| component, test_type, technique, priority | TEXT | Ресурс, вид проверки, техника и приоритет |
| preconditions, steps, expected_result | JSONB | Условия, последовательность действий и ожидаемые проверки |
| requests | JSONB | HTTP-методы, пути, path/query/JSON-аргументы и ожидаемые статусы |
| variants | JSONB | Идентификаторы вариантов и фиксированные параметры |
| postconditions | TEXT | Ожидаемое состояние после выполнения |
| automation_file, automation_function | TEXT | Связь с реализацией; для Java потребуется отдельная привязка |
| spec_refs | JSONB | Указатели на основания в снимке OpenAPI |

`requirement_id` сейчас идентифицирует локальную проверяемую потребность кейса; это не код требования университета и не идентификатор из Swagger.

### Прогон test_runs

| Поле JSON | Логический тип | Содержание |
|---|---|---|
| run_id | UUID | Идентификатор прогона |
| implementation | TEXT | python-procedural или java-oop |
| framework, framework_version, python_version/java_version | TEXT | Среда выполнения; в БД версия унифицирована как runtime_version |
| comparison_id, kind | TEXT | Группа сопоставления и api/diagnostic |
| base_url | TEXT | Адрес проверяемой среды |
| timeout_seconds | DOUBLE PRECISION | Конечный сетевой тайм-аут |
| code_revision | TEXT NULL | Git HEAD; null, если коммит ещё отсутствует или Git недоступен |
| worktree_dirty | BOOLEAN NULL | Наличие незакоммиченных/неотслеживаемых изменений; один HEAD не описывает их содержимое |
| started_at, finished_at | TIMESTAMPTZ | Временные метки UTC; finished_at до завершения равен null |
| status | TEXT | RUNNING, PASSED, FAILED или ERROR |
| exit_code | INTEGER NULL | Итоговый код pytest; ошибка сбора не превращается в успешный пустой прогон |

Верхний уровень JSON дополнительно содержит schema_version, catalogue_version, снимок test_cases, summary и results. Версии формата и каталога при импорте можно хранить вместе с прогоном. summary вычисляется по результатам; это не независимый источник истины.

### Выполнение test_results

| Поле JSON | Логический тип | Содержание |
|---|---|---|
| execution_id, run_id | UUID | Идентификатор выполнения и связь с прогоном |
| case_id, case_version | TEXT | Ссылка на версию кейса |
| variant_id | TEXT | fry/bender у TC-001, default у остальных |
| parameters | JSONB | Фиксированные параметры варианта; динамические данные видны в requests |
| attempt | INTEGER | Сейчас всегда 1; автоматические повторы и параллельный запуск не поддерживаются этой версией сборщика |
| node_id | TEXT | Технический ID pytest; не используется вместо case_id |
| status | TEXT | RUNNING, PASSED, FAILED, ERROR, SKIPPED |
| started_at, finished_at | TIMESTAMPTZ | Временные метки UTC |
| duration_ms | DOUBLE PRECISION | Сумма длительностей setup/call/teardown, миллисекунды |
| error_message | TEXT NULL | Диагностика неуспешного выполнения |
| phases | JSONB | Исходы, длительности и типы ошибок setup/call/teardown |
| requests | JSONB | Фактические аргументы, HTTP-статусы и JSON-ответы с маскированием полей |

Каждая запись requests содержит method, path, query, json, started_at, duration_ms, status_code, response_json. Значения query записываются как строки HTTP-параметров. Для запроса, не получившего ответа, status_code, duration_ms и response_json могут оставаться null; причина отражается в ошибке выполнения.

Предлагаемая уникальность при импорте: `(run_id, case_id, case_version, variant_id, attempt)`. Два варианта TC-001 должны создавать разные строки. Кейс с несколькими HTTP-запросами создаёт одну строку выполнения с несколькими обменами.

**Правила статусов.** Ошибка setup/teardown имеет приоритет и даёт ERROR. Падение assert или pytest.fail в call даёт FAILED; необработанное исключение, в том числе сетевая ошибка, — ERROR. Пропуск — SKIPPED. PASSED присваивается после успешного call и завершения teardown без ошибки. RUNNING — промежуточное состояние. При штатном завершении с незавершённым жизненным циклом запись помечается ERROR. При жёстком прекращении процесса последний снимок может остаться RUNNING и требует последующей сверки.

Python сохраняет JSON после каждой фазы; Java — итоговый JSON при завершении сессии. В Docker файлы находятся в artifacts/python и artifacts/java. Затем один завершённый документ транзакционно импортируется в PostgreSQL через audit.import_document(JSONB). При отказе БД JSON сохраняется, статус прогона — ERROR, код — 3. Временная шкала использует UTC-начало и монотонную дельту. Автоматические повторы и многопроцессный сбор не реализованы. UML Java, физическая модель и результаты проверки описаны в docs/java_design.md, database_design.md и verification_and_quality.md.

## Сводный перечень


| ID | Название | Происхождение | Вид |
|---|---|---|---|
| TC-001 | Получение существующего персонажа по ID | existing | positive |
| TC-002 | Получение отсутствующего персонажа | existing | negative |
| TC-003 | Получение первой страницы с размером по умолчанию | existing | positive |
| TC-004 | Получение случайного персонажа | existing | positive |
| TC-005 | Создание пользователя и поиск по username | existing | positive |
| TC-006 | Отклонение нецелочисленного ID персонажа | new | negative |
| TC-007 | Минимально допустимый размер страницы | new | positive |
| TC-008 | Отсутствие пересечений между соседними страницами | new | positive |
| TC-009 | Сортировка персонажей по ID по убыванию | new | positive |
| TC-010 | Фильтрация персонажей по полу | new | positive |
| TC-011 | Фильтрация персонажей по виду | new | positive |
| TC-012 | Отклонение номера страницы ниже минимума | new | negative |
| TC-013 | Отклонение размера страницы выше максимума | new | negative |
| TC-014 | Отклонение регистрации с некорректным email | new | negative |
| TC-015 | Отклонение регистрации с коротким паролем | new | negative |

Версия API: `1.13.14`. Версия каталога: `1.0`.

SHA-256 снимка OpenAPI: `303393237f8c172470f9a66da02e809d84dc6c1976fef18f706aeec3f1ab908c`.

## TC-001 Получение существующего персонажа по ID

| Поле | Значение |
|---|---|
| case_id | TC-001 |
| case_version | 1.0 |
| origin | existing |
| requirement_id | REQ-001 |
| component | characters |
| test_type | positive |
| technique | классы эквивалентности |
| priority | high |
| automation_file | src/api/tests/test_characters.py |
| automation_function | test_get_character_by_id |

**Цель.** Получение существующего персонажа по ID

**Обоснование.** Проверка основного успешного пути и соответствия ответа запрошенному ресурсу; два набора эталонных данных одного кейса.

**Предусловия.**

1. В эталонных данных существуют ID 1 и 16 с указанными именами.

**Варианты и фиксированные параметры.**

```json
[
  {
    "variant_id": "fry",
    "parameters": {
      "character_id": 1,
      "character_name": "Philip J. Fry"
    }
  },
  {
    "variant_id": "bender",
    "parameters": {
      "character_id": 16,
      "character_name": "Bender Bending Rodríguez"
    }
  }
]
```

**Запросы и все передаваемые аргументы.**

```json
[
  {
    "method": "GET",
    "path": "/api/characters/{character_id}",
    "path_parameters": {
      "character_id": "<character_id из варианта>"
    },
    "query": {},
    "json": null,
    "expected_status": 200
  }
]
```

**Шаги.**

1. Подготовить перечисленные аргументы запроса.
2. Выполнить запрос и проверить HTTP-статус и Content-Type.
3. Проверить перечисленные свойства JSON-ответа.

**Ожидаемый результат.**

1. HTTP 200 и JSON.
2. id равен запрошенному character_id; name равен имени варианта.
3. Проверки общего контракта персонажа CHAR-RESPONSE.

**Постусловия.** Состояние сервера не изменяется.

**Основания в OpenAPI.**

- `#/paths/~1api~1characters~1{character_id}/get`
- `#/components/schemas/GetCharacterResponse`

## TC-002 Получение отсутствующего персонажа

| Поле | Значение |
|---|---|
| case_id | TC-002 |
| case_version | 1.0 |
| origin | existing |
| requirement_id | REQ-002 |
| component | characters |
| test_type | negative |
| technique | классы эквивалентности |
| priority | high |
| automation_file | src/api/tests/test_characters.py |
| automation_function | test_negative_get_character_by_id |

**Цель.** Получение отсутствующего персонажа

**Обоснование.** Отделяет отсутствие ресурса от ошибки формата ID. Число 0 допустимо по типу пути, но не соответствует эталонной записи.

**Предусловия.**

1. Персонаж с ID 0 отсутствует в эталонных данных.

**Варианты и фиксированные параметры.**

```json
[
  {
    "variant_id": "default",
    "parameters": {}
  }
]
```

**Запросы и все передаваемые аргументы.**

```json
[
  {
    "method": "GET",
    "path": "/api/characters/0",
    "path_parameters": {},
    "query": {},
    "json": null,
    "expected_status": 404
  }
]
```

**Шаги.**

1. Подготовить перечисленные аргументы запроса.
2. Выполнить запрос и проверить HTTP-статус и Content-Type.
3. Проверить перечисленные свойства JSON-ответа.

**Ожидаемый результат.**

1. HTTP 404 и JSON.
2. detail == "Character not found".

**Постусловия.** Состояние сервера не изменяется.

**Основания в OpenAPI.**

- `#/paths/~1api~1characters~1{character_id}/get/responses/404`
- `#/components/schemas/NotFoundResponse`

## TC-003 Получение первой страницы с размером по умолчанию

| Поле | Значение |
|---|---|
| case_id | TC-003 |
| case_version | 1.0 |
| origin | existing |
| requirement_id | REQ-003 |
| component | characters |
| test_type | positive |
| technique | классы эквивалентности |
| priority | high |
| automation_file | src/api/tests/test_characters.py |
| automation_function | test_get_characters |

**Цель.** Получение первой страницы с размером по умолчанию

**Обоснование.** Проверяет согласованность метаданных и элементов страницы без зависимости от точного общего числа персонажей.

**Предусловия.**

1. API доступен по BASE_URL; ответ соответствует выбранной версии контракта.

**Варианты и фиксированные параметры.**

```json
[
  {
    "variant_id": "default",
    "parameters": {}
  }
]
```

**Запросы и все передаваемые аргументы.**

```json
[
  {
    "method": "GET",
    "path": "/api/characters",
    "path_parameters": {},
    "query": {
      "orderBy": "id",
      "orderByDirection": "asc",
      "page": 1,
      "size": 50
    },
    "json": null,
    "expected_status": 200
  }
]
```

**Шаги.**

1. Подготовить перечисленные аргументы запроса.
2. Выполнить запрос и проверить HTTP-статус и Content-Type.
3. Проверить перечисленные свойства JSON-ответа.

**Ожидаемый результат.**

1. HTTP 200 и JSON.
2. Проверки общего контракта страницы PAGE-RESPONSE для page=1 и size=50.
3. Все элементы соответствуют CHAR-RESPONSE; ID уникальны и упорядочены по возрастанию.
4. Число элементов равно min(50, total); при total >= 50 сохраняется исходная проверка 50 записей.

**Постусловия.** Состояние сервера не изменяется.

**Основания в OpenAPI.**

- `#/paths/~1api~1characters/get`
- `#/components/schemas/Page_ListCharactersResponse_`

## TC-004 Получение случайного персонажа

| Поле | Значение |
|---|---|
| case_id | TC-004 |
| case_version | 1.0 |
| origin | existing |
| requirement_id | REQ-004 |
| component | random |
| test_type | positive |
| technique | классы эквивалентности |
| priority | medium |
| automation_file | src/api/tests/test_random.py |
| automation_function | test_get_random_character |

**Цель.** Получение случайного персонажа

**Обоснование.** Успешный статус дополнен содержательными проверками контракта; случайность не проверяется нестабильным ожиданием конкретного значения.

**Предусловия.**

1. В API существует хотя бы один персонаж.

**Варианты и фиксированные параметры.**

```json
[
  {
    "variant_id": "default",
    "parameters": {}
  }
]
```

**Запросы и все передаваемые аргументы.**

```json
[
  {
    "method": "GET",
    "path": "/api/random/character",
    "path_parameters": {},
    "query": {},
    "json": null,
    "expected_status": 200
  }
]
```

**Шаги.**

1. Подготовить перечисленные аргументы запроса.
2. Выполнить запрос и проверить HTTP-статус и Content-Type.
3. Проверить перечисленные свойства JSON-ответа.

**Ожидаемый результат.**

1. HTTP 200 и JSON.
2. Ответ соответствует CHAR-RESPONSE.
3. Конкретный ID и отличие от предыдущего случайного ответа не требуются.

**Постусловия.** Состояние сервера не изменяется.

**Основания в OpenAPI.**

- `#/paths/~1api~1random~1character/get`
- `#/components/schemas/GetRandomCharacterResponse`

## TC-005 Создание пользователя и поиск по username

| Поле | Значение |
|---|---|
| case_id | TC-005 |
| case_version | 1.0 |
| origin | existing |
| requirement_id | REQ-005 |
| component | users |
| test_type | positive |
| technique | классы эквивалентности |
| priority | high |
| automation_file | src/api/tests/test_users.py |
| automation_function | test_post_user |

**Цель.** Создание пользователя и поиск по username

**Обоснование.** Проверяет связанный бизнес-сценарий записи и последующего чтения; UUID уменьшает риск конфликтов уникальности.

**Предусловия.**

1. Регистрация на целевом API разрешена: для POST ожидается 201, а не документированный режим 403.
2. Сгенерированы независимые UUID_EMAIL и UUID_USERNAME по 32 шестнадцатеричных символа.
3. Сгенерированные email и username ранее не зарегистрированы.

**Варианты и фиксированные параметры.**

```json
[
  {
    "variant_id": "default",
    "parameters": {}
  }
]
```

**Запросы и все передаваемые аргументы.**

```json
[
  {
    "method": "POST",
    "path": "/api/users",
    "path_parameters": {},
    "query": {},
    "json": {
      "name": "Practice",
      "surname": "Automation",
      "middleName": "Test",
      "email": "practice_<UUID_EMAIL>@example.com",
      "username": "practice_<UUID_USERNAME>",
      "password": "PracticeTest123!",
      "isSubscribed": false
    },
    "expected_status": 201
  },
  {
    "method": "GET",
    "path": "/api/users",
    "path_parameters": {},
    "query": {
      "query": "<username из POST>",
      "page": 1,
      "size": 50
    },
    "json": null,
    "expected_status": 200
  }
]
```

**Шаги.**

1. Сгенерировать уникальные email и username; остальные поля взять из шаблона JSON.
2. Выполнить POST /api/users и проверить созданные данные.
3. Передать тот же username в query запроса GET /api/users.
4. Найти точное совпадение username и сравнить поля с POST-ответом.

**Ожидаемый результат.**

1. POST возвращает HTTP 201 и JSON.
2. id — целое число; createdAt разбирается как ISO date-time.
3. email, username, name, surname, middleName, isSubscribed совпадают с отправленными значениями; isConfirmed имеет тип boolean.
4. GET возвращает HTTP 200 и PAGE-RESPONSE для page=1, size=50.
5. Найдена ровно одна запись с точным username; id, username, name, surname, isConfirmed совпадают с POST.
6. Email не проверяется в GET: схема ListUsersResponse не содержит этого поля.

**Постусловия.** В API остаётся один синтетический пользователь с isSubscribed=false. Автоматического удаления нет: Swagger описывает отдельную авторизованную операцию запроса удаления, а не простой DELETE; её в этот сценарий не включаем.

**Основания в OpenAPI.**

- `#/paths/~1api~1users/post`
- `#/paths/~1api~1users/get`
- `#/components/schemas/CreateUserRequest`
- `#/components/schemas/CreateUserResponse`
- `#/components/schemas/ListUsersResponse`

## TC-006 Отклонение нецелочисленного ID персонажа

| Поле | Значение |
|---|---|
| case_id | TC-006 |
| case_version | 1.0 |
| origin | new |
| requirement_id | REQ-006 |
| component | characters |
| test_type | negative |
| technique | классы эквивалентности |
| priority | medium |
| automation_file | src/api/tests/test_characters.py |
| automation_function | test_get_character_with_non_integer_id |

**Цель.** Отклонение нецелочисленного ID персонажа

**Обоснование.** Представитель недопустимого класса входов: строка вместо integer; дополняет 404 для корректного по типу, но отсутствующего ID.

**Предусловия.**

1. API доступен по BASE_URL; ответ соответствует выбранной версии контракта.

**Варианты и фиксированные параметры.**

```json
[
  {
    "variant_id": "default",
    "parameters": {}
  }
]
```

**Запросы и все передаваемые аргументы.**

```json
[
  {
    "method": "GET",
    "path": "/api/characters/abc",
    "path_parameters": {},
    "query": {},
    "json": null,
    "expected_status": 422
  }
]
```

**Шаги.**

1. Подготовить перечисленные аргументы запроса.
2. Выполнить запрос и проверить HTTP-статус и Content-Type.
3. Проверить перечисленные свойства JSON-ответа.

**Ожидаемый результат.**

1. HTTP 422 и JSON.
2. Проверки VALIDATION-RESPONSE с loc == ["path", "character_id"].

**Постусловия.** Состояние сервера не изменяется.

**Основания в OpenAPI.**

- `#/paths/~1api~1characters~1{character_id}/get/parameters/0/schema`
- `#/components/schemas/HTTPValidationError`

## TC-007 Минимально допустимый размер страницы

| Поле | Значение |
|---|---|
| case_id | TC-007 |
| case_version | 1.0 |
| origin | new |
| requirement_id | REQ-007 |
| component | characters |
| test_type | positive |
| technique | анализ граничных значений |
| priority | medium |
| automation_file | src/api/tests/test_characters.py |
| automation_function | test_get_characters_with_minimum_page_size |

**Цель.** Минимально допустимый размер страницы

**Обоснование.** Проверка нижней допустимой границы size=1 из Swagger.

**Предусловия.**

1. В API существует хотя бы один персонаж.

**Варианты и фиксированные параметры.**

```json
[
  {
    "variant_id": "default",
    "parameters": {}
  }
]
```

**Запросы и все передаваемые аргументы.**

```json
[
  {
    "method": "GET",
    "path": "/api/characters",
    "path_parameters": {},
    "query": {
      "orderBy": "id",
      "orderByDirection": "asc",
      "page": 1,
      "size": 1
    },
    "json": null,
    "expected_status": 200
  }
]
```

**Шаги.**

1. Подготовить перечисленные аргументы запроса.
2. Выполнить запрос и проверить HTTP-статус и Content-Type.
3. Проверить перечисленные свойства JSON-ответа.

**Ожидаемый результат.**

1. HTTP 200; PAGE-RESPONSE для page=1, size=1.
2. total >= 1 и ровно один элемент; элемент соответствует CHAR-RESPONSE.

**Постусловия.** Состояние сервера не изменяется.

**Основания в OpenAPI.**

- `#/paths/~1api~1characters/get/parameters/7/schema`

## TC-008 Отсутствие пересечений между соседними страницами

| Поле | Значение |
|---|---|
| case_id | TC-008 |
| case_version | 1.0 |
| origin | new |
| requirement_id | REQ-008 |
| component | characters |
| test_type | positive |
| technique | проверка связанного сценария |
| priority | medium |
| automation_file | src/api/tests/test_characters.py |
| automation_function | test_get_second_page_without_duplicate_characters |

**Цель.** Отсутствие пересечений между соседними страницами

**Обоснование.** Обнаруживает игнорирование page, повтор страницы и ошибки границ пагинации.

**Предусловия.**

1. В API не меньше десяти персонажей.
2. Между двумя запросами эталонный набор персонажей не изменяется.

**Варианты и фиксированные параметры.**

```json
[
  {
    "variant_id": "default",
    "parameters": {}
  }
]
```

**Запросы и все передаваемые аргументы.**

```json
[
  {
    "method": "GET",
    "path": "/api/characters",
    "path_parameters": {},
    "query": {
      "orderBy": "id",
      "orderByDirection": "asc",
      "page": 1,
      "size": 5
    },
    "json": null,
    "expected_status": 200
  },
  {
    "method": "GET",
    "path": "/api/characters",
    "path_parameters": {},
    "query": {
      "orderBy": "id",
      "orderByDirection": "asc",
      "page": 2,
      "size": 5
    },
    "json": null,
    "expected_status": 200
  }
]
```

**Шаги.**

1. Запросить page=1, size=5, сортировку id asc.
2. Запросить page=2 с остальными теми же аргументами.
3. Проверить обе страницы и отношения между их ID.

**Ожидаемый результат.**

1. Оба ответа — HTTP 200; PAGE-RESPONSE для соответствующих page и size=5.
2. total одинаков в обоих ответах и не меньше 10.
3. Все элементы соответствуют CHAR-RESPONSE; обе последовательности ID возрастают.
4. Наборы ID страниц не пересекаются; max(ID первой страницы) < min(ID второй).

**Постусловия.** Состояние сервера не изменяется.

**Основания в OpenAPI.**

- `#/paths/~1api~1characters/get`
- `#/components/schemas/Page_ListCharactersResponse_`

## TC-009 Сортировка персонажей по ID по убыванию

| Поле | Значение |
|---|---|
| case_id | TC-009 |
| case_version | 1.0 |
| origin | new |
| requirement_id | REQ-009 |
| component | characters |
| test_type | positive |
| technique | классы эквивалентности |
| priority | high |
| automation_file | src/api/tests/test_characters.py |
| automation_function | test_get_characters_sorted_by_id_descending |

**Цель.** Сортировка персонажей по ID по убыванию

**Обоснование.** Проверяет недефолтную ветвь сортировки и обнаруживает ошибочные имена query-параметров клиента.

**Предусловия.**

1. В API не меньше двух персонажей.

**Варианты и фиксированные параметры.**

```json
[
  {
    "variant_id": "default",
    "parameters": {}
  }
]
```

**Запросы и все передаваемые аргументы.**

```json
[
  {
    "method": "GET",
    "path": "/api/characters",
    "path_parameters": {},
    "query": {
      "orderBy": "id",
      "orderByDirection": "desc",
      "page": 1,
      "size": 10
    },
    "json": null,
    "expected_status": 200
  }
]
```

**Шаги.**

1. Подготовить перечисленные аргументы запроса.
2. Выполнить запрос и проверить HTTP-статус и Content-Type.
3. Проверить перечисленные свойства JSON-ответа.

**Ожидаемый результат.**

1. HTTP 200; PAGE-RESPONSE для page=1, size=10.
2. Элементы соответствуют CHAR-RESPONSE; получено хотя бы два элемента.
3. Последовательность ID равна её сортировке по убыванию; дубликатов нет.

**Постусловия.** Состояние сервера не изменяется.

**Основания в OpenAPI.**

- `#/paths/~1api~1characters/get/parameters/3/schema`
- `#/paths/~1api~1characters/get/parameters/4/schema`

## TC-010 Фильтрация персонажей по полу

| Поле | Значение |
|---|---|
| case_id | TC-010 |
| case_version | 1.0 |
| origin | new |
| requirement_id | REQ-010 |
| component | characters |
| test_type | positive |
| technique | классы эквивалентности |
| priority | medium |
| automation_file | src/api/tests/test_characters.py |
| automation_function | test_filter_characters_by_gender |

**Цель.** Фильтрация персонажей по полу

**Обоснование.** Проверяет применение фильтра; значение запроса female пишется в нижнем регистре, ответ FEMALE — в верхнем.

**Предусловия.**

1. В эталонных данных есть персонажи с gender=FEMALE.

**Варианты и фиксированные параметры.**

```json
[
  {
    "variant_id": "default",
    "parameters": {}
  }
]
```

**Запросы и все передаваемые аргументы.**

```json
[
  {
    "method": "GET",
    "path": "/api/characters",
    "path_parameters": {},
    "query": {
      "orderBy": "id",
      "orderByDirection": "asc",
      "page": 1,
      "size": 10,
      "gender": "female"
    },
    "json": null,
    "expected_status": 200
  }
]
```

**Шаги.**

1. Подготовить перечисленные аргументы запроса.
2. Выполнить запрос и проверить HTTP-статус и Content-Type.
3. Проверить перечисленные свойства JSON-ответа.

**Ожидаемый результат.**

1. HTTP 200; PAGE-RESPONSE для page=1, size=10.
2. Список непуст; каждый элемент соответствует CHAR-RESPONSE и имеет gender == "FEMALE".

**Постусловия.** Состояние сервера не изменяется.

**Основания в OpenAPI.**

- `#/paths/~1api~1characters/get/parameters/0/schema`
- `#/components/schemas/CharacterGender`

## TC-011 Фильтрация персонажей по виду

| Поле | Значение |
|---|---|
| case_id | TC-011 |
| case_version | 1.0 |
| origin | new |
| requirement_id | REQ-011 |
| component | characters |
| test_type | positive |
| technique | классы эквивалентности |
| priority | medium |
| automation_file | src/api/tests/test_characters.py |
| automation_function | test_filter_characters_by_species |

**Цель.** Фильтрация персонажей по виду

**Обоснование.** Проверяет второй независимый фильтр и исключает ложный успех на пустом ответе.

**Предусловия.**

1. В эталонных данных есть персонажи с species=ROBOT.

**Варианты и фиксированные параметры.**

```json
[
  {
    "variant_id": "default",
    "parameters": {}
  }
]
```

**Запросы и все передаваемые аргументы.**

```json
[
  {
    "method": "GET",
    "path": "/api/characters",
    "path_parameters": {},
    "query": {
      "orderBy": "id",
      "orderByDirection": "asc",
      "page": 1,
      "size": 10,
      "species": "robot"
    },
    "json": null,
    "expected_status": 200
  }
]
```

**Шаги.**

1. Подготовить перечисленные аргументы запроса.
2. Выполнить запрос и проверить HTTP-статус и Content-Type.
3. Проверить перечисленные свойства JSON-ответа.

**Ожидаемый результат.**

1. HTTP 200; PAGE-RESPONSE для page=1, size=10.
2. Список непуст; каждый элемент соответствует CHAR-RESPONSE и имеет species == "ROBOT".

**Постусловия.** Состояние сервера не изменяется.

**Основания в OpenAPI.**

- `#/paths/~1api~1characters/get/parameters/2/schema`
- `#/components/schemas/CharacterSpecies`

## TC-012 Отклонение номера страницы ниже минимума

| Поле | Значение |
|---|---|
| case_id | TC-012 |
| case_version | 1.0 |
| origin | new |
| requirement_id | REQ-012 |
| component | characters |
| test_type | negative |
| technique | анализ граничных значений |
| priority | high |
| automation_file | src/api/tests/test_characters.py |
| automation_function | test_reject_page_below_minimum |

**Цель.** Отклонение номера страницы ниже минимума

**Обоснование.** Ближайшее недопустимое значение 0 ниже minimum=1.

**Предусловия.**

1. API доступен по BASE_URL; ответ соответствует выбранной версии контракта.

**Варианты и фиксированные параметры.**

```json
[
  {
    "variant_id": "default",
    "parameters": {}
  }
]
```

**Запросы и все передаваемые аргументы.**

```json
[
  {
    "method": "GET",
    "path": "/api/characters",
    "path_parameters": {},
    "query": {
      "orderBy": "id",
      "orderByDirection": "asc",
      "page": 0,
      "size": 50
    },
    "json": null,
    "expected_status": 422
  }
]
```

**Шаги.**

1. Подготовить перечисленные аргументы запроса.
2. Выполнить запрос и проверить HTTP-статус и Content-Type.
3. Проверить перечисленные свойства JSON-ответа.

**Ожидаемый результат.**

1. HTTP 422 и JSON.
2. Проверки VALIDATION-RESPONSE с loc == ["query", "page"].

**Постусловия.** Состояние сервера не изменяется.

**Основания в OpenAPI.**

- `#/paths/~1api~1characters/get/parameters/6/schema`

## TC-013 Отклонение размера страницы выше максимума

| Поле | Значение |
|---|---|
| case_id | TC-013 |
| case_version | 1.0 |
| origin | new |
| requirement_id | REQ-013 |
| component | characters |
| test_type | negative |
| technique | анализ граничных значений |
| priority | high |
| automation_file | src/api/tests/test_characters.py |
| automation_function | test_reject_page_size_above_maximum |

**Цель.** Отклонение размера страницы выше максимума

**Обоснование.** Ближайшее недопустимое значение 101 выше maximum=100.

**Предусловия.**

1. API доступен по BASE_URL; ответ соответствует выбранной версии контракта.

**Варианты и фиксированные параметры.**

```json
[
  {
    "variant_id": "default",
    "parameters": {}
  }
]
```

**Запросы и все передаваемые аргументы.**

```json
[
  {
    "method": "GET",
    "path": "/api/characters",
    "path_parameters": {},
    "query": {
      "orderBy": "id",
      "orderByDirection": "asc",
      "page": 1,
      "size": 101
    },
    "json": null,
    "expected_status": 422
  }
]
```

**Шаги.**

1. Подготовить перечисленные аргументы запроса.
2. Выполнить запрос и проверить HTTP-статус и Content-Type.
3. Проверить перечисленные свойства JSON-ответа.

**Ожидаемый результат.**

1. HTTP 422 и JSON.
2. Проверки VALIDATION-RESPONSE с loc == ["query", "size"].

**Постусловия.** Состояние сервера не изменяется.

**Основания в OpenAPI.**

- `#/paths/~1api~1characters/get/parameters/7/schema`

## TC-014 Отклонение регистрации с некорректным email

| Поле | Значение |
|---|---|
| case_id | TC-014 |
| case_version | 1.0 |
| origin | new |
| requirement_id | REQ-014 |
| component | users |
| test_type | negative |
| technique | классы эквивалентности |
| priority | high |
| automation_file | src/api/tests/test_users.py |
| automation_function | test_reject_user_with_invalid_email |

**Цель.** Отклонение регистрации с некорректным email

**Обоснование.** Проверяется недопустимый класс значений format=email при корректных остальных полях.

**Предусловия.**

1. Сгенерирован уникальный username.
2. Остальные поля соответствуют CreateUserRequest.

**Варианты и фиксированные параметры.**

```json
[
  {
    "variant_id": "default",
    "parameters": {}
  }
]
```

**Запросы и все передаваемые аргументы.**

```json
[
  {
    "method": "POST",
    "path": "/api/users",
    "path_parameters": {},
    "query": {},
    "json": {
      "name": "Practice",
      "surname": "Automation",
      "middleName": "Test",
      "email": "not-an-email",
      "username": "practice_<UUID_USERNAME>",
      "password": "PracticeTest123!",
      "isSubscribed": false
    },
    "expected_status": 422
  }
]
```

**Шаги.**

1. Подготовить перечисленные аргументы запроса.
2. Выполнить запрос и проверить HTTP-статус и Content-Type.
3. Проверить перечисленные свойства JSON-ответа.

**Ожидаемый результат.**

1. HTTP 422 и JSON.
2. Проверки VALIDATION-RESPONSE с loc == ["body", "email"].
3. Отсутствие создания пользователя следует из отклонения запроса; отдельный поиск после 422 в этот кейс не входит.

**Постусловия.** Ожидается отсутствие нового пользователя; непосредственно проверяются статус и ошибка валидации.

**Основания в OpenAPI.**

- `#/paths/~1api~1users/post/responses/422`
- `#/components/schemas/CreateUserRequest/properties/email`

## TC-015 Отклонение регистрации с коротким паролем

| Поле | Значение |
|---|---|
| case_id | TC-015 |
| case_version | 1.0 |
| origin | new |
| requirement_id | REQ-015 |
| component | users |
| test_type | negative |
| technique | анализ граничных значений |
| priority | high |
| automation_file | src/api/tests/test_users.py |
| automation_function | test_reject_user_with_short_password |

**Цель.** Отклонение регистрации с коротким паролем

**Обоснование.** Проверяется ближайшая недопустимая длина 7 символов при корректных остальных полях.

**Предусловия.**

1. Сгенерированы уникальные корректные email и username.
2. Остальные поля соответствуют CreateUserRequest.

**Варианты и фиксированные параметры.**

```json
[
  {
    "variant_id": "default",
    "parameters": {}
  }
]
```

**Запросы и все передаваемые аргументы.**

```json
[
  {
    "method": "POST",
    "path": "/api/users",
    "path_parameters": {},
    "query": {},
    "json": {
      "name": "Practice",
      "surname": "Automation",
      "middleName": "Test",
      "email": "practice_<UUID_EMAIL>@example.com",
      "username": "practice_<UUID_USERNAME>",
      "password": "short12",
      "isSubscribed": false
    },
    "expected_status": 422
  }
]
```

**Шаги.**

1. Подготовить перечисленные аргументы запроса.
2. Выполнить запрос и проверить HTTP-статус и Content-Type.
3. Проверить перечисленные свойства JSON-ответа.

**Ожидаемый результат.**

1. HTTP 422 и JSON.
2. Проверки VALIDATION-RESPONSE с loc == ["body", "password"].
3. Длина отправленного пароля — 7 при minLength=8.
4. Отдельная проверка отсутствия пользователя после 422 в этот кейс не входит.

**Постусловия.** Ожидается отсутствие нового пользователя; непосредственно проверяются статус и ошибка валидации.

**Основания в OpenAPI.**

- `#/paths/~1api~1users/post/responses/422`
- `#/components/schemas/CreateUserRequest/properties/password`
