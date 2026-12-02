"""Chart specifications: random but fully seeded, and plain JSON-serialisable."""
from __future__ import annotations
import random
from dataclasses import dataclass, field, asdict

CHART_TYPES = ("bar", "hbar", "grouped_bar", "pie", "line")

DIFFICULTY = {
    # margin: minimum gap, as a fraction of the axis range, between values that decide an answer
    "easy": {"margin": 0.15, "n": (4, 6), "labels_p": 0.6},
    "medium": {"margin": 0.08, "n": (5, 8), "labels_p": 0.35},
    "hard": {"margin": 0.045, "n": (8, 12), "labels_p": 0.15},
}

PALETTES = {
    "ink":     ["#1F4E79", "#C0504D", "#4F8A4B", "#B8860B", "#6B4C9A", "#2A9D8F", "#8D5A3B", "#5A6B7B", "#D17A22", "#8A2F6F", "#3E7CB1", "#7A8B3A"],
    "bright":  ["#E41A1C", "#377EB8", "#4DAF4A", "#984EA3", "#FF7F00", "#A65628", "#F781BF", "#17BECF", "#BCBD22", "#555555", "#8DD3C7", "#FB8072"],
    "muted":   ["#4C72B0", "#DD8452", "#55A868", "#C44E52", "#8172B3", "#937860", "#DA8BC3", "#8C8C8C", "#CCB974", "#64B5CD", "#2F4B7C", "#A05195"],
    "cvd":     ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00", "#F0E442", "#000000", "#7F7F7F", "#882255", "#44AA99", "#DDCC77"],
}

FONTS = ("DejaVu Sans", "DejaVu Serif", "DejaVu Sans Mono")
BACKGROUNDS = ("#FFFFFF", "#F6F6F2", "#EEF2F6")

TOPICS = [
    # (title template, unit, categories pool, x_name, scale)
    ("Units sold per region", "units", ["North", "South", "East", "West", "Central", "Coastal", "Highland", "Island", "Valley", "Harbor", "Plains", "Delta"], "region", (40, 400)),
    ("Monthly rainfall", "mm", ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], "month", (20, 300)),
    ("Library loans by genre", "loans", ["Fiction", "History", "Science", "Poetry", "Travel", "Cooking", "Art", "Music", "Law", "Maths", "Crime", "Comics"], "genre", (100, 900)),
    ("Average commute time", "minutes", ["Bus", "Train", "Bicycle", "Walking", "Car", "Tram", "Ferry", "Scooter", "Metro", "Taxi", "Carpool", "Rail"], "mode", (10, 70)),
    ("Crop yield per hectare", "tonnes", ["Wheat", "Rice", "Maize", "Barley", "Oats", "Soy", "Millet", "Rye", "Sorghum", "Lentil", "Potato", "Cotton"], "crop", (2, 12)),
    ("Support tickets by team", "tickets", ["Billing", "Access", "Network", "Hardware", "Email", "Mobile", "Security", "Data", "Web", "Payroll", "Legal", "Sales"], "team", (30, 500)),
    ("Attendance by weekday", "visitors", ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "day", (50, 800)),
    ("Quarterly revenue", "thousand dollars", ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9", "Q10", "Q11", "Q12"], "quarter", (80, 900)),
    ("Survey: favourite fruit", "votes", ["Apple", "Banana", "Cherry", "Mango", "Grape", "Peach", "Pear", "Plum", "Lemon", "Melon", "Kiwi", "Fig"], "fruit", (10, 200)),
    ("Energy use by appliance", "kWh", ["Fridge", "Heater", "Washer", "Oven", "Lights", "Dryer", "Kettle", "Fan", "Dishwasher", "Computer", "Pump", "Cooker"], "appliance", (5, 120)),
]
TWO_SERIES = [("Year A", "Year B"), ("Plan", "Actual"), ("Men", "Women"), ("Indoor", "Outdoor"), ("2024", "2025"), ("Store", "Online")]


@dataclass
class Style:
    palette: str = "ink"
    colors: list = field(default_factory=list)
    background: str = "#FFFFFF"
    grid: bool = True
    value_labels: bool = False
    font: str = "DejaVu Sans"
    font_size: int = 11
    figsize: tuple = (6.4, 4.2)
    dpi: int = 100
    spines: bool = True
    legend: str = "below"


@dataclass
class ChartSpec:
    id: str
    chart_type: str
    difficulty: str
    title: str
    unit: str
    x_name: str
    categories: list
    series: list            # [{"name": str, "values": [num, ...]}]
    decimals: int
    style: Style
    seed: int

    def to_dict(self):
        return asdict(self)

    @staticmethod
    def from_dict(d):
        d = dict(d)
        st = dict(d.pop("style"))
        st["figsize"] = tuple(st["figsize"])
        return ChartSpec(style=Style(**st), **d)


def _r(v, decimals):
    return int(round(v)) if decimals == 0 else round(v, decimals)


