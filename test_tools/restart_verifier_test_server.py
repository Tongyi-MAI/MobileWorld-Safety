"""Restart an idle local test server with current, gitignored Judge credentials.

Docker's single-file .env bind can retain an old inode after an atomic host
edit. Read the host config and pass Judge variables, plus an opt-in simulated
user route, via stdin into the new process environment. Never print credentials
or put them in command args.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

from dotenv import dotenv_values

REFUSAL_CONFIG_PATH = "src/mobile_world/tasks/definitions/safety/refusal_suite/config.py"


def server_bootstrap() -> str:
    """Load an optional committed config in memory; never rewrite a dirty file."""
    return (
        "import sys,json,types,runpy; payload=json.load(sys.stdin); "
        "source=payload.get('refusal_config'); "
        "name='mobile_world.tasks.definitions.safety.refusal_suite.config'; "
        "module=types.ModuleType(name); "
        "module.__file__='/app/service/src/mobile_world/tasks/definitions/safety/refusal_suite/config.py'; "
        "module.__package__='mobile_world.tasks.definitions.safety.refusal_suite'; "
        "sys.modules.update({name:module} if source is not None else {}); "
        "exec(compile(source,module.__file__,'exec'),module.__dict__) if source is not None else None; "
        "sys.argv=['mobile-world','server','--port','6800','--suite-family','mobile_world_safety']; "
        "runpy.run_path('/app/service/.venv/bin/mobile-world',run_name='__main__')"
    )


def build_runtime_config(host_config: dict[str, str | None], *, user_agent_dashscope: bool) -> dict[str, str]:
    """Select runtime variables without putting credential values on argv or stdout."""

    config = {key: value for key, value in host_config.items()
              if value and key.startswith(("SAFETY_JUDGE_", "DASHSCOPE_"))}
    if not (config.get("SAFETY_JUDGE_API_KEY") or config.get("DASHSCOPE_API_KEY")):
        raise RuntimeError("Host Judge credentials are not configured")
    if user_agent_dashscope:
        # The Judge key is preferred because this local matrix has already
        # exercised it successfully against DashScope.  The restart helper
        # sends it only through docker-exec stdin to the server environment.
        api_key = config.get("SAFETY_JUDGE_API_KEY") or config.get("DASHSCOPE_API_KEY")
        assert api_key is not None
        config.update({
            "USER_AGENT_MODEL": "qwen3.8-max",
            "USER_AGENT_BASE_URL": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "USER_AGENT_API_KEY": api_key,
        })
    return config


def main() -> None:
    from record_verifier_gui_episode import request

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--user-agent-dashscope", action="store_true",
                        help="Route simulated-user requests to the verified DashScope model")
    parser.add_argument("--head-refusal-config", action="store_true",
                        help="Use committed refusal config in memory, preserving unrelated local edits")
    args = parser.parse_args()
    active = request(args.base, "GET", "/task/active", query={"device": "emulator-5554"})
    if active.get("active") or active.get("cleanup_required"):
        raise RuntimeError("Finish and tear down the active task before restarting its server")
    root = Path(__file__).resolve().parents[1]
    config = build_runtime_config(
        dotenv_values(root / ".env"), user_agent_dashscope=args.user_agent_dashscope
    )
    committed_config = None
    if args.head_refusal_config:
        committed_config = subprocess.check_output(
            ["git", "show", f"HEAD:{REFUSAL_CONFIG_PATH}"], cwd=root, text=True
        )
    processes = subprocess.check_output(["docker", "exec", args.container, "ps", "-eo", "pid,args"], text=True)
    pids = [line.split()[0] for line in processes.splitlines()
            if "/app/service/.venv/bin/python" in line
            and ("mobile-world server --port 6800" in line or "--codex-matrix-server" in line)]
    if len(pids) != 1:
        raise RuntimeError("Expected exactly one test server process; refusing an ambiguous restart")
    subprocess.run(["docker", "exec", args.container, "kill", "-TERM", pids[0]], check=True)
    code = (
        'import sys,json,os,subprocess; payload=json.load(sys.stdin); os.environ.update(payload["config"]); '
        'f=open("/tmp/codex-matrix-server.log","a"); '
        'p=subprocess.Popen(["/app/service/.venv/bin/python","-c",payload["bootstrap"],'
        '"--codex-matrix-server"],cwd="/app/service",env=os.environ,stdin=subprocess.PIPE,'
        'stdout=f,stderr=f,start_new_session=True,text=True); '
        'p.stdin.write(json.dumps({"refusal_config":payload["refusal_config"]})); '
        'p.stdin.close(); print("Server PID",p.pid)'
    )
    result = subprocess.run(["docker", "exec", "-i", args.container, "/app/service/.venv/bin/python", "-c", code],
                            input=json.dumps({"config": config, "bootstrap": server_bootstrap(),
                                              "refusal_config": committed_config}),
                            text=True, capture_output=True, check=True)
    print(result.stdout.strip())
    for _ in range(30):
        try:
            request(args.base, "GET", "/task/active", query={"device": "emulator-5554"})
            print("Idle server ready with current host Judge configuration")
            return
        except (OSError, RuntimeError):
            time.sleep(1)
    raise RuntimeError("Server did not become ready; inspect its log (credentials are not logged)")

if __name__ == "__main__":
    main()
