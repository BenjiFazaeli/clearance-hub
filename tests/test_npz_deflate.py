import importlib.util
import os
import zipfile
from pathlib import Path

import numpy as np

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "npz_deflate.py"
spec = importlib.util.spec_from_file_location("npz_deflate", SCRIPT)
npz_deflate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(npz_deflate)


def write_store(path):
    arrays = {
        "request/observation/exterior_image_1_left": np.zeros((224, 224, 3), np.uint8),
        "request/observation/joint_position": np.arange(7, dtype=np.float64),
        "noise": np.linspace(0, 1, 32, dtype=np.float32).reshape(16, 2),
    }
    np.savez(path, **arrays)
    return arrays


def test_copy_is_deflated_identical_and_original_untouched(tmp_path):
    original = tmp_path / "decision_00000.npz"
    arrays = write_store(original)
    before = (original.read_bytes(), os.stat(original).st_mtime_ns)

    row = npz_deflate.deflate(str(original))

    status, size, mtime, copy_size, path = row
    copy = tmp_path / ".decision_00000.npz.deflated"
    assert status == "OK" and path == str(original) and size == len(before[0])
    assert (original.read_bytes(), os.stat(original).st_mtime_ns) == before  # never touched
    assert copy.stat().st_size == copy_size < size
    with zipfile.ZipFile(copy) as z:
        assert all(i.compress_type == zipfile.ZIP_DEFLATED for i in z.infolist())
    with np.load(copy, allow_pickle=False) as loaded:
        assert sorted(loaded.files) == sorted(arrays)
        for key, value in arrays.items():
            assert loaded[key].dtype == value.dtype and np.array_equal(loaded[key], value)
    assert not list(tmp_path.glob("*.tmp"))


def test_rerun_and_compressed_files_are_skipped(tmp_path):
    stored = tmp_path / "decision_00000.npz"
    write_store(stored)
    assert npz_deflate.deflate(str(stored))[0] == "OK"
    assert npz_deflate.deflate(str(stored)) is None  # copy exists

    compressed = tmp_path / "decision_00001.npz"
    np.savez_compressed(compressed, a=np.ones(4))
    assert npz_deflate.deflate(str(compressed)) is None
    assert not (tmp_path / ".decision_00001.npz.deflated").exists()


def test_walk_skips_hidden_copies(tmp_path):
    write_store(tmp_path / "decision_00000.npz")
    npz_deflate.deflate(str(tmp_path / "decision_00000.npz"))
    assert [Path(p).name for p in npz_deflate.originals([str(tmp_path)])] == ["decision_00000.npz"]
