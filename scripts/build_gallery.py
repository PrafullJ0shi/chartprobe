"""Build docs/index.html (a static page) from examples/dataset and examples/results.
usage: python scripts/build_gallery.py"""
import html
import json
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DS = os.path.join(ROOT, "examples", "dataset")
RES = os.path.join(ROOT, "examples", "results")
OUT = os.path.join(ROOT, "docs")

tasks = [json.loads(l) for l in open(os.path.join(DS, "tasks.jsonl"))]
picked, seen_charts, seen_q = [], set(), set()
per_type = {}
for t in tasks:
    ct = t["chart_type"]
    if t["chart_id"] in seen_charts or t["qtype"] in per_type.get(ct, set()) or len(per_type.get(ct, set())) >= 3:
        continue
    if len({p["qtype"] for p in picked}) >= 9 and t["qtype"] in {p["qtype"] for p in picked} and len(picked) > 8:
        pass
    picked.append(t); seen_charts.add(t["chart_id"]); per_type.setdefault(ct, set()).add(t["qtype"])
os.makedirs(os.path.join(OUT, "gallery"), exist_ok=True)
cards = []
for t in picked:
    shutil.copy(os.path.join(DS, t["image"]), os.path.join(OUT, "gallery", os.path.basename(t["image"])))
    m = t["measured"]
    cards.append(f"""<figure>
  <img src="gallery/{os.path.basename(t['image'])}" alt="{html.escape(t['chart_type'])} chart" loading="lazy">
  <figcaption><span class="tag">{html.escape(t['chart_type'])}</span><span class="tag">{html.escape(t['difficulty'])}</span><span class="tag">{html.escape(t['qtype'])}</span>
  <p class="q">{html.escape(t['question'])}</p>
  <p class="a">Answer: <b>{html.escape(str(t['gold']))}</b><br><span class="mut">Measured from pixels: {html.escape(str(round(m, 2)) if isinstance(m, float) else str(m))}</span></p></figcaption>
</figure>""")

rows = []
for name in ("random", "first", "pixel-ordinal", "pixel", "oracle"):
    r = json.load(open(os.path.join(RES, name, "results.json")))
    o = r["overall"]
    ct = r["by_chart_type"]
    def g(types):
        c = sum(ct.get(x, {"correct": 0})["correct"] for x in types); n = sum(ct.get(x, {"total": 0})["total"] for x in types)
        return f"{100 * c / n:.0f}%" if n else "-"
    rows.append(f"<tr><td>{name}</td><td>{o['accuracy'] * 100:.1f}%</td><td>{g(['bar', 'hbar', 'grouped_bar'])}</td><td>{g(['line'])}</td><td>{g(['pie'])}</td></tr>")
ver = json.load(open(os.path.join(DS, "verification.json")))
div = json.load(open(os.path.join(DS, "diversity.json")))

page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>chartprobe: synthetic chart questions with verified answers</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&family=Gabarito:wght@600;700&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="./style.css">
</head>
<body>
<main>
  <h1><span></span>chartprobe</h1>
  <p class="lede">A pipeline that draws synthetic charts, writes questions about them, and keeps a question only if its answer is confirmed by measuring the image pixels. It includes a harness that scores any vision model and shows where it succeeds and fails. This page shows a sample of the {div['tasks']} tasks in <code>examples/dataset</code>.</p>
  <p class="links"><a href="https://github.com/PrafullJ0shi/chartprobe">Source on GitHub</a> · <a href="https://github.com/PrafullJ0shi/chartprobe/blob/main/docs/METHOD.md">Method</a> · <a href="https://github.com/PrafullJ0shi/chartprobe/blob/main/docs/RESULTS.md">Results</a></p>

  <section>
    <h2>Sample tasks</h2>
    <div class="gallery">
{chr(10).join(cards)}
    </div>
    <p class="note">The answer is computed from the data the chart was drawn from. The check measures the image only, using the plot rectangle, the visible axis range and the series colours, never the data.</p>
  </section>

  <section>
    <h2>Checks on this sample</h2>
    <div class="wrap"><table>
      <tr><th>Charts sampled</th><td>{ver['charts_sampled']}</td></tr>
      <tr><th>Charts kept</th><td>{ver['charts_kept']}</td></tr>
      <tr><th>Questions written</th><td>{ver['questions_written']}</td></tr>
      <tr><th>Confirmed by the pixel measurement</th><td>{ver['questions_verified']}</td></tr>
      <tr><th>Charts dropped because they could not be measured</th><td>{ver['charts_rejected_measurement']}</td></tr>
      <tr><th>Wrong answers the check caught (of {ver['mutation_test']['corrupted_answers_tested']} tried)</th><td>{ver['mutation_test']['rejected']}</td></tr>
    </table></div>
  </section>

  <section>
    <h2>Baselines on this sample</h2>
    <div class="wrap"><table>
      <tr><th>Model</th><th>Overall</th><th>Bar charts</th><th>Line</th><th>Pie</th></tr>
      {chr(10).join(rows)}
    </table></div>
    <p class="note"><b>random</b> and <b>first</b> guess. <b>pixel</b> and <b>pixel-ordinal</b> are measurement programs, not learned models: they show the tasks can be answered from the image, and where reading printed numbers is needed. <b>oracle</b> returns the stored answer. Plug in a real vision model with the <code>openai</code> adapter (your own key).</p>
  </section>

  <footer>Built with AI-assisted coding. MIT licence. Charts are synthetic.</footer>
</main>
</body>
</html>
"""
import re
old = os.path.join(OUT, "index.html")
if os.path.exists(old):
    m = re.search(r"\n?\s*<!-- seo -->.*?<!-- /seo -->", open(old).read(), flags=re.S)
    if m:  # keep the meta tags written by the SEO step
        page = page.replace("  <link rel=\"preconnect\" href=\"https://fonts.googleapis.com\">", m.group(0).strip("\n") + "\n  <link rel=\"preconnect\" href=\"https://fonts.googleapis.com\">", 1)
open(old, "w").write(page)
open(os.path.join(OUT, "gallery.json"), "w").write(json.dumps([{k: t[k] for k in ("task_id", "chart_type", "qtype", "question", "gold")} for t in picked], indent=1))
print("ok", len(picked), "cards")
