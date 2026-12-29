"""Stage only the public lessons and gallery for GitHub Pages."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import study

sys.path.insert(0, str(ROOT / study.SKILL / "scripts"))
from build_workbook import render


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


def hosted(page):
    if page.count("</header>") != 1 or '<div class="brand"><svg' not in page:
        raise ValueError("Expected a lesson header with the Study Plan brand")
    return page.replace("</header>", "</header>" + NAVIGATION, 1)


def public_content(obj):
    private = {"progress", "log", "attempts", "tutor", "profile", "learnerProfile",
               "personalization", "memory", "courseMemory", "teachingPreferences",
               "deferredActivity", "deferred", "shortened", "schedule", "scheduledDate", "scheduledFor",
               "startedAt", "submittedAt"}
    if private.intersection(obj):
        raise ValueError("Public courses must not contain learner data or reviews")
    return obj


def public_pages(root):
    def read(relative):
        return study.checked(root, relative).read_text(encoding="utf-8")

    index = read("site/index.html")
    standalone = read("examples/rate-changes.html")
    if any('id="progress"' in page for page in (index, standalone)):
        raise ValueError("Unexpected saved workbook in a static page")
    pages = {"index.html": index, "examples/rate-changes.html": hosted(standalone)}
    for name in study.EXAMPLES:
        course = json.loads(read(f"examples/{name}.json"), object_hook=public_content)
        page = render(course)
        filename = f"examples/{name}.html"
        if page != read(filename) or '<script id="progress" type="application/json">null</script>' not in page:
            raise ValueError(f"Rebuild {filename} from its clean public course before deploying")
        pages[filename] = hosted(page)
    return pages


def build(output, root=ROOT):
    output = Path(output).absolute()
    study.checked(Path(output.anchor), output.relative_to(output.anchor))
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("Choose a new or empty output directory")
    # Validate every source before creating any part of the site.
    pages = public_pages(root)
    (output / "examples").mkdir(parents=True)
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
