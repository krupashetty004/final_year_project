"""Convert an independently archived OSMnx Overpass response to an OSRM input."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from xml.etree import ElementTree as ET

SOURCE_COMMIT = "7fbf27e54acc09a4087c753e33aaba5462c1f494"
SOURCE_BLOB = "570d181590ba47d0b0253bb0063b455f72499673"
SOURCE_URL = f"https://raw.githubusercontent.com/vivek2589/bangalore_graph_package/{SOURCE_COMMIT}/cache/9acbd3866194d5ac7e41b4fc75eaed75c1e2fd85.json"


def git_blob_sha(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def convert(doc):
    if not isinstance(doc, dict) or doc.get("remark") or not isinstance(doc.get("elements"), list):
        raise ValueError("Invalid or incomplete Overpass response")
    nodes = {}
    ways = {}
    for item in doc["elements"]:
        kind = item.get("type")
        if kind not in ("node", "way"):
            continue
        ident = item["id"]
        if type(ident) is not int or ident <= 0:
            raise ValueError("Invalid OSM ID")
        target = nodes if kind == "node" else ways
        if ident in target and target[ident] != item:
            raise ValueError("Conflicting duplicate OSM element")
        target[ident] = item
    root = ET.Element("osm", version="0.6", generator="retail-connect-archived-osm")
    road_ways = {i: w for i, w in ways.items() if w.get("tags", {}).get("highway") and len(w.get("nodes", [])) >= 2}
    refs = {n for w in road_ways.values() for n in w["nodes"]}
    if not road_ways or not refs.issubset(nodes):
        raise ValueError("Missing road ways or referenced nodes")
    def tags(element, obj):
        for k, v in sorted(obj.get("tags", {}).items()):
            ET.SubElement(element, "tag", k=str(k), v=str(v))
    for i in sorted(refs):
        obj = nodes[i]
        lat, lon = float(obj["lat"]), float(obj["lon"])
        if not math.isfinite(lat) or not math.isfinite(lon) or not -90 <= lat <= 90 or not -180 <= lon <= 180:
            raise ValueError("Invalid coordinate")
        element = ET.SubElement(root, "node", id=str(i), lat=str(lat), lon=str(lon), version="1")
        tags(element, obj)
    for i, obj in sorted(road_ways.items()):
        element = ET.SubElement(root, "way", id=str(i), version="1")
        for n in obj["nodes"]:
            ET.SubElement(element, "nd", ref=str(n))
        tags(element, obj)
    return root, {"nodes": len(refs), "ways": len(road_ways),
                  "osm_timestamp": doc.get("osm3s", {}).get("timestamp_osm_base"),
                  "scope": "Archived drive-network node/way extract; turn-restriction relations are not reconstructed."}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("graph", type=Path)
    p.add_argument("metadata", type=Path)
    a = p.parse_args()
    if a.source.stat().st_size > 50_000_000:
        p.error("Source exceeds the bounded archive size")
    raw = a.source.read_bytes()
    if git_blob_sha(raw) != SOURCE_BLOB:
        p.error("Source differs from pinned Git blob")
    root, metadata = convert(json.loads(raw))
    if metadata["ways"] < 100 or metadata["nodes"] < 100:
        p.error("Archive too small for regional pilot")
    ET.ElementTree(root).write(a.graph, encoding="utf-8", xml_declaration=True)
    metadata.update(source=SOURCE_URL, source_commit=SOURCE_COMMIT, source_git_blob=SOURCE_BLOB,
                    source_sha256=hashlib.sha256(raw).hexdigest(),
                    graph_sha256=hashlib.sha256(a.graph.read_bytes()).hexdigest(),
                    attribution="© OpenStreetMap contributors, ODbL: https://www.openstreetmap.org/copyright; archived by vivek2589/bangalore_graph_package")
    a.metadata.write_text(json.dumps(metadata, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
