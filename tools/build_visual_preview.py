"""Rebuild the local visual sampler from a public example and the installed engine."""
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents/skills/study-plan"
EXAMPLES = ROOT / "examples/visuals"
sys.path.insert(0, str(SKILL / "scripts"))
from build_workbook import validate
from visual_engine import VisualBook


def sampler(course):
    book = VisualBook()
    validate(course, visuals=book)
    samples = []
    for path in course["paths"]:
        trace = path["lessons"][0]["steps"][0]
        samples.append([path["name"], trace])

    def dump(data):
        return json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c")

    values = {
        "__LICENSE__": (SKILL / "LICENSE").read_text(encoding="utf-8").strip(),
        "__SAMPLES__": dump(samples),
        "__VISUALS__": dump(book.plans),
        "/*__CSS__*/": (SKILL / "assets/visual-engine.css").read_text(encoding="utf-8"),
        "/*__JS__*/": (SKILL / "assets/visual-engine.js").read_text(encoding="utf-8"),
    }
    source = Path(__file__).with_name("visual-preview.html").read_text(encoding="utf-8")
    return re.sub("|".join(map(re.escape, values)), lambda match: values[match[0]], source)


if __name__ == "__main__":
    data = json.loads((EXAMPLES / "fieldbook.json").read_text(encoding="utf-8"))
    (EXAMPLES / "index.html").write_bytes(sampler(data).encode("utf-8"))
