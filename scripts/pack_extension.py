"""Pack extension/ into web/public/rolevani-extension.zip. The same files always give the same zip."""
import zipfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
TARGET = ROOT / "web" / "public" / "rolevani-extension.zip"

TARGET.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(TARGET, "w", zipfile.ZIP_DEFLATED) as archive:
    for path in sorted((ROOT / "extension").iterdir()):
        entry = zipfile.ZipInfo(f"rolevani-extension/{path.name}", (2026, 1, 1, 0, 0, 0))
        entry.compress_type = zipfile.ZIP_DEFLATED
        content = path.read_bytes()
        archive.writestr(entry, content if path.suffix == ".png" else content.replace(b"\r\n", b"\n"))
print(f"{TARGET.relative_to(ROOT)}: {TARGET.stat().st_size} bytes")
