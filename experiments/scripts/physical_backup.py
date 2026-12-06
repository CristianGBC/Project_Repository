from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from sqlalchemy import create_engine, text

from experiments.scripts.common import ExperimentError, utc_now


SAFE_FILENAME = re.compile(r"[^A-Za-z0-9._-]+")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while block := source.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def inventory(database_url: str) -> list[dict]:
    query = text(
        """
        SELECT r.id::text AS replica_id, r.version_id::text,
               CASE WHEN v.version_number = 1 THEN v.document_id::text ELSE v.id::text END AS storage_id,
               r.node_id,
               h.ip_address::text, n.port, v.filename, v.size_bytes, v.sha256
          FROM document_replicas r
          JOIN document_versions v ON v.id = r.version_id
          JOIN storage_nodes n ON n.id = r.node_id
          JOIN physical_hosts h ON h.id = n.physical_host_id
         WHERE r.status = 'healthy'
         ORDER BY r.version_id, r.node_id
        """
    )
    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            return [dict(row) for row in connection.execute(query).mappings()]
    finally:
        engine.dispose()


def download_replica(row: dict, token: str, output: Path, timeout: float) -> dict:
    host = str(row["ip_address"]).split("/", 1)[0]
    url = f"http://{host}:{row['port']}/files/{row['storage_id']}"
    suffix = Path(str(row["filename"])).suffix or ".bin"
    safe_node = SAFE_FILENAME.sub("_", str(row["node_id"]))
    target = output / "storage" / safe_node / f"{row['version_id']}{suffix}"
    target.parent.mkdir(parents=True, exist_ok=True)
    request = Request(url, headers={"X-Storage-Token": token})
    try:
        with urlopen(request, timeout=timeout) as response, target.open("wb") as destination:
            while block := response.read(1024 * 1024):
                destination.write(block)
    except (HTTPError, URLError, TimeoutError, OSError) as error:
        target.unlink(missing_ok=True)
        raise ExperimentError(
            f"No se pudo respaldar {row['version_id']} desde {row['node_id']}: {type(error).__name__}"
        ) from error
    actual_size = target.stat().st_size
    actual_sha256 = sha256_file(target)
    if actual_size != row["size_bytes"] or actual_sha256 != row["sha256"]:
        target.unlink(missing_ok=True)
        raise ExperimentError(f"Integridad inválida en {row['version_id']} desde {row['node_id']}")
    return {
        "replica_id": row["replica_id"],
        "version_id": row["version_id"],
        "storage_id": row["storage_id"],
        "node_id": row["node_id"],
        "source_url": url,
        "relative_path": str(target.relative_to(output)),
        "size_bytes": actual_size,
        "sha256": actual_sha256,
        "verified": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout-seconds", type=float, default=120)
    args = parser.parse_args()
    database_url = os.getenv("DATABASE_URL")
    token = os.getenv("STORAGE_INTERNAL_TOKEN")
    if not database_url or not token:
        raise ExperimentError("DATABASE_URL y STORAGE_INTERNAL_TOKEN deben venir del entorno.")
    args.output.mkdir(parents=True, exist_ok=True)
    rows = inventory(database_url)
    replicas = [download_replica(row, token, args.output, args.timeout_seconds) for row in rows]
    manifest = {
        "created_at": utc_now(),
        "database": "yachayrepo_physical",
        "replica_count": len(replicas),
        "total_bytes": sum(item["size_bytes"] for item in replicas),
        "replicas": replicas,
    }
    manifest_path = args.output / "storage-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"replicas={len(replicas)} bytes={manifest['total_bytes']} manifest={manifest_path}")


if __name__ == "__main__":
    main()
