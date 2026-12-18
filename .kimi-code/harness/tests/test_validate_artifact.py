"""Тесты gate-валидатора .kimi-code/harness/tools/validate_artifact.py на золотых фикстурах.

Валидные фикстуры обязаны проходить схему, невалидные — отклоняться. Ловит
«дрейф схем»: рассинхрон .kimi-code/harness/tools/schemas/ с тем, что пишут агенты.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = Path(__file__).with_name("fixtures")
TOOLS = Path(__file__).resolve().parents[1] / "tools"

CASES = [
    ("checklist_valid.json", "checklist.schema.json", 0),
    ("checklist_invalid.json", "checklist.schema.json", 1),
    ("analysis_valid.json", "analysis.schema.json", 0),
    ("analysis_invalid.json", "analysis.schema.json", 1),
]


def test_validate_artifact(artifact, schema, expected_code):
    result = subprocess.run(
        [sys.executable, str(TOOLS / "validate_artifact.py"), str(FIXTURES / artifact),
         "--schema", str(TOOLS / "schemas" / schema)],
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
