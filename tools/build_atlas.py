"""Rebuild the offline atlas from two pinned Natural Earth GeoJSON files."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
ATLAS = ROOT / ".agents/skills/study-plan/assets/atlas.json"
SOURCE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/"
PLACES = "ne_10m_populated_places.geojson"
LAND = "ne_50m_land.geojson"
HASHES = {
    PLACES: "9b8e3de09048ef00dfc70357dbb9fa324493f214b5e0ae4daf1aa79a8d10116b",
    LAND: "e874b27a51d146452be360cafb3cc50c86001074a67d534113e6534682f9826b",
}


def features(filename, directory):
    if directory is None:
        with urlopen(SOURCE + filename, timeout=60) as response:
            data = response.read(25_000_000)
    else:
        data = (directory / filename).read_bytes()
    if hashlib.sha256(data).hexdigest() != HASHES[filename]:
        raise ValueError(f"Unexpected SHA-256 for {filename}. Check the release and file bytes.")
    source = json.loads(data)
    if source["crs"]["properties"]["name"] != "urn:ogc:def:crs:OGC:1.3:CRS84":
        raise ValueError("Expected WGS 84 longitude, latitude coordinates")
    return source["features"]


def check_point(point):
    x, y = point
    if not (-180 <= x <= 180 and -90 <= y <= 90):
        raise ValueError(f"Out of bounds coordinate {point}")


def places(records):
    result = {}
    for record in records:
        props, geometry = record["properties"], record["geometry"]
        key = str(props["NE_ID"])
        if geometry["type"] != "Point" or not key.isdecimal() or key in result:
            raise ValueError(f"Expected a unique point ID at {key}")
        area = props["ADM0NAME"]
        if key == "1159151731":
            # The one spelling correction to the source labels. See docs/atlas.md.
            if (props["NAME"], area, props["SOV0NAME"]) != ("Wanaka", "Necw Zealand", "New Zealand"):
                raise ValueError("Recheck the Wanaka spelling correction against this release")
            area = props["SOV0NAME"]
        if not props["NAME"] or not area:
            raise ValueError(f"Missing place label at {key}")
        point = geometry["coordinates"]
        check_point(point)
        # Legacy coordinate attributes differ from geometry. Use them only
        # as a coarse check for swapped axes or gross extraction errors.
        if abs(point[0] - props["LONGITUDE"]) > 1 or abs(point[1] - props["LATITUDE"]) > 1:
            raise ValueError(f"Check axis order for {key}")
        result[key] = [props["NAME"], area, props["ADM1NAME"] or "", *point]
    return result


def land(records):
    exterior, holes = [], []
    for record in records:
        geometry = record["geometry"]
        polygons = geometry["coordinates"]
        if geometry["type"] == "Polygon":
            polygons = [polygons]
        elif geometry["type"] != "MultiPolygon":
            raise ValueError("Expected land polygons")
        for polygon in polygons:
            for ring in polygon:
                if len(ring) < 4 or ring[0] != ring[-1]:
                    raise ValueError("Invalid or unclosed land ring")
                previous = ring[0]
                for point in ring:
                    check_point(point)
                    if abs(point[0] - previous[0]) > 180:
                        raise ValueError("Land must already be split at the antimeridian")
                    previous = point
            exterior.append(polygon[0])
            holes.extend(polygon[1:])
    # One compound path with even-odd fill retains the Caspian Sea.
    return exterior + holes


def build(directory):
    atlas = {"places": places(features(PLACES, directory)), "land": land(features(LAND, directory))}
    if len(atlas["places"]) != 7342 or len(atlas["land"]) != 1422:
        raise ValueError("Unexpected place or ring count for this release")
    return (json.dumps(atlas, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--sources", type=Path, help="Folder with the two original GeoJSON files")
    source.add_argument("--download", action="store_true", help="Read the two pinned files from GitHub")
    parser.add_argument("--output", type=Path, default=ATLAS, help="Atlas file (default: bundled asset)")
    parser.add_argument("--check", action="store_true", help="Compare bytes without writing anything")
    args = parser.parse_args()
    try:
        data = build(args.sources)
        if args.check:
            if args.output.read_bytes() != data:
                raise ValueError(f"Atlas differs from the pinned sources at {args.output}")
        else:
            args.output.write_bytes(data)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"{'Checked' if args.check else 'Built'} {args.output}  SHA-256 {hashlib.sha256(data).hexdigest()}")


if __name__ == "__main__":
    main()
