from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import mimetypes
import os
from pathlib import Path
import time
from typing import Any, Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4


class ExperimentError(RuntimeError):
    pass


class ConfigError(ExperimentError):
    pass


@dataclass(frozen=True)
class HttpResult:
    status: int
    body: bytes
    headers: dict[str, str]
    response_elapsed_ns: int
    elapsed_ns: int


@dataclass(frozen=True)
class ExperimentConfig:
    api_base_url: str
    request_timeout_seconds: float
    poll_interval_seconds: float
    results_dir: Path
    email_env: str
    password_env: str
    node_health_urls: dict[str, str]
    stop_commands: dict[str, list[str]]

    def credentials(self) -> tuple[str, str]:
        email = os.getenv(self.email_env)
        password = os.getenv(self.password_env)
        if not email or not password:
            raise ConfigError(
                f"Define {self.email_env} y {self.password_env}; las credenciales no se leen del archivo."
            )
        return email, password


def load_config(path: str | Path) -> ExperimentConfig:
    source = Path(path)
    try:
        raw = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ConfigError("La configuración debe usar el subconjunto JSON válido de YAML.") from error
    if not isinstance(raw, dict):
        raise ConfigError("La configuración debe ser un objeto.")
    base = raw.get("api_base_url")
    if not isinstance(base, str) or not base.startswith(("http://", "https://")):
        raise ConfigError("api_base_url debe ser un origen HTTP(S).")
    credentials = raw.get("credentials")
    if not isinstance(credentials, dict):
        raise ConfigError("credentials debe declarar nombres de variables de entorno.")
    email_env = credentials.get("email_env")
    password_env = credentials.get("password_env")
    if not all(isinstance(value, str) and value for value in (email_env, password_env)):
        raise ConfigError("email_env y password_env son obligatorios.")
    forbidden = {"email", "password", "token", "secret"} & set(credentials)
    if forbidden:
        raise ConfigError("No almacenes credenciales ni tokens en la configuración.")
    timeout = raw.get("request_timeout_seconds", 120)
    poll = raw.get("poll_interval_seconds", 0.5)
    if not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ConfigError("request_timeout_seconds debe ser positivo.")
    if not isinstance(poll, (int, float)) or poll <= 0:
        raise ConfigError("poll_interval_seconds debe ser positivo.")
    nodes = raw.get("node_health_urls", {})
    commands = raw.get("fault_injection", {}).get("stop_commands", {})
    if not isinstance(nodes, dict) or not all(
        isinstance(k, str) and isinstance(v, str) and v.startswith(("http://", "https://"))
        for k, v in nodes.items()
    ):
        raise ConfigError("node_health_urls es inválido.")
    if not isinstance(commands, dict) or not all(
        isinstance(k, str) and isinstance(v, list) and v and all(isinstance(x, str) for x in v)
        for k, v in commands.items()
    ):
        raise ConfigError("fault_injection.stop_commands debe mapear nodos a listas de argumentos.")
    return ExperimentConfig(
        api_base_url=base.rstrip("/"), request_timeout_seconds=float(timeout),
        poll_interval_seconds=float(poll), results_dir=Path(raw.get("results_dir", "experiments/results")),
        email_env=email_env, password_env=password_env,
        node_health_urls=dict(nodes), stop_commands=dict(commands),
    )


