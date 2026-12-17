"""Тесты gate-валидатора agents/tools/validate_artifact.py на золотых фикстурах.

Валидные фикстуры обязаны проходить схему, невалидные — отклоняться. Ловит
«дрейф схем»: рассинхрон agents/tools/schemas/ с тем, что пишут агенты.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FIXTURES = os.path.join(ROOT, "agents", "tests", "fixtures")
SCHEMAS = os.path.join(ROOT, "agents", "tools", "schemas")

CASES = [
    ("checklist_valid.json", "checklist.schema.json", 0),
    ("checklist_invalid.json", "checklist.schema.json", 1),
    ("analysis_valid.json", "analysis.schema.json", 0),
    ("analysis_invalid.json", "analysis.schema.json", 1),
]


def test_validate_artifact(artifact, schema, expected_code):
    result = subprocess.run(
        [sys.executable, os.path.join(ROOT, "agents", "tools", "validate_artifact.py"),
         os.path.join(FIXTURES, artifact), "--schema", os.path.join(SCHEMAS, schema)],
        check=False, capture_output=True, text=True, cwd=ROOT, timeout=30,
    )
    assert result.returncode == expected_code, result.stdout + result.stderr


def pytest_generate_tests(metafunc):
    if "artifact" in metafunc.fixturenames:
        metafunc.parametrize(
            "artifact,schema,expected_code",
            CASES,
            ids=[f"{artifact}-{'ok' if code == 0 else 'reject'}" for artifact, _, code in CASES],
        )
