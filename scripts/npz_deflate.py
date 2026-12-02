#!/usr/bin/env python3
"""Phase 1 of compressing the request store losslessly (owner decision 2026-12-01).

The policy servers write each decision with ``np.savez``, which stores the zip members
uncompressed. For every ``<dir>/<name>.npz`` under the given roots that has a stored member,
this writes ``<dir>/.<name>.npz.deflated``: the same members, in the same order and with the
same bytes, compressed with deflate (what ``np.savez_compressed`` writes; ``np.load`` reads
both). It NEVER writes to, moves or deletes an original. The copy is written to a temporary
file, read back and compared member by member (names, CRC32, sizes and bytes), and renamed to
its final name only if everything matches, so a copy exists only when verified and a rerun
skips the originals that have one. Phase 2 (swapping the copies in) is a separate command, run
only after the owner approves.

    python scripts/npz_deflate.py --manifest <tsv> [--workers 8] <root> [<root> ...]

Manifest columns: status, original bytes, original mtime (epoch), copy bytes, original path.

Phase 2, only after the owner approves: swap in each OK copy whose original still has the size
and mtime recorded in phase 1 (mv on one filesystem is an atomic rename):

    awk -F'\t' '$1 == "OK"' <manifest> |
    while IFS=$'\t' read -r st old mt new f; do
      c="$(dirname "$f")/.$(basename "$f").deflated"
      [ -f "$c" ] && [ "$(stat -c %s "$f")" = "$old" ] && [ "$(stat -c %Y "$f")" = "$mt" ] &&
        touch -r "$f" "$c" && mv -f "$c" "$f"
    done
"""

import argparse
import os
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor


def copy_path(path):
    head, tail = os.path.split(path)
    return os.path.join(head, "." + tail + ".deflated")


def deflate(path):
    copy = copy_path(path)
    if os.path.exists(copy):
        return None
    st = os.stat(path)
    tmp = "%s.%d.tmp" % (copy, os.getpid())
    try:
        with zipfile.ZipFile(path) as src:
            infos = src.infolist()
            if all(i.compress_type == zipfile.ZIP_DEFLATED for i in infos):
                return None
            members = [(i, src.read(i)) for i in infos]  # read() checks each CRC32
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as dst:
            for info, data in members:
                zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
                zi.compress_type = zipfile.ZIP_DEFLATED
                zi.external_attr = info.external_attr
                dst.writestr(zi, data)
        with zipfile.ZipFile(tmp) as chk:
            back = chk.infolist()
            ok = len(back) == len(members) and all(
                b.filename == i.filename
                and b.CRC == i.CRC
                and b.file_size == i.file_size
                and chk.read(b) == data
                for b, (i, data) in zip(back, members, strict=True)
            )
        if ok:
            os.replace(tmp, copy)
            return ("OK", st.st_size, int(st.st_mtime), os.stat(copy).st_size, path)
        os.remove(tmp)
        return ("FAIL", st.st_size, int(st.st_mtime), 0, path)
    except Exception as exc:  # keep going; the original is untouched
        if os.path.exists(tmp):
            os.remove(tmp)
        return ("FAIL:%s" % type(exc).__name__, st.st_size, int(st.st_mtime), 0, path)


def originals(roots):
    for root in roots:
        for dirpath, _, files in os.walk(root):
            for name in sorted(files):
                if name.endswith(".npz") and not name.startswith("."):
                    yield os.path.join(dirpath, name)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("roots", nargs="+")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--workers", type=int, default=len(os.sched_getaffinity(0)))
    args = ap.parse_args()
    counts = {}
    with open(args.manifest, "a") as man, ProcessPoolExecutor(args.workers) as pool:
        for row in pool.map(deflate, originals(args.roots), chunksize=64):
            if row is None:
                counts["skipped"] = counts.get("skipped", 0) + 1
                continue
            counts[row[0]] = counts.get(row[0], 0) + 1
            man.write("\t".join(str(x) for x in row) + "\n")
    print(counts)
    return 0 if not any(k.startswith("FAIL") for k in counts) else 1


if __name__ == "__main__":
    sys.exit(main())
