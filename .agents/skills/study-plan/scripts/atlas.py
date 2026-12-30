"""Look up Natural Earth populated places and prepare workbook maps offline."""

import argparse
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import unicodedata


ATLAS = Path(__file__).resolve().parents[1] / "assets/atlas.json"
SHA256 = "3cf8af865ac5051c6bda0a7976dea45a0d56f92999e5a2265f32a8d27e08d0d7"
SOURCE = "Natural Earth · v5.1.2 · 1:10m populated places, 1:50m land"
WIDTH, HEIGHT = 800, 480


def _key(name):
    text = unicodedata.normalize("NFD", " ".join(name.casefold().split()))
    return "".join(c for c in text if not unicodedata.combining(c))


@lru_cache(maxsize=1)
def _data():
    try:
        data = ATLAS.read_bytes().replace(b"\r\n", b"\n")
    except OSError as exc:
        raise ValueError("Missing map data. Restore assets/atlas.json from this skill version.") from exc
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Map data does not match this skill version. Restore the bundled atlas.")
    raw = json.loads(data)
    names = {}
    for identifier, (name, country, region, lon, lat) in raw["places"].items():
        # Two Granada labels contain an invisible trailing left-to-right mark.
        name = name.rstrip("\u200e")
        record = dict(id=identifier, name=name, country=country, region=region, lon=lon, lat=lat)
        names.setdefault(_key(name), []).append(record)
    rings = []
    for ring in raw["land"]:
        xs, ys = zip(*ring)
        rings.append((min(xs), max(xs), min(ys), max(ys), ring))
    return names, rings


def lookup(name, country=None):
    """Suggestions for authors. Never silently select a partial or ambiguous match."""
    names, _ = _data()
    term = _key(name)
    groups = [names[term]] if term in names else (group for key, group in names.items() if term in key)
    return [dict(row) for rows in groups for row in rows
            if country is None or _key(row["country"]) == _key(country)]


def _resolve(place):
    name, area = place["name"], place["country"]
    rows = [row for row in _data()[0].get(_key(name), ()) if _key(row["country"]) == _key(area)]
    if "id" in place:
        rows = [row for row in rows if row["id"] == place["id"]]
    if len(rows) != 1:
        issue = "Ambiguous place. Supply its id" if rows else "No exact atlas match"
        raise ValueError(f"{issue} for {name}, {area}. Check the name, country and id using scripts/atlas.py")
    return dict(rows[0])


def _delta(angle):
    return (angle + 180) % 360 - 180


def _distance(a, b):
    """Rounded great-circle km on a sphere, independent of screen coordinates."""
    lat, other = math.radians(a["lat"]), math.radians(b["lat"])
    lon = math.radians(_delta(a["lon"] - b["lon"]))
    h = math.sin((lat - other)/2)**2 + math.cos(lat)*math.cos(other)*math.sin(lon/2)**2
    return round(2 * 6371 * math.asin(math.sqrt(min(1, h))))


def _view(points):
    # Discard the largest empty arc so the Pacific can be the middle of a map.
    xs = sorted(row["lon"] for row in points)
    gap, end = max((b - a, a) for a, b in zip(xs, xs[1:] + [xs[0]+360]))
    span = 360-gap
    lon = _delta(end - span/2)
    bottom, top = min(p["lat"] for p in points), max(p["lat"] for p in points)
    lat = (bottom + top)/2
    # Equirectangular at a local standard parallel. Limit magnification of
    # generalized coastlines and leave room for markers on all four sides.
    factor = max(.32, math.cos(math.radians(lat)))
    scale = min(90, 360 / max(1, top-bottom), 640 / max(1, span*factor))
    return dict(lon=round(lon, 9), lat=round(lat, 9),
                sx=round(max(WIDTH/360, scale*factor), 9), sy=round(scale, 9))


def _clip(ring, axis, edge, sign):
    """Clip one edge of a polygon in unwrapped screen coordinates."""
    if not ring:
        return []
    cut = []
    a = ring[-1]
    inside = (a[axis] - edge) * sign >= 0
    for b in ring:
        keep = (b[axis] - edge) * sign >= 0
        if keep != inside:
            t = (edge-a[axis]) / (b[axis]-a[axis])
            cut.append((a[0] + (b[0]-a[0])*t, a[1] + (b[1]-a[1])*t))
        if keep:
            cut.append(b)
        a, inside = b, keep
    return cut


def _land(view):
    # Only the relevant coastlines enter the HTML. The fixed numeric path
    # contains no learner or author text. Include both sides of the date line.
    cx, cy, sx, sy = (view[k] for k in ("lon", "lat", "sx", "sy"))
    half_x, half_y = (WIDTH/2+2)/sx, (HEIGHT/2+2)/sy
    paths = []
    for west, east, south, north, ring in _data()[1]:
        if south > cy+half_y or north < cy-half_y:
            continue
        for shift in (-360, 0, 360):
            if west+shift > cx+half_x or east+shift < cx-half_x:
                continue
            xy = [(WIDTH/2+(x+shift-cx)*sx, HEIGHT/2+(cy-y)*sy) for x, y in ring]
            for axis, edge, sign in ((0, -2, 1), (0, WIDTH+2, -1), (1, -2, 1), (1, HEIGHT+2, -1)):
                xy = _clip(xy, axis, edge, sign)
            vertices = []
            for x, y in xy:
                # Tenths of a pixel. Keep small islands and remove duplicate vertices.
                pt = (round(10*x), round(10*y))
                if not vertices or vertices[-1] != pt:
                    vertices.append(pt)
            if len(vertices) >= 3:
                paths.append("M" + " ".join(f"{x},{y}" for x, y in vertices) + "Z")
    return "".join(paths)


def compile_map(places):
    points = [_resolve(place) for place in places]
    if len({p["id"] for p in points}) != len(points):
        raise ValueError("Use each atlas place only once")
    view = _view(points)
    for p in points:
        p["x"] = round(WIDTH/2 + _delta(p["lon"] - view["lon"])*view["sx"], 3)
        p["y"] = round(HEIGHT/2 + (view["lat"] - p["lat"])*view["sy"], 3)
        p["km"] = [_distance(p, q) for q in points]
    return dict(staged=False, frames=points, view=view, land=_land(view), source=SOURCE)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", help="Place name or part of one")
    parser.add_argument("--country", help="Exact atlas country or area label")
    args = parser.parse_args()
    if not args.name.strip():
        parser.error("Supply a place name")
    try:
        rows = lookup(args.name, args.country)
    except ValueError as exc:
        parser.error(str(exc))
    if not rows:
        parser.error("No match. Check spelling or try a nearby covered place.")
    if len(rows) > 50:
        parser.error("More than 50 matches. Use a longer name or --country.")
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
