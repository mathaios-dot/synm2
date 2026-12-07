"""Fetching, change detection and LLM extraction for the SYNM pipeline."""
import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent


def load_config(path: Path | None = None) -> dict:
    return tomllib.loads((path or HERE / "config.toml").read_text(encoding="utf-8"))


def load_labels() -> dict:
    return json.loads((HERE / "labels.json").read_text(encoding="utf-8"))
