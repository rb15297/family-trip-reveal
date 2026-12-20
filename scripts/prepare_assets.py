#!/usr/bin/env python3
"""Copy, resize, and download trip and reveal photos for the family trip site."""

from __future__ import annotations

import json
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
STARTER_PHOTOS = Path("/home/ross/starter-photos")
TRIPS_DIR = ROOT / "assets" / "trips"
REVEAL_DIR = ROOT / "assets" / "reveal"
CREDITS_PATH = ROOT / "CREDITS.md"
MAX_EDGE = 1600
JPEG_QUALITY = 85
USER_AGENT = (
    "FamilyTripReveal/1.0 "
    "(https://github.com/family-trip-reveal; educational family project) "
    "Python-urllib/3"
)

TRIP_SOURCES = [
    ("st pete 2020", "st-pete-2020"),
    ("smokey mountains", "smoky-mountains"),
    ("florida-2021", "florida-2021"),
    ("Grand canyon", "grand-canyon"),
    ("florida-2022", "florida-2022"),
    ("Black hills 2022", "black-hills-2022"),
    ("San Diego-2023", "san-diego-2023"),
    ("Hiltonhead", "hilton-head"),
    ("purto rico 2024", "puerto-rico-2024"),
    ("Galveston 2025", "galveston-2025"),
    ("st pete 2025", "st-pete-2025"),
    ("purto rico 2026", "puerto-rico-2026"),
    ("Glacier", "glacier"),
]

REVEAL_PHOTOS = [
    {
        "filename": "01-la-jolla-beach.jpg",
        "title": "La Jolla beach",
        "commons_file": "File:La Jolla beach, San Diego, CA (55314423688).jpg",
        "page": "https://commons.wikimedia.org/wiki/File:La_Jolla_beach,_San_Diego,_CA_(55314423688).jpg",
        "author": "Sergiy Galyonkin",
        "license": "CC BY-SA 4.0",
    },
    {
        "filename": "02-downtown-san-diego-skyline.jpg",
        "title": "Downtown San Diego Skyline from Coronado",
        "commons_file": "File:Downtown San Diego Skyline from Coronado.jpg",
        "page": "https://commons.wikimedia.org/wiki/File:Downtown_San_Diego_Skyline_from_Coronado.jpg",
        "author": "Erin Asadourian",
        "license": "CC BY 4.0",
    },
    {
        "filename": "03-coronado-beach.jpg",
        "title": "Coronado Beach 2018",
        "commons_file": "File:Coronado Beach 2018.jpg",
        "page": "https://commons.wikimedia.org/wiki/File:Coronado_Beach_2018.jpg",
        "author": "Antony-22",
        "license": "CC BY-SA 4.0",
    },
    {
        "filename": "04-la-jolla-shores.jpg",
        "title": "La Jolla Shores",
        "commons_file": "File:La Jolla Shores photo Don Ramey Logan.jpg",
        "page": "https://commons.wikimedia.org/wiki/File:La_Jolla_Shores_photo_Don_Ramey_Logan.jpg",
        "author": "Don Ramey Logan",
        "license": "CC BY-SA 4.0",
    },
    {
        "filename": "05-hotel-del-coronado.jpg",
        "title": "Hotel del Coronado from the beach",
        "commons_file": "File:2019 Hotel del Coronado from beach.jpg",
        "page": "https://commons.wikimedia.org/wiki/File:2019_Hotel_del_Coronado_from_beach.jpg",
        "author": "Beyond My Ken",
        "license": "CC BY-SA 4.0 / GFDL",
    },
]

JPEG_SUFFIXES = {".jpg", ".jpeg"}


