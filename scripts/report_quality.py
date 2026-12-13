"""Derive a quality summary from coverage and actual test reports."""

import json
from pathlib import Path
import xml.etree.ElementTree as ET


def report():
    output = Path("/artifacts") if Path("/artifacts").exists() else Path("artifacts")
    python = ET.parse(output / "python/coverage.xml").getroot()
    counts = {"lines": 0, "covered_lines": 0, "branches": 0, "covered_branches": 0}
    for source in python.findall(".//class"):
        if "/tests/" in "/" + source.get("filename", ""):
            continue
        for line in source.findall("./lines/line"):
            counts["lines"] += 1
            counts["covered_lines"] += int(int(line.get("hits")) > 0)
            if line.get("condition-coverage"):
                covered, total = map(int, line.get("condition-coverage").split("(")[1].split(")")[0].split("/"))
                counts["branches"] += total
                counts["covered_branches"] += covered
    java = ET.parse(output / "java/quality/jacoco/jacoco.xml").getroot()
    counters = {entry.get("type"): {key: int(entry.get(key)) for key in ("missed", "covered")} for entry in java.findall("counter")}
    python_units = next(ET.parse(output / "python/quality.xml").getroot().iter("testsuite"))
    java_units = [ET.parse(path).getroot() for path in (output / "java/quality").glob("TEST-*.xml")]
    assert int(python_units.get("failures")) == int(python_units.get("errors")) == 0
    assert all(int(suite.get("failures")) == int(suite.get("errors")) == int(suite.get("skipped")) == 0 for suite in java_units)
    payload = {
        "python_infrastructure_tests": int(python_units.get("tests")),
        "java_infrastructure_tests": sum(int(suite.get("tests")) for suite in java_units),
        "python_without_api_test_modules": counts, "java_main_counters": counters,
    }
    (output / "quality.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    java_lines = counters["LINE"]["covered"] + counters["LINE"]["missed"]
    java_branches = counters["BRANCH"]["covered"] + counters["BRANCH"]["missed"]
    lines = ["# Измеренное качество кода", "", "| Область | Покрытые строки | Покрытые ветви |", "|---|---|---|",
             f"| Python без модулей API-тестов | {counts['covered_lines']}/{counts['lines']} ({counts['covered_lines']/counts['lines']:.1%}) | {counts['covered_branches']}/{counts['branches']} ({counts['covered_branches']/counts['branches']:.1%}) |",
             f"| Java main classes | {counters['LINE']['covered']}/{java_lines} ({counters['LINE']['covered']/java_lines:.1%}) | {counters['BRANCH']['covered']}/{java_branches} ({counters['BRANCH']['covered']/java_branches:.1%}) |", "",
             f"Проверки инфраструктуры: Python — {payload['python_infrastructure_tests']}, Java — {payload['java_infrastructure_tests']}; ошибок и пропусков нет.", "",
             "Python: покрытие измерено coverage.py после API- и инфраструктурных проверок. Java: JaCoCo объединил инструментированные API- и unit/integration-прогоны; отчёт относится к main classes, без тестовых классов и адаптеров JUnit из src/test.", "",
             "Это покрытие авторского кода, а не исходников внешнего Futurama API. Инструменты и области измерения различаются; проценты нельзя использовать как рейтинг языков. Полное покрытие строк не означает полного покрытия условий или отсутствия дефектов.", ""]
    (output / "quality.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))


if __name__ == "__main__":
    report()
