from __future__ import annotations

import argparse
import json
from pathlib import Path

from experiments.scripts.common import (
    ApiClient,
    ExperimentError,
    load_config,
    sha256_bytes,
    sha256_file,
    utc_now,
    write_csv,
)


FIELDS = [
    "timestamp_utc", "group", "title", "school_id", "file", "document_id",
    "version_id", "version_number", "target_replicas", "size_bytes", "sha256",
    "action", "integrity_ok", "error",
]


def expected_title(group: str, file_id: str) -> str:
    return f"EXP-{group}-{file_id}"


def validate_manifest(dataset: Path, manifest: dict) -> None:
    files = manifest.get("files")
    if manifest.get("seed") != 9101 or not isinstance(files, list) or len(files) not in (24, 100):
        raise ExperimentError("El manifiesto debe contener 24 o 100 PDF de la semilla 9101.")
    for item in files:
        source = dataset / item["name"]
        if source.stat().st_size != item["size_bytes"] or sha256_file(source) != item["sha256"]:
            raise ExperimentError(f"Dataset inválido: {source}")


def existing_upload(client: ApiClient, title: str, school_id: str) -> dict | None:
    result, uploads = client.get_json(
        "/documents/my/uploads", query={"q": title, "school_id": school_id, "limit": 100}
    )
    if result.status != 200 or not isinstance(uploads, list):
        raise ExperimentError(f"No se pudo consultar publicaciones: HTTP {result.status}.")
    matches = [item for item in uploads if item.get("title") == title and item.get("school_id") == school_id]
    if len(matches) > 1:
        raise ExperimentError(f"Hay títulos experimentales duplicados: {title}")
    return matches[0] if matches else None


def reuse_row(client: ApiClient, item: dict, expected: dict, group: str, title: str) -> dict:
    versions = item.get("versions") or []
    if len(versions) != 1:
        raise ExperimentError(f"{title} debe tener exactamente una versión.")
    version = versions[0]
    result = client.request(
        "GET", f"/documents/{item['document_id']}/versions/{version['version_number']}/download"
    )
    integrity = (
        result.status == 200
        and len(result.body) == expected["size_bytes"]
        and sha256_bytes(result.body) == expected["sha256"]
    )
    if not integrity:
        raise ExperimentError(f"El documento existente no coincide con el dataset: {title}")
    return {
        "document_id": item["document_id"], "version_id": version["version_id"],
        "version_number": version["version_number"], "target_replicas": "",
        "action": "reused", "integrity_ok": True,
    }


def publish(client: ApiClient, dataset: Path, item: dict, group: str, target: int) -> dict:
    title = expected_title(group, item["file_id"])
    existing = existing_upload(client, title, item["school_id"])
    if existing:
        return reuse_row(client, existing, item, group, title)
    result, payload = client.upload_file(
        "/documents", dataset / item["name"],
        {"school_id": item["school_id"], "title": title,
         "description": f"YachayRepo physical experiment {group}; seed 9101"},
    )
    if result.status != 201:
        raise ExperimentError(f"Publicación fallida HTTP {result.status}: {title}")
    integrity = payload.get("size_bytes") == item["size_bytes"] and payload.get("sha256") == item["sha256"]
    if payload.get("target_replicas") != target or not integrity:
        raise ExperimentError(f"Confirmación inválida para {title}")
    return {
        "document_id": payload["document_id"], "version_id": payload["version_id"],
        "version_number": payload["version_number"], "target_replicas": payload["target_replicas"],
        "action": "created", "integrity_ok": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--dataset", type=Path, default=Path("experiments/datasets/generated"))
    parser.add_argument("--group", choices=("RF1", "RF3"), required=True)
    parser.add_argument("--expected-rf", type=int, choices=(1, 3), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    expected = int(args.group[-1])
    if args.expected_rf != expected:
        raise ExperimentError("El grupo y --expected-rf no coinciden.")
    manifest = json.loads((args.dataset / "manifest.json").read_text(encoding="utf-8"))
    validate_manifest(args.dataset, manifest)
    client = ApiClient(load_config(args.config)); client.login()
    rows = []
    for item in manifest["files"]:
        title = expected_title(args.group, item["file_id"])
        base = {
            "timestamp_utc": utc_now(), "group": args.group, "title": title,
            "school_id": item["school_id"], "file": item["name"],
            "size_bytes": item["size_bytes"], "sha256": item["sha256"], "error": "",
        }
        try:
            base.update(publish(client, args.dataset, item, args.group, args.expected_rf))
        except ExperimentError as error:
            base.update(document_id="", version_id="", version_number="", target_replicas="",
                        action="failed", integrity_ok=False, error=str(error))
            rows.append(base); write_csv(args.output, FIELDS, rows); raise
        rows.append(base); write_csv(args.output, FIELDS, rows)
    print(f"group={args.group} documents={len(rows)} output={args.output}")


if __name__ == "__main__":
    main()