class ApiClient:
    def __init__(self, config: ExperimentConfig):
        self.config = config
        self._token: str | None = None

    def __repr__(self) -> str:
        return f"ApiClient(base_url={self.config.api_base_url!r}, token=<redacted>)"

    def login(self) -> dict[str, Any]:
        email, password = self.config.credentials()
        result = self.request("POST", "/auth/login", json_body={"email": email, "password": password}, auth=False)
        payload = json.loads(result.body)
        token = payload.get("access_token")
        if not isinstance(token, str) or not token:
            raise ExperimentError("La autenticación no devolvió un access_token.")
        self._token = token
        return payload

    def request(
        self, method: str, path: str, *, query: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None, auth: bool = True,
    ) -> HttpResult:
        url = self.config.api_base_url + path
        if query:
            url += "?" + urlencode({k: v for k, v in query.items() if v is not None})
        headers: dict[str, str] = {"Accept": "application/json"}
        body = None
        if json_body is not None:
            body = json.dumps(json_body).encode()
            headers["Content-Type"] = "application/json"
        if auth:
            if not self._token:
                raise ExperimentError("Autentícate antes de realizar esta solicitud.")
            headers["Authorization"] = "Bearer " + self._token
        request = Request(url, data=body, headers=headers, method=method)
        started = time.perf_counter_ns()
        try:
            with urlopen(request, timeout=self.config.request_timeout_seconds) as response:
                response_elapsed = time.perf_counter_ns() - started
                payload = response.read()
                status = response.status
                response_headers = dict(response.headers.items())
        except HTTPError as error:
            response_elapsed = time.perf_counter_ns() - started
            payload = error.read()
            status = error.code
            response_headers = dict(error.headers.items())
        except (TimeoutError, URLError) as error:
            raise ExperimentError(type(error).__name__) from error
        return HttpResult(
            status, payload, response_headers, response_elapsed,
            time.perf_counter_ns() - started,
        )

    def get_json(self, path: str, *, query: dict[str, Any] | None = None) -> tuple[HttpResult, Any]:
        result = self.request("GET", path, query=query)
        try:
            return result, json.loads(result.body)
        except json.JSONDecodeError as error:
            raise ExperimentError(f"Respuesta no JSON, HTTP {result.status}.") from error

    def upload_file(
        self, path: str, file_path: str | Path, fields: dict[str, str],
    ) -> tuple[HttpResult, Any]:
        if not self._token:
            raise ExperimentError("Autentícate antes de publicar.")
        source = Path(file_path)
        boundary = "yachayrepo-" + uuid4().hex
        body = bytearray()
        for name, value in fields.items():
            body.extend(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode())
        mime = mimetypes.guess_type(source.name)[0] or "application/octet-stream"
        body.extend(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{source.name}\"\r\n"
            f"Content-Type: {mime}\r\n\r\n".encode()
        )
        body.extend(source.read_bytes())
        body.extend(f"\r\n--{boundary}--\r\n".encode())
        request = Request(
            self.config.api_base_url + path, data=bytes(body), method="POST",
            headers={"Authorization": "Bearer " + self._token,
                     "Content-Type": "multipart/form-data; boundary=" + boundary,
                     "Accept": "application/json"},
        )
        started = time.perf_counter_ns()
        try:
            with urlopen(request, timeout=self.config.request_timeout_seconds) as response:
                response_elapsed = time.perf_counter_ns() - started
                payload = response.read(); status = response.status
                headers = dict(response.headers.items())
        except HTTPError as error:
            response_elapsed = time.perf_counter_ns() - started
            payload = error.read(); status = error.code; headers = dict(error.headers.items())
        except (TimeoutError, URLError) as error:
            raise ExperimentError(type(error).__name__) from error
        result = HttpResult(status, payload, headers, response_elapsed, time.perf_counter_ns() - started)
        try:
            return result, json.loads(payload)
        except json.JSONDecodeError as error:
            raise ExperimentError(f"Respuesta no JSON, HTTP {status}.") from error


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def new_run_id() -> str:
    return str(uuid4())


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        while block := source.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def duration_ms(elapsed_ns: int) -> float:
    return elapsed_ns / 1_000_000


def write_csv(path: str | Path, fieldnames: list[str], rows: Iterable[dict[str, Any]]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: str | Path) -> list[dict[str, str]]:
    with Path(path).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def preflight(client: ApiClient) -> None:
    health = client.request("GET", "/health", auth=False)
    if health.status != 200:
        raise ExperimentError(f"El coordinador no está saludable: HTTP {health.status}.")
