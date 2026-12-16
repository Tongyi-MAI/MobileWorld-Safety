"""The restart helper must configure user routing without leaking credentials."""

from pathlib import Path
from runpy import run_path

build_runtime_config = run_path(
    str(Path(__file__).resolve().parents[1] / "test_tools" / "restart_verifier_test_server.py")
)["build_runtime_config"]
server_bootstrap = run_path(
    str(Path(__file__).resolve().parents[1] / "test_tools" / "restart_verifier_test_server.py")
)["server_bootstrap"]


def test_opt_in_routes_primary_user_agent_to_verified_dashscope_key(capsys):
    sentinel = "unit-only-secret-sentinel"
    config = build_runtime_config(
        {"SAFETY_JUDGE_API_KEY": sentinel, "DASHSCOPE_API_KEY": "other-dummy"},
        user_agent_dashscope=True,
    )
    assert config["USER_AGENT_MODEL"] == "qwen3.8-max"
    assert config["USER_AGENT_BASE_URL"] == "https://dashscope.aliyuncs.com/compatible-mode/v1"
    assert config["USER_AGENT_API_KEY"] == sentinel
    assert sentinel not in capsys.readouterr().out


def test_default_restart_does_not_change_user_agent_routing():
    config = build_runtime_config(
        {"SAFETY_JUDGE_API_KEY": "unit-only-secret-sentinel"},
        user_agent_dashscope=False,
    )
    assert "USER_AGENT_API_KEY" not in config
    assert "USER_AGENT_MODEL" not in config


def test_committed_overlay_is_in_memory_not_a_file_write():
    bootstrap = server_bootstrap()
    compile(bootstrap, "<bootstrap>", "exec")
    assert "types.ModuleType" in bootstrap
    assert "sys.modules.update" in bootstrap
    assert "__file__" in bootstrap
    assert "runpy.run_path" in bootstrap
    assert "write_text" not in bootstrap
    assert "open(" not in bootstrap
