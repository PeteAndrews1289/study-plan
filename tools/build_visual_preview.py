"""Rebuild the local visual sampler from a public example and the installed engine."""
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents/skills/study-plan"
EXAMPLES = ROOT / "examples/visuals"
sys.path.insert(0, str(SKILL / "scripts"))
from build_workbook import validate, visual_assets
from visual_engine import VisualBook


def sampler(course, *, explorers=False):
    book = VisualBook()
    validate(course, visuals=book)
    samples = []
    for path in course["paths"]:
        trace = path["lessons"][0]["steps"][0]
        samples.append([path["name"], trace])

    def dump(data):
        return json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c")

    js, css = visual_assets(book)
    atlas = samples[0][1]["visual"].get("type") == "map"
    values = {
        "__WORKBOOK__": "atlas.html" if atlas else "relations.html" if explorers else "fieldbook.html",
        "__RELATED__": ('<a href="maps.html">Try three interactive maps →</a>' if explorers and not atlas else
                        '<a href="index.html">Explore four more diagrams →</a>' if explorers else
                        '<a href="explore.html">Try graphs, timelines and scenarios →</a>'),
        "__LICENSE__": (SKILL / "LICENSE").read_text(encoding="utf-8").strip(),
        "__SAMPLES__": dump(samples),
        "__VISUALS__": dump(book.plans),
        "/*__CSS__*/": css,
        "/*__JS__*/": js,
    }
    source = Path(__file__).with_name("visual-preview.html").read_text(encoding="utf-8")
    if atlas:
        source = source.replace("Visual fieldbook", "Field atlas")
        source = source.replace("The workbook checks each setting before it opens.",
                                "The workbook finds each place in its offline Natural Earth atlas.")
    return re.sub("|".join(map(re.escape, values)), lambda match: values[match[0]], source)


if __name__ == "__main__":
    for name, page in (("fieldbook", "index"), ("relations", "explore"), ("atlas", "maps")):
        data = json.loads((EXAMPLES / (name + ".json")).read_text(encoding="utf-8"))
        html = sampler(data, explorers=page != "index")
        (EXAMPLES / (page + ".html")).write_bytes(html.encode("utf-8"))
