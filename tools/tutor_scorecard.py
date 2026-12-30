"""Render an offline scorecard from the detailed teaching report."""
from html import escape


HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Tutor scorecard · Study Plan</title>
<style>
:root{--paper:#f9f7ef;--ink:#1e3331;--muted:#485d58;--rule:#c6cec3;--green:#115a4d;--warm:#913d1f;
  --serif:Georgia,"Times New Roman",serif;--small:600 .8rem/1.5 Consolas,monospace}
*{box-sizing:border-box}
body{max-width:63rem;margin:auto;padding:0 clamp(1rem,4vw,3rem) 4rem;background:var(--paper);
  color:var(--ink);font:1rem/1.55 system-ui,sans-serif;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
header,.line,dl{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:.5rem 1rem}
header{border-bottom:1px solid var(--ink);padding:1rem 0}
header strong{font:700 1.45rem var(--serif);letter-spacing:-.04em}
header span,dt{font:var(--small);color:var(--muted);text-transform:uppercase;letter-spacing:.06em}
h1,h2,h3,dd,p{margin:0}
h1,h2{font:400 clamp(2rem,5vw,3.5rem)/1.15 var(--serif);letter-spacing:-.035em}
h1{margin:2rem 0 .6rem}
h2{font-size:1.8rem}
h3{font:600 1rem/1.45 system-ui,sans-serif}
dl{justify-content:start;gap:.6rem 2rem;margin:1.25rem 0}
dd{margin-top:.15rem}
.totals{border-block:1px solid var(--rule);padding:1rem 0;display:grid;grid-template-columns:repeat(4,1fr);gap:.5rem}
.totals dt{letter-spacing:0}
.totals dd{font:1.8rem var(--serif)}
.hint{color:var(--muted);font-size:.93rem}
.pass,a{color:var(--green)}
.fail{color:var(--warm)}
a{display:inline-block;padding:.3rem 0;text-underline-offset:4px}
a:hover{text-decoration-thickness:2px}
:focus-visible{outline:3px solid var(--warm);outline-offset:3px}
table{width:100%;border-collapse:collapse;text-align:right;margin-bottom:.6rem;font-size:.93rem}
caption{text-align:left;font:1.4rem var(--serif);margin-bottom:.3rem}
th,td{border-bottom:1px solid var(--rule);padding:.4rem .15rem}
th:first-child{text-align:left;padding-left:0}
.subjects{overflow-x:auto}
.subjects table{min-width:28rem}
section{margin-top:2rem}
section>p{margin:.4rem 0}
article{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,3fr);gap:.4rem 2rem;
  border-top:1px solid var(--rule);padding:1rem 0;scroll-margin-top:1rem}
