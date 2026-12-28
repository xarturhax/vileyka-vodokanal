"""Download pinned public model artifacts. No document text leaves the machine."""

import hashlib
import tempfile
from pathlib import Path
from urllib.request import urlopen

REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
BASE = f"https://huggingface.co/intfloat/multilingual-e5-small/resolve/{REVISION}"
FILES = {
    "sentencepiece.bpe.model": "cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865",
    "onnx/model_qint8_avx512_vnni.onnx": "dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88",
}
DIRECTORY = Path(__file__).resolve().parents[1] / "artifacts" / "e5"


def verified(path, digest):
    if not path.is_file():
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == digest


def main():
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    for name, digest in FILES.items():
        dest = DIRECTORY / Path(name).name
        if not verified(dest, digest):
            with tempfile.TemporaryDirectory(dir=DIRECTORY) as folder:
                tmp = Path(folder) / "download"
                with urlopen(f"{BASE}/{name}", timeout=120) as response, tmp.open("wb") as file:
                    while chunk := response.read(1 << 20):
                        file.write(chunk)
                if not verified(tmp, digest):
                    raise SystemExit(f"Неверная контрольная сумма {name}")
                tmp.replace(dest)
        print(dest.name, "OK")


if __name__ == "__main__":
    main()
