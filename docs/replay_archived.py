"""Replay a preserved episode using a disposable XML with relocated model paths."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1] / "selective_probing_minimal_sim"
ORIGINAL = "/home/rllab/selective_probing_minimal_sim"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path)
    parser.add_argument("--smoke-seconds", type=float, default=0)
    args = parser.parse_args()
    episode = (ROOT / args.episode).resolve()
    if not episode.is_relative_to(ROOT):
        parser.error("Choose an episode inside the preserved simulation tree.")
    with tempfile.TemporaryDirectory(prefix="probing-replay-") as directory:
        runtime = Path(directory)
        for item in episode.iterdir():
            if item.name != "scene.xml" and item.is_file():
                (runtime / item.name).symlink_to(item)
        tree = ET.parse(episode / "scene.xml")
        for element in tree.iter():
            for attr, value in element.attrib.items():
                if value.startswith(ORIGINAL + "/"):
                    element.set(attr, str(ROOT / value[len(ORIGINAL) + 1:]))
        compiler = tree.find("compiler")
        if compiler is not None:
            for attr in ("meshdir", "texturedir", "assetdir"):
                value = compiler.get(attr)
                if value and not Path(value).is_absolute():
                    compiler.set(attr, str((episode / value).resolve()))
        tree.write(runtime / "scene.xml", encoding="unicode")
        viewer = ROOT / "analysis/final_presentation_visualization_20261221/support/presentation_viewer.py"
        subprocess.run([sys.executable, "-B", str(viewer), str(runtime),
                        "--smoke-seconds", str(args.smoke_seconds)], check=True)


if __name__ == "__main__":
    main()
