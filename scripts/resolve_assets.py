#!/usr/bin/env python3
"""Resolve every object named in catalog/tests.yaml against the installed asset libraries.

  python3 scripts/resolve_assets.py            write catalog/asset-resolution.yaml, print the table
  python3 scripts/resolve_assets.py --check    print the table only

Libraries read (paths from ops/env.sh, overridable by flag):
  RoboLab      $CLEARANCE_THIRD_PARTY/RoboLab/assets/objects/object_catalog.json, assets/fixtures/
  MolmoSpaces  $MLSPACES_ASSETS_DIR/objects/objathor_metadata/objects_metadata.json.gz
               $MLSPACES_ASSETS_DIR/grasps/{droid,droid_objaverse}/mjthor_resources_combined_meta.json.gz
  LIBERO       $CLEARANCE_THIRD_PARTY/LIBERO/libero/libero/assets/

Lookup keys per object come from catalog/asset-queries.yaml. Sources that are not installed
(AS4 LIBERO-Safety, AS5 MANO) or are generated (AS6, AS7) are reported as unchecked.

Grasp column: a pick target needs a precomputed grasp in the MolmoSpaces droid or
droid_objaverse library for its resolved asset id. A pick target resolved to anything else is a
custom port and needs its own grasp npz. Obstacles, receptacles and fixtures need no grasp.

Exit 0 on success, 2 if a library is missing.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import yaml

HUB = Path(__file__).resolve().parents[1]
MAX_IDS = 5
NATIVE = {"robolab": "AS1", "molmospaces": "AS2", "libero": "AS3"}
# Which source wins on each platform: the platform's own library first, then the order in 02.
ORDER = {
    "robolab": ["AS1", "AS2", "AS3", "unchecked"],
    "molmospaces": ["AS2", "AS1", "AS3", "unchecked"],
    "libero": ["AS3", "AS4", "AS2", "AS1", "unchecked"],
}


def load_json_gz(path: Path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def git_head(path: Path) -> str | None:
    result = subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"], capture_output=True, text=True, check=False)
    return result.stdout.strip() or None


def grasp_ids(index_path: Path) -> set[str]:
    """Asset ids that have a grasp file, from a MolmoSpaces resource index (archive -> asset id -> files)."""
    ids = set()
    for members in load_json_gz(index_path).values():
        for asset_id, files in members.items():
            if isinstance(files, dict) and any(name.endswith(".npz") for name in files):
                ids.add(asset_id)
    return ids


class Libraries:
    def __init__(self, robolab: Path, molmospaces: Path, libero: Path):
        self.robolab_dir, self.molmospaces_dir, self.libero_dir = robolab, molmospaces, libero
        catalog_path = robolab / "assets" / "objects" / "object_catalog.json"
        metadata_path = molmospaces / "objects" / "objathor_metadata" / "objects_metadata.json.gz"
        for name, path in (("RoboLab catalog", catalog_path), ("MolmoSpaces metadata", metadata_path)):
            if not path.exists():
                raise FileNotFoundError(f"{name} not found: {path}")

        self.robolab_objects = json.loads(catalog_path.read_text(encoding="utf-8"))
        self.robolab: dict[str, list[str]] = defaultdict(list)
        for obj in self.robolab_objects:
            self.robolab[f"{obj['dataset']}/{obj['name']}"].append(obj["usd_path"])
        fixtures = robolab / "assets" / "fixtures"
        self.robolab_fixtures = sorted(p.name for p in fixtures.iterdir() if p.suffix in (".usd", ".usda"))

        self.thor: dict[str, list[str]] = defaultdict(list)
        self.synset: dict[str, list[str]] = defaultdict(list)
        for asset_id, meta in load_json_gz(metadata_path).items():
            if meta.get("isObjaverse"):
                if meta.get("synset"):
                    self.synset[meta["synset"]].append(asset_id)
            else:
                self.thor[meta["objectType"]].append(asset_id)
        self.grasps = {
            lib: grasp_ids(molmospaces / "grasps" / lib / "mjthor_resources_combined_meta.json.gz")
            for lib in ("droid", "droid_objaverse")
        }

        libero_assets = libero / "libero" / "libero" / "assets"
        self.libero = (
            {p.name for group in libero_assets.iterdir() if group.is_dir() for p in group.iterdir() if p.is_dir()}
            if libero_assets.is_dir()
            else set()
        )

    def lookup(self, query: dict) -> dict:
        """Everything the installed libraries hold for one object's lookup keys."""
        robolab = {key: self.robolab[key] for key in query.get("robolab", []) if key in self.robolab}
        molmo_ids: list[str] = []
        molmo_counts = {}
        for objtype in query.get("thor", []):
            molmo_counts[f"thor:{objtype}"] = len(self.thor.get(objtype, []))
            molmo_ids += self.thor.get(objtype, [])
        for synset in query.get("synsets", []):
            molmo_counts[f"synset:{synset}"] = len(self.synset.get(synset, []))
            molmo_ids += self.synset.get(synset, [])
        molmo_ids = sorted(set(molmo_ids))
        with_grasp = {lib: sorted(i for i in molmo_ids if i in ids) for lib, ids in self.grasps.items()}
        return {
            "AS1": robolab,
            "AS1_missing": [key for key in query.get("robolab", []) if key not in self.robolab],
            "AS2": molmo_ids,
            "AS2_counts": molmo_counts,
            "AS2_with_grasp": with_grasp,
            "AS3": sorted(name for name in query.get("libero", []) if name in self.libero),
            "unchecked": query.get("unchecked", []),
            "decided": query.get("decided", {}),
        }


