"""Validate a data-only lesson visual and compile checked offline states."""

import argparse
import ast
import itertools
import json
import math
import operator
from pathlib import Path
import re


COLORS = ("ink", "muted", "paper", "blue", "teal", "amber", "rose", "violet", "none")
SHAPES = {"line": 4, "rect": 4, "circle": 3, "ellipse": 4, "text": 2, "polygon": 0, "polyline": 0}
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.Mod: operator.mod, ast.UAdd: operator.pos,
       ast.USub: operator.neg, ast.Lt: operator.lt, ast.LtE: operator.le,
       ast.Gt: operator.gt, ast.GtE: operator.ge, ast.Eq: operator.eq, ast.NotEq: operator.ne}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def tangent(angle):
    check(angle % 180 != 90, "tan is undefined at this angle")
    return math.tan(math.radians(angle))


FUNCTIONS = {"sin": lambda x: math.sin(math.radians(x)), "cos": lambda x: math.cos(math.radians(x)),
             "tan": tangent, "sqrt": math.sqrt, "abs": abs, "floor": math.floor,
             "ceil": math.ceil, "min": min, "max": max}


def fields(obj, required, optional=""):
    check(isinstance(obj, dict), "Expected an object")
    missing = set(required.split()) - obj.keys()
    extra = obj.keys() - set((required + " " + optional).split())
    check(not missing, f"Missing fields {sorted(missing)}")
    check(not extra, f"Unknown fields {sorted(map(str, extra))}")


def items(seq, least, most, what):
    check(isinstance(seq, list) and least <= len(seq) <= most, f"Use {least} to {most} {what}")
    return seq


def label(value, limit, optional=False):
    check(isinstance(value, str) and (optional or value.strip()) and len(value) <= limit
          and value.isprintable(), f"Expected printable text up to {limit} characters")


def integer(value, low, high):
    check(type(value) is int and low <= value <= high, f"Expected an integer from {low} to {high}")
    return value


def expression(source, names, location, budget):
    """Translate only the listed arithmetic nodes into numeric operations."""
    if type(source) is int:
        integer(source, -10**9, 10**9)
        return lambda env: source
    check(isinstance(source, str) and 0 < len(source) <= 120
          and re.fullmatch(r"[a-z0-9_., ()+*/%<>=!-]+", source),
          f"{location} needs a short arithmetic expression")
    try:
        tree = ast.parse(source.strip(), mode="eval")
    except (SyntaxError, ValueError, RecursionError) as error:
        raise ValueError(f"{location} has invalid syntax") from error
    cost = len(list(ast.walk(tree)))
    check(cost <= 64, f"{location} is too complex")

    def parse(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            check(abs(node.value) <= 10**9, f"{location} constant out of range")
            return lambda env: node.value
        if isinstance(node, ast.Name):
            check(node.id in names, f"{location} uses unknown name {node.id}")
            return operator.itemgetter(node.id)
        if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
            op, args = OPS[type(node.op)], [node.operand]
        elif isinstance(node, ast.BinOp) and type(node.op) in OPS:
            op, args = OPS[type(node.op)], [node.left, node.right]
        elif isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in OPS:
            op, args = OPS[type(node.ops[0])], [node.left, node.comparators[0]]
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
              and node.func.id in FUNCTIONS and not node.keywords):
            op, args = FUNCTIONS[node.func.id], node.args
            check(len(args) == (2 if op in (min, max) else 1), f"{location} has wrong argument count")
        else:
            raise ValueError(f"{location} contains an unsupported operation")
        operands = [parse(arg) for arg in args]

        def compute(env):
            result = op(*(operand(env) for operand in operands))
            if not abs(result) <= 10**9:
                raise ArithmeticError("magnitude exceeds one billion")
            return int(result) if type(result) is bool else result
        return compute

    calculate = parse(tree.body)

    def resolve(env):
        budget[0] -= cost
        check(budget[0] >= 0, "Diagram too complex. Reduce repetitions or slider positions")
        try:
            return calculate(env)
        except (ArithmeticError, ValueError) as error:
            raise ValueError(f"{location} ({source}) failed — {error}") from error
    return resolve


