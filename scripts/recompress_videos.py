#!/usr/bin/env python3
"""Recompress the episode videos of finished episodes in campaign run folders (decision 28).

    scripts/recompress_videos.py <run folder> [<run folder> ...] [--envs 1] [--crf 23] [--min-ssim 0.97]
        [--ffmpeg PATH] [--dry-run] [--json OUT]

A run folder is a cell's folder, <root>/<executor>/<variant>: it holds done/ and the task's folder
with the videos. Only episodes with a done marker whose job has left the queue are touched; each
video is re-encoded, checked (decodes, same frame count, SSIM >= min) and then replaced by rename;
recompress_manifest.tsv in the run folder lists every outcome and a later run skips what it lists.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from clearance_hub import recompress  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folders", nargs="+")
    parser.add_argument("--envs", type=int, default=1, help="environments per run of these cells (video naming)")
    parser.add_argument("--crf", type=int, default=recompress.DEFAULT_CRF)
    parser.add_argument("--min-ssim", type=float, default=recompress.DEFAULT_MIN_SSIM)
    parser.add_argument("--ffmpeg", default=None)
    parser.add_argument("--dry-run", action="store_true", help="list what would be done; encode nothing")
    parser.add_argument("--json", default=None, help="write the reports here as JSON")
    args = parser.parse_args(argv)
    ffmpeg = recompress.find_ffmpeg(args.ffmpeg)
    if ffmpeg is None:
        print("no ffmpeg found (give --ffmpeg)", file=sys.stderr)
        return 69
    print("ffmpeg {} ({}); {}".format(ffmpeg, recompress.ffmpeg_version(ffmpeg), recompress.setting_text(args.crf)))
    reports = recompress.recompress_folders(args.folders, ffmpeg, envs=args.envs, crf=args.crf, min_ssim=args.min_ssim,
                                            dry_run=args.dry_run)
    for report in reports:
        print(report.text())
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump([{**report.__dict__, "saving": report.saving} for report in reports], handle, indent=1)
    return 1 if any(report.failed for report in reports) else 0


if __name__ == "__main__":
    sys.exit(main())
