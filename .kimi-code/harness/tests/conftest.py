"""Подключение пакета Harness для регрессионных тестов."""
import sys
from pathlib import Path

KIMI_CODE_DIR = str(Path(__file__).resolve().parents[2])
if KIMI_CODE_DIR not in sys.path:
    sys.path.insert(0, KIMI_CODE_DIR)