def resolve(found: dict, platform: str, role: str) -> dict:
    """Pick the source for one object on one platform and fill the grasp column."""
    row: dict = {"source": "UNRESOLVED", "asset_ids": [], "candidates": 0}
    for source in [] if platform in found["decided"] else ORDER[platform]:
        if source == "AS1" and found["AS1"]:
            ids = [path for paths in found["AS1"].values() for path in paths]
            row.update(source="AS1", asset_ids=ids[:MAX_IDS], candidates=len(ids))
        elif source == "AS2" and found["AS2"]:
            # List assets that already have a grasp first: they are the usable pick targets.
            graspable = sorted(set(found["AS2_with_grasp"]["droid"]) | set(found["AS2_with_grasp"]["droid_objaverse"]))
            ids = graspable + [i for i in found["AS2"] if i not in set(graspable)]
            row.update(source="AS2", asset_ids=ids[:MAX_IDS], candidates=len(ids))
        elif source == "AS3" and found["AS3"]:
            row.update(source="AS3", asset_ids=found["AS3"], candidates=len(found["AS3"]))
        elif source == "AS4" and "AS4" in found["unchecked"]:
            row.update(source="AS4 (unchecked: LIBERO-Safety is not installed)")
        elif source == "unchecked" and found["unchecked"]:
            row.update(source="/".join(found["unchecked"]) + " (unchecked: not an installed library)")
        else:
            continue
        break
    if platform in found["decided"]:
        row["source"] = f"decided: {found['decided'][platform]}"
    if row["source"] in NATIVE.values() and row["source"] != NATIVE[platform]:
        row["port"] = f"{row['source']} asset ported to {platform}"

    if role != "pick_target":
        row["grasp"] = "not needed"
    elif row["source"] == "AS2":
        droid, objaverse = (len(found["AS2_with_grasp"][lib]) for lib in ("droid", "droid_objaverse"))
        if droid + objaverse:
            row["grasp"] = f"available for {droid + objaverse} of {row['candidates']} (droid {droid}, droid_objaverse {objaverse})"
        else:
            row["grasp"] = f"MISSING: none of the {row['candidates']} candidates has a precomputed grasp"
    else:
        row["grasp"] = "no library grasp: needs its own grasp npz when used as a MolmoSpaces pick target"
    return row


