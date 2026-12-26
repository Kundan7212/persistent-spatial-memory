import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from psm.schema import Box, FrameError
from psm.store import AsOfStore, FutureReadError, ObservationLog
from tests.conftest import make_frame


@given(
    times=st.lists(st.integers(0, 1000), min_size=1, max_size=30, unique=True),
    t=st.integers(-1, 1001),
)
def test_view_holds_exactly_the_frames_up_to_t(times, t):
    log = ObservationLog(make_frame(f"f{x}", x) for x in sorted(times))
    view = AsOfStore(log).view(t)
    assert [f.t for f in view.frames] == [x for x in sorted(times) if x <= t]


def test_reading_a_later_frame_raises(frame):
    view = AsOfStore(ObservationLog([frame("a", 1), frame("b", 2)])).view(1)
    assert view.frame("a").t == 1
    with pytest.raises(FutureReadError):
        view.frame("b")


def test_later_frames_do_not_change_an_existing_view(frame):
    log = ObservationLog([frame("a", 1)])
    view = AsOfStore(log).view(5)
    log.append(frame("b", 2))
    assert [f.frame_id for f in view.frames] == ["a"]


def test_log_only_grows_forwards(frame):
    log = ObservationLog([frame("a", 5, visit=1)])
    for bad in (frame("b", 5, visit=1), frame("a", 6, visit=1), frame("c", 7, visit=0)):
        with pytest.raises(FrameError):
            log.append(bad)


@pytest.mark.parametrize(
    ("pose", "message"),
    [
        (np.full((4, 4), np.nan), "not finite"),
        (np.diag([2.0, 2, 2, 1]), "not a rigid"),
        (np.diag([1.0, 1, -1, 1]), "not a rigid"),
    ],
)
def test_bad_pose_is_refused_with_the_frame_name(frame, pose, message):
    with pytest.raises(FrameError, match=f"f9.*{message}"):
        ObservationLog([frame("f9", pose=pose)])


def test_bad_images_and_boxes_are_refused(frame):
    empty = lambda: (np.zeros((8, 8, 3), np.uint8), np.zeros((8, 8), np.float32))  # noqa: E731
    with pytest.raises(FrameError, match="no readings"):
        frame(load=empty).images()
    with pytest.raises(FrameError, match="empty or not finite"):
        ObservationLog([frame(boxes=[Box("b", (5, 5, 5, 9))])])