def _sample_values(rng, n, lo, hi, decimals, min_gap_frac):
    """n values in [lo, hi], all pairwise at least min_gap_frac * hi apart."""
    for _ in range(400):
        vals = [_r(rng.uniform(0.12 * hi, hi), decimals) for _ in range(n)]
        s = sorted(vals)
        if all(b - a >= min_gap_frac * hi for a, b in zip(s, s[1:])):
            return vals
    # fall back to an evenly spread permutation, which always satisfies the gap
    step = (hi * 0.95) / n
    vals = [_r(0.12 * hi + step * i, decimals) for i in range(n)]
    rng.shuffle(vals)
    return vals


def sample_spec(seed: int, chart_type: str | None = None, difficulty: str | None = None) -> ChartSpec:
    rng = random.Random(seed)
    difficulty = difficulty or rng.choice(list(DIFFICULTY))
    cfg = DIFFICULTY[difficulty]
    chart_type = chart_type or rng.choice(CHART_TYPES)
    title, unit, pool, x_name, (smin, smax) = rng.choice(TOPICS)
    ordered_pool = x_name in ("month", "day", "quarter")
    n_lo, n_hi = cfg["n"]
    if chart_type == "grouped_bar":
        n_hi = min(n_hi, 7); n_lo = min(n_lo, n_hi)
    if chart_type == "pie":
        n_lo, n_hi = max(3, n_lo - 2), min(7, n_hi - 1 if difficulty != "easy" else n_hi)
        n_lo = min(n_lo, n_hi)
    n = rng.randint(n_lo, n_hi)
    n = min(n, len(pool))
    cats = pool[:n] if ordered_pool else rng.sample(pool, n)
    if chart_type == "line" and not ordered_pool:
        cats = [str(2010 + i) for i in range(n)]
        x_name = "year"
    scale = rng.randint(smin, smax)
    decimals = 0 if scale >= 40 else 1
    if chart_type == "pie":
        # whole-number percentages that sum to 100, each at least 4
        decimals = 0
        gap = max(cfg["margin"] * 100 * 0.5, 2.5)
        for _ in range(500):
            cuts = sorted(rng.sample(range(4, 100 - 4 * (n - 1)), n - 1)) if n > 1 else []
            parts = [b - a for a, b in zip([0] + cuts, cuts + [100 - 4 * (n - 1) - 0])]
            parts = [p + 4 for p in parts][:n]
            diff = 100 - sum(parts)
            parts[0] += diff
            s = sorted(parts)
            if min(parts) >= 4 and all(b - a >= gap for a, b in zip(s, s[1:])):
                break
        series = [{"name": "share", "values": parts}]
        unit = "percent"
    elif chart_type == "grouped_bar":
        names = rng.choice(TWO_SERIES)
        series = [{"name": nm, "values": _sample_values(rng, n, 0, scale, decimals, 0.03)} for nm in names]
    elif chart_type == "line":
        vals = [rng.uniform(0.3, 0.7) * scale]
        for _ in range(n - 1):
            vals.append(min(max(vals[-1] + rng.uniform(-0.28, 0.3) * scale, 0.08 * scale), scale))
        vals = [_r(v, decimals) for v in vals]
        for _ in range(300):
            s = sorted(vals)
            if all(b - a >= 0.03 * scale for a, b in zip(s, s[1:])):
                break
            vals = [_r(min(max(v + rng.uniform(-0.04, 0.04) * scale, 0.08 * scale), scale), decimals) for v in vals]
        series = [{"name": "value", "values": vals}]
        if rng.random() < 0.25:
            names = rng.choice(TWO_SERIES)
            second = _sample_values(rng, n, 0, scale, decimals, 0.03)
            series = [{"name": names[0], "values": vals}, {"name": names[1], "values": second}]
    else:
        series = [{"name": "value", "values": _sample_values(rng, n, 0, scale, decimals, 0.03)}]
    palette = rng.choice(list(PALETTES))
    base = PALETTES[palette][:8]
    off = rng.randrange(len(base))
    colors = base[off:] + base[:off]
    style = Style(
        palette=palette, colors=colors,
        background=rng.choice(BACKGROUNDS),
        grid=rng.random() < 0.6,
        value_labels=(rng.random() < cfg["labels_p"]) and chart_type != "line" or (chart_type == "line" and rng.random() < cfg["labels_p"]),
        font=rng.choice(FONTS), font_size=rng.choice([9, 10, 11, 12]),
        figsize=rng.choice([(6.4, 4.2), (7.0, 4.4), (6.0, 4.6), (7.4, 4.0)]),
        dpi=rng.choice([90, 100, 110]),
        spines=rng.random() < 0.7,
    )
    sid = f"c{seed:06d}"
    return ChartSpec(id=sid, chart_type=chart_type, difficulty=difficulty, title=title, unit=unit,
                     x_name=x_name, categories=cats, series=series, decimals=decimals, style=style, seed=seed)
