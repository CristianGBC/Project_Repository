from __future__ import annotations

import argparse
from pathlib import Path

from experiments.scripts.common import read_csv, utc_now, write_csv


def successful_request_rate(successes: int, total: int) -> float:
    if total < 0 or successes < 0 or successes > total:
        raise ValueError("Los conteos son inválidos.")
    return 0.0 if total == 0 else successes / total * 100.0


def summarize(rows: list[dict[str, str]]) -> dict:
    successes = sum(str(row.get("success", "")).lower() in {"true", "1", "yes"} for row in rows)
    return {"timestamp_utc": utc_now(), "total_requests": len(rows), "successful_requests": successes,
            "failed_requests": len(rows) - successes,
            "successful_request_rate_percent": f"{successful_request_rate(successes, len(rows)):.6f}"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    summary = summarize(read_csv(args.input))
    write_csv(args.output, list(summary), [summary])
    print(summary["successful_request_rate_percent"])


if __name__ == "__main__":
    main()
