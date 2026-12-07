"""Replace figure placeholders in batch02/common.tex with real vector figures."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
p = ROOT / "paper" / "paper" / "batch02" / "common.tex"
s = p.read_text(encoding="utf-8")

FIGMACRO = (
    "\\newcommand{\\fig}[2]{\\begin{figure}[htbp]\\centering"
    "\\includegraphics[width=0.94\\linewidth]{../../figures/#1}"
    "\\caption{#2}\\label{fig:#1}\\end{figure}}"
)

replacements = {
    "\\newcommand{\\placeholder}[2]{\\begin{figure}[htbp]\\centering\\fbox{\\parbox[c][42mm][c]{0.88\\linewidth}{\\centering\\textbf{Figure placeholder: #1}\\\\[3pt]#2}}\\caption{#1}\\end{figure}}": FIGMACRO,
    "\\date{Batch P01 --- 3 December 2026}": "\\date{Batch P01-r3 --- 4 December 2026}",
    "\\placeholder{Figure 1. SafeSlack dispatch architecture}{Show the input-confirmation layer, common feasibility model, four lexicographic stages, frozen-plan replay, and result metrics. Use arrows to distinguish data, constraints, optimization, and evaluation.}":
        "\\fig{figure1_architecture.pdf}{SafeSlack dispatch architecture. Input confirmation and a common CP-SAT feasibility model feed four lexicographic stages; the frozen plan is then replayed under perturbation and evaluated. Solid arrows mark optimization flow; dashed connectors mark data and constraints.}",
    "\\placeholder{Figure 2. Effective slack definition}{Show one donor--receiver--base route with the donor deadline, receiver closing time, vehicle shift end, handoff completion, return time, and the minimum residual margin highlighted.}":
        "\\fig{figure2_slack_definition.pdf}{Effective slack is the tightest residual margin across the donor handoff deadline, receiver closing time, and vehicle shift end. In this illustrative task the receiver closes first and is therefore binding; the donor and vehicle-return margins are larger.}",
    "\\placeholder{Figure 3. Objective-isolation comparison}{Plot paired instance-level differences between SafeSlack and DistanceMin for minimum effective slack and frozen retention. Include zero reference lines and 95\\% paired confidence intervals.}":
        "\\fig{figure3_objective_isolation.pdf}{Paired instance-level differences (SafeSlack minus DistanceMin) over $N=240$ scenario--seed instances. Solid vertical lines mark the mean; dotted lines mark the 95\\% paired confidence interval; the black line marks zero. Left: minimum effective slack. Right: frozen retention after a 15-minute perturbation.}",
    "\\placeholder{Figure 4. Directed Hong Kong road-network example}{Show the directed road graph, sampled donors, receivers, base, and two algorithm plans. Use identical points and a visible 15-minute perturbation annotation.}":
        "\\fig{figure4_hong_kong.pdf}{Directed Hong Kong road-network instance (Wan Chai / Causeway Bay, OpenStreetMap geometry). Donors, receivers, and the vehicle base are snapped to the directed graph; blue arrows show an illustrative assignment and the 15-minute perturbation is applied at the frozen plan.}",
    "\\placeholder{Figure 5. Boundary sensitivity}{Plot delivered quantity and effective slack across E1 window factors and E8 receiver/vehicle closing boundaries. Use separate panels so throughput and resilience are not visually conflated.}":
        "\\fig{figure5_boundary_sensitivity.pdf}{Boundary sensitivity. (a) E1 window scale versus delivered quantity. (b) E8 receiver/vehicle closing boundaries versus delivered quantity. (c) The same E8 boundaries versus minimum effective slack. Throughput and resilience are shown in separate panels so they are not visually conflated.}",
}

for old, new in replacements.items():
    if old not in s:
        raise SystemExit("NOT FOUND: " + old[:80])
    s = s.replace(old, new)

p.write_text(s, encoding="utf-8")
print("common.tex updated:", p)