def prepare_layer(layer, names, index, budget):
    fields(layer, "shape coords", "color fill width count when text")
    shape = layer["shape"]
    check(isinstance(shape, str) and shape in SHAPES, "Unknown shape")
    check(layer.get("color", "ink") in COLORS and layer.get("fill", "none") in COLORS,
          "Choose a named palette color")
    integer(layer.get("width", 2), 1, 8)
    if shape == "text":
        label(layer.get("text"), 32)
    else:
        check(layer.get("text", "") == "", "Only text layers can have text")
    size = SHAPES[shape]
    coords = items(layer["coords"], size or (6 if shape == "polygon" else 4), size or 64, "coordinates")
    check(size or len(coords) % 2 == 0, "Supply coordinate pairs")
    key = f"layers[{index}]"
    count = expression(layer.get("count", "1"), names, key + ".count", budget)
    local = names | {"i"}
    when = expression(layer.get("when", "1"), local, key + ".when", budget)
    points = [expression(v, local, f"{key}.coords[{j}]", budget) for j, v in enumerate(coords)]
    return shape, count, when, points


def check_bounds(shape, coords):
    x, y = coords[:2]
    if shape in ("circle", "ellipse"):
        rx, ry = coords[2], coords[-1]
        check(rx >= 0 and ry >= 0, "Negative radius")
        coords = [x - rx, y - ry, x + rx, y + ry]
    if shape == "rect":
        w, h = coords[2:]
        check(w >= 0 and h >= 0, "Negative rectangle dimension")
        coords = [x, y, x + w, y + h]
    check(all(0 <= c <= (180 if j % 2 else 320) for j, c in enumerate(coords)),
          "Geometry outside the 320 × 180 canvas")


def numeric(value, where):
    """Accept JSON numbers or portable numeric strings, never formulas or markup."""
    if type(value) is int:
        return integer(value, -10**6, 10**6)
    check(type(value) in (float, str) and re.fullmatch(r"-?[0-9]{1,7}(?:\.[0-9]{1,4})?", str(value)),
          f"{where} needs a decimal number with up to four fractional digits")
    result = float(value)
    check(abs(result) <= 10**6, f"{where} is outside ±1000000")
    return result or 0


def distinct(labels, where):
    check(len({s.strip().casefold() for s in labels}) == len(labels), f"Use distinct {where}")


def scale(axis, extra=""):
    fields(axis, "label unit " + extra)
    label(axis["label"], 48)
    label(axis["unit"], 12, True)


def graph_frames(spec):
    """Keep real spacing between observations. No browser-side formula evaluation."""
    scale(spec["x"], "points")
    scale(spec["y"], "digits")
    digits = integer(spec["y"]["digits"], 0, 4)
    points = [numeric(v, "x.points") for v in items(spec["x"]["points"], 2, 64, "x points")]
    check(all(a < b for a, b in zip(points, points[1:])), "x points must increase strictly")
    frames = [[x, []] for x in points]
    budget = [50000]
    for j, series in enumerate(items(spec["series"], 1, 3, "series")):
        key = f"series[{j}]"
        fields(series, "label", "expr values")
        label(series["label"], 48)
        check(("expr" in series) != ("values" in series), f"{key} needs exactly one of expr or values")
        if "expr" in series:
            fn = expression(series["expr"], {"x"}, key + ".expr", budget)
            for x, row in frames:
                try:
                    result = fn({"x": x})
                    check(abs(result) <= 10**6, "Graph result outside ±1000000")
                    row.append(round(result, digits) or 0)
                except ValueError as error:
                    raise ValueError(f"{key} at x={x} — {error}") from error
        else:
            samples = items(series["values"], len(points), len(points), f"values for {key}")
            for (_, row), sample in zip(frames, samples):
                result = numeric(sample, key + ".values")
                check(round(result, digits) == result, f"Increase y.digits to preserve {key} values")
                row.append(result)
    distinct([s["label"] for s in spec["series"]], "series labels")
    return frames


def timeline_frames(spec):
    """An ordinal timeline uses an empty unit and reports no invented durations."""
    label(spec["unit"], 12, True)
    events = items(spec["events"], 2, 24, "events")
    frames = []
    for i, event in enumerate(events):
        fields(event, "at label title detail")
        at = integer(event["at"], -10**9, 10**9)
        label(event["label"], 48)
        label(event["title"], 96)
        label(event["detail"], 360)
        gap = at - events[i-1]["at"] if i else 0
        check(not i or gap > 0, f"Event {i+1} must come after the previous event")
        frames.append([gap, at - events[0]["at"]] if spec["unit"] else [])
    return frames


