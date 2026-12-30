"""Pre-render transparent WebP fallback motion packs (assets/motion/*.zip)."""
from __future__ import annotations

import argparse
import io
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image

from .clips import CLIPS, STYLES
from .engine import Studio

ROOT = Path(__file__).resolve().parents[2]


def bake_all(sprites_root: Path | None = None, out_dir: Path | None = None, size: int = 256) -> list[Path]:
    sprites_root = Path(sprites_root) if sprites_root else (ROOT / "assets" / "sprites")
    out_dir = Path(out_dir) if out_dir else (ROOT / "assets" / "motion")
    out_dir.mkdir(parents=True, exist_ok=True)
    studio = Studio(size=size, ss=2, sprites_root=sprites_root)
    written: list[Path] = []
    try:
        for skin in STYLES:
            dest = out_dir / f"{skin}.zip"
            with ZipFile(dest, "w", compression=ZIP_DEFLATED) as zf:
                for action, (dur, frames, _loop) in CLIPS.items():
                    for i in range(frames):
                        t = (i / max(1, frames)) * dur
                        arr = studio.render(skin, action, t, size=size, ss=2, return_bytes=False)
                        im = Image.fromarray(arr, "RGBA")
                        buf = io.BytesIO()
                        im.save(buf, format="WEBP", quality=90, method=4)
                        zf.writestr(f"{action}/{i:03d}.webp", buf.getvalue())
            written.append(dest)
            print(f"Baked {dest} ({dest.stat().st_size} bytes)")
    finally:
        studio.close()
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sprites", type=Path, default=ROOT / "assets" / "sprites")
    parser.add_argument("--output", type=Path, default=ROOT / "assets" / "motion")
    parser.add_argument("--size", type=int, default=256)
    args = parser.parse_args()
    bake_all(args.sprites, args.output, args.size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
