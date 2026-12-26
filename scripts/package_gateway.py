"""Build a portable, offline gateway kit from an explicit allowlist."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
src = root / "layer1-input-gateway"
target = root / "applications/gateway.zip"
files = ["LICENSE", "docs/AI_SYSTEM_SPEC.md", "examples/quickstart_offline.py",
         "examples/simulate_host_app_agent_cli.py"]
for pattern in ("*.py", "*.md"):
    files.extend(p.relative_to(src).as_posix() for p in (src / "fde_gateway").rglob(pattern))
with ZipFile(target, "w", ZIP_DEFLATED) as archive:
    archive.write(root / "applications/gateway-start.md", "gateway/README.md")
    for name in sorted(files):
        archive.write(src / name, "gateway/" + name)
print(target)
