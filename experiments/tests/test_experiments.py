from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import URLError

from experiments.scripts.common import (
    ApiClient, ConfigError, ExperimentError, duration_ms, load_config,
    read_csv, sha256_bytes, sha256_file, write_csv,
)
from experiments.scripts.failure_detection import execute_or_plan
from experiments.scripts.generate_dataset import _pdf, generate
from experiments.scripts.replica_recovery import accessible_counts
from experiments.scripts.storage_overhead import storage_overhead
from experiments.scripts.successful_request_rate import successful_request_rate


def config(path: Path, credentials: dict | None = None) -> Path:
    path.write_text(json.dumps({
        "api_base_url": "http://127.0.0.1:18000", "request_timeout_seconds": 1,
        "poll_interval_seconds": .1, "results_dir": "results",
        "credentials": credentials or {"email_env": "TEST_EMAIL", "password_env": "TEST_PASSWORD"},
        "node_health_urls": {"node-bio": "http://127.0.0.1:18001/health"},
        "fault_injection": {"stop_commands": {"node-bio": ["docker", "stop", "test"]}},
    }))
    return path


class ExperimentsTest(unittest.TestCase):
    def test_config_and_credentials_are_environment_only(self):
        with tempfile.TemporaryDirectory() as directory:
            loaded = load_config(config(Path(directory) / "config.yaml"))
            self.assertEqual(loaded.email_env, "TEST_EMAIL")
            with self.assertRaises(ConfigError):
                load_config(config(Path(directory) / "bad.yaml", {"email_env": "A", "password_env": "B", "password": "secret"}))

    def test_pdf_is_exact_reproducible_and_valid(self):
        first = _pdf(100 * 1024, 42, "school-math")
        self.assertEqual(first, _pdf(100 * 1024, 42, "school-math"))
        self.assertEqual(len(first), 100 * 1024)
        self.assertTrue(first.startswith(b"%PDF-1.4")); self.assertTrue(first.endswith(b"%%EOF\n"))

    def test_small_dataset_manifest_and_sha256(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch("experiments.scripts.generate_dataset.SCHOOLS", ("school-math",)), \
             patch("experiments.scripts.generate_dataset.SIZES", (("4kib", 4096),)):
            first = Path(directory) / "first"; second = Path(directory) / "second"
            manifest = generate(first, 9)
            self.assertEqual(manifest, generate(second, 9))
            item = manifest["files"][0]
            self.assertEqual(item["size_bytes"], 4096)
            self.assertEqual(item["sha256"], sha256_file(first / item["name"]))

    def test_hash_and_duration(self):
        self.assertEqual(sha256_bytes(b"abc"), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
        self.assertEqual(duration_ms(1_500_000), 1.5)

    def test_success_rate_and_storage_overhead(self):
        self.assertEqual(successful_request_rate(3, 4), 75.0)
        self.assertEqual(storage_overhead(100, 300), 200.0)
        with self.assertRaises(ValueError): successful_request_rate(2, 1)
        with self.assertRaises(ValueError): storage_overhead(0, 3)

    def test_csv_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "result.csv"
            write_csv(path, ["success", "error"], [{"success": False, "error": "timeout"}])
            self.assertEqual(read_csv(path)[0]["error"], "timeout")

    def test_http_error_is_recorded_and_timeout_is_classified(self):
        with tempfile.TemporaryDirectory() as directory:
            client = ApiClient(load_config(config(Path(directory) / "config.yaml")))
            client._token = "not-logged"
            response = unittest.mock.MagicMock()
            response.__enter__.return_value.status = 503
            response.__enter__.return_value.read.return_value = b"failed"
            response.__enter__.return_value.headers.items.return_value = []
            with patch("experiments.scripts.common.urlopen", return_value=response):
                self.assertEqual(client.request("GET", "/x").status, 503)
            with patch("experiments.scripts.common.urlopen", side_effect=URLError("offline")):
                with self.assertRaises(ExperimentError): client.request("GET", "/x")

    def test_api_repr_redacts_token(self):
        with tempfile.TemporaryDirectory() as directory:
            client = ApiClient(load_config(config(Path(directory) / "config.yaml")))
            client._token = "super-secret"
            self.assertNotIn("super-secret", repr(client))

    def test_upload_requires_authentication(self):
        with tempfile.TemporaryDirectory() as directory:
            client = ApiClient(load_config(config(Path(directory) / "config.yaml")))
            with self.assertRaises(ExperimentError):
                client.upload_file("/documents", Path(directory) / "missing.pdf", {})

    def test_failure_injection_defaults_to_dry_run(self):
        with patch("subprocess.run") as run:
            self.assertFalse(execute_or_plan(["docker", "stop", "x"], execute=False, authorization=None))
            run.assert_not_called()

    def test_accessible_replica_count_uses_health_and_distinct_hosts(self):
        replicas = [{"status": "healthy", "node_id": "a", "physical_host_id": "h1"},
                    {"status": "healthy", "node_id": "b", "physical_host_id": "h2"},
                    {"status": "healthy", "node_id": "c", "physical_host_id": "h3"}]
        nodes = [{"id": "a", "is_active": True, "health": "up"},
                 {"id": "b", "is_active": True, "health": "down"},
                 {"id": "c", "is_active": True, "health": "up"}]
        hosts = [{"id": item, "is_active": True} for item in ("h1", "h2", "h3")]
        self.assertEqual(accessible_counts(replicas, nodes, hosts)[:2], (2, 2))


if __name__ == "__main__":
    unittest.main()
