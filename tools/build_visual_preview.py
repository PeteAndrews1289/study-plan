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
    values = {
        "__WORKBOOK__": "relations.html" if explorers else "fieldbook.html",
        "__RELATED__": ('<a href="index.html">Explore four more diagrams →</a>' if explorers else
                        '<a href="explore.html">Try graphs, timelines and scenarios →</a>'),
        "__LICENSE__": (SKILL / "LICENSE").read_text(encoding="utf-8").strip(),
        "__SAMPLES__": dump(samples),
        "__VISUALS__": dump(book.plans),
        "/*__CSS__*/": css,
        "/*__JS__*/": js,
    }
    source = Path(__file__).with_name("visual-preview.html").read_text(encoding="utf-8")
    return re.sub("|".join(map(re.escape, values)), lambda match: values[match[0]], source)


if __name__ == "__main__":
    for name, page in (("fieldbook", "index"), ("relations", "explore")):
        data = json.loads((EXAMPLES / (name + ".json")).read_text(encoding="utf-8"))
        html = sampler(data, explorers=page == "explore")
        (EXAMPLES / (page + ".html")).write_bytes(html.encode("utf-8"))
