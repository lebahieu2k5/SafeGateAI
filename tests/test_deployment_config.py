from pathlib import Path

import yaml


def test_local_api_deployment_keeps_inputs_out_of_the_image() -> None:
    root = Path(__file__).resolve().parents[1]
    compose = yaml.safe_load((root / "docker-compose.yml").read_text(encoding="utf-8"))
    assert compose["services"]["api"]["ports"] == ["127.0.0.1:8000:8000"]
    dockerfile = (root / "docker/Dockerfile").read_text(encoding="utf-8")
    assert "COPY data" not in dockerfile
    ignored = (root / ".dockerignore").read_text(encoding="utf-8").splitlines()
    assert {"data/", "models/", ".env", ".git/", ".venv/"} <= set(ignored)
