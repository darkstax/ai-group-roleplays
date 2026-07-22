import importlib.util
import tarfile
from pathlib import Path


TOOL_PATH = Path(__file__).parents[2] / "tools" / "container_smoke.py"
SPEC = importlib.util.spec_from_file_location("container_smoke_tool", TOOL_PATH)
assert SPEC and SPEC.loader
container_smoke = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(container_smoke)


def test_container_smoke_defaults_are_isolated():
    args = container_smoke.build_parser().parse_args([])

    assert args.image == "ai-group-roleplays:container-smoke"
    assert args.skip_build is False
    assert args.keep is False
    assert args.timeout == 30.0


def test_container_smoke_resource_names_are_unique_and_scoped():
    first = container_smoke.resource_names()
    second = container_smoke.resource_names()

    assert first != second
    assert all(name.startswith("codex-ai-group-smoke-") for name in first)
    assert all(name.startswith("codex-ai-group-smoke-") for name in second)


def test_container_smoke_archive_contains_minimal_hot_release(tmp_path):
    archive_path = tmp_path / "frontend.tar.gz"

    container_smoke.make_archive(archive_path)

    with tarfile.open(archive_path, "r:gz") as archive:
        members = {member.name: archive.extractfile(member).read() for member in archive}
    assert members == {
        "index.html": b"<main>container-hot-release</main>",
        "assets/smoke.js": b"container-hot",
    }
