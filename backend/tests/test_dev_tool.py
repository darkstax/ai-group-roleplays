import argparse

import pytest

from tools import dev


def test_port_number_rejects_out_of_range_values():
    with pytest.raises(argparse.ArgumentTypeError):
        dev.port_number("0")
    with pytest.raises(argparse.ArgumentTypeError):
        dev.port_number("65536")
    assert dev.port_number("5173") == 5173


def test_parse_args_supports_independent_frontend_mode():
    args = dev.parse_args([
        "--frontend-only",
        "--frontend-port",
        "4173",
        "--api-target",
        "http://127.0.0.1:9000",
    ])

    assert args.frontend_only is True
    assert args.backend_only is False
    assert args.frontend_port == 4173
    assert args.api_target == "http://127.0.0.1:9000"


def test_parse_args_rejects_frontend_options_in_backend_only_mode():
    with pytest.raises(SystemExit):
        dev.parse_args(["--backend-only", "--install"])
    with pytest.raises(SystemExit):
        dev.parse_args(["--backend-only", "--api-target", "http://127.0.0.1:9000"])


def test_backend_command_enables_reload_by_default():
    args = dev.parse_args(["--backend-port", "8001"])

    command = dev.build_backend_command("uv", args)

    assert command[:6] == [
        "uv",
        "run",
        "--with-requirements",
        "requirements.txt",
        "uvicorn",
        "app.main:app",
    ]
    assert "--reload" in command
    assert command[-2:] == ["--port", "8001"]


def test_backend_command_can_disable_reload():
    args = dev.parse_args(["--no-backend-reload"])

    assert "--reload" not in dev.build_backend_command("uv", args)


def test_frontend_command_uses_strict_port_and_custom_proxy():
    args = dev.parse_args([
        "--frontend-only",
        "--frontend-port",
        "4173",
        "--api-target",
        "http://127.0.0.1:9000",
    ])

    command = dev.build_frontend_command("npm", args)
    environment = dev.frontend_environment(args)

    assert command[-5:] == ["--host", "127.0.0.1", "--port", "4173", "--strictPort"]
    assert environment["VITE_API_PROXY_TARGET"] == "http://127.0.0.1:9000"


def test_occupied_port_has_actionable_error(monkeypatch):
    monkeypatch.setattr(dev, "port_is_available", lambda _host, _port: False)

    with pytest.raises(SystemExit, match=r"--frontend-port"):
        dev.ensure_port_available("Frontend", "127.0.0.1", 5173, "--frontend-port")


def test_frontend_only_main_does_not_require_backend_runtime(monkeypatch):
    args = dev.parse_args(["--frontend-only", "--frontend-port", "4173"])
    required_commands: list[str] = []
    popen_calls: list[tuple[list[str], dict]] = []

    class ExitedProcess:
        def poll(self):
            return 7

        def terminate(self):
            raise AssertionError("finished process must not be terminated")

        def wait(self, timeout=None):
            return 7

        def kill(self):
            raise AssertionError("finished process must not be killed")

    def fake_require_command(name: str):
        required_commands.append(name)
        return name

    def fake_popen(command, **kwargs):
        popen_calls.append((command, kwargs))
        return ExitedProcess()

    monkeypatch.setattr(dev, "parse_args", lambda: args)
    monkeypatch.setattr(dev, "require_command", fake_require_command)
    monkeypatch.setattr(dev, "ensure_port_available", lambda *_args: None)
    monkeypatch.setattr(dev.subprocess, "Popen", fake_popen)

    assert dev.main() == 7
    assert required_commands == ["npm"]
    assert len(popen_calls) == 1
    assert popen_calls[0][0][-1] == "--strictPort"
    assert popen_calls[0][1]["cwd"] == dev.ROOT / "frontend"