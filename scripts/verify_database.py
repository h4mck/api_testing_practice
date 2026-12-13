"""Compare the two actual API runs using PostgreSQL as the source of truth."""

import json
import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row


def normalized_requests(case_id, requests):
    normalized = []
    for exchange in requests:
        request = {key: exchange[key] for key in ("method", "path", "query", "json", "status_code")}
        request = json.loads(json.dumps(request))
        if request["json"]:
            request["json"]["username"] = "<UUID_USERNAME>"
            if case_id != "TC-014":
                request["json"]["email"] = "<UUID_EMAIL>"
        if case_id == "TC-005" and "query" in request["query"]:
            request["query"]["query"] = "<UUID_USERNAME>"
        normalized.append(request)
    return normalized


def verify():
    comparison_id = os.environ["COMPARISON_ID"]
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as connection:
        summaries = connection.execute(
            "SELECT * FROM audit.run_summary WHERE comparison_id = %s AND kind = 'api' ORDER BY implementation",
            (comparison_id,),
        ).fetchall()
        assert len(summaries) == 2, "Expected exactly one Python run and one Java run in this comparison group"
        assert {row["implementation"] for row in summaries} == {"python-procedural", "java-oop"}
        rows = connection.execute(
            "SELECT * FROM audit.case_history WHERE comparison_id = %s AND kind = 'api' ORDER BY case_id, variant_id",
            (comparison_id,),
        ).fetchall()
        metadata = connection.execute(
            "SELECT implementation, framework, framework_version, runtime_version, base_url, timeout_seconds FROM audit.test_runs WHERE comparison_id = %s AND kind = 'api'",
            (comparison_id,),
        ).fetchall()
        indexes = connection.execute("SELECT indexname FROM pg_indexes WHERE schemaname = 'audit' ORDER BY indexname").fetchall()
    for run in summaries:
        assert (run["total"], run["unique_cases"], run["passed"], run["failed"], run["errors"], run["skipped"]) == (16, 15, 16, 0, 0, 0), run
        assert run["status"] == "PASSED"
    by_language = {
        language: {(row["case_id"], row["variant_id"]): row for row in rows if row["implementation"] == language}
        for language in ("python-procedural", "java-oop")
    }
    assert by_language["python-procedural"].keys() == by_language["java-oop"].keys()
    pairs = []
    for key, python in by_language["python-procedural"].items():
        java = by_language["java-oop"][key]
        assert python["status"] == java["status"] == "PASSED"
        assert python["parameters"] == java["parameters"]
        assert normalized_requests(key[0], python["requests"]) == normalized_requests(key[0], java["requests"]), key
        pairs.append({"case_id": key[0], "variant_id": key[1], "python_status": python["status"], "java_status": java["status"],
                      "python_ms": float(python["duration_ms"]), "java_ms": float(java["duration_ms"])})
    for language in by_language:
        assert sum(len(row["requests"]) for row in by_language[language].values()) == 18
    output = Path("/artifacts")
    if not output.exists():
        output = Path("artifacts")
    report = {"comparison_id": comparison_id, "summaries": summaries, "metadata": metadata, "pairs": pairs, "indexes": indexes}
    (output / "comparison.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    lines = ["# Результаты сравнения в Docker", "", f"Группа сравнения: `{comparison_id}`.", "",
             "Источник чисел — реальные записи PostgreSQL. Для каждой реализации подтверждены 15 кейсов, 16 успешных выполнений и 18 HTTP-обменов.", "",
             "После замены сгенерированных UUID на одинаковые обозначения совпали методы, пути, query/JSON-аргументы и HTTP-статусы всех обменов. Случайные персонажи и служебные даты не сравнивались на полное равенство; их контракт проверен каждым тестом отдельно.", "",
             "| Кейс | Вариант | Python | Java | Python, мс | Java, мс |", "|---|---|---|---|---:|---:|"]
    for pair in pairs:
        lines.append(f"| {pair['case_id']} | {pair['variant_id']} | PASSED | PASSED | {pair['python_ms']:.3f} | {pair['java_ms']:.3f} |")
    lines += ["", "| Реализация | Среда | Версия | Сумма длительностей тестов, мс |", "|---|---|---|---:|"]
    for run in summaries:
        environment = next(item for item in metadata if item["implementation"] == run["implementation"])
        lines.append(f"| {run['implementation']} | {environment['framework']} {environment['framework_version']} | {environment['runtime_version']} | {run['test_duration_ms']} |")
    lines += ["", "Измерения включают сеть и жизненный цикл тестов. Один последовательный прогон на внешнем API характеризует эти реализации в этих условиях; он не доказывает превосходства языка или парадигмы по производительности.", ""]
    (output / "comparison.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Database comparison verified: {len(pairs)} matching executions, 18 matching HTTP exchanges per implementation.")


if __name__ == "__main__":
    verify()