def scenario_frames(spec):
    """Check every factor combination and compare each outcome to the first options."""
    label(spec["assumption"], 360)
    grid = []
    for factor in items(spec["factors"], 1, 2, "factors"):
        fields(factor, "label options")
        label(factor["label"], 48)
        options = items(factor["options"], 2, 4, "options")
        for option in options:
            label(option, 48)
        distinct(options, "option labels")
        grid.append(range(len(options)))
    distinct([f["label"] for f in spec["factors"]], "factor labels")
    metrics = items(spec["metrics"], 0, 3, "metrics")
    for metric in metrics:
        scale(metric)
    distinct([m["label"] for m in metrics], "metric labels")
    settings = list(itertools.product(*grid))
    lookup = {}
    for i, outcome in enumerate(items(spec["outcomes"], len(settings), len(settings), "outcomes")):
        fields(outcome, "at mechanism effect values")
        position = items(outcome["at"], len(grid), len(grid), "option indices per outcome")
        key = tuple(integer(n, 0, len(axis)-1) for n, axis in zip(position, grid))
        check(key not in lookup, f"Duplicate outcome for {key}")
        label(outcome["mechanism"], 360)
        label(outcome["effect"], 360)
        values = items(outcome["values"], len(metrics), len(metrics), "metric values per outcome")
        lookup[key] = (i, [numeric(v, f"outcomes[{i}].values") for v in values])
    # Unique in-bounds entries and an exact count guarantee complete coverage.
    for j, factor in enumerate(spec["factors"]):
        groups = {}
        for key, (i, values) in lookup.items():
            fixed = key[:j] + key[j+1:]
            effect = spec["outcomes"][i]["effect"].strip().casefold()
            groups.setdefault(fixed, set()).add((effect, *values))
        check(any(len(group) > 1 for group in groups.values()),
              f"Factor {factor['label']} never changes the effect or metrics")
    baseline = lookup[settings[0]][1]
    frames = []
    for key in settings:
        index, values = lookup[key]
        deltas = [round(value - start, 4) or 0 for value, start in zip(values, baseline)]
        frames.append([index, values, deltas])
    return frames


def compile_visual(spec, stages):
    """Validate a visual and return its finite, subject-independent states."""
    check(isinstance(spec, dict), "Expected a visual object")
    version = integer(spec.get("version"), 1, 2)
    integer(stages, 1, 12)
    label(spec.get("title"), 96)
    label(spec.get("description"), 360)
    if version == 1:
        return diagram_frames(spec, stages)
    formats = {"graph": ("x y series", graph_frames),
               "timeline": ("unit events", timeline_frames),
               "scenario": ("assumption factors metrics outcomes", scenario_frames)}
    kind = spec.get("type")
    if kind == "map":
        from atlas import compile_map
        fields(spec, "version type title description places")
        for point in items(spec["places"], 2, 12, "map places"):
            fields(point, "name country detail", "id")
            label(point["name"], 96)
            label(point["country"], 96)
            label(point["detail"], 360)
            if "id" in point:
                check(isinstance(point["id"], str) and re.fullmatch("[0-9]{1,20}", point["id"]),
                      "Use a decimal Natural Earth place id from scripts/atlas.py")
        return compile_map(spec["places"])
    check(isinstance(kind, str) and kind in formats, "Use graph, timeline, scenario or map for visual version 2")
    keys, prepare = formats[kind]
    fields(spec, "version type title description " + keys)
    return {"staged": False, "frames": prepare(spec)}


