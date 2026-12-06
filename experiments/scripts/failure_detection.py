from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import time
from urllib.error import URLError
from urllib.request import urlopen

from experiments.scripts.common import ApiClient, ConfigError, duration_ms, load_config, new_run_id, preflight, utc_now, write_csv


AUTHORIZATION = "ALLOW_ISOLATED_NODE_STOP"
FIELDS = ["run_id", "experiment_id", "node_id", "dry_run", "command_started_at",
          "command_finished_at", "unavailable_confirmed_at", "first_heartbeat_failed_at",
          "down_observed_at", "health_changed_at", "detection_ms", "poll_interval_ms",
          "observation_uncertainty_ms", "error"]


def execute_or_plan(command: list[str], *, execute: bool, authorization: str | None) -> bool:
    if not execute:
        print("DRY-RUN:", json.dumps(command))
        return False
    if authorization != AUTHORIZATION:
        raise ConfigError(f"La ejecución real requiere --authorization {AUTHORIZATION}.")
    subprocess.run(command, check=True)
    return True


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--experiment-id", required=True)
    parser.add_argument("--node", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--authorization")
    parser.add_argument("--max-wait-seconds", type=float, default=60)
    args = parser.parse_args()
    config = load_config(args.config)
    if args.node == "node-agro" and args.execute:
        raise ConfigError("La inyección real sobre node-agro está bloqueada porque comparte host con PostgreSQL.")
    command = config.stop_commands.get(args.node)
    if not command:
        raise ConfigError("No existe un comando de detención autorizado para ese nodo.")
    row = {"run_id": new_run_id(), "experiment_id": args.experiment_id, "node_id": args.node,
           "dry_run": not args.execute, "first_heartbeat_failed_at": "",
           "poll_interval_ms": config.poll_interval_seconds * 1000,
           "observation_uncertainty_ms": config.poll_interval_seconds * 1000, "error": ""}
    if not args.execute:
        execute_or_plan(command, execute=False, authorization=None)
        row.update(command_started_at="", command_finished_at="", unavailable_confirmed_at="",
                   down_observed_at="", health_changed_at="", detection_ms="")
        write_csv(args.output, FIELDS, [row]); return
    client = ApiClient(config); preflight(client); client.login()
    started_ns = time.perf_counter_ns(); row["command_started_at"] = utc_now()
    execute_or_plan(command, execute=True, authorization=args.authorization)
    row["command_finished_at"] = utc_now()
    deadline = time.monotonic() + args.max_wait_seconds
    unavailable = None
    while time.monotonic() < deadline:
        if unavailable is None:
            try:
                with urlopen(config.node_health_urls[args.node], timeout=1) as response:
                    if response.status != 200:
                        unavailable = utc_now()
            except (OSError, TimeoutError, URLError):
                unavailable = utc_now()
        result, nodes = client.get_json("/operations/nodes")
        node = next((item for item in nodes if item["id"] == args.node), None) if result.status == 200 else None
        if node and node["health"] == "down":
            row.update(unavailable_confirmed_at=unavailable or "", down_observed_at=utc_now(),
                       health_changed_at=node.get("health_changed_at", ""),
                       detection_ms=f"{duration_ms(time.perf_counter_ns()-started_ns):.6f}")
            write_csv(args.output, FIELDS, [row]); return
        time.sleep(config.poll_interval_seconds)
    row.update(unavailable_confirmed_at=unavailable or "", down_observed_at="", health_changed_at="",
               detection_ms="", error="timeout waiting for DOWN")
    write_csv(args.output, FIELDS, [row]); raise SystemExit(1)


if __name__ == "__main__":
    main()
