"""Generate the human-readable catalogue from its database-ready JSON source."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

INTRO = """# Каталог тестовых сценариев Futurama API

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

"""


def numbered(values):
    return "\n".join(f"{number}. {value}" for number, value in enumerate(values, 1))


def generate():
    catalogue = json.loads((ROOT / "docs/test_cases.json").read_text(encoding="utf-8"))
    cases = catalogue["cases"]
    lines = [INTRO]
    lines += ["| ID | Название | Происхождение | Вид |", "|---|---|---|---|"]
    for case in cases:
        lines.append(f"| {case['case_id']} | {case['title']} | {case['origin']} | {case['test_type']} |")
    source = catalogue["source"]
    lines += ["", f"Версия API: `{source['api_version']}`. Версия каталога: `{catalogue['catalogue_version']}`.",
              "", f"SHA-256 снимка OpenAPI: `{source['sha256']}`.", ""]
    for case in cases:
        lines += [f"## {case['case_id']} {case['title']}", "", "| Поле | Значение |", "|---|---|"]
        for key in ("case_id", "case_version", "origin", "requirement_id", "component", "test_type", "technique", "priority", "automation_file", "automation_function"):
            lines.append(f"| {key} | {case[key]} |")
        lines += ["", f"**Цель.** {case['objective']}", "", f"**Обоснование.** {case['rationale']}",
                  "", "**Предусловия.**", "", numbered(case["preconditions"]),
                  "", "**Варианты и фиксированные параметры.**", "", "```json",
                  json.dumps(case["variants"], ensure_ascii=False, indent=2), "```",
                  "", "**Запросы и все передаваемые аргументы.**", "", "```json",
                  json.dumps(case["requests"], ensure_ascii=False, indent=2), "```",
                  "", "**Шаги.**", "", numbered(case["steps"]),
                  "", "**Ожидаемый результат.**", "", numbered(case["expected_result"]),
                  "", f"**Постусловия.** {case['postconditions']}", "", "**Основания в OpenAPI.**", ""]
        lines += [f"- `{reference}`" for reference in case["spec_refs"]]
        lines.append("")
    target = ROOT / "docs/test_cases.md"
    target.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print(f"Generated {target}: {len(cases)} cases")


if __name__ == "__main__":
    generate()
