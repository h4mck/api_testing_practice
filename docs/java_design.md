# Объектно ориентированная реализация на Java

Материал закрывает пункты 16 и 17 плана: проектирование классов, наследования и интерфейсов и реализацию согласованного решения средствами ООП. Java-версия находится в `java/`; исходный процедурный вариант Python сохранён в `src/api/`.

Разработано 15 логических API-сценариев, соответствующих TC-001 … TC-015 общего каталога. У TC-001 два варианта fry и bender, поэтому JUnit выполняет 16 тестов. Набор выбран JUnit Launcher явно; диагностические классы не смешиваются с API-набором.

## Структура классов

```mermaid
classDiagram
    class ApiClient {
        <<abstract>>
        -HttpClient client
        -URI base
        -Duration timeout
        #send(method, path, query, body) ApiResponse
    }
    ApiClient <|-- CharactersClient
    ApiClient <|-- UsersClient
    ApiClient <|-- RandomClient
    class CharactersClient {
        +byId(id) ApiResponse
        +list(overrides) ApiResponse
    }
    class UsersClient {
        +create(data) ApiResponse
        +search(username) ApiResponse
    }
    class RandomClient {
        +character() ApiResponse
    }
    class ResultsRepository {
        <<interface>>
        +save(document) boolean
    }
    ResultsRepository <|.. JsonResultsRepository
    ResultsRepository <|.. PostgresResultsRepository
    AuditSession ..> ResultsRepository : persists through contract
    AuditSession *-- TestRun
    AuditSession *-- TestResult
    TestRun *-- RunClock
    TestResult ..> CaseDefinition : initialized from
    TestResult ..> TestRun : uses run clock
    BaseApiCases <|-- FuturamaApiCases
    BaseApiCases --> CharactersClient
    BaseApiCases --> UsersClient
    BaseApiCases --> RandomClient
    Runner --> RunListener
    RunListener --> AuditSession
    AuditExtension --> AuditSession
```

| Класс или интерфейс | Ответственность |
|---|---|
| ApiClient | Общая отправка HTTP-запроса, тайм-аут, кодирование query, сбор обмена и маскирование структурированных данных |
| CharactersClient, UsersClient, RandomClient | Операции конкретных REST-ресурсов; корректные имена и значения аргументов |
| ApiResponse | Типизированный контейнер статуса, media type и разобранного JSON |
| Checks | Общие содержательные проверки контракта и поведения; нарушение порождает AssertionError |
| CaseDefinition | Идентификатор, версия и определение кейса из общего каталога |
| TestRun | Метаданные и итог сессии; общая временная шкала RunClock |
| TestResult | Состояние одного варианта кейса, фазы, длительности, ошибка и HTTP-обмены |
| AuditSession | Каталог, результаты и итоговый документ; выбор хранилищ через интерфейс |
| ResultsRepository | Общий контракт сохранения документа; true при новой записи, false при уже импортированном идентичном прогоне в БД |
| JsonResultsRepository | Маскирование и атомарная запись файла |
| PostgresResultsRepository | PreparedStatement, вызов функции импорта, commit/rollback и закрытие соединения |
| BaseApiCases | Создание и закрытие HTTP-клиента, предоставление ресурсных клиентов и уникальных тестовых данных |
| FuturamaApiCases | Реализация проверяемых сценариев |
| RunListener, AuditExtension | Связь JUnit с предметной моделью результатов, включая ошибки подготовки и завершения |

## Применение принципов ООП

**Инкапсуляция.** Настройки HTTP и обработка запроса сосредоточены в ApiClient. TestResult управляет переходами фаз и итоговым статусом. JDBC-соединение и SQL не появляются в тестовых методах. Поля состояния закрыты; методы предоставляют операции, необходимые вызывающему коду. Для сериализации используется JSON, поэтому внутренняя модель не является полностью неизменяемой; изменение результата ограничено временем его выполнения.

**Наследование.** Ресурсные клиенты наследуют общую реализацию запроса. Различающиеся операции остаются в наследниках. FuturamaApiCases наследует единый жизненный цикл из BaseApiCases. Это две небольшие иерархии с общей практической ответственностью, без искусственных промежуточных классов.

**Полиморфизм.** AuditSession работает с ResultsRepository и не выбирает SQL или файловые операции условием внутри каждого теста. Файловая и JDBC-реализации подставляются через общий контракт. Если БД настроена, сначала сохраняется JSON, затем тот же документ отправляется в PostgreSQL. При сбое БД сохраняется восстановимый файл и возвращается ненулевой код.

**Композиция.** Сессия объединяет прогон и выполнения; прогон владеет монотонными часами. Клиент использует стандартный Java HttpClient. Установка и закрытие общих ресурсов выполняются один раз на тест, аналогично Python-фикстуре.

## Связь с каталогом

| case_id | Java-метод в FuturamaApiCases | Вариант |
|---|---|---|
| TC-001 | existingCharacter | fry, bender |
| TC-002 | missingCharacter | default |
| TC-003 | defaultPage | default |
| TC-004 | randomCharacter | default |
| TC-005 | createAndFindUser | default |
| TC-006 | nonIntegerId | default |
| TC-007 | minimumPageSize | default |
| TC-008 | secondPage | default |
| TC-009 | descendingOrder | default |
| TC-010 | genderFilter | default |
| TC-011 | speciesFilter | default |
| TC-012 | invalidPage | default |
| TC-013 | invalidSize | default |
| TC-014 | invalidEmail | default |
| TC-015 | shortPassword | default |

Аннотация CaseId связывает метод с независимым от языка ID. Имена Java-методов могут отличаться от Python-функций: сопоставление выполняется по case_id, case_version, variant_id и attempt.

## Жизненный цикл и временные метки

RunListener получает события JUnit Platform и создаёт/завершает TestResult. AuditExtension отделяет setup, call и teardown и обрабатывает исключения методов жизненного цикла. Падение утверждения получает FAILED; необработанное исключение и ошибка подготовки/освобождения ресурсов — ERROR; отмена по предположению — SKIPPED. Ошибка teardown имеет приоритет над успешным телом теста. Контейнерная ошибка JUnit или неполный набор не может дать успешный общий результат.

RunClock фиксирует UTC-начало и прибавляет System.nanoTime-дельту. Коррекция системных часов после старта не меняет порядок временных меток. Длительности фаз также рассчитываются монотонным таймером. Правило введено после реального отказа CHECK-ограничения при обратном сдвиге часов Docker.

Текущая реализация рассчитана на последовательный запуск. Контекст выполнения хранится в ThreadLocal; HTTP-аудит связан с текущим TestResult. Параллелизм, автоматические повторы, произвольные внешние расширения JUnit и отключённые через @Disabled кейсы требуют отдельного расширения сборщика. Эти режимы в проверенном наборе не используются.

## Средства и запуск

Используются JDK 21, Maven 3.9.9, JUnit Jupiter 5.11.4, Jackson 2.18.2, PostgreSQL JDBC 42.7.5. Компилятор настроен на `-Xlint:all -Werror`. Версии задаются в `java/pom.xml`.

```powershell
docker compose build java-tests
docker compose up -d --wait db
docker compose run --rm java-tests
```

Полный воспроизводимый сценарий обеих реализаций: `scripts/run_docker_checks.ps1`. Для обычного JUnit/Surefire-набора качества используется Maven verify; API-набор запускается Runner отдельно. Отчёты хранятся в artifacts/java.

Основания: [руководство JUnit](https://docs.junit.org/current/user-guide/), [Java 21 HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html). В сборке закреплены перечисленные версии, а не автоматически выбираемые последние выпуски.
