"""Sample-size calculations. Each one returns its formula, the working with your numbers, a reference
and a sentence for the synopsis, so the result can be checked by hand and defended.

Adjustments run in this order (each one only where it applies):
  1. base size n0 from the formula (simple random sampling, large population);
  2. x design effect, for cluster sampling (several animals from each farm);
  3. finite population correction  n / (1 + n / N), when the whole population is small;
  4. / (1 - expected losses), for refusals and lost or unusable samples;
  5. rounded up to a whole number.
Step 3 follows from the variance of a proportion under cluster sampling without replacement,
deff x (1 - n/N) x p(1-p) / n = (d/z)^2, which gives n = deff x n0 / (1 + deff x n0 / N).
"""
from __future__ import annotations

import math
from statistics import NormalDist

_Z = NormalDist()


class SampleSizeError(ValueError):
    """An input is missing or impossible. The message is written to be shown as is."""


def z_two_sided(confidence: float) -> float:
    return _Z.inv_cdf(1 - (1 - confidence) / 2)


def z_power(power: float) -> float:
    return _Z.inv_cdf(power)


def _up(x: float) -> int:
    """Round up, ignoring floating-point dust (96.00000000001 is 96)."""
    return int(math.ceil(x - 1e-9))


def _g(x: float) -> str:
    return f"{x:.4g}"


def _pct(x: float) -> str:
    return f"{x * 100:.4g}%"


# ------------------------------------------------------------------ inputs
def _inp(key, label, kind, default=None, lo=None, hi=None, help="", open_=False):
    return {"key": key, "label": label, "kind": kind, "default": default, "min": lo, "max": hi,
            "open": open_, "help": help}


CONF = _inp("confidence", "Confidence level", "proportion", 0.95, 0.80, 0.999,
            "How sure you want to be that the true value lies within your margin. 95% is standard.")
ALPHA = _inp("alpha", "Significance level (alpha, two-sided)", "proportion", 0.05, 0.001, 0.20,
             "The chance of declaring a difference that is not real (type I error). 0.05 is standard.")
POWER = _inp("power", "Power", "proportion", 0.80, 0.50, 0.99,
             "The chance of detecting the difference if it is real. 80% is the usual minimum; 90% is safer.")
RATIO = _inp("ratio", "Ratio of group 2 to group 1", "number", 1, 0.1, 10,
             "How many in the second group for each one in the first. 1 = equal groups.")
CC = _inp("continuity_correction", "Continuity correction", "bool", True,
          help="Fleiss's correction for using a smooth formula on whole counts. It gives a slightly larger, "
               "safer sample; Epi Info and OpenEpi report both.")
DEFF = _inp("design_effect", "Design effect", "number", 1, 1, 20,
            "How much cluster sampling inflates the variance; 1 means simple random sampling. Or leave it "
            "at 1 and give the ICC and units per cluster to calculate it.")
ICC = _inp("icc", "Intra-cluster correlation (ICC)", "proportion", None, 0, 1,
           "How alike animals in the same herd are: 0 = no more alike than animals from different herds, "
           "1 = identical. Take it from a published study of the same disease and species.")
CLUSTER = _inp("cluster_size", "Units per cluster", "integer", None, 1, 100_000,
               "How many animals (or units) you will sample from each farm, village or other cluster.")
POP = _inp("population_size", "Population size (optional)", "integer", None, 1, 10**9,
           "Total number of units in the population, if it is known and small (for example all animals in "
           "one district's dairy farms). Leave it empty for a large population.")
LOSS = _inp("expected_loss", "Expected losses", "proportion", 0, 0, 0.5,
            "Share you expect to lose to refusals and lost or unusable samples, for example 0.10 for 10%.")


def _p(key, label, help, default=None):
    return _inp(key, label, "proportion", default, 0, 1, help, open_=True)


