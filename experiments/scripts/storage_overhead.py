from __future__ import annotations

import argparse
from pathlib import Path

from experiments.scripts.common import utc_now, write_csv


def storage_overhead(original_bytes: int, replicated_bytes: int) -> float:
    if original_bytes <= 0 or replicated_bytes < 0:
        raise ValueError("Los bytes deben ser válidos.")
    return (replicated_bytes - original_bytes) / original_bytes * 100.0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--experiment-id", required=True)
    parser.add_argument("--original-bytes", type=int, required=True)
    parser.add_argument("--catalog-bytes", type=int, required=True)
    parser.add_argument("--physical-bytes", type=int, required=True)
    parser.add_argument("--target-replicas", type=int, required=True)
    parser.add_argument("--registered-replicas", type=int, required=True)
    parser.add_argument("--filesystem-bytes", type=int)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    row = {"timestamp_utc": utc_now(), "experiment_id": args.experiment_id,
           "original_bytes": args.original_bytes, "catalog_bytes": args.catalog_bytes,
           "physical_verified_bytes": args.physical_bytes,
           "filesystem_bytes": args.filesystem_bytes if args.filesystem_bytes is not None else "",
           "target_replicas": args.target_replicas, "registered_replicas": args.registered_replicas,
           "excess_replicas": max(args.registered_replicas - args.target_replicas, 0),
           "catalog_overhead_percent": f"{storage_overhead(args.original_bytes, args.catalog_bytes):.6f}",
           "physical_overhead_percent": f"{storage_overhead(args.original_bytes, args.physical_bytes):.6f}",
           "filesystem_overhead_percent": "" if args.filesystem_bytes is None else
               f"{storage_overhead(args.original_bytes, args.filesystem_bytes):.6f}"}
    write_csv(args.output, list(row), [row])
    print(row["physical_overhead_percent"])


if __name__ == "__main__":
    main()
