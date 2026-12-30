"""Stage only the public lessons and gallery for GitHub Pages."""
import argparse
import json
from html.parser import HTMLParser
import posixpath
from urllib.parse import urlsplit
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import study

sys.path.insert(0, str(ROOT / study.SKILL / "scripts"))
from build_workbook import render
from diagnostics import validate_answer_fields
from question_review import check_build
from build_visual_preview import sampler

# Explicitly opt in to public courses. Never walk a folder that can contain backups.
VISUAL_COURSES = study.VISUAL_COURSES
SAMPLERS = {"atlas": "maps", "relations": "explore", "fieldbook": "index"}


# Remove the hosted script before the workbook clones its original HTML for
# offline backups. Wait for that clone before replacing the brand with a link.
NAVIGATION = """<script>
document.currentScript.remove();
if(location.protocol==='https:'||location.protocol==='http:'){
  document.addEventListener('DOMContentLoaded',()=>{
    const brand=document.querySelector('header .brand');
    const link=document.createElement('a');
    link.className='brand';
    link.href='../index.html';
    link.style.color='inherit';
    link.append(brand.querySelector('svg'),'All lessons');
    brand.replaceWith(link);
  });
}
</script>"""


def hosted(page, *, nested=False):
    if page.count("</header>") != 1 or '<div class="brand">' not in page or "<svg" not in page:
        raise ValueError("Expected a lesson header with the Study Plan brand")
    navigation = NAVIGATION.replace("../index.html", "../../index.html") if nested else NAVIGATION
    return page.replace("</header>", "</header>" + navigation, 1)


class GalleryLinks(HTMLParser):
    def __init__(self, pages, filename):
        super().__init__()
        self.pages, self.filename = pages, filename

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        link = urlsplit(dict(attrs).get("href") or "")
        if link.scheme == "https" and link.netloc:
            return
        target = posixpath.normpath(posixpath.join(posixpath.dirname(self.filename), link.path))
        if link.scheme or link.netloc or (link.path and target not in self.pages):
            raise ValueError(f"Unexpected link in {self.filename} to {target}")


def public_content(obj):
    private = {"progress", "log", "attempts", "tutor", "profile", "learnerProfile",
               "personalization", "memory", "courseMemory", "teachingPreferences",
               "deferredActivity", "deferred", "shortened", "schedule", "scheduledDate", "scheduledFor",
               "startedAt", "submittedAt", "lessonFeedback"}
    if private.intersection(obj):
        raise ValueError("Public courses must not contain learner data or reviews")
    return obj


def public_pages(root):
    def read(relative):
        return study.checked(root, relative).read_text(encoding="utf-8")

    # The project keeps the gallery in site/. Pages puts it beside examples/.
    index = read("site/index.html").replace('href="../examples/', 'href="examples/')
    request = read("site/plan.html")
    standalone = read("examples/rate-changes.html")
    if any('id="progress"' in page for page in (index, request, standalone)):
        raise ValueError("Unexpected saved workbook in a static page")
    pages = {"index.html": index, "plan.html": request, "examples/rate-changes.html": hosted(standalone)}
    for name in (*study.EXAMPLES, *VISUAL_COURSES):
        nested = name in VISUAL_COURSES
        folder = "examples/visuals" if nested else "examples"
        course = json.loads(read(f"{folder}/{name}.json"), object_hook=public_content)
        page = render(course)
        validate_answer_fields(course)
        check_build(course, quiet=True)
        filename = f"{folder}/{name}.html"
        if page != read(filename) or '<script id="progress" type="application/json">null</script>' not in page:
            raise ValueError(f"Rebuild {filename} from its clean public course before deploying")
        pages[filename] = hosted(page, nested=nested)
        if name in SAMPLERS:
            filename = f"{folder}/{SAMPLERS[name]}.html"
            preview = sampler(course, explorers=name != "fieldbook")
            if preview != read(filename):
                raise ValueError(f"Rebuild {filename} from its clean public course before deploying")
            pages[filename] = hosted(preview, nested=True)
    for filename, page in pages.items():
        parser = GalleryLinks(pages, filename)
        parser.feed(page)
        parser.close()
    return pages


def build(output, root=ROOT):
    output = Path(output).absolute()
    study.checked(Path(output.anchor), output.relative_to(output.anchor))
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("Choose a new or empty output directory")
    # Validate every source before creating any part of the site.
    pages = public_pages(root)
    (output / "examples/visuals").mkdir(parents=True)
    for name, page in pages.items():
        with (output / name).open("xb") as stream:
            stream.write(page.encode("utf-8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="A new or empty folder")
    try:
        build(parser.parse_args().output)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
