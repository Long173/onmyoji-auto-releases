"""Boss candidates known to be common, and learning new ones."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

import parade_common
import parade_pick
import parade_rare
import paths

SHIPPED = parade_common.packed_path()
RARES = Path(paths.template("DemonParade", "rare"))


def _picture(seed, size=(160, 120)):
    """A figure of coloured patches: the same seed is the same shikigami."""
    patches = np.random.default_rng(seed).integers(40, 255, (8, 6, 3), np.uint8)
    return np.kron(patches, np.ones((size[0] // 8, size[1] // 6, 1), np.uint8))


def _lit(seed, x=450, y=250, column=1):
    """A pick screen with that figure lit up, and the candidate it was."""
    picture = _picture(seed)
    height, width = picture.shape[:2]
    frame = np.full((633, 1122, 3), 90, np.uint8)
    frame[y:y + height, x:x + width] = picture
    mask = np.zeros((633, 1122), np.uint8)
    mask[y:y + height, x:x + width] = 1
    return frame, parade_pick.Candidate(column, int(mask.sum()), 1.0, ((x, y),), mask)


@pytest.fixture(autouse=True)
def own_library(monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(parade_common, "packed_path", lambda: tmp_path / "common.npz")
    parade_common.reload_library()
    yield
    parade_common.reload_library()


def test_a_learned_common_is_known_from_then_on_and_after_a_restart():
    assert not parade_common.is_known(parade_common.of_candidate(*_lit(1)))

    assert parade_common.learn(*_lit(1))

    assert parade_common.is_known(parade_common.of_candidate(*_lit(1)))
    parade_common.reload_library()
    assert parade_common.is_known(parade_common.of_candidate(*_lit(1)))


def test_a_common_swaying_a_little_is_still_known():
    parade_common.learn(*_lit(1))

    assert parade_common.is_known(parade_common.of_candidate(*_lit(1, x=458, y=246)))


def test_another_shikigami_is_not_taken_for_a_known_common():
    parade_common.learn(*_lit(1))

    assert not parade_common.is_known(parade_common.of_candidate(*_lit(2)))


def test_a_known_common_is_known_in_every_column():
    """It is drawn at another angle there, in the same colours."""
    parade_common.learn(*_lit(1))

    assert parade_common.is_known(parade_common.of_candidate(*_lit(1, x=750, column=3)))


def test_the_same_common_is_learned_once():
    assert parade_common.learn(*_lit(1))
    assert not parade_common.learn(*_lit(1))

    assert len(list(parade_common.learned_dir().glob("*.png"))) == 1


def test_a_packed_library_reads_back(tmp_path):
    samples = [parade_common.of_candidate(*_lit(seed)) for seed in (1, 2)]
    parade_common.pack(samples, parade_common.packed_path())
    parade_common.reload_library()

    assert len(parade_common.library()) == 2
    assert all(parade_common.is_known(s) for s in samples)
    assert not parade_common.is_known(parade_common.of_candidate(*_lit(3)))


def test_a_picture_cut_short_does_not_cost_the_whole_library():
    """The app can be closed while one is being written."""
    parade_common.learn(*_lit(1))
    (parade_common.learned_dir() / "20261227-120000_c2_x450_y250.png").write_bytes(b"")
    parade_common.reload_library()

    assert parade_common.is_known(parade_common.of_candidate(*_lit(1)))


def test_a_library_of_another_kind_is_left_out():
    np.savez_compressed(str(parade_common.packed_path()), marks=np.zeros((3, 7), np.float16))
    parade_common.reload_library()

    assert len(parade_common.library()) == 0
    assert not parade_common.is_known(parade_common.of_candidate(*_lit(1)))


def test_the_shipped_library_knows_no_ssr():
    """One would be passed over every time it was offered."""
    shipped = parade_common.read_packed(SHIPPED)
    rares = [parade_rare.read_sample(path) for path in sorted(RARES.glob("*.png"))]

    assert len(shipped) > 300 and len(rares) > 30
    for rare in rares:
        seen = parade_common.mark(rare.image, rare.mask)
        assert not parade_common.is_known(seen, shipped), rare.name