def diagram_frames(spec, stages):
    """Return a finite table in stage, then slider order (last varies fastest)."""
    fields(spec, "version title description controls layers readouts", "values")
    names = {"stage"}
    budget = [4_000_000]

    def new_name(name):
        check(isinstance(name, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,11}", name)
              and name not in names and name not in FUNCTIONS and name != "i",
              "Use unique short lowercase names and avoid stage, i and function names")
        return name

    sliders, grid = [], []
    for control in items(spec["controls"], 1, 2, "controls"):
        fields(control, "name label min max value", "step unit")
        name = new_name(control["name"])
        label(control["label"], 48)
        label(control.get("unit", ""), 12, True)
        lo = integer(control["min"], -10000, 9999)
        hi = integer(control["max"], lo + 1, 10000)
        step = integer(control.get("step", 1), 1, hi - lo)
        start = integer(control["value"], lo, hi)
        check((hi - lo) % step == (start - lo) % step == 0, f"Off-grid max or value for {name}")
        names.add(name)
        sliders.append(name)
        grid.append(range(lo, hi + 1, step))
    check(math.prod(map(len, grid)) <= 256, "Use at most 256 combinations of slider positions")
    values = []
    for j, value in enumerate(items(spec.get("values", []), 0, 16, "values")):
        fields(value, "name expr")
        name = new_name(value["name"])
        values.append((name, expression(value["expr"], names, f"values[{j}].expr", budget)))
        names.add(name)
    layers = []
    for j, layer in enumerate(items(spec["layers"], 1, 32, "layers")):
        try:
            layers.append(prepare_layer(layer, names, j, budget))
        except ValueError as error:
            raise ValueError(f"Layer {j + 1} — {error}") from error
    outputs = []
    for j, out in enumerate(items(spec["readouts"], 1, 3, "readouts")):
        fields(out, "label expr", "unit digits")
        label(out["label"], 48)
        label(out.get("unit", ""), 12, True)
        outputs.append((expression(out["expr"], names, f"readouts[{j}].expr", budget),
                        integer(out.get("digits", 0), 0, 3)))

    def frame(env):
        for name, calculate in values:
            env[name] = calculate(env)
        marks = []
        for index, (shape, count, when, points) in enumerate(layers):
            n = count(env)
            check(0 <= n <= 64 and n == int(n), f"Layer {index + 1} needs an integer count from 0 to 64")
            for i in range(int(n)):
                env["i"] = i
                if when(env):
                    check(len(marks) < 128, "Use at most 128 visible marks per frame")
                    coords = [round(point(env), 4) for point in points]
                    try:
                        check_bounds(shape, coords)
                    except ValueError as error:
                        raise ValueError(f"Layer {index + 1} — {error}") from error
                    marks.append([index, coords])
        check(marks, "An entire frame is empty")
        readings = [f"{round(fn(env), digits) or 0:.{digits}f}" for fn, digits in outputs]
        return [marks, readings]

    # A stage-independent diagram needs just one copy of its slider table.
    staged = any(re.search(r"\bstage\b", str(item.get(key, "")))
                 for item in spec.get("values", []) + spec["layers"] + spec["readouts"]
                 for key in ("expr", "coords", "count", "when"))
    frames = []
    size = 0
    active = set()
    strides = [math.prod(map(len, grid[j + 1:])) for j in range(len(grid))]
    rows = range(1, (stages if staged else 1) + 1)
    for stage, *positions in itertools.product(rows, *grid):
        env = dict(zip(sliders, positions), stage=stage)
        try:
            current = frame(env.copy())
        except ValueError as error:
            raise ValueError(f"{env} — {error}") from error
        size += len(json.dumps(current, separators=(",", ":")))
        check(size <= 1_000_000, "Diagram exceeds 1 MB. Reduce the grid, stages or repetitions")
        # Compare adjacent grid positions with all other inputs held fixed.
        # A slider that changes neither the drawing nor a reading is a broken control.
        for j, name in enumerate(sliders):
            if positions[j] != grid[j].start and current != frames[-strides[j]]:
                active.add(name)
        frames.append(current)
    for name in sliders:
        check(name in active, f"Slider {name} has no effect on any shape or readout")
    return {"staged": staged, "frames": frames}


class VisualBook:
    """Collect validated diagrams, including ones on alternate lesson routes."""

    def __init__(self):
        self.plans = []
        self.size = 0
        self.known = set()

    def include(self, spec, stages):
        key = json.dumps([stages, spec], ensure_ascii=False, separators=(",", ":"))
        if key in self.known:
            return
        check(len(self.known) < 64, "Use at most 64 different visuals per workbook")
        plan = [stages, spec, compile_visual(spec, stages)]
        self.size += len(json.dumps(plan, separators=(",", ":")).encode("utf-8"))
        check(self.size <= 3_000_000, "Reduce visual detail to keep workbook visuals within 3 MB")
        self.plans.append(plan)
        self.known.add(key)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("visual", type=Path, help="JSON visual object")
    parser.add_argument("--stages", type=int, required=True, help="Number of trace rows")
    args = parser.parse_args()
    try:
        spec = json.loads(args.visual.read_text(encoding="utf-8-sig"))
        result = compile_visual(spec, args.stages)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(f"Checked {len(result['frames'])} distinct settings across {args.stages} stage(s).")


if __name__ == "__main__":
    main()