METHODS: dict[str, dict] = {
    "proportion": {
        "cite": "Thrusfield, 2018",
        "label": "Estimate a proportion (prevalence survey)",
        "use": "How common something is: infection, resistance, vaccination, a practice.",
        "inputs": [_p("expected_p", "Expected proportion", "Your best guess from earlier studies. If you have no "
                      "idea, use 0.5: it gives the largest (safest) sample.", 0.5),
                   _inp("precision", "Absolute precision (margin, +/-)", "proportion", 0.05, 0.001, 0.5,
                        "How close the estimate must be to the truth. 0.05 means +/- 5 percentage points.",
                        open_=True),
                   CONF, DEFF, ICC, CLUSTER, POP, LOSS],
        "deff": True, "fpc": True,
        "reference": "Thrusfield M. Veterinary Epidemiology, 4th ed. Wiley-Blackwell, 2018, ch. 14; "
                     "Naing L, Winn T, Rusli BN. Arch Orofac Sci 2006;1:9-14.",
    },
    "proportion_imperfect_test": {
        "cite": "Humphry et al., 2004",
        "label": "Estimate true prevalence with an imperfect test",
        "use": "A prevalence survey where the test (for example serology) has known sensitivity and specificity.",
        "inputs": [_p("expected_p", "Expected true prevalence", "Your best guess of the real share infected.", 0.5),
                   _inp("precision", "Absolute precision (margin, +/-)", "proportion", 0.05, 0.001, 0.5,
                        "How close the true-prevalence estimate must be. 0.05 means +/- 5 points.", open_=True),
                   _p("sensitivity", "Test sensitivity", "Share of infected animals the test calls positive, "
                      "from a validation study of this test in this species."),
                   _p("specificity", "Test specificity", "Share of uninfected animals the test calls negative."),
                   CONF, DEFF, ICC, CLUSTER, POP, LOSS],
        "deff": True, "fpc": True,
        "reference": "Humphry RW, Cameron A, Gunn GJ. Prev Vet Med 2004;65:173-188.",
    },
    "detect_presence": {
        "cite": "Cannon and Roe, 1982",
        "label": "Detect disease if present (freedom from disease)",
        "use": "How many to test to find at least one positive if the disease is present at a stated level. "
               "It does not estimate prevalence.",
        "inputs": [_p("design_prevalence", "Design prevalence", "The lowest prevalence you want to be able to "
                      "detect, for example 0.05 for 5%.", 0.05),
                   CONF,
                   _inp("sensitivity", "Test sensitivity", "proportion", 1.0, 0, 1,
                        "Share of infected animals the test detects. 1 = perfect.", open_=False),
                   POP, LOSS],
        "deff": False, "fpc": False,
        "reference": "Cannon RM, Roe RT. Livestock disease surveys: a field manual for veterinarians. "
                     "AGPS, Canberra, 1982; Cameron AR, Baldock FC. Prev Vet Med 1998;34:1-17.",
    },
    "mean": {
        "cite": "Thrusfield, 2018",
        "label": "Estimate a mean",
        "use": "An average: milk yield, antibody titre, a knowledge score.",
        "inputs": [_inp("sd", "Expected standard deviation", "number", None, 1e-9, 1e12,
                        "How much values vary, from an earlier study, in the same units as the margin."),
                   _inp("precision", "Precision (margin, +/-)", "number", None, 1e-9, 1e12,
                        "How close the estimated mean must be, in the same units."),
                   CONF, DEFF, ICC, CLUSTER, POP, LOSS],
        "deff": True, "fpc": True,
        "reference": "Thrusfield M. Veterinary Epidemiology, 4th ed. 2018, ch. 14.",
    },
    "two_proportions": {
        "cite": "Fleiss et al., 2003",
        "label": "Compare two proportions",
        "use": "Two groups compared on a proportion, for example prevalence in exposed and unexposed animals "
               "in a survey, or a trial.",
        "inputs": [_p("p1", "Proportion in group 1", "Expected share with the outcome in group 1 (for example "
                      "exposed)."),
                   _p("p2", "Proportion in group 2", "Expected share in group 2 (for example unexposed)."),
                   ALPHA, POWER, RATIO, CC, DEFF, ICC, CLUSTER, LOSS],
        "deff": True, "fpc": False,
        "groups": ("Group 1", "Group 2"),
        "reference": "Fleiss JL, Levin B, Paik MC. Statistical Methods for Rates and Proportions, 3rd ed. "
                     "Wiley, 2003 (as in Epi Info and OpenEpi).",
    },
    "case_control": {
        "cite": "Kelsey et al., 1996",
        "label": "Case-control study (unmatched)",
        "use": "Cases and controls compared on how often they were exposed.",
        "inputs": [_p("p0", "Exposure among controls", "Expected share of controls that were exposed."),
                   _inp("odds_ratio", "Odds ratio to detect", "number", 2, 1e-6, 100,
                        "The smallest odds ratio worth detecting. Not 1."),
                   ALPHA, POWER,
                   _inp("ratio", "Controls per case", "number", 1, 0.1, 10,
                        "How many controls for each case. More than 4 adds little power."),
                   CC, DEFF, ICC, CLUSTER, LOSS],
        "deff": True, "fpc": False,
        "groups": ("Cases", "Controls"),
        "reference": "Kelsey JL, Whittemore AS, Evans AS, Thompson WD. Methods in Observational Epidemiology, "
                     "2nd ed. OUP, 1996; Fleiss JL et al. 2003.",
    },
    "cohort_rr": {
        "cite": "Fleiss et al., 2003",
        "label": "Cohort study (risk ratio)",
        "use": "Exposed and unexposed groups followed to count new cases.",
        "inputs": [_p("p0", "Risk in the unexposed", "Expected share of unexposed animals that develop the "
                      "outcome over the follow-up."),
                   _inp("risk_ratio", "Risk ratio to detect", "number", 2, 1e-6, 100,
                        "The smallest risk ratio worth detecting. Not 1."),
                   ALPHA, POWER,
                   _inp("ratio", "Unexposed per exposed", "number", 1, 0.1, 10,
                        "How many unexposed for each exposed. 1 = equal groups."),
                   CC, DEFF, ICC, CLUSTER, LOSS],
        "deff": True, "fpc": False,
        "groups": ("Exposed", "Unexposed"),
        "reference": "Fleiss JL et al. 2003; Kelsey JL et al. 1996.",
    },
    "two_means": {
        "cite": "Rosner, 2016",
        "label": "Compare two means",
        "use": "Two groups compared on an average.",
        "inputs": [_inp("sd", "Standard deviation (within groups)", "number", None, 1e-9, 1e12,
                        "Expected spread of values within each group."),
                   _inp("difference", "Difference to detect", "number", None, 1e-9, 1e12,
                        "The smallest difference in means worth detecting, same units."),
                   ALPHA, POWER, RATIO, DEFF, ICC, CLUSTER, LOSS],
        "deff": True, "fpc": False,
        "groups": ("Group 1", "Group 2"),
        "reference": "Rosner B. Fundamentals of Biostatistics, 8th ed. Cengage, 2016, ch. 8.",
    },
    "diagnostic_accuracy": {
        "cite": "Buderer, 1996",
        "label": "Diagnostic accuracy (sensitivity and specificity)",
        "use": "A new test compared with a reference standard on the same animals.",
        "inputs": [_p("sensitivity", "Expected sensitivity", "From earlier studies of the test.", 0.9),
                   _p("specificity", "Expected specificity", "From earlier studies of the test.", 0.9),
                   _inp("precision", "Precision (margin, +/-)", "proportion", 0.05, 0.001, 0.5,
                        "How close each estimate must be, for example 0.05 for +/- 5 points.", open_=True),
                   _p("prevalence", "Prevalence among the animals tested", "Share of the tested animals that "
                      "truly have the disease. Low prevalence needs many animals to get enough cases."),
                   CONF, LOSS],
        "deff": False, "fpc": False,
        "reference": "Buderer NM. Acad Emerg Med 1996;3:895-900.",
    },
    "prediction_epv": {
        "cite": "Peduzzi et al., 1996",
        "label": "Prediction model (events per variable)",
        "use": "A risk-prediction model, for example logistic regression of disease on several predictors.",
        "inputs": [_inp("predictors", "Candidate predictor parameters", "integer", None, 1, 500,
                        "Count every parameter the model could include: one per continuous predictor, and "
                        "categories minus 1 for each categorical one."),
                   _p("outcome_prevalence", "Outcome prevalence", "Expected share with the outcome."),
                   _inp("epv", "Events per variable", "number", 10, 5, 50,
                        "Outcome events needed per parameter. 10 is the old minimum; 20 is safer."),
                   LOSS],
        "deff": False, "fpc": False,
        "reference": "Peduzzi P et al. J Clin Epidemiol 1996;49:1373-1379; Riley RD et al. BMJ 2020;368:m441.",
    },
}


