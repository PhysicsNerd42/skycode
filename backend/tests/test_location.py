import pytest
import yaml
from app.lessons import build_curriculum
from app.location import LocationError, localize, neighbors, resolve, stations, unknown_placeholders


@pytest.mark.parametrize("zip_code,station", [
    ("", "KOKC"), ("11371", "KLGA"), ("80202", "KBJC"), ("99501", "PANC"), ("02139", "KBOS"), ("67801", "KDDC"),
])
def test_nearest_station(zip_code, station):
    assert resolve(zip_code).id == station


def test_station_override_wins_and_accepts_three_letters():
    assert resolve("11371", "sea").id == "KSEA"


@pytest.mark.parametrize("zip_code,station", [("1234", ""), ("abcde", ""), ("", "XXXX")])
def test_bad_settings_are_explained(zip_code, station):
    with pytest.raises(LocationError):
        resolve(zip_code, station)


def test_comparison_stations_never_share_a_state_with_home():
    for station in stations().values():
        near, far = neighbors(station)
        assert len({station.state, near["state"], far["state"]}) == 3
        assert len({station.id, near["station"], far["station"]}) == 3


@pytest.mark.parametrize("station,hour,noon", [("KOKC", "11", "11 AM"), ("KLGA", "12", "12 PM (noon)"), ("PHNL", "7", "7 AM")])
def test_clock_placeholders(station, hour, noon):
    assert localize(["{{local:17}}", "{{clock:17}}"], resolve("", station)) == [hour, noon]


def test_localize_leaves_python_braces_alone():
    text = 'f"{temp}" + "{{other}}"'
    assert localize(text) == text
    assert unknown_placeholders(text) == ["{{other}}"]


def test_curriculum_has_no_unfilled_placeholders():
    assert unknown_placeholders(yaml.safe_dump(build_curriculum({}), allow_unicode=True)) == []
