"""Thesis figures (pgfplots) from the ranking results: P@10 vs store size (experiment 11)
and the bootstrap CIs of the sequence model (experiment 8).

Run from backend/: python -m evaluation.figures
"""
import csv
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results"
IMAGES = Path(__file__).resolve().parents[2] / "dokumentum" / "images"

# Validated categorical palette (dataviz reference, light): slot 1-3, fixed order.
# Every series also has its own mark and line style (print, colour vision deficiency).
SERIES = [
    ("hybrid_sequence_0.5", "Hibrid + sorrend-modell", "2A78D6", "*", "solid"),
    ("hybrid", "Hibrid", "EB6834", "square*", "dashed"),
    ("popularity", "Popularitás", "1BAF7A", "triangle*", "dotted"),
]


def rows(name):
    with open(RESULTS / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def size_axis(mode, title, ymin, ymax, legend):
    data = rows(f"ranking_{mode}_size.csv")
    plots = []
    for method, label, color, mark, style in SERIES:
        points = " ".join(
            f"({float(r['fraction']) * 100:g},{float(r['precision@10']):.4f}) +- (0,{float(r['precision@10_std']):.4f})"
            for r in data
            if r["method"] == method
        )
        plots.append(
            f"\\addplot[color=c{color}, mark={mark}, {style}, thick, mark size=2pt,\n"
            f"\t\t\terror bars/.cd, y dir=both, y explicit] coordinates {{{points}}};\n"
            + (f"\t\t\\addlegendentry{{{label}}}\n" if legend else "")
        )
    return f"""\\begin{{tikzpicture}}
	\\begin{{axis}}[
		width=\\linewidth, height=5.4cm, title={{{title}}}, title style={{font=\\small}},
		xmode=log, xtick={{10,25,50,100}}, xticklabels={{10,25,50,100}},
		xlabel={{a mintatár mérete (\\%)}}, ylabel={{P@10}}, ymin={ymin}, ymax={ymax},
		axis lines*=left, ymajorgrids, grid style={{black!12}},
		tick label style={{font=\\footnotesize}}, label style={{font=\\small}},
		legend style={{font=\\footnotesize, draw=none, fill=white, fill opacity=0.85, text opacity=1}}, legend pos=north west, legend cell align=left,
		y tick label style={{/pgf/number format/.cd, fixed, fixed zerofill, precision=2, use comma}},
	]
		{"".join(plots)}	\\end{{axis}}
\\end{{tikzpicture}}"""


colors = "\n".join(f"\\definecolor{{c{c}}}{{HTML}}{{{c}}}" for _, _, c, _, _ in SERIES)
size_fig = f"""% A mintatár méretének hatása (11. kísérlet). Generálva: ranking_flow_size.csv,
% ranking_early_size.csv. Beillesztés: \\input{{images/meret.tex}}
{colors}
\\begin{{figure}}[htbp]
	\\centering
	\\begin{{minipage}}[t]{{0.49\\textwidth}}
		{size_axis("flow", "Valós incidensek (flow)", 0.08, 0.20, False)}
	\\end{{minipage}}\\hfill
	\\begin{{minipage}}[t]{{0.49\\textwidth}}
		{size_axis("early", "Szimulált felosztás (early)", 0.30, 0.46, True)}
	\\end{{minipage}}
	\\caption{{A rangsor pontossága (P@10) a mintatár méretének függvényében. A ritkítás csak
		az ATT\\&CK-mintatárat érinti, a sorrend-modell tanítóadata (Attack Flow) változatlan. A
		hibasáv a véletlen ritkítások szórása (flow: 5, early: 3 futás); 100\\%-nál nincs ritkítás.}}
	\\label{{fig:res:size}}
\\end{{figure}}
"""
(IMAGES / "meret.tex").write_text(size_fig, encoding="utf-8", newline="\n")

# Differences to popularity with 95% bootstrap CIs (experiment 8)
LABELS = [
    ("idf_cosine_knn", "kNN"),
    ("cooccurrence", "Együttes előfordulás"),
    ("hybrid", "Hibrid"),
    ("hybrid_sequence_0.25", "Hibrid + sorrend, $\\gamma$ = 0,25"),
    ("hybrid_sequence_0.5", "\\textbf{{Hibrid + sorrend, $\\gamma$ = 0,5}}"),
    ("hybrid_sequence_0.75", "Hibrid + sorrend, $\\gamma$ = 0,75"),
    ("hybrid_sequence_1.0", "Csak sorrend, $\\gamma$ = 1"),
]
ci = {r["method"]: r for r in rows("ranking_flow_sequence_ci.csv")}
order = list(reversed(LABELS))  # first label on top
points = " ".join(
    f"({float(ci[m]['precision@10']):.4f},{i}) += ({float(ci[m]['precision@10_high']) - float(ci[m]['precision@10']):.4f},0)"
    f" -= ({float(ci[m]['precision@10']) - float(ci[m]['precision@10_low']):.4f},0)"
    for i, (m, _) in enumerate(order)
)
names = ",".join("{" + label.replace("{{", "{").replace("}}", "}") + "}" for _, label in order)
ci_fig = f"""% A popularitáshoz mért P@10-különbség 95%-os bootstrap konfidencia-intervallummal (8. kísérlet).
% Generálva: ranking_flow_sequence_ci.csv. Beillesztés: \\input{{images/sorrend_ci.tex}}
\\definecolor{{c2A78D6}}{{HTML}}{{2A78D6}}
\\begin{{figure}}[htbp]
	\\centering
	\\begin{{tikzpicture}}
	\\begin{{axis}}[
		width=0.62\\textwidth, height=6.2cm,
		xlabel={{$\\Delta$P@10 a popularitáshoz képest}}, xmin=-0.04, xmax=0.13,
		ytick={{0,...,{len(order) - 1}}}, yticklabels={{{names}}}, enlarge y limits=0.08,
		y tick label style={{font=\\footnotesize}}, ytick style={{draw=none}},
		tick label style={{font=\\footnotesize}}, label style={{font=\\small}},
		axis lines*=left, xmajorgrids, grid style={{black!12}},
		x tick label style={{/pgf/number format/.cd, fixed, precision=2, use comma}},
	]
		\\draw[black!60, thick] (axis cs:0,-1) -- (axis cs:0,{len(order)});
		\\addplot[only marks, mark=*, mark size=2.2pt, color=c2A78D6, thick,
			error bars/.cd, x dir=both, x explicit] coordinates {{{points}}};
	\\end{{axis}}
	\\end{{tikzpicture}}
	\\caption{{A rangsor pontosságának különbsége a popularitáshoz képest valós incidenseken
		(38 Attack Flow-incidens, P@10), 95\\%-os páros bootstrap konfidencia-intervallummal. Ahol
		az intervallum metszi a 0-t, a különbség nem kimutatható: sorrend-modell nélkül egyik
		módszernél sem az.}}
	\\label{{fig:res:sequence:ci}}
\\end{{figure}}
"""
(IMAGES / "sorrend_ci.tex").write_text(ci_fig, encoding="utf-8", newline="\n")
print("ok")
