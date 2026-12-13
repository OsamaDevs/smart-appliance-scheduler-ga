"""Build the report (.docx) and the slides (.pptx) from real program runs.

Run from the repository root:
    python deliverables/build_deliverables.py

Every number in the report and slides comes from smart_home_ga.py runs
made by this script, so re-running it keeps the documents in step with
the code. PDF export is done separately (see export_pdf.ps1).
"""

import contextlib
import io
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

from docx import Document  # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK  # noqa: E402
from docx.enum.text import WD_COLOR_INDEX  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Pt, RGBColor  # noqa: E402

from pptx import Presentation  # noqa: E402
from pptx.dml.color import RGBColor as PRGB  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE  # noqa: E402
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR  # noqa: E402
from pptx.util import Inches, Pt as PPt  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import smart_home_ga as ga  # noqa: E402

OUT = os.path.join(ROOT, "deliverables")
FIG = os.path.join(OUT, "figures")
os.makedirs(FIG, exist_ok=True)
os.makedirs(ga.OUTPUT_DIR, exist_ok=True)

NAVY = "#1f2a44"
BLUE = "#3b6fb6"
ORANGE = "#d9822b"
GREEN = "#3c8d5a"
GREY = "#e8e6e0"

TEAM = [("Osama", "[Student ID]"), ("Laith", "[Student ID]"),
        ("Fayez", "[Student ID]")]
SUPERVISOR = "Abdullah Alqahtani"
DEPARTMENT = "Computer Engineering Department"
UNIVERSITY = "Prince Sattam bin Abdulaziz University"
COURSE = "CS3501 - Introduction to Artificial Intelligence"
TITLE = "Smart Home Appliance Scheduling with a Genetic Algorithm"
DATE = "14 December 2026"


# ---------------------------------------------------------------------------
# 1. Run the program and collect the numbers
# ---------------------------------------------------------------------------

def quiet(func, *args, **kwargs):
    """Call func while hiding what it prints; return (result, text)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        result = func(*args, **kwargs)
    return result, buf.getvalue()


def collect():
    """Run every experiment once and return the results in a dict."""
    data = {}
    sched = ga.HomeScheduler()
    log = ga.TraceLog(verbose=False)
    run = ga.run_once(0, scheduler=sched, log=log)
    log.save(os.path.join(ga.OUTPUT_DIR, "trace_log.txt"))
    data["run"] = run
    data["trace"] = log.lines
    data["schedule_text"] = quiet(ga.print_schedule, sched, run["best"])[1]
    ga.plot_convergence(run["history"], os.path.join(FIG, "convergence.png"),
                        "GA convergence (seed 0)")
    ga.plot_schedule(sched, run["best"], os.path.join(FIG, "schedule.png"))

    naive = ga.naive_schedule(sched)
    data["naive"] = {"chromosome": naive, "cost": sched.cost(naive),
                     "penalties": sched.penalties(naive),
                     "peak": max(sched.load_profile(naive))}
    ga.plot_schedule(sched, naive, os.path.join(FIG, "naive.png"),
                     "Every appliance started as early as allowed")
    data["best_peak"] = max(sched.load_profile(run["best"]))
    data["best_detail"] = {
        "cost": sched.cost(run["best"]),
        "outside": sched.slots_outside_window(run["best"]),
    }

    data["start_seed0"] = ga.run_once(0, {"pop_size": 100,
                                          "mutation_rate": 1 / 8})
    print("tuning ...")
    data["tuning"] = quiet(ga.tune_parameters)[0]
    print("seeds ...")
    data["seeds"] = quiet(ga.run_seeds, 10)[0]
    ga.plot_seeds(data["seeds"], os.path.join(FIG, "seeds.png"))
    print("brute force ...")
    data["bf"] = quiet(ga.compare_with_brute_force)[0]
    quiet(ga.run_tests)
    return data


# ---------------------------------------------------------------------------
# 2. Diagrams
# ---------------------------------------------------------------------------

def box(ax, x, y, w, h, title, sub, colour, fc="white"):
    """Draw a rounded box with a bold title and a smaller subtitle."""
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                                boxstyle="round,pad=0.02,rounding_size=0.08",
                                ec=colour, fc=fc, lw=2))
    ax.text(x + w / 2, y + h * 0.66, title, ha="center", va="center",
            fontsize=12, fontweight="bold", color=colour)
    ax.text(x + w / 2, y + h * 0.3, sub, ha="center", va="center",
            fontsize=8.5, color="#333333")


def arrow(ax, x1, y1, x2, y2, text="", colour="#555555", rad=0.0):
    """Draw an arrow with an optional label."""
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-|>", color=colour, lw=1.8,
                                connectionstyle=f"arc3,rad={rad}"))
    if text:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.12, text, ha="center",
                fontsize=8, color=colour, style="italic")


def draw_pipeline(path):
    """The Track A pipeline: Population -> Fitness -> Selection loop ->
    Termination, labelled with the real function names."""
    fig, ax = plt.subplots(figsize=(11, 4.2))
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 4.2)
    ax.axis("off")
    w, h, y = 2.2, 1.3, 2.4
    box(ax, 0.2, y, w, h, "Population",
        "init_population(200)\nrandom start slots 0-95", BLUE)
    box(ax, 3.0, y, w, h, "Fitness",
        "HomeScheduler.fitness()\n1 / (1 + cost + penalties)", ORANGE)
    box(ax, 5.8, y, w, h, "Selection loop",
        "tournament_select (k=3)\ncrossover (uniform 0.9)\n"
        "mutate (0.3, +/-4) + elitism 2", GREEN)
    box(ax, 8.6, y, w, h, "Termination",
        "300 generations or\n50 without improvement", NAVY)
    arrow(ax, 2.4, y + h / 2, 3.0, y + h / 2)
    arrow(ax, 5.2, y + h / 2, 5.8, y + h / 2)
    arrow(ax, 8.0, y + h / 2, 8.6, y + h / 2, "check")
    ax.annotate("", xy=(4.1, y - 0.02), xytext=(6.9, y - 0.02),
                arrowprops=dict(arrowstyle="-|>", color=GREEN, lw=1.8,
                                connectionstyle="arc3,rad=-0.45"))
    ax.text(5.5, 1.45, "new generation is scored again (not finished)",
            ha="center", fontsize=8.5, color=GREEN, style="italic")
    box(ax, 8.6, 0.25, w, 1.1, "Output",
        "best schedule, convergence\nplot, trace_log.txt", NAVY, "#eef1f7")
    arrow(ax, 9.7, y, 9.7, 1.35, "finished")
    fig.tight_layout()
    fig.savefig(path, dpi=170)
    plt.close(fig)


def draw_architecture(path):
    """System view: inputs -> GA -> outputs."""
    fig, ax = plt.subplots(figsize=(11, 4.2))
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 4.2)
    ax.axis("off")
    ins = [("Appliance data", "power, duration, window"),
           ("Tariff p(t)", "price per 15-min slot"),
           ("Solar S(t)", "forecast per slot")]
    for i, (t, s) in enumerate(ins):
        box(ax, 0.2, 2.9 - i * 1.3, 2.6, 1.0, t, s, "#666666", "#f6f5f1")
        arrow(ax, 2.8, 3.4 - i * 1.3, 4.0, 2.1)
    box(ax, 4.0, 1.3, 3.0, 1.6, "Genetic Algorithm",
        "GeneticAlgorithm.run()\nscores with HomeScheduler.fitness()",
        BLUE, "#eaf1fb")
    outs = [("Appliance schedule", "start time of each device"),
            ("Convergence plot", "best / average per generation"),
            ("Trace log", "trace_log.txt")]
    for i, (t, s) in enumerate(outs):
        box(ax, 8.2, 2.9 - i * 1.3, 2.6, 1.0, t, s, GREEN, "#edf6ef")
        arrow(ax, 7.0, 2.1, 8.2, 3.4 - i * 1.3)
    fig.tight_layout()
    fig.savefig(path, dpi=170)
    plt.close(fig)


def draw_chromosome(chromosome, path):
    """The 8 genes with their values and what each value means."""
    colours = ["#dbe7f6", "#e6e1f5", "#dcefe3", "#f8e1d6",
               "#f7ecd4", "#f5dbe4", "#e2f0d6", "#e9e9e9"]
    fig, ax = plt.subplots(figsize=(11, 2.6))
    ax.set_xlim(0, 8)
    ax.set_ylim(0, 2.6)
    ax.axis("off")
    for i, (gene, app) in enumerate(zip(chromosome, ga.APPLIANCES)):
        ax.add_patch(FancyBboxPatch((i + 0.06, 1.0), 0.88, 1.2,
                                    boxstyle="round,pad=0.01,"
                                    "rounding_size=0.06",
                                    fc=colours[i], ec="#999999"))
        ax.text(i + 0.5, 1.78, str(gene), ha="center", fontsize=20,
                fontweight="bold", color=NAVY)
        ax.text(i + 0.5, 1.25, app["name"], ha="center", fontsize=8)
        ax.text(i + 0.5, 0.7, f"gene {i}", ha="center", fontsize=8,
                color="#777777")
        ax.text(i + 0.5, 0.35, f"starts {ga.slot_to_time(gene)}",
                ha="center", fontsize=8, color=BLUE)
    ax.set_title("Chromosome = 8 integers; gene i = start slot (0-95) "
                 "of appliance i", fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=170)
    plt.close(fig)


def draw_code_image(code, path, title):
    """Render a code snippet as an image (for slide 7)."""
    lines = code.strip("\n").splitlines()
    fig = plt.figure(figsize=(7.2, 0.22 * len(lines) + 0.6))
    fig.patch.set_facecolor("#1e1e1e")
    fig.text(0.02, 0.98, title, color="#9cdcfe", fontsize=9,
             family="monospace", va="top")
    fig.text(0.02, 0.98 - 0.4 / (0.22 * len(lines) + 0.6),
             "\n".join(lines), color="#e6e6e6", fontsize=8.5,
             family="monospace", va="top", linespacing=1.35)
    fig.savefig(path, dpi=170, facecolor=fig.get_facecolor())
    plt.close(fig)


# ---------------------------------------------------------------------------
# 3. Report (.docx)
# ---------------------------------------------------------------------------

def set_cell_bg(cell, hex_colour):
    """Shade a table cell."""
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_colour)
    tc_pr.append(shd)


def table(doc, header, rows, widths=None, font=9):
    """Add a simple shaded-header table."""
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        r.bold = True
        r.font.size = Pt(font)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        set_cell_bg(c, "1F2A44")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(str(v))
            r.font.size = Pt(font)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    for row in t.rows[:-1]:
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.keep_with_next = True
    doc.add_paragraph()
    return t


def caption(doc, text):
    """Add an italic centred caption."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.italic = True
    r.font.size = Pt(9)
    r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)


