from __future__ import annotations

import argparse
from pathlib import Path
import time

from experiments.scripts.common import (
    ApiClient, ExperimentError, duration_ms, load_config, new_run_id,
    preflight, sha256_bytes, utc_now, write_csv,
)


FIELDS = ["run_id", "experiment_id", "document_id", "version_id", "version_number", "rf",
          "size_bytes", "http_status", "response_latency_ms", "download_latency_ms",
          "sha256_verification_ms", "total_with_verification_ms", "latency_ms", "bytes_received", "sha256_expected",
          "sha256_obtained", "integrity_ok", "success", "timestamp_utc", "error"]


def measure(client: ApiClient, *, experiment_id: str, document_id: str, version_id: str,
            version_number: int, rf: int, size_bytes: int, expected_sha256: str,
            repetitions: int) -> list[dict]:
    rows = []
    for _ in range(repetitions):
        row = {"run_id": new_run_id(), "experiment_id": experiment_id, "document_id": document_id,
               "version_id": version_id, "version_number": version_number, "rf": rf,
               "size_bytes": size_bytes, "timestamp_utc": utc_now(), "error": ""}
        try:
            result = client.request("GET", f"/documents/{document_id}/versions/{version_number}/download")
            hash_started = time.perf_counter_ns()
            obtained = sha256_bytes(result.body)
            hash_elapsed = time.perf_counter_ns() - hash_started
            integrity = len(result.body) == size_bytes and obtained == expected_sha256
            row.update(http_status=result.status,
                       response_latency_ms=f"{duration_ms(result.response_elapsed_ns):.6f}",
                       download_latency_ms=f"{duration_ms(result.elapsed_ns):.6f}",
                       sha256_verification_ms=f"{duration_ms(hash_elapsed):.6f}",
                       total_with_verification_ms=f"{duration_ms(result.elapsed_ns + hash_elapsed):.6f}",
                       latency_ms=f"{duration_ms(result.elapsed_ns):.6f}",
                       bytes_received=len(result.body), sha256_expected=expected_sha256,
                       sha256_obtained=obtained, integrity_ok=integrity,
                       success=result.status == 200 and integrity)
        except ExperimentError as error:
            row.update(http_status="", response_latency_ms="", download_latency_ms="",
                       sha256_verification_ms="", total_with_verification_ms="", latency_ms="", bytes_received=0,
                       sha256_expected=expected_sha256, sha256_obtained="", integrity_ok=False,
                       success=False, error=str(error))
        rows.append(row)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--experiment-id", required=True)
    parser.add_argument("--document-id", required=True)
    parser.add_argument("--version-id", required=True)
    parser.add_argument("--version-number", type=int, required=True)
    parser.add_argument("--rf", type=int, choices=(1, 3), required=True)
    parser.add_argument("--size-bytes", type=int, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--repetitions", type=int, default=30)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config = load_config(args.config)
    client = ApiClient(config); preflight(client); client.login()
    rows = measure(client, experiment_id=args.experiment_id, document_id=args.document_id,
                   version_id=args.version_id, version_number=args.version_number, rf=args.rf,
                   size_bytes=args.size_bytes, expected_sha256=args.sha256,
                   repetitions=args.repetitions)
    write_csv(args.output, FIELDS, rows)
    print(f"requests={len(rows)} successful={sum(bool(row['success']) for row in rows)} output={args.output}")


if __name__ == "__main__":
    main()
