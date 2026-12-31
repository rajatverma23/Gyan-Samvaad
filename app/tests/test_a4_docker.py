"""A4: the backend's Dockerfile and compose file must point at things that exist."""

import json
import re
from pathlib import Path

import yaml

BACKEND = Path(__file__).resolve().parents[1] / "yoga_models" / "yoga_rag_app_no_mongo_ii_eng_hin_latest"


def compose():
    return yaml.safe_load((BACKEND / "docker-compose.yml").read_text())


def test_cmd_starts_an_existing_module():
    command = json.loads(re.search(r"^CMD (\[.*\])$", (BACKEND / "Dockerfile").read_text(), re.M)[1])
    module, attribute = command[1].split(":")
    source = BACKEND / f"{module}.py"
    assert source.exists(), f"CMD starts {command[1]}, but {source.name} does not exist"
    assert re.search(rf"^{attribute} = FastAPI\(", source.read_text(), re.M)


def test_services_use_only_defined_networks():
    config = compose()
    defined = set(config.get("networks") or {}) | {"default"}
    for name, service in config["services"].items():
        assert set(service.get("networks") or []) <= defined, name


def test_models_are_cached_in_the_host_hugging_face_cache():
    app = compose()["services"]["app"]
    mounts = dict(reversed(volume.rsplit(":", 1)) for volume in app["volumes"])
    environment = dict(item.split("=", 1) for item in app["environment"])
    assert mounts[environment.get("HF_HOME")] == "${HF_HOME:-${HOME}/.cache/huggingface}"
    assert app["user"] == "${PUID:-1003}:${PGID:-1003}"


def test_torch_is_built_for_cuda_12():
    dockerfile = (BACKEND / "Dockerfile").read_text()
    torch = re.search(r"^RUN pip install .*torch==\S+ --index-url \S+/cu12\d$", dockerfile, re.M)
    assert torch and torch.start() < dockerfile.index("-r requirements.txt")
