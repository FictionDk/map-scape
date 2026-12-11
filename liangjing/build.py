#!/usr/bin/env python3
"""Build index.html: thin wrapper over the svg-journey-player skill builder."""
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / '.agents/skills/svg-journey-player/scripts'
sys.path.insert(0, str(SKILL))
from build_journey import build

ROOT = Path(__file__).resolve().parent

build(ROOT / 'journey.json', ROOT / 'terrain.svg', ROOT / 'player.html.in',
      ROOT / 'index.html', project_path=ROOT / 'relief.py', marker_label='朱')
