from __future__ import annotations

import argparse
from pathlib import Path
import statistics

from experiments.scripts.common import read_csv, utc_now, write_csv
from experiments.scripts.successful_request_rate import successful_request_rate


def summary(path: Path, rf: int) -> dict:
    rows = read_csv(path)
    successful = [row for row in rows if row.get("success", "").lower() in {"true", "1", "yes"}]
    latencies = [float(row["latency_ms"]) for row in successful if row.get("latency_ms")]
    return {"timestamp_utc": utc_now(), "rf": rf, "requests": len(rows), "successful": len(successful),
            "successful_request_rate_percent": f"{successful_request_rate(len(successful), len(rows)):.6f}",
            "mean_latency_ms": "" if not latencies else f"{statistics.fmean(latencies):.6f}",
            "median_latency_ms": "" if not latencies else f"{statistics.median(latencies):.6f}"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rf1", type=Path, required=True)
    parser.add_argument("--rf3", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = [summary(args.rf1, 1), summary(args.rf3, 3)]
    write_csv(args.output, list(rows[0]), rows)
    print(f"output={args.output}")


if __name__ == "__main__":
    main()
