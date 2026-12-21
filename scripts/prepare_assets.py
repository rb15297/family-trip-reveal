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
        "filename": "01-miami-beach-sunrise.jpg",
        "title": "Miami Beach sunrise",
        "commons_file": "File:Miami Beach.jpg",
        "page": "https://commons.wikimedia.org/wiki/File:Miami_Beach.jpg",
        "author": "Bjornsphoto",
        "license": "CC BY-SA 3.0",
    },
    {
        "filename": "02-miami-beach-lifeguard-hut.jpg",
        "title": "Lifeguard hut on South Beach at sunrise",
        "commons_file": "File:Lifeguard Hut on South Beach at sunrise - Miami, Florida.jpg",
        "page": "https://commons.wikimedia.org/wiki/File:Lifeguard_Hut_on_South_Beach_at_sunrise_-_Miami,_Florida.jpg",
        "author": "Matt Kieffer",
        "license": "CC BY-SA 2.0",
    },
    {
        "filename": "03-clearwater-beach-pier.jpg",
        "title": "Clearwater Beach pier",
        "commons_file": "File:Clearwater Beach, Florida (35188097760).jpg",
        "page": "https://commons.wikimedia.org/wiki/File:Clearwater_Beach,_Florida_(35188097760).jpg",
        "author": "Michel Rathwell",
        "license": "CC BY 2.0",
    },
    {
        "filename": "04-seven-mile-bridge.jpg",
        "title": "Seven Mile Bridge, Florida Keys",
        "commons_file": "File:Seven Mile Bridge, Florida Keys aerial (2003).jpg",
        "page": "https://commons.wikimedia.org/wiki/File:Seven_Mile_Bridge,_Florida_Keys_aerial_(2003).jpg",
        "author": "United States Department of Transportation",
        "license": "Public domain",
    },
    {
        "filename": "05-key-west-fort-zachary-taylor-beach.jpg",
        "title": "Fort Zachary Taylor Beach, Key West",
        "commons_file": "File:Fort Zachary Taylor Beach from the West, Key West, Florida.jpg",
        "page": "https://commons.wikimedia.org/wiki/File:Fort_Zachary_Taylor_Beach_from_the_West,_Key_West,_Florida.jpg",
        "author": "Julian Lupyan",
        "license": "CC0",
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
