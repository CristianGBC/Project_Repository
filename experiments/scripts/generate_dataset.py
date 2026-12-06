from __future__ import annotations

import argparse
import json
from pathlib import Path
import random

from experiments.scripts.common import sha256_file


SCHOOLS = ("school-bio", "school-phy", "school-math", "school-chem", "school-earth", "school-agro")
SIZES = (("100kib", 100 * 1024), ("1mib", 1024 * 1024), ("5mib", 5 * 1024 * 1024), ("9mib", 9 * 1024 * 1024))


def _pdf(content_size: int, seed: int, label: str) -> bytes:
    rng = random.Random(f"{seed}:{label}")
    text = f"BT /F1 12 Tf 72 720 Td (YachayRepo {label}) Tj ET\n".encode()

    def build(filler_size: int) -> bytes:
        random_hex = rng.randbytes((filler_size + 1) // 2).hex().encode()
        filler = (b"%" + random_hex)[:filler_size]
        stream = text + filler
        objects = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
            f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        ]
        output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]
        for index, obj in enumerate(objects, 1):
            offsets.append(len(output))
            output.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
        xref = len(output)
        output.extend(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode())
        output.extend(b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets[1:]))
        output.extend(f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
        return bytes(output)

    filler_size = max(0, content_size - 1024)
    for _ in range(8):
        result = build(filler_size)
        if len(result) == content_size:
            return result
        filler_size += content_size - len(result)
        rng = random.Random(f"{seed}:{label}")
    raise RuntimeError("No se pudo producir el tamaño PDF exacto.")


def generate(output: Path, seed: int) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    entries = []
    for school_index, school in enumerate(SCHOOLS):
        for size_index, (size_label, size_bytes) in enumerate(SIZES):
            file_id = f"{school}-{size_label}"
            path = output / f"{file_id}.pdf"
            path.write_bytes(_pdf(size_bytes, seed + school_index * 100 + size_index, file_id))
            entries.append({"file_id": file_id, "school_id": school, "name": path.name,
                            "size_bytes": path.stat().st_size, "sha256": sha256_file(path),
                            "seed": seed, "format": "application/pdf"})
    manifest = {"seed": seed, "files": entries}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("experiments/datasets/generated"))
    parser.add_argument("--seed", type=int, default=9101)
    args = parser.parse_args()
    manifest = generate(args.output, args.seed)
    print(f"generated={len(manifest['files'])} output={args.output}")


if __name__ == "__main__":
    main()
