import importlib.util
import os
import zipfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "npz_deflate.py"
spec = importlib.util.spec_from_file_location("npz_deflate", SCRIPT)
npz_deflate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(npz_deflate)

# Members shaped like np.savez output: STORED .npy entries (the bytes need not be real .npy here).
MEMBERS = {
    "request/observation/exterior_image_1_left.npy": bytes(224 * 224 * 3),
    "request/observation/joint_position.npy": bytes(range(56)),
    "noise.npy": b"\x01\x02" * 64,
}


def write_stored(path, members=MEMBERS):
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as z:
        for name, data in members.items():
            z.writestr(name, data)


def copy_of(path):
    return path.parent / ("." + path.name + ".deflated")


def test_copy_is_deflated_identical_and_original_untouched(tmp_path):
    original = tmp_path / "decision_00000.npz"
    write_stored(original)
    before = (original.read_bytes(), os.stat(original).st_mtime_ns)

    status, size, mtime, copy_size, path = npz_deflate.deflate(str(original))

    copy = copy_of(original)
    assert status == "OK" and path == str(original) and size == len(before[0])
    assert (original.read_bytes(), os.stat(original).st_mtime_ns) == before  # never touched
    assert copy.stat().st_size == copy_size < size
    with zipfile.ZipFile(copy) as z:
        infos = z.infolist()
        assert [i.filename for i in infos] == list(MEMBERS)
        assert all(i.compress_type == zipfile.ZIP_DEFLATED for i in infos)
        assert {i.filename: z.read(i) for i in infos} == MEMBERS
    assert not list(tmp_path.glob("*.tmp"))


def test_rerun_and_compressed_files_are_skipped(tmp_path):
    stored = tmp_path / "decision_00000.npz"
    write_stored(stored)
    assert npz_deflate.deflate(str(stored))[0] == "OK"
    assert npz_deflate.deflate(str(stored)) is None  # copy exists

    compressed = tmp_path / "decision_00001.npz"
    with zipfile.ZipFile(compressed, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("a.npy", b"\x00" * 100)
    assert npz_deflate.deflate(str(compressed)) is None
    assert not copy_of(compressed).exists()


def test_walk_skips_hidden_copies(tmp_path):
    write_stored(tmp_path / "decision_00000.npz")
    npz_deflate.deflate(str(tmp_path / "decision_00000.npz"))
    assert [Path(p).name for p in npz_deflate.originals([str(tmp_path)])] == ["decision_00000.npz"]


def test_np_load_reads_the_copy_unchanged(tmp_path):
    np = pytest.importorskip("numpy")  # not in the hub's CI environment; runs where numpy exists
    arrays = {"request/observation/joint_position": np.arange(7.0), "noise": np.ones((16, 2), np.float32)}
    original = tmp_path / "decision_00000.npz"
    np.savez(original, **arrays)
    assert npz_deflate.deflate(str(original))[0] == "OK"
    with np.load(copy_of(original), allow_pickle=False) as loaded:
        for key, value in arrays.items():
            assert loaded[key].dtype == value.dtype and np.array_equal(loaded[key], value)