def request(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as response:
        return response.read()


def commons_original_url(commons_file: str) -> str:
    query = urllib.parse.urlencode(
        {
            "action": "query",
            "format": "json",
            "prop": "imageinfo",
            "iiprop": "url",
            "titles": commons_file,
        }
    )
    try:
        payload = json.loads(request(f"https://commons.wikimedia.org/w/api.php?{query}"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Commons API returned non-JSON for {commons_file}") from exc
    pages = payload.get("query", {}).get("pages", {})
    for page in pages.values():
        imageinfo = page.get("imageinfo") or []
        if imageinfo and imageinfo[0].get("url"):
            return imageinfo[0]["url"]
    raise RuntimeError(f"Could not resolve download URL for {commons_file}")


def to_rgb(image: Image.Image) -> Image.Image:
    if image.mode in ("RGB", "L"):
        return image.convert("RGB")
    if image.mode in ("RGBA", "LA", "P"):
        converted = image.convert("RGBA")
        background = Image.new("RGB", converted.size, (255, 255, 255))
        background.paste(converted, mask=converted.split()[-1])
        return background
    return image.convert("RGB")


def resize_to_jpeg(source: Path | bytes, dest: Path) -> None:
    if isinstance(source, Path):
        opened = Image.open(source)
    else:
        opened = Image.open(BytesIO(source))
    with opened:
        image = ImageOps.exif_transpose(opened)
        image = to_rgb(image)
        width, height = image.size
        long_edge = max(width, height)
        if long_edge > MAX_EDGE:
            scale = MAX_EDGE / long_edge
            image = image.resize(
                (max(1, round(width * scale)), max(1, round(height * scale))),
                Image.Resampling.LANCZOS,
            )
        dest.parent.mkdir(parents=True, exist_ok=True)
        image.save(dest, format="JPEG", quality=JPEG_QUALITY, optimize=True)


def source_jpegs(folder: Path) -> list[Path]:
    files = [
        path
        for path in folder.iterdir()
        if path.is_file() and path.suffix.lower() in JPEG_SUFFIXES
    ]
    return sorted(files, key=lambda path: path.name)


def prepare_trips() -> dict[str, int]:
    counts: dict[str, int] = {}
    TRIPS_DIR.mkdir(parents=True, exist_ok=True)
    for folder_name, slug in TRIP_SOURCES:
        source_dir = STARTER_PHOTOS / folder_name
        if not source_dir.is_dir():
            raise FileNotFoundError(f"Missing source folder: {source_dir}")
        dest_dir = TRIPS_DIR / slug
        files = source_jpegs(source_dir)
        staging_dir = TRIPS_DIR / f".{slug}.tmp"
        if staging_dir.exists():
            shutil.rmtree(staging_dir)
        staging_dir.mkdir(parents=True)
        try:
            for index, source in enumerate(files, start=1):
                resize_to_jpeg(source, staging_dir / f"{index:02d}.jpg")
            if dest_dir.exists():
                shutil.rmtree(dest_dir)
            staging_dir.rename(dest_dir)
        except Exception:
            if staging_dir.exists():
                shutil.rmtree(staging_dir)
            raise
        counts[slug] = len(files)
        print(f"{slug}: {len(files)} photos")
    return counts


def prepare_reveal() -> list[str]:
    REVEAL_DIR.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    issues: list[str] = []
    for photo in REVEAL_PHOTOS:
        dest = REVEAL_DIR / photo["filename"]
        try:
            url = commons_original_url(photo["commons_file"])
            data = request(url)
            resize_to_jpeg(data, dest)
            written.append(photo["filename"])
            print(f"reveal: {photo['filename']}")
        except (urllib.error.URLError, TimeoutError, RuntimeError, OSError, json.JSONDecodeError) as exc:
            issues.append(f"{photo['commons_file']}: {exc}")
            print(f"download failed: {photo['commons_file']}: {exc}", file=sys.stderr)
    if issues:
        raise RuntimeError("Reveal download issues:\n" + "\n".join(issues))
    return written


def write_credits() -> None:
    lines = [
        "# Photo credits",
        "",
        "Reveal photos are from Wikimedia Commons. Each photo is used under the license listed below.",
        "",
    ]
    for photo in REVEAL_PHOTOS:
        lines.extend(
            [
                f"## {photo['title']}",
                "",
                f"- File: `{photo['filename']}`",
                f"- Author: {photo['author']}",
                f"- File page: {photo['page']}",
                f"- License: {photo['license']}",
                "",
            ]
        )
    CREDITS_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {CREDITS_PATH.relative_to(ROOT)}")


def remove_gitkeeps() -> None:
    for path in (TRIPS_DIR / ".gitkeep", REVEAL_DIR / ".gitkeep"):
        if path.exists():
            path.unlink()
            print(f"removed {path.relative_to(ROOT)}")


def main() -> int:
    prepare_trips()
    prepare_reveal()
    write_credits()
    remove_gitkeeps()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
