#!/usr/bin/env python3
"""Render a local SVG map to PNG using an isolated headless Chromium."""

import argparse
import math
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import xml.etree.ElementTree as ET


def svg_size(source: Path) -> tuple[int, int]:
    root = ET.parse(source).getroot()
    if root.tag != "{http://www.w3.org/2000/svg}svg":
        raise ValueError("Input must have an SVG root with the SVG namespace")
    viewbox = re.split(r"[\s,]+", root.get("viewBox", "").strip())
    dimensions = []
    for index, name in enumerate(("width", "height")):
        value = root.get(name)
        if value is None and len(viewbox) == 4:
            value = viewbox[index + 2]
        if value is None or not re.fullmatch(r"(?:\d+(?:\.\d*)?|\.\d+)(?:px)?", value.strip()):
            raise ValueError(f"SVG {name} must be a positive pixel value, or provided by viewBox")
        dimension = math.ceil(float(value.strip().removesuffix("px")))
        if dimension <= 0:
            raise ValueError(f"SVG {name} must be positive")
        dimensions.append(dimension)
    return dimensions[0], dimensions[1]


def render(source: Path, output: Path, browser: str) -> tuple[int, int]:
    if source == output:
        raise ValueError("Output must not overwrite the source SVG")
    width, height = svg_size(source)
    with tempfile.TemporaryDirectory(prefix="svg-map-") as directory:
        temporary = Path(directory)
        image = temporary / "map.png"
        result = subprocess.run(
            [
                browser,
                "--headless=new",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-background-networking",
                f"--user-data-dir={temporary / 'profile'}",
                f"--window-size={width},{height}",
                "--force-device-scale-factor=1",
                "--hide-scrollbars",
                "--virtual-time-budget=1000",
                f"--screenshot={image}",
                source.as_uri(),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode or not image.is_file():
            raise RuntimeError(f"Browser export failed: {result.stderr.strip()}")
        with image.open("rb") as stream:
            header = stream.read(24)
        if len(header) != 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
            raise RuntimeError("Browser output is not a PNG")
        actual_size = struct.unpack(">II", header[16:24])
        if actual_size != (width, height):
            raise RuntimeError(f"PNG size {actual_size} differs from SVG size {(width, height)}")
        shutil.copyfile(image, output)
    return width, height


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Local SVG file")
    parser.add_argument("-o", "--output", type=Path, help="PNG path; defaults to source with .png suffix")
    parser.add_argument("--browser", help="Chrome/Chromium executable name or path")
    args = parser.parse_args()
    source = args.source.resolve()
    output = args.output.resolve() if args.output else source.with_suffix(".png")
    candidates = [args.browser] if args.browser else ["google-chrome", "chromium", "chromium-browser"]
    browser = next((path for name in candidates if (path := shutil.which(name))), None)
    if not browser:
        parser.exit(1, "error: Install Chrome/Chromium or specify --browser\n")
    try:
        width, height = render(source, output, browser)
    except (OSError, ValueError, OverflowError, ET.ParseError, RuntimeError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"error: {error}\n")
    print(f"Rendered {output} ({width}×{height})")


if __name__ == "__main__":
    main()
