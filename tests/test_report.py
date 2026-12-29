"""The report must say what the saved outputs say."""

import re
import sys

import pytest

sys.path.insert(0, "report")
import build


def test_every_number_in_the_report_comes_from_a_saved_output():
    text, missing = build.written()
    assert missing == 0
    assert "{{" not in text and "}}" not in text
    assert len(re.findall("<img", text)) >= 9  # the pictures are inside the page


def test_the_build_stops_when_an_output_says_something_else(tmp_path):
    saved = tmp_path / "output.txt"
    saved.write_text("38 of 143 were matched")
    assert build.seen("38", saved, "38 of 143") == "38"
    with pytest.raises(SystemExit, match="no longer says"):
        build.seen("39", saved, "39 of 143")
