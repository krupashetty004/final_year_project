from app.convert_archived_osm import convert, git_blob_sha
import pytest


def fixture():
    return {"osm3s": {"timestamp_osm_base": "2025-01-01T00:00:00Z"}, "elements": [
        {"type":"way","id":10,"nodes":[2,1],"tags":{"highway":"residential","oneway":"yes"}},
        {"type":"node","id":1,"lat":12.97,"lon":77.59},
        {"type":"node","id":2,"lat":12.98,"lon":77.60},
    ]}


def test_preserves_road_direction_and_nodes():
    root, meta = convert(fixture())
    assert [x.get("id") for x in root.findall("node")] == ["1","2"]
    assert [x.get("ref") for x in root.findall("way/nd")] == ["2","1"]
    assert root.find("way/tag[@k='oneway']").get("v") == "yes"
    assert meta["nodes"] == 2 and meta["ways"] == 1
    assert meta["osm_timestamp"] == "2025-01-01T00:00:00Z"


def test_rejects_missing_references():
    doc=fixture()
    doc["elements"].pop()
    with pytest.raises(ValueError):
        convert(doc)


def test_rejects_partial_response():
    doc=fixture()
    doc["remark"]="timeout"
    with pytest.raises(ValueError):
        convert(doc)


def test_git_blob_checksum():
    assert git_blob_sha(b"") == "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"
