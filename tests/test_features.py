"""The extra test with learned image features (report/features.py): the parts that can be checked
without the model and without 3RScan."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "report"))

import features
from box_features import MEAN, SIDE, SPREAD, cut_out

from psm.io import read_room
from psm.memory import identity
from psm.memory.stays import Stay, StayBook
from psm.perception import Perceiver
from psm.store import AsOfStore

ROOM = Path("data_small/obs/syn_dev_00")


@pytest.fixture(scope="module")
def frames():
    seen = AsOfStore(read_room(ROOM)[0]).view(float("inf")).frames
    return [f for f in seen if f.boxes][:12]


def vectors_for(frames, size=384):
    """A different vector for every box, so that a mix-up would show."""
    rng = np.random.default_rng(0)
    return {(f.frame_id, b.box_id): rng.normal(size=size) for f in frames for b in f.boxes}


def test_a_box_is_cut_out_upright_on_a_grey_square():
    picture = np.zeros((100, 200, 3), dtype=np.uint8)
    picture[40:60, 50:150] = (255, 0, 0)  # lies on its side: 100 wide, 20 high
    picture[40:60, 50:60] = (0, 0, 255)  # its left end is the top once it stands upright
    piece = cut_out(picture, (50, 40, 150, 60))
    assert piece.shape == (3, SIDE, SIDE)
    shown = np.round((piece.transpose(1, 2, 0) * SPREAD + MEAN) * 255)
    middle = SIDE // 2
    assert np.allclose(shown[middle, 5], 255 * MEAN, atol=2)  # filled up with grey
    assert shown[30, middle].argmax() == 2 and shown[200, middle].argmax() == 0


def test_only_the_looks_change_and_each_box_keeps_its_own(frames):
    plain, vectors = Perceiver(), vectors_for(frames)
    only, both = features.WithFeatures(False, vectors), features.WithFeatures(True, vectors)
    for f in frames:
        for d, v, b in zip(plain(f), only(f), both(f), strict=True):
            mine = vectors[(d.frame_id, d.box_id)]
            assert np.array_equal(v.color, mine)
            assert np.array_equal(b.color, np.r_[d.color, mine])
            assert d.box_id == v.box_id and np.array_equal(d.points, v.points)
        assert only(f) is only(f)


def test_the_new_input_is_the_angle_between_the_mean_vectors(frames, monkeypatch):
    for name in ("summary", "features", "LOOKS", "FEATURES"):
        monkeypatch.setattr(identity, name, getattr(identity, name))  # put back afterwards
    plain = {k: tuple(v) for k, v in identity.FEATURES.items()}
    looks, before = identity.LOOKS, (identity.summary, identity.features)
    vectors, books = vectors_for(frames), []
    for perceive in (Perceiver(), features.WithFeatures(True, vectors)):
        book = StayBook()
        for f in frames:
            book.add(f, perceive(f), perceive.look(f))
        books.append(book)
    usual, seen = books
    assert usual.of == seen.of  # which boxes belong together does not depend on looks
    a, b = 0, next(s.index for s in usual.stays if s.index and len(s.frames) > 1)
    old = before[1](
        usual.stays[a], usual.stays[b], before[0](usual.stays[a]), before[0](usual.stays[b])
    )
    features.add_look()
    new = identity.features(
        *(seen.stays[i] for i in (a, b)), *(identity.summary(seen.stays[i]) for i in (a, b))
    )
    look = new.pop("look")
    assert new == pytest.approx(old)  # colour and all other inputs are what they were
    mean = [sum(vectors[k] for k, i in seen.of.items() if i == s) for s in (a, b)]
    cosine = mean[0] @ mean[1] / np.linalg.norm(mean[0]) / np.linalg.norm(mean[1])
    assert look == pytest.approx(1 - cosine)
    assert identity.LOOKS == looks + 1
    assert identity.FEATURES == {k: ("look", *v) for k, v in plain.items()}


def test_a_stay_without_vectors_is_never_compared():
    """Every box with depth has a vector; a missing one stops the run instead of counting as 0."""
    with pytest.raises(FileNotFoundError):
        features.WithFeatures()._vector(type("D", (), {"frame_id": "none_v0_0000", "box_id": "b"}))
    assert not len(Stay(0, 0).color)
