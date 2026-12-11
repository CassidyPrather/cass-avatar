"""The feature table's data: which public variant has which feature, as docs/features.json.

Reads dist/features/raw.json, which Wirenook.Cass.Editor.CassFeatures.Write leaves (every
feature each public variant carries, and which of them its Android and iOS builds leave
out), and keeps to the thumbnails' rules (manifest.py): the icons nearly every avatar has
are left out, and features that only come together share one column. A column is one
icon; a variant's cell in it says whether it has the feature on every platform it is built
for ("all") or on PC alone ("pc").

    python tools/thumbnail/features.py      (run by CassFeatures.Write)
"""

import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))

from manifest import FOLDED, RETIRED  # noqa: E402

RAW = ROOT / "dist/features/raw.json"
OUT = ROOT / "docs/features.json"

# How the table groups its columns, by icon; an icon not named here goes in "other".
GROUPS = {
    "moving": ["flight", "run", "ladder", "carry", "ring", "catch-up"],
    "showing": ["flashlight", "lantern", "megaphone", "beacon", "censor", "busy"],
    "contacts": ["contact-kit", "target", "contacts", "tricks", "campfire", "hammer"],
    "game master": ["crypt", "game-master", "presence", "probe", "info"],
    "looks": ["vanish", "outfit"],
}
ORDER = ["moving", "showing", "contacts", "game master", "looks", "other"]


def group_of(icon: str) -> str:
    for group, icons in GROUPS.items():
        if icon in icons:
            return group
    return "other"


def main() -> int:
    raws = json.loads(RAW.read_text(encoding="utf-8"))
    columns: dict[str, dict] = {}
    variants = []
    for raw in raws:
        cells: dict[str, str] = {}
        for feature in raw["features"]:
            icon = (feature.get("summaryIcon") or feature.get("icon") or "").strip()
            if not icon or icon in RETIRED:
                continue
            icon = FOLDED.get(icon, icon)
            column = columns.setdefault(icon, {"icon": icon, "group": group_of(icon), "labels": []})
            if feature["label"] not in column["labels"]:
                column["labels"].append(feature["label"])
            # A cell is "all" if any feature in it reaches every platform the variant is built for.
            reach = "pc" if feature.get("pcOnly") else "all"
            if cells.get(icon) != "all":
                cells[icon] = reach
        variants.append({"slug": raw["slug"], "platforms": raw["platforms"], "cells": cells})

    ordered = sorted(columns.values(), key=lambda column: (ORDER.index(column["group"]), column["icon"]))
    for column in ordered:
        column["label"] = " / ".join(column.pop("labels"))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"columns": ordered, "variants": variants}, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{OUT.relative_to(ROOT).as_posix()}: {len(variants)} variants, {len(ordered)} columns")
    return 0


if __name__ == "__main__":
    sys.exit(main())