def _value(spec: dict, inputs: dict):
    key, kind = spec["key"], spec["kind"]
    raw = inputs.get(key)
    if raw in (None, ""):
        raw = spec["default"]
    if raw is None:
        return None
    if kind == "bool":
        if isinstance(raw, str):
            return raw.strip().lower() in ("1", "true", "yes", "on")
        return bool(raw)
    try:
        v = float(raw)
    except (TypeError, ValueError):
        raise SampleSizeError(f"{spec['label']} must be a number.") from None
    if math.isnan(v) or math.isinf(v):
        raise SampleSizeError(f"{spec['label']} must be a number.")
    lo, hi = spec["min"], spec["max"]
    if spec["open"]:
        if not (lo < v < hi):
            raise SampleSizeError(f"{spec['label']} must be above {lo:g} and below {hi:g}.")
    elif (lo is not None and v < lo) or (hi is not None and v > hi):
        raise SampleSizeError(f"{spec['label']} must be between {lo:g} and {hi:g}.")
    if kind == "integer":
        if v != int(v):
            raise SampleSizeError(f"{spec['label']} must be a whole number.")
        return int(v)
    return v


def _need(vals: dict, *keys: str) -> None:
    labels = {s["key"]: s["label"] for m in METHODS.values() for s in m["inputs"]}
    missing = [labels.get(k, k) for k in keys if vals.get(k) is None]
    if missing:
        raise SampleSizeError("Give: " + ", ".join(missing) + ".")


