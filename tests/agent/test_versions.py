"""Version numbers on the two channels (shared/starglance_shared/versions.py)."""

import pytest
from starglance_shared.versions import (
    from_tag,
    is_beta,
    newer,
    newest,
    release_tag,
    version_key,
    version_name,
)


def test_a_beta_comes_between_the_release_before_it_and_its_own():
    order = ["1.4.5", "1.4.10", "1.5.0b1", "1.5.0b2", "1.5.0b10", "1.5.0", "1.5.1b1", "1.5.1"]
    assert sorted(reversed(order), key=version_key) == order
    assert newer("1.5.0", "1.5.0b10") and not newer("1.5.0b1", "1.5.0")
    assert not newer("1.5.0b1", "1.5.0b1")
    assert newest(["1.4.5", None, "1.5.0b2", "junk", "1.5.0b1"]) == "1.5.0b2"
    assert newest([None, "junk"]) is None


@pytest.mark.parametrize(
    ("version", "tag", "name"),
    [("1.5.0", "v1.5.0", "1.5.0"), ("1.5.0b2", "v1.5.0-beta.2", "1.5.0 beta 2")],
)
def test_tags_and_names(version, tag, name):
    assert release_tag(version) == tag and from_tag(tag) == version
    assert version_name(version) == name


def test_only_release_versions_count():
    for junk in (None, "", "dev", "1.5", "1.5.0-beta.2", "1.5.0rc1", "v1.5.0", "1.5.0b", 150):
        assert version_key(junk) is None and not is_beta(junk)
        assert not newer(junk, "0.0.1") and not newer("9.9.9", junk)
    for tag in (None, "1.5.0", "v1.5.0b2", "v1.5.0-beta", "v1.5.0-beta.2/../x", "v1.5.0-rc.1"):
        assert from_tag(tag) is None
    with pytest.raises(ValueError, match="Not a version"):
        release_tag("../../evil")


def test_todays_stable_apps_dont_take_a_betas_number_for_news():
    """1.4.5 and before compare versions with ``version_tuple``: a beta hub's version must mean
    nothing to them, or it would tell every Stable player to update."""
    from starglance_shared import version_tuple

    assert version_tuple("1.5.0b1") is None
