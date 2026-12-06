from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import time

from experiments.scripts.common import ApiClient, duration_ms, load_config, new_run_id, preflight, utc_now, write_csv


FIELDS = ["run_id", "experiment_id", "version_id", "sample_timestamp_utc", "observation_elapsed_ms",
          "failure_to_rf_ms", "down_to_rf_ms", "repair_grace_seconds",
          "target_replicas", "healthy_registered", "accessible_replicas", "distinct_accessible_hosts",
          "node_down_observed", "rf_restored", "nodes", "hosts", "error"]


def accessible_counts(replicas: list[dict], nodes: list[dict], hosts: list[dict]) -> tuple[int, int, str, str]:
    node_map = {item["id"]: item for item in nodes}
    host_map = {item["id"]: item for item in hosts}
    accessible = [item for item in replicas if item["status"] == "healthy"
                  and node_map.get(item["node_id"], {}).get("is_active")
                  and node_map.get(item["node_id"], {}).get("health") != "down"
                  and host_map.get(item["physical_host_id"], {}).get("is_active")]
    return (
        len(accessible),
        len({item["physical_host_id"] for item in accessible}),
        ",".join(sorted({item["node_id"] for item in accessible})),
        ",".join(sorted({item["physical_host_id"] for item in accessible})),
    )


def parse_utc(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Los timestamps deben incluir zona horaria.")
    return parsed.astimezone(timezone.utc)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--experiment-id", required=True)
    parser.add_argument("--version-id", required=True)
    parser.add_argument("--failed-node", required=True)
    parser.add_argument("--target-replicas", type=int, required=True)
    parser.add_argument("--failure-timestamp-utc")
    parser.add_argument("--down-timestamp-utc")
    parser.add_argument("--repair-grace-seconds", type=float, default=60)
    parser.add_argument("--max-wait-seconds", type=float, default=240)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config = load_config(args.config); client = ApiClient(config); preflight(client); client.login()
    failure_at = parse_utc(args.failure_timestamp_utc); down_at = parse_utc(args.down_timestamp_utc)
    run_id = new_run_id(); started = time.perf_counter_ns(); deadline = time.monotonic() + args.max_wait_seconds
    rows = []; down_seen = False
    while time.monotonic() < deadline:
        _, replicas = client.get_json("/operations/replicas", query={"version_id": args.version_id})
        _, nodes = client.get_json("/operations/nodes")
        _, hosts = client.get_json("/operations/hosts")
        node = next((item for item in nodes if item["id"] == args.failed_node), {})
        down_seen = down_seen or node.get("health") == "down"
        accessible, distinct, node_ids, host_ids = accessible_counts(replicas, nodes, hosts)
        restored = down_seen and accessible >= args.target_replicas and distinct >= args.target_replicas
        sampled_at_text = utc_now(); sampled_at = parse_utc(sampled_at_text)
        rows.append({"run_id": run_id, "experiment_id": args.experiment_id, "version_id": args.version_id,
                     "sample_timestamp_utc": sampled_at_text,
                     "observation_elapsed_ms": f"{duration_ms(time.perf_counter_ns()-started):.6f}",
                     "failure_to_rf_ms": "" if not restored or failure_at is None else f"{(sampled_at-failure_at).total_seconds()*1000:.6f}",
                     "down_to_rf_ms": "" if not restored or down_at is None else f"{(sampled_at-down_at).total_seconds()*1000:.6f}",
                     "repair_grace_seconds": args.repair_grace_seconds,
                     "target_replicas": args.target_replicas,
                     "healthy_registered": sum(item["status"] == "healthy" for item in replicas),
                     "accessible_replicas": accessible, "distinct_accessible_hosts": distinct,
                     "node_down_observed": down_seen, "rf_restored": restored,
                     "nodes": node_ids, "hosts": host_ids, "error": ""})
        if restored:
            write_csv(args.output, FIELDS, rows); return
        time.sleep(config.poll_interval_seconds)
    rows.append({"run_id": run_id, "experiment_id": args.experiment_id, "version_id": args.version_id,
                 "sample_timestamp_utc": utc_now(), "observation_elapsed_ms": f"{duration_ms(time.perf_counter_ns()-started):.6f}",
                 "failure_to_rf_ms": "", "down_to_rf_ms": "", "repair_grace_seconds": args.repair_grace_seconds,
                 "target_replicas": args.target_replicas, "healthy_registered": "", "accessible_replicas": "",
                 "distinct_accessible_hosts": "", "node_down_observed": down_seen, "rf_restored": False,
                 "nodes": "", "hosts": "", "error": "timeout waiting for accessible RF"})
    write_csv(args.output, FIELDS, rows); raise SystemExit(1)


if __name__ == "__main__":
    main()