def _step(label: str, formula: str, working: str, value: float) -> dict:
    return {"label": label, "formula": formula, "working": working, "value": round(value, 4)}


def _two_group(p1: float, p2: float, za: float, zb: float, r: float, cc: bool, steps: list) -> float:
    """Fleiss: size of group 1 when group 2 = r x group 1."""
    if p1 == p2:
        raise SampleSizeError("The two proportions are equal, so there is no difference to detect.")
    pbar = (p1 + r * p2) / (1 + r)
    qbar = 1 - pbar
    delta = abs(p1 - p2)
    n = (za * math.sqrt((1 + 1 / r) * pbar * qbar) + zb * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2) / r)) ** 2 / delta ** 2
    steps.append(_step("Pooled proportion", "p = (p1 + r p2) / (1 + r)",
                       f"({_g(p1)} + {_g(r)} x {_g(p2)}) / (1 + {_g(r)})", pbar))
    steps.append(_step("Group 1, no correction",
                       "n1 = [z_a sqrt((1 + 1/r) p q) + z_b sqrt(p1 q1 + p2 q2 / r)]^2 / (p1 - p2)^2",
                       f"[{_g(za)} x sqrt({_g(1 + 1 / r)} x {_g(pbar)} x {_g(qbar)}) + {_g(zb)} x "
                       f"sqrt({_g(p1)} x {_g(1 - p1)} + {_g(p2)} x {_g(1 - p2)} / {_g(r)})]^2 / {_g(delta)}^2", n))
    if cc:
        n_cc = n / 4 * (1 + math.sqrt(1 + 2 * (r + 1) / (n * r * delta))) ** 2
        steps.append(_step("With continuity correction", "n1' = n1/4 x [1 + sqrt(1 + 2(r + 1) / (n1 r |p1 - p2|))]^2",
                           f"{_g(n)}/4 x [1 + sqrt(1 + 2 x {_g(r + 1)} / ({_g(n)} x {_g(r)} x {_g(delta)}))]^2", n_cc))
        n = n_cc
    return n


def _log_hyper_pmf(k: int, N: int, D: int, n: int) -> float:
    lc = lambda a, b: math.lgamma(a + 1) - math.lgamma(b + 1) - math.lgamma(a - b + 1)
    return lc(D, k) + lc(N - D, n - k) - lc(N, n)


def _p_miss(N: int, D: int, n: int, se: float) -> float:
    """Chance that n animals drawn from N (D of them diseased) give no positive test (perfect specificity)."""
    lo, hi = max(0, n - (N - D)), min(n, D)
    if se >= 1:
        return math.exp(_log_hyper_pmf(0, N, D, n)) if lo == 0 else 0.0
    return sum(math.exp(_log_hyper_pmf(k, N, D, n)) * (1 - se) ** k for k in range(lo, hi + 1))


