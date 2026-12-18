"""Convert draft-v1.md to main.tex (the Markdown draft stays the single source)."""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
import sys
DRAFT = sys.argv[1] if len(sys.argv) > 1 else "paper-v1.0.md"
src = (HERE / DRAFT).read_text().split("\n---\n")[0]      # drop the "not part of the paper" notes
lines = src.split("\n")
title = lines[0].lstrip("# ").strip()


def esc(t: str) -> str:
    code = []
    def stash(m):
        body = m.group(1)
        for a, b in (("\\", r"\textbackslash{}"), ("_", r"\_"), ("{", r"\{"), ("}", r"\}"), ("%", r"\%"), ("#", r"\#"), ("&", r"\&"), ("$", r"\$"), ("^", r"\^{}"), ("~", r"\~{}")):
            body = body.replace(a, b) if a != "\\" else body.replace("\\", "\x00")
        body = body.replace("\x00", r"\textbackslash{}")
        code.append(r"\texttt{" + body + "}")
        return f"\x01{len(code) - 1}\x02"
    t = re.sub(r"`([^`]+)`", stash, t)
    for a, b in (("&", r"\&"), ("%", r"\%"), ("$", r"\$"), ("#", r"\#"), ("_", r"\_"), ("×", r"$\times$"), ("³", r"$^3$"), ("−", r"$-$"), ("±", r"$\pm$")):
        t = t.replace(a, b)
    t = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", t)
    t = re.sub(r"\*(.+?)\*", r"\\emph{\1}", t)
    t = re.sub(r'"([^"]+)"', r"``\1''", t)
    t = re.sub(r"\[(\d+)\]", r"[\1]", t)
    return re.sub(r"\x01(\d+)\x02", lambda m: code[int(m.group(1))], t)


out, i, in_refs = [], 1, False
while i < len(lines):
    ln = lines[i]
    if ln.startswith("*") and i < 4:           # byline under the title; the title block carries it
        i += 1
    elif ln.startswith("## "):
        name = ln[3:].strip()
        if name == "Abstract":
            body = []
            i += 1
            while not lines[i].startswith("## "):
                body.append(lines[i]); i += 1
            out.append("\\begin{abstract}\n" + esc(" ".join(b for b in body if b.strip())) + "\n\\end{abstract}")
            continue
        in_refs = name == "References"
        name = re.sub(r"^\d+\.\s*", "", name)
        out.append(("\\section*{" if name in ("References", "Data and code") else "\\section{") + esc(name) + "}")
        i += 1
    elif ln.startswith("### "):
        out.append("\\subsection{" + esc(re.sub(r"^[\d.]+\s*", "", ln[4:])) + "}"); i += 1
    elif ln.startswith("|"):
        rows = []
        while i < len(lines) and lines[i].startswith("|"):
            rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")]); i += 1
        head, body = rows[0], rows[2:]
        caption = ""
        if out and out[-1].startswith("\\textbf{Table"):
            caption = re.sub(r"^\\textbf\{Table \d+\.\}\s*", "", out.pop())
        spec = "l" * min(2, len(head)) + "r" * max(0, len(head) - 2)
        tex = ["\\begin{table}[t]\\centering\\small"] + (["\\caption{" + caption + "}\\vspace{4pt}"] if caption else [])
        tex += ["\\begin{tabular}{" + spec + "}\\toprule", " & ".join(esc(c) for c in head) + r" \\ \midrule"]
        tex += [" & ".join(esc(c) for c in r) + r" \\" for r in body] + ["\\bottomrule\\end{tabular}\\end{table}"]
        out.append("\n".join(tex))
    elif re.match(r"^(- |\d+\. )", ln):
        numbered = not ln.startswith("- ")
        items = []
        while i < len(lines) and re.match(r"^(- |\d+\. )", lines[i]):
            items.append(re.sub(r"^(- |\d+\. )", "", lines[i])); i += 1
        if in_refs:
            out.append("\\begin{enumerate}\\small\\setlength{\\itemsep}{1pt}\n" + "\n".join(
                "\\item[" + f"[{k}]" + "] " + esc(it) for k, it in enumerate(items, 1)) + "\n\\end{enumerate}")
        else:
            env = "enumerate" if numbered else "itemize"
            out.append(f"\\begin{{{env}}}\\setlength{{\\itemsep}}{{2pt}}\n" + "\n".join("\\item " + esc(it) for it in items) + f"\n\\end{{{env}}}")
    elif ln.strip():
        para = []
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#|\||- |\d+\. )", lines[i]):
            para.append(lines[i]); i += 1
        text = esc(" ".join(para))
        if "(Figure 1: \\texttt{fig/task-grid.png})" in text:
            text = text.replace(" (Figure 1: \\texttt{fig/task-grid.png})", " (Figure~1)")
            out.append(text)
            out.append("\\begin{figure}[t]\\centering\\includegraphics[width=\\linewidth]{fig/task-grid.pdf}"
                       "\\caption{Stale cells without the mitigation sentence, per task. A dark cell means the stale value was in the "
                       "final patch in at least one run (the number is how many); a light cell means only checker-detected stale lookups "
                       "occurred (number of runs). Corrected labels.}\\end{figure}")
        else:
            out.append(text)
    else:
        i += 1

tex = r"""\documentclass[11pt]{article}
\usepackage[a4paper,margin=1in]{geometry}
\usepackage[T1]{fontenc}
\usepackage{lmodern,microtype,booktabs,graphicx,enumitem}
\usepackage[hidelinks]{hyperref}
\emergencystretch=2em
\title{""" + esc(title) + r"""}
\author{Rayaan Sheikh\\\small \href{https://dorislabs.com}{Doris Labs}, London, UK\\\small \texttt{rsheikh@meetdoris.com}}
\date{""" + ("Draft " + DRAFT.split("-")[1].split(".")[0] + ", " if DRAFT.startswith("draft") else "") + r"""18 December 2026}
\begin{document}
\maketitle
""" + "\n\n".join(out) + "\n\\end{document}\n"
(HERE / "main.tex").write_text(tex)