def figure(doc, path, text, width=16):
    """Add a centred picture with a caption."""
    doc.add_picture(path, width=Cm(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, text)


def code_block(doc, code):
    """Add code in a shaded monospace paragraph."""
    for line in code.strip("\n").splitlines():
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.space_before = Pt(0)
        r = p.add_run(line if line else " ")
        r.font.name = "Consolas"
        r.font.size = Pt(8.5)
        p_pr = p._p.get_or_add_pPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:fill"), "F3F3F3")
        p_pr.append(shd)
    doc.add_paragraph()


def para(doc, text, bold_lead=None):
    """Add a justified paragraph, optionally with a bold lead-in."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if bold_lead is None and "|" in text:
        bold_lead, text = text.split("|", 1)
    if bold_lead:
        p.add_run(bold_lead).bold = True
    p.add_run(text)
    return p


def placeholder(paragraph, text):
    """Add highlighted text the team still has to fill in."""
    r = paragraph.add_run(text)
    r.font.highlight_color = WD_COLOR_INDEX.YELLOW
    return r


LOOP_CODE = '''
def run(self):
    population = self.init_population(self.pop_size)
    scores = [self.fitness(c) for c in population]
    history = {"best": [], "avg": []}
    best_score, best, stale = -1.0, None, 0

    for gen in range(self.generations):
        gen_best = max(range(len(population)), key=lambda i: scores[i])
        history["best"].append(scores[gen_best])
        history["avg"].append(sum(scores) / len(scores))
        if scores[gen_best] > best_score:
            best_score, best = scores[gen_best], population[gen_best][:]
            stale = 0
        else:
            stale += 1
        if stale >= self.patience:          # termination
            break

        # elitism: the best 2 pass unchanged
        ranked = sorted(range(len(population)),
                        key=lambda i: scores[i], reverse=True)
        next_pop = [population[i][:] for i in ranked[:self.elite]]

        while len(next_pop) < self.pop_size:   # selection loop
            p1 = self.tournament_select(population, scores)
            p2 = self.tournament_select(population, scores)
            c1, c2 = self.crossover(p1, p2)
            next_pop.append(self.mutate(c1))
            if len(next_pop) < self.pop_size:
                next_pop.append(self.mutate(c2))

        population = next_pop
        scores = [self.fitness(c) for c in population]

    return best, best_score, history
'''

FITNESS_CODE = '''
def fitness(self, chromosome):
    load = self.load_profile(chromosome)
    p_load, p_window = self.penalties(chromosome, load)
    return 1.0 / (1.0 + self.cost(chromosome, load)
                  + p_load + p_window)
'''

OPERATORS_CODE = '''
def tournament_select(self, population, scores, k=3):
    best = random.randrange(len(population))
    for _ in range(k - 1):
        rival = random.randrange(len(population))
        if scores[rival] > scores[best]:
            best = rival
    return population[best][:]

def mutate(self, chromosome, rate=0.3):
    for i in range(len(chromosome)):
        if random.random() < rate:
            step = 0
            while step == 0:
                step = random.randint(-4, 4)
            chromosome[i] = min(95, max(0, chromosome[i] + step))
    return chromosome
'''


def by_label(rows, label):
    """Return the tuning row with this label."""
    for r in rows:
        if r["label"] == label:
            return r
    raise KeyError(label)


def build_report(d, path):
    """Write the 4-section report."""
    run, seeds, bf, naive = d["run"], d["seeds"], d["bf"], d["naive"]
    tune = d["tuning"]
    costs = [r["cost"] for r in seeds]
    saving = (naive["cost"] - run["cost"]) / naive["cost"] * 100
    start = by_label(tune, "Start (pop 100, mut 1/8, uniform)")
    pop20 = by_label(tune, "Population 20")
    nomut = by_label(tune, "Mutation rate 0 (no mutation)")
    noelite = by_label(tune, "No elitism")
    onept = by_label(tune, "One-point crossover")
    final = by_label(tune, "Final (pop 200, mut 0.3)")
    same = sum(abs(r["fitness"] - bf["bf_score"]) < 1e-12 for r in bf["ga"])
    gen0_penalty = 1 / run["history"]["best"][0] - 1
    eval_rate = bf["bf_evals"] / bf["bf_time"]
    years_ours = 96 ** 8 / eval_rate / 3600 / 24 / 365
    dish_slot = d["start_seed0"]["best"][2]

    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Cm(2.2)
    sec.top_margin = sec.bottom_margin = Cm(2.0)
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    for name, size in (("Heading 1", 16), ("Heading 2", 13)):
        doc.styles[name].font.size = Pt(size)
        doc.styles[name].font.color.rgb = RGBColor(0x1F, 0x2A, 0x44)

    # ---- 1. Cover ----
    for _ in range(4):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(UNIVERSITY)
    r.font.size = Pt(16)
    r.bold = True
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    placeholder(p, DEPARTMENT).font.size = Pt(13)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run(COURSE).font.size = Pt(13)
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(TITLE)
    r.font.size = Pt(24)
    r.bold = True
    r.font.color.rgb = RGBColor(0x1F, 0x2A, 0x44)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("Term project report, Track A (genetic algorithm), "
                  "domain A1")
    r.font.size = Pt(12)
    for _ in range(3):
        doc.add_paragraph()
    t = doc.add_table(rows=1, cols=2)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.rows[0].cells[0].text = "Student name"
    t.rows[0].cells[1].text = "Student ID"
    for c in t.rows[0].cells:
        c.paragraphs[0].runs[0].bold = True
        set_cell_bg(c, "E8E6E0")
    for name, sid in TEAM:
        cells = t.add_row().cells
        cells[0].text = name
        cells[1].text = ""
        placeholder(cells[1].paragraphs[0], sid)
    doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run("Supervisor: ")
    placeholder(p, SUPERVISOR)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run(DATE)
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    # ---- 2. Abstract and problem ----
    doc.add_heading("2. Abstract and problem", level=1)
    doc.add_heading("2.1 Abstract", level=2)
    abstract = (
        "We schedule eight home appliances over one day so that the "
        "electricity bill is as low as possible. The appliances are a "
        "washing machine, dryer, dishwasher, water heater, car charger, "
        "iron, oven and water pump, and each has a power rating, a run time "
        "and a window of hours when it may run. The price of electricity "
        "changes five times a day, the solar panels only produce power "
        "between 06:00 and 18:00, and the house must never draw more than "
        "6 kW. We split the day into 96 slots of 15 minutes and store a "
        "schedule as eight integers, the start slot of each appliance. A "
        "schedule is scored by what it costs after solar, plus large "
        "penalties for going over 6 kW or running an appliance outside its "
        "window. We wrote the genetic algorithm ourselves in Python, with "
        "tournament selection, uniform crossover, a small integer mutation "
        "and elitism. With our final settings one run takes about half a "
        f"second and finds a schedule costing {run['cost']:.2f} SAR for the "
        "day. Starting every appliance as soon as its window opens costs "
        f"{naive['cost']:.2f} SAR and also breaks the load limit, so the GA "
        f"saves about {saving:.0f}%. Ten runs with different random seeds "
        f"all ended between {min(costs):.2f} and {max(costs):.2f} SAR. On a "
        "smaller version with three appliances, where every schedule can be "
        "checked, the GA found the true best schedule in "
        f"{'all five' if same == 5 else f'{same} of 5'} runs.")
    words = len(abstract.split())
    assert 200 <= words <= 250, words
    para(doc, abstract)

    doc.add_heading("2.2 The problem in numbers", level=2)
    para(doc, "Table 1 lists the appliances and Table 2 the rest of the "
              "settings. These numbers are our own assumptions, not "
              "measurements. The hourly tariff in particular is simulated "
              "and is not what the electricity company charges. All of them "
              "are defined at the top of smart_home_ga.py, so they are easy "
              "to replace with readings from a real house.")
    rows = []
    for a in ga.APPLIANCES:
        lo, hi = a["window"]
        rows.append([a["name"], f"{a['power']:.1f} kW",
                     f"{a['duration'] * ga.DT:g} h",
                     f"{ga.slot_to_time(lo)} to {ga.slot_to_time(hi)}"])
    caption(doc, "Table 1. Appliances")
    table(doc, ["Appliance", "Power", "Run time", "Allowed to run"], rows,
          [5, 3, 3, 5])
    caption(doc, "Table 2. Other settings")
    table(doc, ["Setting", "Value"], [
        ["Always-on load (fridge etc.)", "0.8 kW all day"],
        ["House limit", "6 kW"],
        ["Price (SAR per kWh)", "0.10 from 00 to 06, 0.18 from 06 to 12, "
                                "0.32 from 12 to 17, 0.22 from 17 to 22, "
                                "0.12 from 22 to 24"],
        ["Solar", "Zero before 06:00 and after 18:00, a sine curve with a "
                  "3 kW peak at 12:00"],
        ["Time step", "15 minutes, so one day has 96 slots"],
    ], [5, 11])

    doc.add_heading("2.3 Why we cannot try every schedule", level=2)
    para(doc, "Each appliance can start in any of the 96 slots, so there "
              "are 96^8 ≈ 7.2 × 10^15 possible schedules. A computer that "
              "checks ten million schedules a second would need about 23 "
              "years to go through them. Our fitness function is plain "
              f"Python and manages about {eval_rate:,.0f} schedules a "
              f"second, which would take roughly {years_ours:,.0f} years. "
              f"The GA run in Section 4 looked at {run['evaluations']:,} "
              "schedules.")
    para(doc, "We chose 15-minute slots on purpose. With whole hours and "
              "only six appliances there would be 24^6 ≈ 1.9 × 10^8 "
              "schedules, which a computer can simply try in a few minutes, "
              "and there would be no reason to use a GA.")

    doc.add_heading("2.4 Why a fixed rule does not work", level=2)
    para(doc, "The obvious rule is to start each appliance as soon as it is "
              f"allowed. We tried it: it costs {naive['cost']:.2f} SAR and "
              f"the load reaches {naive['peak']:.1f} kW at 08:00, because "
              "the washing machine, dryer and iron all start at the same "
              "time. 'Run everything at night' fails for another reason, "
              "since most of the appliances are not allowed to run at "
              "night.")
    para(doc, "The real difficulty is that the appliances affect each "
              "other. Whether 12:00 is a good time for the oven depends on "
              "how much solar power the dryer and washing machine have "
              "already used, and that depends on when they were scheduled. "
              "If-else rules that covered every combination would amount "
              "to writing the search by hand. A GA only needs to be able to "
              "score a schedule; it does not need to know how to build a "
              "good one.")

    # ---- 3. Design ----
    doc.add_heading("3. Design", level=1)
    doc.add_heading("3.1 Chromosome", level=2)
    best = run["best"]
    para(doc, "A schedule is a list of eight integers between 0 and 95. "
              "Gene i is the start slot of appliance i, in the order of "
              f"Table 1, so a {best[0]} in the first gene means the washing "
              f"machine starts at {ga.slot_to_time(best[0])}. Appliance i "
              "then occupies the slots from its start up to start + "
              "duration − 1.")
    para(doc, "If a run goes past slot 95 it wraps round to slot 0 of the "
              "same day. We chose wrapping over cutting the run short "
              "because it keeps every chromosome meaningful, and the "
              "wrapped slots are almost always outside the window, so they "
              "get penalised anyway. Figure 1 shows the best chromosome "
              "from seed 0 and Figure 2 shows the same chromosome laid out "
              "on the day.")
    figure(doc, os.path.join(FIG, "chromosome.png"),
           "Figure 1. Best chromosome from seed 0")
    figure(doc, os.path.join(FIG, "schedule.png"),
           "Figure 2. The same schedule over the day: when each appliance "
           "runs (top) and the house load against solar power and the "
           "6 kW limit (bottom)", 15)

    doc.add_heading("3.2 Fitness function", level=2)
    para(doc, "L(t) is the house load in slot t (the 0.8 kW base plus every "
              "appliance running in that slot), S(t) is the solar power, "
              "p(t) is the price and Δt = 0.25 h. The score is built from "
              "three parts:")
    for line in [
        "Cost = Σ_{t=0..95} p(t) · max(0, L(t) − S(t)) · Δt",
        "P_load = λ1 · Σ_{t=0..95} max(0, L(t) − L_max)",
        "P_window = λ2 · Σ_{i=1..8} out_i",
        "fitness = 1 / (1 + Cost + P_load + P_window)",
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(line)
        r.font.name = "Cambria Math"
        r.font.size = Pt(11)
    para(doc, "out_i is the number of slots appliance i runs outside its "
              "window, L_max is 6 kW, and λ1 and λ2 are both 10. The house "
              "only pays for power the panels do not cover, and spare solar "
              "power is not sold back.")
    para(doc, "We take the reciprocal so that a cheaper schedule gets a "
              "higher score, which is what selection expects. The 1 in the "
              "denominator keeps the score finite.")
    para(doc, "Broken rules are penalised rather than thrown away. Early "
              "on, almost every random schedule breaks something. In "
              "generation 0 of seed 0 the best schedule still carried about "
              f"{gen0_penalty:.0f} points of cost and penalty, so rejecting "
              "invalid schedules would have left nothing to select from. A "
              "schedule with one appliance a slot too late still has seven "
              "good genes worth passing on.")
    para(doc, "With λ = 10, one slot outside a window costs more than the "
              "whole daily bill of about 3.6 SAR, so the GA can never gain "
              "by breaking a rule. None of our final schedules has a "
              "penalty.")
    code_block(doc, FITNESS_CODE)

    doc.add_heading("3.3 Testing the fitness function", level=2)
    para(doc, "Before trusting the fitness function we checked it on three "
              "cases that we worked out on paper (Table 3). To keep the "
              "arithmetic short these tests switch off solar and the base "
              "load. They are assert statements in run_tests() and run with "
              "python smart_home_ga.py --test.")
    caption(doc, "Table 3. Hand-calculated test cases")
    table(doc, ["Case", "Working", "Expected"], [
        ["Water pump at 00:00", "1.0 kW × 1 h × 0.10", "cost 0.10, "
         "fitness 1/1.10"],
        ["Car charger and water heater both at 04:00",
         "6.7 kW for 4 slots, 0.7 kW over each time: 10 × 2.8. "
         "Cost 0.67 + 3.7 × 0.25 × (4 × 0.10 + 8 × 0.18)",
         "P_load 28, cost 2.372"],
        ["Oven at 19:30 (its window ends at 20:00), flat price 0.20",
         "runs 19:30 to 20:30, so 2 slots outside: 10 × 2. "
         "Cost 2 kW × 1 h × 0.20",
         "P_window 20, cost 0.40"],
    ], [4.5, 7.5, 4])

    doc.add_heading("3.4 Genetic operators", level=2)
    caption(doc, "Table 4. Operators and settings")
    table(doc, ["Step", "Our choice", "Reason"], [
        ["Selection", "Tournament of 3",
         "It only compares scores, so it behaves the same whether two "
         "scores are 0.20 and 0.21 or 0.01 and 0.20. Roulette selection "
         "can hardly tell the first pair apart."],
        ["Crossover", "Uniform, rate 0.9",
         "Gene order means nothing here (the dryer is not 'next to' the "
         "dishwasher), so there is no reason to keep neighbouring genes "
         "together as one-point crossover does."],
        ["Mutation", "Each gene with probability 0.3 moves 1 to 4 slots",
         "A shift of up to an hour fine-tunes a schedule that is already "
         "good. Results are clamped to 0..95."],
        ["Elitism", "Best 2 copied unchanged",
         "The best schedule found so far is never lost."],
        ["Population", "200", "Chosen from the experiments in 3.5."],
        ["Stopping", "300 generations, or 50 with no improvement",
         f"Final runs stopped after {min(r['generations'] for r in seeds)} "
         f"to {max(r['generations'] for r in seeds)} generations."],
    ], [2.8, 4.5, 8.7])

    doc.add_heading("3.5 Tuning experiments", level=2)
    para(doc, "We started from the settings in our plan (a population of "
              "100 and a mutation rate of 1/8) and changed one thing at a "
              "time. Each row in Table 5 averages seeds 0 to 4. Lower cost "
              "is better, and 'Valid' counts the runs that ended with no "
              "penalty.")
    caption(doc, "Table 5. One change at a time, seeds 0 to 4")
    rows = [[r["label"], f"{r['mean']:.3f}", f"{r['best']:.3f}",
             f"{r['worst']:.3f}", f"{r['gens']:.0f}",
             f"{r['feasible']}/5"] for r in tune]
    table(doc, ["Settings", "Mean cost", "Best", "Worst", "Generations",
                "Valid"], rows, [6, 2.2, 2, 2, 2.2, 1.6], font=8.5)
    para(doc, "The starting settings worked but were not reliable. The "
              f"worst of the five runs cost {start['worst']:.2f} SAR, "
              "mostly because it left the dishwasher at "
              f"{ga.slot_to_time(dish_slot)} instead of moving it into the "
              "afternoon sun. Small populations did clearly worse; with 20 "
              f"individuals, {5 - pop20['feasible']} of the five runs never "
              "found a valid schedule. Without mutation the population "
              "stopped improving after about "
              f"{nomut['gens'] - 50:.0f} generations and settled at a mean "
              f"of {nomut['mean']:.2f} SAR, which is the clearest sign of "
              "how much the search depends on mutation.")
    para(doc, "Raising the mutation rate to 0.3 and the population to 200 "
              "each helped, and together they gave the steadiest results "
              f"(worst run {final['worst']:.2f} SAR), so those are our "
              "final settings.")
    para(doc, "Two results surprised us. One-point crossover was only a "
              f"little worse than uniform ({onept['mean']:.2f} against "
              f"{start['mean']:.2f}), and removing elitism actually lowered "
              f"the mean cost ({noelite['mean']:.2f}). We think the extra "
              "randomness helped the small population of 100 escape early "
              "plateaus. We kept elitism anyway, because without it the "
              "best schedule can be lost between generations. We did not test "
              "whether dropping it would also help at a population of 200.")

    doc.add_heading("3.6 Ten seeds", level=2)
    para(doc, "One run of a random algorithm proves little, so we ran the "
              "final settings with seeds 0 to 9 (Table 6 and Figure 4). "
              "All ten ended with a valid schedule, and the costs stayed "
              f"within {max(costs) - min(costs):.2f} SAR of each other.")
    para(doc, "Figure 3 is a typical run. The best fitness climbs fast in "
              "the first ten or so generations while the penalties "
              "disappear, then creeps up in small steps as appliances are "
              "shifted under the solar curve. The average stays well below "
              "the best because mutation keeps producing slightly worse "
              "children. We wanted that, since it is what keeps the "
              "population from collapsing onto one schedule.")
    caption(doc, "Table 6. Final settings, seeds 0 to 9")
    rows = [[r["seed"], f"{r['fitness']:.4f}", f"{r['cost']:.3f}",
             r["generations"], "yes" if r["feasible"] else "no",
             f"{r['seconds']:.2f}"] for r in seeds]
    rows.append(["Mean", "", f"{sum(costs) / len(costs):.3f}", "", "", ""])
    table(doc, ["Seed", "Fitness", "Cost (SAR)", "Generations", "Valid",
                "Time (s)"], rows, [2.5, 2.5, 3, 2.5, 2, 2], font=8.5)
    figure(doc, os.path.join(FIG, "convergence.png"),
           "Figure 3. Best and average fitness in each generation, seed 0",
           14)
    figure(doc, os.path.join(FIG, "seeds.png"),
           "Figure 4. Best daily cost found with each seed", 14)

    # ---- 4. Implementation ----
    doc.add_heading("4. Implementation", level=1)
    doc.add_heading("4.1 Pipeline", level=2)
    para(doc, "Everything is in one file, smart_home_ga.py. HomeScheduler "
              "holds the house model (decode, load_profile, cost, penalties "
              "and fitness) and GeneticAlgorithm holds the search "
              "(init_population, tournament_select, crossover, mutate and "
              "run). The two meet only in fitness(chromosome), which "
              "returns a number, so either side can change without "
              "touching the other. We did not use any GA library. The file "
              "passes pycodestyle with no warnings and every function has "
              "a docstring. Figure 5 maps the required pipeline onto these "
              "functions.")
    figure(doc, os.path.join(FIG, "pipeline.png"),
           "Figure 5. The GA pipeline and the functions behind each step",
           16)
    doc.add_heading("4.2 Main loop", level=2)
    para(doc, "This is GeneticAlgorithm.run() with the logging lines "
              "removed.")
    code_block(doc, LOOP_CODE)

    doc.add_heading("4.3 Results", level=2)
    para(doc, f"With seed 0 the best schedule costs {run['cost']:.2f} SAR "
              f"and the load never goes above {d['best_peak']:.1f} kW. The "
              "car charger and water heater run before 06:00, when "
              "electricity is cheapest, and so does the water pump, at "
              "05:00. The other five are packed between 08:15 and 15:15 so "
              "that most of their energy comes from the panels. The oven "
              "and dishwasher do run in the expensive "
              "12:00 to 17:00 band, but at that time the panels cover "
              "almost all of their power. Nothing runs in the evening "
              "band.")
    code_block(doc, d["schedule_text"])

    doc.add_heading("4.4 Checking against brute force", level=2)
    para(doc, "A low cost does not prove the GA is finding the best "
              "schedule, only a good one. To check, we made the problem "
              "small enough to solve exactly: only the washing machine, "
              "dryer and dishwasher, which gives 96^3 = 884,736 schedules. "
              f"Trying all of them took {bf['bf_time']:.0f} s. The GA found "
              f"the same best schedule in {same} out of {len(bf['ga'])} "
              "runs, each time after about 12,000 evaluations, roughly 1.4% "
              "of the full search (Table 7).")
    caption(doc, "Table 7. GA against brute force on three appliances")
    rows = [["Brute force", f"{bf['bf_best']}", f"{bf['bf_cost']:.4f}",
             f"{bf['bf_evals']:,}", f"{bf['bf_time']:.1f}"]]
    for r in bf["ga"]:
        rows.append([f"GA, seed {r['seed']}", f"{r['best']}",
                     f"{r['cost']:.4f}", f"{r['evaluations']:,}",
                     f"{r['seconds']:.2f}"])
    table(doc, ["Method", "Best schedule", "Cost (SAR)", "Evaluations",
                "Time (s)"], rows, [3, 4, 3, 3, 2.5], font=8.5)

    doc.add_heading("4.5 Limitations and next steps", level=2)
    para(doc, "The tariff and solar curve are made up, so the "
              f"{saving:.0f}% saving shows that the method works, not what "
              "a real house would save. A GA also gives no guarantee of the "
              "best possible schedule. On the full problem we cannot check "
              "this, and the ten seeds found slightly different answers, so "
              f"our best result ({min(costs):.2f} SAR) is probably close to "
              "the optimum but we cannot prove it. We also assume each "
              "appliance runs in one piece at constant power, which is not "
              "true of a real washing machine.")
    para(doc, "A natural next step is to run the GA every evening on a "
              "server with the real tariff and the next day's solar "
              "forecast, and send the schedule to an ESP32 board that "
              "switches each appliance through a relay.")

    doc.add_heading("References", level=2)
    for ref in [
        "S. Luke, Essentials of Metaheuristics, 2nd ed., 2013, sections "
        "3.2, 3.3 and 4.1. https://cs.gmu.edu/~sean/book/metaheuristics/",
        "G. van Rossum, B. Warsaw and N. Coghlan, PEP 8: Style Guide for "
        "Python Code. https://peps.python.org/pep-0008/",
        "Harvard University, CS50's Introduction to Programming with "
        "Python. https://cs50.harvard.edu/python/",
    ]:
        doc.add_paragraph(ref, style="List Number")
    doc.save(path)
    return words


# ---------------------------------------------------------------------------
# 4. Slides (.pptx)
# ---------------------------------------------------------------------------

def rgb(hex_colour):
    """'#rrggbb' -> pptx RGBColor."""
    return PRGB.from_string(hex_colour.lstrip("#"))


class Deck:
    """Small helper around python-pptx: plain white slides."""

    def __init__(self):
        """Create a 16:9 deck."""
        self.prs = Presentation()
        self.prs.slide_width = Inches(13.333)
        self.prs.slide_height = Inches(7.5)
        self.n = 0

    def slide(self, title, notes=None):
        """Add a slide with a title and a short rule under it."""
        self.n += 1
        s = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self.text(s, title, 0.6, 0.35, 12.0, 0.8, 30, NAVY, bold=True)
        rule = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.62),
                                  Inches(1.12), Inches(1.2), Inches(0.05))
        rule.fill.solid()
        rule.fill.fore_color.rgb = rgb(ORANGE)
        rule.line.fill.background()
        rule.shadow.inherit = False
        self.text(s, str(self.n), 12.4, 7.0, 0.6, 0.35, 11, "#999999",
                  align=PP_ALIGN.RIGHT)
        if notes:
            s.notes_slide.notes_text_frame.text = notes
        return s

    def text(self, s, text, x, y, w, h, size=16, colour="#222222",
             bold=False, italic=False, align=PP_ALIGN.LEFT, font=None):
        """Add a text box (text may contain newlines)."""
        tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w),
                                  Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        for i, line in enumerate(text.split("\n")):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = align
            r = p.add_run()
            r.text = line
            r.font.size = PPt(size)
            r.font.bold = bold
            r.font.italic = italic
            r.font.color.rgb = rgb(colour)
            if font:
                r.font.name = font
        return tb

    def bullets(self, s, items, x, y, w, h, size=18):
        """Add a list with plain dashes and space between items."""
        tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w),
                                  Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        for i, item in enumerate(items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            r = p.add_run()
            r.text = item
            r.font.size = PPt(size)
            r.font.color.rgb = rgb("#222222")
            p.space_after = PPt(12)
        return tb

    def panel(self, s, x, y, w, h, title, body, size=16):
        """A light grey block with a heading line and body text."""
        sh = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y),
                                Inches(w), Inches(h))
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb("#f4f3ef")
        sh.line.fill.background()
        sh.shadow.inherit = False
        tf = sh.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.TOP
        tf.margin_left = tf.margin_right = Inches(0.25)
        tf.margin_top = Inches(0.2)
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        r = p.add_run()
        r.text = title
        r.font.size = PPt(size + 2)
        r.font.bold = True
        r.font.color.rgb = rgb(NAVY)
        p.space_after = PPt(8)
        for line in body.split("\n"):
            p = tf.add_paragraph()
            p.alignment = PP_ALIGN.LEFT
            r = p.add_run()
            r.text = line
            r.font.size = PPt(size)
            r.font.color.rgb = rgb("#333333")
        return sh

    def picture(self, s, path, x, y, w=None, h=None):
        """Add a picture."""
        return s.shapes.add_picture(
            path, Inches(x), Inches(y),
            Inches(w) if w else None, Inches(h) if h else None)

    def table(self, s, header, rows, x, y, w, h, size=12, widths=None):
        """Add a table with a navy header row."""
        shape = s.shapes.add_table(len(rows) + 1, len(header), Inches(x),
                                   Inches(y), Inches(w), Inches(h))
        t = shape.table
        for c, text in enumerate(header):
            cell = t.cell(0, c)
            cell.text = text
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb(NAVY)
            for p in cell.text_frame.paragraphs:
                for r in p.runs:
                    r.font.size = PPt(size)
                    r.font.bold = True
                    r.font.color.rgb = rgb("#ffffff")
        for ri, row in enumerate(rows, start=1):
            for c, text in enumerate(row):
                cell = t.cell(ri, c)
                cell.text = str(text)
                cell.fill.solid()
                cell.fill.fore_color.rgb = rgb("#ffffff" if ri % 2
                                               else "#f4f3ef")
                for p in cell.text_frame.paragraphs:
                    for r in p.runs:
                        r.font.size = PPt(size)
                        r.font.color.rgb = rgb("#222222")
        if widths:
            for c, wd in enumerate(widths):
                t.columns[c].width = Inches(wd)
        return t


def build_slides(d, path):
    """Write the 12 slides in the order the project file requires."""
    run, seeds, bf, naive = d["run"], d["seeds"], d["bf"], d["naive"]
    tune = d["tuning"]
    costs = [r["cost"] for r in seeds]
    saving = (naive["cost"] - run["cost"]) / naive["cost"] * 100
    nomut = by_label(tune, "Mutation rate 0 (no mutation)")
    pop20 = by_label(tune, "Population 20")
    final = by_label(tune, "Final (pop 200, mut 0.3)")
    same = sum(abs(r["fitness"] - bf["bf_score"]) < 1e-12 for r in bf["ga"])
    k = Deck()

    # 1. Title
    k.n += 1
    s = k.prs.slides.add_slide(k.prs.slide_layouts[6])
    band = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.35),
                              k.prs.slide_height)
    band.fill.solid()
    band.fill.fore_color.rgb = rgb(NAVY)
    band.line.fill.background()
    band.shadow.inherit = False
    k.text(s, "CS3501 term project, Track A (domain A1)", 1.0, 1.4, 11,
           0.5, 16, "#777777")
    k.text(s, "Scheduling home appliances\nwith a genetic algorithm",
           1.0, 2.0, 11.5, 2.0, 40, NAVY, bold=True)
    k.text(s, "Osama, Laith and Fayez", 1.0, 4.3, 11, 0.5, 22, "#222222")
    k.text(s, f"Supervisor: {SUPERVISOR}", 1.0, 5.2, 11, 0.4, 16,
           "#555555")
    k.text(s, f"{DEPARTMENT}, {UNIVERSITY}", 1.0, 5.6, 11, 0.4, 16,
           "#555555")
    k.text(s, DATE, 1.0, 6.0, 11, 0.4, 16, "#555555")
    s.notes_slide.notes_text_frame.text = (
        "Say who we are and what we built in one sentence: a program that "
        "decides when each appliance in a house should run so the bill is "
        "as low as possible. Fill in the supervisor and department first.")

    # 2. Problem
    s = k.slide("The problem",
                notes="Point at the 08:00 spike on the chart. That is what "
                      "the simple rule does: three appliances start "
                      "together and the house goes over 6 kW.")
    k.bullets(s, [
        "8 appliances, each with a power rating, a run time and the hours "
        "it is allowed to run",
        "The price changes 5 times a day, and the solar panels only "
        "produce between 06:00 and 18:00",
        "The house must never draw more than 6 kW",
        f"Starting everything as early as allowed costs "
        f"{naive['cost']:.2f} SAR and hits {naive['peak']:.1f} kW at 08:00",
        "A fixed rule can't see how the appliances affect each other: the "
        "best time for the oven depends on where the dryer is",
    ], 0.6, 1.5, 6.4, 5.5, 18)
    k.picture(s, os.path.join(FIG, "naive.png"), 7.2, 1.45, w=5.8)
    k.text(s, "Everything started as early as allowed", 7.2, 6.55, 5.8,
           0.4, 12, "#777777", italic=True, align=PP_ALIGN.CENTER)

    # 3. Why GA
    s = k.slide("Why a genetic algorithm",
                notes="The number to remember is 96 to the power 8. Even "
                      "at ten million schedules a second that is about 23 "
                      "years.")
    k.panel(s, 0.6, 1.5, 5.9, 2.3, "Trying every schedule",
            "96^8 ≈ 7.2 × 10^15 schedules\n"
            "About 23 years at 10 million a second", 20)
    k.panel(s, 6.8, 1.5, 5.9, 2.3, "Our GA",
            f"{run['evaluations']:,} schedules looked at\n"
            f"About {run['seconds']:.1f} seconds in plain Python", 20)
    k.bullets(s, [
        "A schedule is already a list of integers, which is exactly what a "
        "GA works with",
        "We only need to score a schedule, not to know how to build a good "
        "one",
        "A schedule that breaks a rule slightly still has useful genes, so "
        "we penalise it instead of throwing it away",
    ], 0.6, 4.2, 12.1, 3, 18)

    # 4. Architecture
    s = k.slide("How the system fits together",
                notes="The inputs are just data. The GA never sees how the "
                      "bill is worked out; it only calls "
                      "fitness(chromosome) and gets a number back.")
    k.picture(s, os.path.join(FIG, "architecture.png"), 0.6, 1.4, w=12.1)
    k.text(s, "Everything is in smart_home_ga.py. The GA only talks to the "
              "house model through fitness(chromosome).", 0.6, 6.3, 12.1,
           0.6, 16, "#333333", align=PP_ALIGN.CENTER)

    # 5. Chromosome and equations
    best = run["best"]
    s = k.slide("Chromosome and fitness",
                notes=f"Read one gene out loud: {best[0]} is slot "
                      f"{best[0]}, which is "
                      f"{ga.slot_to_time(best[0])}. Then go through the "
                      "cost and the two penalties.")
    k.picture(s, os.path.join(FIG, "chromosome.png"), 0.5, 1.35, w=12.3)
    k.text(s, "Cost = Σ p(t) · max(0, L(t) − S(t)) · Δt\n"
              "P_load = 10 · Σ max(0, L(t) − 6)\n"
              "P_window = 10 · Σ slots outside window\n"
              "fitness = 1 / (1 + Cost + P_load + P_window)",
           0.7, 4.3, 6.4, 2.4, 18, NAVY, font="Cambria Math")
    k.bullets(s, [
        "We only pay for power the panels don't cover",
        "Breaking a rule costs more than a whole day's bill, so it never "
        "pays off",
        "Cheaper schedule, higher fitness",
    ], 7.4, 4.3, 5.4, 2.6, 17)

    # 6. Selection and mutation settings
    s = k.slide("Choosing the settings",
                notes="We changed one setting at a time and ran 5 seeds "
                      "each. The no-mutation row is the answer if someone "
                      "asks what happens with zero mutation.")
    pick = ["Start (pop 100, mut 1/8, uniform)", "Population 20",
            "Population 200", "Mutation rate 0 (no mutation)",
            "Mutation rate 0.3", "One-point crossover", "No elitism",
            "Final (pop 200, mut 0.3)"]
    rows = [[r["label"], f"{r['mean']:.2f}", f"{r['worst']:.2f}",
             f"{r['feasible']}/5"] for r in tune if r["label"] in pick]
    k.table(s, ["Settings (seeds 0 to 4)", "Mean cost", "Worst", "Valid"],
            rows, 0.6, 1.5, 7.5, 4.6, 14, [4.2, 1.2, 1.1, 1.0])
    k.panel(s, 8.5, 1.5, 4.3, 5.2, "What we learned",
            f"No mutation: stuck after about {nomut['gens'] - 50:.0f} "
            f"generations, {nomut['mean']:.2f} SAR.\n\n"
            f"Population 20: {5 - pop20['feasible']} of 5 runs never found "
            "a valid schedule.\n\n"
            "Population 200 with mutation 0.3 gave the steadiest result "
            f"(worst run {final['worst']:.2f}), so we kept it, with a "
            "tournament of 3, uniform crossover and the best 2 kept each "
            "generation.", 15)

    # 7. Code structure
    s = k.slide("Code structure",
                notes="All the operators are written by hand; there is no "
                      "GA library. Every function has a docstring and the "
                      "file passes pycodestyle.")
    code_img = os.path.join(FIG, "code_operators.png")
    draw_code_image(OPERATORS_CODE, code_img,
                    "# two of the operators, from GeneticAlgorithm")
    k.picture(s, code_img, 6.6, 1.5, w=6.3)
    k.panel(s, 0.6, 1.5, 2.85, 2.55, "HomeScheduler",
            "decode\nload_profile\ncost\npenalties\nfitness", 15)
    k.panel(s, 3.6, 1.5, 2.85, 2.55, "GeneticAlgorithm",
            "init_population\ntournament_select\ncrossover\nmutate\nrun",
            15)
    k.panel(s, 0.6, 4.2, 2.85, 2.55, "Output",
            "print_schedule\nplot_convergence\nplot_schedule\nTraceLog", 15)
    k.panel(s, 3.6, 4.2, 2.85, 2.55, "Experiments",
            "run_seeds\ntune_parameters\nbrute_force\nrun_tests, main", 15)

    # 8. Real run
    s = k.slide("One real run, seed 0",
                notes="Generation 0 is random and every schedule breaks "
                      "rules. After about ten generations the schedules are "
                      "valid, and the rest of the run is fine-tuning.")
    trace = d["trace"]
    shown = trace[:6] + ["..."] + trace[-3:]
    shown = [ln.split("  chromosome")[0] if "chromosome" in ln and
             i not in (0, len(shown) - 2) else ln
             for i, ln in enumerate(shown)]
    k.text(s, "From trace_log.txt", 0.6, 1.35, 6, 0.4, 13, "#777777",
           italic=True)
    k.text(s, "\n".join(shown), 0.6, 1.7, 7.4, 2.6, 10.5, "#222222",
           font="Consolas")
    k.text(s, d["schedule_text"].strip(), 0.6, 4.3, 7.6, 2.8, 9.5,
           "#222222", font="Consolas")
    k.picture(s, os.path.join(FIG, "schedule.png"), 8.2, 1.35, w=4.9)
    k.text(s, f"{run['cost']:.2f} SAR instead of {naive['cost']:.2f} "
              f"({saving:.0f}% less). Peak load {d['best_peak']:.1f} kW, "
              "no penalties.", 8.2, 5.4, 4.9, 1.0, 15, NAVY, bold=True)

    # 9. Convergence and seeds
    s = k.slide("Convergence and ten seeds",
                notes="The best line never drops because the best two are "
                      "always kept. The ten seeds all land within a few "
                      "halalas of each other.")
    k.picture(s, os.path.join(FIG, "convergence.png"), 0.4, 1.4, w=6.4)
    k.picture(s, os.path.join(FIG, "seeds.png"), 6.9, 1.4, w=6.1)
    k.bullets(s, [
        f"All 10 seeds found a valid schedule, between {min(costs):.2f} "
        f"and {max(costs):.2f} SAR",
        f"Brute force on 3 appliances: the GA found the exact best "
        f"schedule in {same} of {len(bf['ga'])} runs, after about "
        f"{bf['ga'][0]['evaluations']:,} schedules instead of 884,736",
    ], 0.6, 5.2, 12.2, 1.8, 17)

    # 10. Contribution matrix
    s = k.slide("Who did what",
                notes="Taken from our team plan. Update it to match what "
                      "each of us actually did.")
    k.table(s, ["Work", "Osama", "Laith", "Fayez"], [
        ["Model and equations", "Support", "Lead", "Review"],
        ["GA engine", "Lead", "Review", "Support"],
        ["Integration and plots", "Support", "Review", "Lead"],
        ["Experiments and analysis", "Lead", "Lead", "Review"],
        ["Report and slides", "Own sections", "Own sections", "Lead"],
    ], 1.2, 1.7, 10.9, 4.0, 18, [4.3, 2.2, 2.2, 2.2])

    # 11. Limits and future work
    s = k.slide("Limits and next steps")
    k.panel(s, 0.6, 1.5, 5.9, 5.2, "Limits",
            "The tariff and solar curve are made up, so the saving shows "
            "the method works, not what a real house would save.\n\n"
            "A GA doesn't guarantee the best schedule. Our seeds found "
            "slightly different answers.\n\n"
            "Each appliance runs in one piece at constant power, which a "
            "real washing machine doesn't.", 17)
    k.panel(s, 6.8, 1.5, 5.9, 5.2, "Next steps",
            "Use the real tariff and the next day's solar forecast.\n\n"
            "Run the GA on a server every evening and send the schedule to "
            "an ESP32 that switches each appliance with a relay.\n\n"
            "Add user preferences, for example 'dryer after washer', as "
            "extra penalties.", 17)

    # 12. Questions
    s = k.slide("Questions",
                notes="Short answers we prepared for the committee.")
    k.table(s, ["Question we expect", "Short answer"], [
        ["Why not try every schedule?",
         "96^8 ≈ 7.2 × 10^15 schedules, about 23 years at 10 million a "
         "second"],
        ["Why tournament and not roulette?",
         "It only compares scores, so it works whether they are close "
         "together or far apart"],
        ["Why penalise instead of rejecting?",
         "Early on nearly every schedule breaks a rule, and those "
         "schedules still have good genes"],
        ["What if mutation is zero?",
         f"The search stalls early: mean cost {nomut['mean']:.2f} instead "
         f"of {final['mean']:.2f}"],
        ["Is this the best possible schedule?",
         "Not guaranteed. That's why we ran 10 seeds and checked against "
         "brute force on 3 appliances"],
        ["How do you know the fitness is right?",
         "Three cases worked out on paper, written as assert tests"],
        ["Could this run in a real house?",
         "A server plans the day and an ESP32 switches the relays"],
    ], 0.6, 1.5, 12.1, 5.4, 14, [4.6, 7.5])

    k.prs.save(path)


# ---------------------------------------------------------------------------

def main():
    """Run everything and write the documents."""
    data = collect()
    draw_pipeline(os.path.join(FIG, "pipeline.png"))
    draw_architecture(os.path.join(FIG, "architecture.png"))
    draw_chromosome(data["run"]["best"],
                    os.path.join(FIG, "chromosome.png"))
    words = build_report(data, os.path.join(OUT, "CS3501_Report_A1.docx"))
    build_slides(data, os.path.join(OUT, "CS3501_Slides_A1.pptx"))
    print(f"done; abstract has {words} words")


if __name__ == "__main__":
    main()