def calculate(method: str, inputs: dict | None = None, unit: str = "units") -> dict:
    """``unit`` names what is counted in the synopsis sentence, for example "animals"."""
    if method not in METHODS:
        raise SampleSizeError(f"Unknown method {method!r}. Methods: {', '.join(METHODS)}.")
    m = METHODS[method]
    inputs = dict(inputs or {})
    known = {s["key"] for s in m["inputs"]}
    extra = sorted(k for k, v in inputs.items() if k not in known and v not in (None, ""))
    if extra:
        raise SampleSizeError(f"{m['label']} does not use: {', '.join(extra)}.")
    vals = {s["key"]: _value(s, inputs) for s in m["inputs"]}
    steps: list[dict] = []
    notes: list[str] = []
    warnings: list[str] = []
    names = m.get("groups", ("Sample",))
    ratio = 1.0

    # ---------------------------------------------------------------- base size per group
    if method == "proportion":
        _need(vals, "expected_p", "precision")
        p, d, z = vals["expected_p"], vals["precision"], z_two_sided(vals["confidence"])
        n0 = z ** 2 * p * (1 - p) / d ** 2
        steps.append(_step("z for the confidence level", "z", f"{_pct(vals['confidence'])} two-sided", z))
        steps.append(_step("Base sample size", "n0 = z^2 p (1 - p) / d^2",
                           f"{_g(z)}^2 x {_g(p)} x {_g(1 - p)} / {_g(d)}^2", n0))
        if d >= min(p, 1 - p):
            warnings.append(f"The margin (+/- {_pct(d)}) is as large as the expected proportion itself, so the "
                            "interval could run below 0% or above 100%. Use a smaller margin.")
        elif p < 0.1 and d > p / 2:
            warnings.append(f"For a rare condition (expected {_pct(p)}), a margin of +/- {_pct(d)} is too wide to be "
                            f"useful. A common rule is a margin of at most half the prevalence (+/- {_pct(p / 2)}).")
        elif p > 0.9 and d > (1 - p) / 2:
            warnings.append(f"For a very common condition (expected {_pct(p)}), use a margin of at most half of "
                            f"1 - p (+/- {_pct((1 - p) / 2)}).")
        if p == 0.5:
            notes.append("0.5 gives the largest sample; with a good earlier estimate the sample can be smaller.")
        base = [n0]
        what = f"an expected prevalence of {_pct(p)}, an absolute precision of +/- {_pct(d)} and {_pct(vals['confidence'])} confidence"

    elif method == "proportion_imperfect_test":
        _need(vals, "expected_p", "precision", "sensitivity", "specificity")
        p, d, se, sp = vals["expected_p"], vals["precision"], vals["sensitivity"], vals["specificity"]
        if se + sp <= 1:
            raise SampleSizeError("Sensitivity + specificity must be above 1; otherwise the test is no better than chance.")
        z = z_two_sided(vals["confidence"])
        ap = se * p + (1 - sp) * (1 - p)
        n0 = z ** 2 * ap * (1 - ap) / (d ** 2 * (se + sp - 1) ** 2)
        steps.append(_step("Apparent prevalence (share testing positive)", "AP = Se p + (1 - Sp)(1 - p)",
                           f"{_g(se)} x {_g(p)} + {_g(1 - sp)} x {_g(1 - p)}", ap))
        steps.append(_step("z for the confidence level", "z", f"{_pct(vals['confidence'])} two-sided", z))
        steps.append(_step("Base sample size", "n0 = z^2 AP (1 - AP) / [d^2 (Se + Sp - 1)^2]",
                           f"{_g(z)}^2 x {_g(ap)} x {_g(1 - ap)} / [{_g(d)}^2 x {_g(se + sp - 1)}^2]", n0))
        notes.append("Analyse with the Rogan-Gladen estimator: true prevalence = (AP + Sp - 1) / (Se + Sp - 1).")
        base = [n0]
        what = (f"an expected true prevalence of {_pct(p)}, an absolute precision of +/- {_pct(d)}, "
                f"{_pct(vals['confidence'])} confidence and a test with sensitivity {_pct(se)} and specificity {_pct(sp)}")

    elif method == "detect_presence":
        _need(vals, "design_prevalence")
        p, conf, se, N = vals["design_prevalence"], vals["confidence"], vals["sensitivity"], vals["population_size"]
        if se <= 0:
            raise SampleSizeError("Test sensitivity must be above 0.")
        if N is None:
            n0 = math.log(1 - conf) / math.log(1 - p * se)
            steps.append(_step("Sample size (large population)", "n = ln(1 - confidence) / ln(1 - p Se)",
                               f"ln({_g(1 - conf)}) / ln(1 - {_g(p)} x {_g(se)})", n0))
        else:
            D = max(1, round(N * p))
            if _p_miss(N, D, N, se) > 1 - conf:
                raise SampleSizeError("Even testing every unit cannot reach this confidence with this test "
                                      "sensitivity. Use a more sensitive test, repeat testing, or accept lower confidence.")
            lo, hi = 1, N
            while lo < hi:
                mid = (lo + hi) // 2
                if _p_miss(N, D, mid, se) <= 1 - conf:
                    hi = mid
                else:
                    lo = mid + 1
            n0 = float(lo)
            steps.append(_step("Diseased units at the design prevalence", "D = N x p", f"{N} x {_g(p)}", D))
            steps.append(_step("Smallest sample with P(no positive) <= 1 - confidence",
                               "exact hypergeometric: P(miss) = sum_k P(k diseased in sample) (1 - Se)^k",
                               f"N = {N}, D = {D}, Se = {_g(se)}", n0))
            approx = (1 - (1 - conf) ** (1 / D)) * (N - (D - 1) / 2)
            if se >= 1:
                notes.append(f"Cannon and Roe's approximation gives {_up(approx)}.")
        notes.append("This finds disease if it is present at the design prevalence or more; a negative result "
                     "supports freedom at that level, not absence. Positives should be confirmed, because the "
                     "calculation assumes a perfectly specific test.")
        notes.append("For freedom of many herds (herd level), use a two-stage design, for example FreeCalc or EpiTools.")
        base = [n0]
        what = (f"a design prevalence of {_pct(p)}, {_pct(conf)} confidence and a test sensitivity of {_pct(se)}"
                + (f" in a population of {N}" if N else ""))

    elif method == "mean":
        _need(vals, "sd", "precision")
        sd, d, z = vals["sd"], vals["precision"], z_two_sided(vals["confidence"])
        n0 = z ** 2 * sd ** 2 / d ** 2
        steps.append(_step("Base sample size", "n0 = z^2 sd^2 / d^2", f"{_g(z)}^2 x {_g(sd)}^2 / {_g(d)}^2", n0))
        base = [n0]
        what = f"a standard deviation of {_g(sd)}, a precision of +/- {_g(d)} and {_pct(vals['confidence'])} confidence"

    elif method in ("two_proportions", "case_control", "cohort_rr"):
        za, zb = z_two_sided(1 - vals["alpha"]), z_power(vals["power"])
        ratio = vals["ratio"]
        if method == "two_proportions":
            _need(vals, "p1", "p2")
            p1, p2 = vals["p1"], vals["p2"]
            what = f"proportions of {_pct(p1)} and {_pct(p2)}"
        elif method == "case_control":
            _need(vals, "p0", "odds_ratio")
            p2, orr = vals["p0"], vals["odds_ratio"]
            if orr == 1:
                raise SampleSizeError("An odds ratio of 1 means no association; give the smallest odds ratio worth detecting.")
            p1 = orr * p2 / (1 + p2 * (orr - 1))
            steps.append(_step("Exposure among cases", "p1 = OR p0 / [1 + p0 (OR - 1)]",
                               f"{_g(orr)} x {_g(p2)} / [1 + {_g(p2)} x {_g(orr - 1)}]", p1))
            what = f"an exposure of {_pct(p2)} among controls and an odds ratio of {_g(orr)}"
            notes.append("This is for an unmatched design. A matched design needs a method for matched pairs.")
        else:
            _need(vals, "p0", "risk_ratio")
            p2, rr = vals["p0"], vals["risk_ratio"]
            if rr == 1:
                raise SampleSizeError("A risk ratio of 1 means no effect; give the smallest risk ratio worth detecting.")
            p1 = rr * p2
            if not 0 < p1 < 1:
                raise SampleSizeError(f"Risk in the exposed would be {_pct(p1)}; risk ratio x risk in the unexposed must stay below 100%.")
            steps.append(_step("Risk in the exposed", "p1 = RR x p0", f"{_g(rr)} x {_g(p2)}", p1))
            what = f"a risk of {_pct(p2)} in the unexposed and a risk ratio of {_g(rr)}"
            notes.append("Cohorts lose animals to death, sale and movement; set the expected losses.")
        steps.append(_step("z for alpha (two-sided) and for power", "z_a, z_b", f"alpha {_g(vals['alpha'])}, "
                           f"power {_pct(vals['power'])}: {_g(za)}, {_g(zb)}", za))
        n1 = _two_group(p1, p2, za, zb, ratio, vals["continuity_correction"], steps)
        base = [n1, n1 * ratio]
        what += (f", {_pct(vals['power'])} power and a two-sided alpha of {_g(vals['alpha'])}"
                 + (" with continuity correction" if vals["continuity_correction"] else ""))

    elif method == "two_means":
        _need(vals, "sd", "difference")
        za, zb = z_two_sided(1 - vals["alpha"]), z_power(vals["power"])
        ratio, sd, delta = vals["ratio"], vals["sd"], vals["difference"]
        n1 = (1 + 1 / ratio) * (za + zb) ** 2 * sd ** 2 / delta ** 2
        steps.append(_step("Group 1", "n1 = (1 + 1/r)(z_a + z_b)^2 sd^2 / difference^2",
                           f"{_g(1 + 1 / ratio)} x ({_g(za)} + {_g(zb)})^2 x {_g(sd)}^2 / {_g(delta)}^2", n1))
        notes.append("Uses the normal approximation; with fewer than about 30 per group add 1 or 2 per group.")
        base = [n1, n1 * ratio]
        what = (f"a standard deviation of {_g(sd)}, a difference of {_g(delta)}, {_pct(vals['power'])} power and "
                f"a two-sided alpha of {_g(vals['alpha'])}")

    elif method == "diagnostic_accuracy":
        _need(vals, "sensitivity", "specificity", "precision", "prevalence")
        se, sp, d, prev = vals["sensitivity"], vals["specificity"], vals["precision"], vals["prevalence"]
        z = z_two_sided(vals["confidence"])
        n_se = z ** 2 * se * (1 - se) / (d ** 2 * prev)
        n_sp = z ** 2 * sp * (1 - sp) / (d ** 2 * (1 - prev))
        steps.append(_step("For sensitivity", "n = z^2 Se (1 - Se) / (d^2 x prevalence)",
                           f"{_g(z)}^2 x {_g(se)} x {_g(1 - se)} / ({_g(d)}^2 x {_g(prev)})", n_se))
        steps.append(_step("For specificity", "n = z^2 Sp (1 - Sp) / (d^2 x (1 - prevalence))",
                           f"{_g(z)}^2 x {_g(sp)} x {_g(1 - sp)} / ({_g(d)}^2 x {_g(1 - prev)})", n_sp))
        n0 = max(n_se, n_sp)
        notes.append(f"Sensitivity needs {_up(n_se)} and specificity {_up(n_sp)}; the larger number is used so both "
                     f"reach the margin. About {_up(n0 * prev)} of them should be truly diseased.")
        notes.append("Test a consecutive or random series of the animals the test is meant for, not known cases "
                     "and healthy controls (spectrum bias).")
        base = [n0]
        names = ("Animals tested with both tests",)
        what = (f"an expected sensitivity of {_pct(se)}, specificity of {_pct(sp)}, a precision of +/- {_pct(d)}, "
                f"{_pct(vals['confidence'])} confidence and a prevalence of {_pct(prev)} among those tested")

    elif method == "prediction_epv":
        _need(vals, "predictors", "outcome_prevalence")
        k, prev, epv = vals["predictors"], vals["outcome_prevalence"], vals["epv"]
        n0 = epv * k / prev
        steps.append(_step("Events needed", "events = EPV x parameters", f"{_g(epv)} x {k}", epv * k))
        steps.append(_step("Sample size", "n = events / outcome prevalence", f"{_g(epv * k)} / {_g(prev)}", n0))
        warnings.append("Events per variable is a rough minimum. The criteria of Riley et al. (BMJ 2020), "
                        "available in the pmsampsize package, usually ask for more; check with them.")
        base = [n0]
        what = f"{k} candidate parameters, an outcome prevalence of {_pct(prev)} and {_g(epv)} events per parameter"
    else:  # pragma: no cover
        raise SampleSizeError(f"Method {method} has no calculation.")

    # ---------------------------------------------------------------- adjustments
    deff = 1.0
    icc, m_size = vals.get("icc"), vals.get("cluster_size")
    given_deff = vals.get("design_effect") or 1.0
    if not m["deff"]:
        pass
    elif icc is not None:
        if given_deff > 1:
            raise SampleSizeError("Give either a design effect or the ICC with units per cluster, not both.")
        if m_size is None:
            raise SampleSizeError("The ICC needs the number of units per cluster to give a design effect.")
        deff = 1 + (m_size - 1) * icc
        steps.append(_step("Design effect from the ICC", "deff = 1 + (m - 1) ICC",
                           f"1 + ({m_size} - 1) x {_g(icc)}", deff))
    else:
        deff = given_deff
    sizes = list(base)
    if deff > 1:
        sizes = [n * deff for n in sizes]
        steps.append(_step("Times the design effect", "n x deff", f"{_g(base[0])} x {_g(deff)}", sizes[0]))
    N = vals.get("population_size")
    if m["fpc"] and N:
        before = sizes[0]
        sizes = [n / (1 + n / N) for n in sizes]
        steps.append(_step("Finite population correction", "n / (1 + n / N)", f"{_g(before)} / (1 + {_g(before)} / {N})",
                           sizes[0]))
    loss = vals.get("expected_loss") or 0.0
    if loss > 0:
        before = sizes[0]
        sizes = [n / (1 - loss) for n in sizes]
        steps.append(_step("Allowing for losses", "n / (1 - losses)", f"{_g(before)} / (1 - {_g(loss)})", sizes[0]))
    if len(sizes) == 2 and ratio != 1:
        steps.append(_step(f"{names[1]} = ratio x {names[0].lower()}", "n2 = r x n1",
                           f"{_g(ratio)} x {_g(sizes[0])}", sizes[1]))
    groups = [{"name": names[i] if i < len(names) else f"Group {i + 1}", "n": _up(n)} for i, n in enumerate(sizes)]
    n_total = sum(g["n"] for g in groups)
    clusters = None
    if m["deff"] and m_size:
        clusters = sum(_up(g["n"] / m_size) for g in groups)
    if N and n_total > N:
        warnings.append(f"The sample ({n_total}) is larger than the population ({N}): test every unit (a census).")
    if deff > 1 and not m_size:
        notes.append("Give the units per cluster to see how many farms or clusters to visit.")

    # ---------------------------------------------------------------- the sentence for the synopsis
    size_text = (" and ".join(f"{g['n']} {g['name'].lower()}" for g in groups) if len(groups) > 1
                 else f"{groups[0]['n']} {unit}")
    adj = []
    if deff > 1:
        adj.append(f"a design effect of {_g(deff)}")
    if m["fpc"] and N:
        adj.append(f"a population of {N}")
    if loss > 0:
        adj.append(f"{_pct(loss)} expected losses")
    adj_text = adj[0] if len(adj) == 1 else ", ".join(adj[:-1]) + " and " + adj[-1] if adj else ""
    writeup = (f"The sample size was calculated for {what} ({m['cite']}), giving {size_text}"
               + (f" after allowing for {adj_text}" if adj else "")
               + (f", to be taken from {clusters} clusters of {m_size}" if clusters else "") + ".")
    return {
        "method": method, "label": m["label"], "inputs": {k: v for k, v in vals.items() if v is not None},
        "groups": groups, "n_total": n_total, "design_effect": round(deff, 4), "cluster_size": m_size if m["deff"] else None,
        "clusters": clusters, "steps": steps, "notes": notes, "warnings": warnings,
        "reference": m["reference"], "cite": m["cite"], "writeup": writeup,
    }


def methods_catalogue() -> dict:
    return {k: {"label": v["label"], "use": v["use"], "inputs": v["inputs"], "reference": v["reference"],
                "cite": v["cite"], "adjusts": {"design_effect": v["deff"], "population": v["fpc"]},
                "groups": list(v.get("groups", ("Sample",)))} for k, v in METHODS.items()}
