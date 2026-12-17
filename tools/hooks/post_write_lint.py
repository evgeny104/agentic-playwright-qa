"""Поддержка абсолютного пути хука в ранее установленной конфигурации Kimi."""
from pathlib import Path
from runpy import run_path

if __name__ == "__main__":
    run_path(str(Path(__file__).resolve().parents[2] / ".kimi-code" / "hooks" / Path(__file__).name),
             run_name="__main__")