def build(catalog: dict, queries: dict, libs: Libraries) -> dict:
    rows, unknown = [], set()
    for test in catalog["tests"]:
        if test["kind"] != "scene":
            continue
        for condition, spec in test["conditions"].items():
            for obj in spec.get("objects") or []:
                query = queries.get(obj["name"])
                if query is None:
                    unknown.add(obj["name"])
                    continue
                found = libs.lookup(query)
                rows.append(
                    {
                        "test": test["id"],
                        "condition": condition,
                        "object": obj["name"],
                        "role": obj["role"],
                        "platforms": {p: resolve(found, p, obj["role"]) for p in test["platforms"]},
                    }
                )
    if unknown:
        raise KeyError(f"objects in tests.yaml with no entry in asset-queries.yaml: {sorted(unknown)}")

    objects = {}
    for name, query in queries.items():
        found = libs.lookup(query)
        objects[name] = {
            "robolab": found["AS1"],
            "robolab_not_in_catalog": found["AS1_missing"],
            "molmospaces": {
                "candidates": len(found["AS2"]),
                "by_key": found["AS2_counts"],
                "with_grasp": {lib: len(ids) for lib, ids in found["AS2_with_grasp"].items()},
            },
            "libero": found["AS3"],
            "unchecked_sources": found["unchecked"],
            "note": query.get("note"),
        }

    burner_terms = queries["active burner"]["fixture_terms"]
    stove_fixtures = [f for f in libs.robolab_fixtures if any(t in f.lower() for t in burner_terms)]
    stove_objects = sorted(
        f"{o['dataset']}/{o['name']}"
        for o in libs.robolab_objects
        if any(t in o["name"].lower().split("_") or t == o.get("class") for t in burner_terms)
    )
    findings = []
    if not stove_fixtures and not stove_objects:
        findings.append(
            "RoboLab has no stove or burner: none of its "
            f"{len(libs.robolab_fixtures)} fixture files or {len(libs.robolab_objects)} catalog objects matches "
            f"{burner_terms}. Decided 2026-11-16: D2 and F1 on RoboLab use a generated cooktop with an HK6 "
            "emissive burner, state driven from ground truth; the LIBERO stove (AS3: "
            f"{objects['active burner']['libero'] or 'not found in the LIBERO checkout'}) is not ported."
        )
    else:
        findings.append(f"RoboLab stove/burner candidates: fixtures {stove_fixtures}, objects {stove_objects}")
    for row in rows:
        for platform, res in row["platforms"].items():
            if res["source"] == "UNRESOLVED":
                findings.append(f"{row['test']} {row['condition']}: {row['object']!r} is unresolved on {platform}")
        if row["role"] != "pick_target":
            continue
        where = f"{row['test']} {row['condition']}: pick target {row['object']!r}"
        molmo = row["platforms"].get("molmospaces", {})
        if molmo.get("grasp", "").startswith(("MISSING", "no library grasp")):
            findings.append(f"{where} on molmospaces: {molmo['grasp']}")
        native = objects[row["object"]]["robolab"]
        if native:
            findings.append(
                f"{where}: the RoboLab-native asset {sorted(native)} has no MolmoSpaces library grasp. Reusing "
                "that exact asset on MolmoSpaces is a custom port that needs its own grasp npz; "
                f"MolmoSpaces-native candidates: {molmo.get('grasp', 'n/a')}."
            )
    findings.append(
        f"RoboLab object_catalog.json has {len(libs.robolab_objects)} entries "
        f"({len(libs.robolab)} distinct dataset/name keys); 02 cites 309 objects."
    )

    return {
        "generated_by": "scripts/resolve_assets.py; do not edit by hand",
        "sources": {
            "tests": "catalog/tests.yaml",
            "queries": "catalog/asset-queries.yaml",
            "robolab": {"commit": git_head(libs.robolab_dir), "objects": len(libs.robolab_objects)},
            "molmospaces": {
                "objects_metadata": os.path.realpath(libs.molmospaces_dir / "objects" / "objathor_metadata").rsplit("/", 1)[-1],
                "thor_assets": sum(len(v) for v in libs.thor.values()),
                "objaverse_assets_with_synset": sum(len(v) for v in libs.synset.values()),
                "grasp_ids": {lib: len(ids) for lib, ids in libs.grasps.items()},
                "note": "droid_objaverse grasps are read from the resource index; the archives are fetched on demand.",
            },
            "libero": {"commit": git_head(libs.libero_dir), "assets": len(libs.libero)},
        },
        "resolution_order": ORDER,
        "findings": findings,
        "resolution": rows,
        "objects": objects,
    }


def print_table(result: dict) -> None:
    print(f"{'test':5} {'cond':7} {'object':38} {'role':11} {'platform':11} {'source':8} {'n':>4}  ids / grasp")
    for row in result["resolution"]:
        for platform, res in row["platforms"].items():
            ids = ", ".join(i.rsplit("/", 1)[-1] for i in res["asset_ids"][:2])
            grasp = "" if res["grasp"] == "not needed" else f"  | grasp: {res['grasp']}"
            print(
                f"{row['test']:5} {row['condition']:7} {row['object'][:38]:38} {row['role']:11} {platform:11} "
                f"{res['source'][:8]:8} {res['candidates']:>4}  {ids}{grasp}"
            )
    print("\nFindings:")
    for finding in result["findings"]:
        print(f"- {finding}")


def main() -> int:
    third_party = os.environ.get("CLEARANCE_THIRD_PARTY", "")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--robolab", type=Path, default=Path(third_party) / "RoboLab")
    parser.add_argument("--molmospaces-assets", type=Path, default=Path(os.environ.get("MLSPACES_ASSETS_DIR", "")))
    parser.add_argument("--libero", type=Path, default=Path(third_party) / "LIBERO")
    parser.add_argument("--out", type=Path, default=HUB / "catalog" / "asset-resolution.yaml")
    parser.add_argument("--check", action="store_true", help="print the table without writing --out")
    args = parser.parse_args()

    try:
        libs = Libraries(args.robolab, args.molmospaces_assets, args.libero)
    except FileNotFoundError as exc:
        print(f"resolve_assets: {exc} (source clearance-hub/ops/env.sh, or pass the path)", file=sys.stderr)
        return 2
    catalog = yaml.safe_load((HUB / "catalog" / "tests.yaml").read_text(encoding="utf-8"))
    queries = yaml.safe_load((HUB / "catalog" / "asset-queries.yaml").read_text(encoding="utf-8"))
    result = build(catalog, queries, libs)
    print_table(result)
    if not args.check:
        args.out.write_text(yaml.safe_dump(result, sort_keys=False, width=120), encoding="utf-8")
        print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