article:first-of-type{margin-top:.8rem;border-color:var(--ink)}
article:target{background:#e4ede5;outline:.35rem solid #e4ede5}
.note{white-space:pre-wrap;unicode-bidi:plaintext}
@media(max-width:42rem){article{display:block}article>div+div{margin-top:.35rem}table{font-size:.86rem}}
@media print{body{background:white;padding:0;font-size:10pt}article,table{break-inside:avoid}h2{break-after:avoid}}
</style>
</head>
<body>
"""


def _text(value):
    return escape(str(value))


def _decisions(summary):
    rows = []
    for move in ("probe", "stop"):
        counts = summary["byTutorDecision"][move]
        cells = "".join(f"<td>{_text(counts[k])}</td>" for k in ("planned", "pass", "fail", "unrated"))
        rows.append(f'<tr><th scope="row">{move.title()}</th>{cells}</tr>')
    return f"""<table><caption>Tutor decisions in valid replies</caption>
<thead><tr><th scope="col">Decision</th><th scope="col">Cases</th><th scope="col">Pass</th>
<th scope="col">Fail</th><th scope="col">Unrated</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<p class="hint">Automatic failures for a mismatched decision · {_text(summary['decisionMismatches'])}</p>"""


def _subjects(groups):
    fields = ("planned", "pass", "fail", "unrated", "missing", "invalid")
    headings = "".join(f'<th scope="col">{key.title()}</th>' for key in fields)
    rows = []
    for subject, counts in groups.items():
        cells = "".join(f"<td>{_text(counts[key])}</td>" for key in fields)
        rows.append(f'<tr><th scope="row">{_text(subject)}</th>{cells}</tr>')
    return f"""<div class="subjects" tabindex="0" role="region" aria-label="Subject results">
<table><caption>Cases by subject</caption>
<thead><tr><th scope="col">Subject</th>{headings}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>"""


def _entry(anchor, title, context, row):
    # Use the final outcome, which includes automatic misses and linked case failures.
    if row.get("reviewTitle"):
        title = _text(row["reviewTitle"]) + " · " + title
    outcome = row["outcome"]
    tone = {"pass": "pass", "fail": "fail", "invalid": "fail"}.get(outcome, "hint")
    notes = []
    if row.get("decisionMatches") is False:
        notes.append(f'<p class="fail">Automatic failure · Expected {_text(row["expectedDecision"])}</p>')
    rating = row.get("rating")
    if rating:
        if rating["failed"]:
            failed = ", ".join(map(_text, rating["failed"]))
            notes.append(f'<p class="fail">Failed criteria · {failed}</p>')
        notes.append(f'<p class="note" dir="auto">{_text(rating["note"])}</p>')
    elif outcome in ("unrated", "fail"):
        notes.append('<p class="hint">No reviewer rating yet.</p>')
    return f"""<article id="{anchor}" tabindex="-1">
<div><div class="line"><h3>{title}</h3><strong class="{tone}">{_text(outcome.title())}</strong></div>
<div class="hint">{context}</div></div><div>{''.join(notes)}</div></article>"""


def render(report) -> str:
    """Include reviewer notes, omitting drafts, learner evidence and private grading data."""
    if report.get("rubric") != "teaching":
        raise ValueError("A scorecard requires the teaching rubric")
    summary = report["summary"]
    counts = summary["outcomes"]
    cases, pairs = report["cases"], report["pairs"]
    kind, selection = "planned", ""
    if "selection" in report:
        kind = "selected"
        full = _text(report["selection"]["fullPlanned"])
        names = ", ".join(map(_text, report["selection"]["ids"]))
        selection = (f'<p><strong>Targeted subset</strong> · {_text(counts["planned"])} of {full} '
                     f'cases in the full suite · {names}</p>')
    parts = [HEAD, f"""<header><strong>Tutor scorecard</strong>
<span>Study Plan · {_text(report['suite'])} · Round {_text(report['round'])}</span></header>
<main><h1><span class="pass">{_text(counts['pass'])} of {_text(counts['planned'])}</span> {kind} cases passed</h1>
{selection}
<p class="hint">Fictional cases only. These results cannot establish what real learners learned.</p>
<dl><div><dt>Assistant</dt><dd>{_text(report['assistant'])}</dd></div>
<div><dt>Reviewer</dt><dd>{_text(report['reviewer'] or 'No reviewer yet')}</dd></div></dl>
<dl class="totals">"""]
    for key in ("fail", "unrated", "missing", "invalid"):
        parts.append(f'<div><dt>{key.title()}</dt><dd>{_text(counts[key])}</dd></div>')
    parts.append("</dl>")
    if pairs:
        parts.append(_decisions(summary))
    if summary.get("bySubject"):
        parts.append(_subjects(summary["bySubject"]))
    jump = '<a href="#pairs">View pairs</a>' if pairs else ""
    parts.append(f'<section id="cases"><div class="line"><h2>Cases</h2>{jump}</div>')
    failures = [f"{_text(k)} × {_text(n)}" for k, n in summary["failedCriteria"].items() if n]
    if failures:
        parts.append(f'<p class="fail">Failed case criteria · {" · ".join(failures)}</p>')
    # Numeric anchors keep even custom case names out of HTML attributes.
    links = {key: f"case-{i}" for i, key in enumerate(cases, 1)}
    parents = {key: f'<a href="#pair-{i}">Pair {_text(name)}</a>'
               for i, (name, pair) in enumerate(pairs.items(), 1) for key in pair["cases"]}
    for name, row in cases.items():
        context = []
        if pairs:
            context.extend([parents[name], f"Turn {_text(row['turn'])}"])
            if "decision" in row:
                context.append(_text(row["decision"].title()))
        if row.get("subject"):
            context.append(_text(row["subject"]))
        parts.append(_entry(links[name], _text(name), " · ".join(context), row))
    parts.append("</section>")
    if pairs:
        tally = summary["pairs"]
        parts.append(f"""<section id="pairs"><div class="line">
<h2>{_text(tally['pass'])} of {_text(tally['planned'])} pairs passed</h2><a href="#cases">View cases</a></div>
<p>Fail {_text(tally['fail'])} · Unrated {_text(tally['unrated'])} · Incomplete {_text(tally['incomplete'])}</p>
<p class="hint">Both cases and the reviewer’s comparison must pass. A missing or invalid reply leaves a pair incomplete.</p>""")
        for i, (name, pair) in enumerate(pairs.items(), 1):
            refs = " and ".join(f'<a href="#{links[k]}">{_text(k)} ({_text(cases[k]["outcome"])})</a>'
                                for k in pair["cases"])
            parts.append(_entry(f"pair-{i}", _text(name), f"{refs} · {_text(pair['subject'])}", pair))
        parts.append("</section>")
    parts.append("</main></body></html>")
    return "\n".join(parts)
