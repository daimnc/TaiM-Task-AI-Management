"""Prepare frontend static files for Vercel's CDN."""
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "frontend"
DESTINATION = ROOT / "public"

if not (SOURCE / "index.html").is_file():
    raise SystemExit("frontend/index.html is missing; cannot prepare static output.")

if DESTINATION.exists():
    shutil.rmtree(DESTINATION)

shutil.copytree(SOURCE, DESTINATION)
print(f"Copied frontend assets from {SOURCE} to {DESTINATION}.")
