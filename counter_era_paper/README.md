# COUNTER-ERA (V5.6) — Reproducible Research Package

This repository accompanies the manuscript:

> **COUNTER-ERA: Overcoming Long-Horizon Prose Collapse in 9B Local LLMs via Closed-CoT Cadence Injection, Pink-Elephant Logit Shielding, and Asymmetric Blind Actor Rehearsal**

All evaluation benchmarks (`benchmarks.py`) and human cadence anchors (`cc0_cadence.py`) in this package are **100% original CC0 clean-room works** containing zero third-party copyrighted text, zero private API keys, and zero platform credentials.

---

## Directory Structure

```text
counter_era_paper/
├── benchmarks.py             # 3 original cross-genre fixtures (Rules-Horror, Hard Sci-Fi, Xianxia)
├── cc0_cadence.py            # 100% original CC0 human cadence anchors + 20 explicit shield terms
├── run_ablation.py           # Resumable 1x RTX 5060 GPU runner (Exps 1–4, ~33.6 min total)
├── plot_figures.py           # Generates all 4 vector PDF/PNG figures + LaTeX tables + p-values
├── results/
│   ├── exp1_pink_elephant.json       # Exp 1: 45 controlled continuations (Neutral / Neg-Ban / Closed-CoT)
│   ├── exp2_plans_and_rehearsals.json# Frozen canonical plans + Native-9B blind rehearsals
│   ├── exp2_raw_drafts.json          # Raw E0–E5 drafts (54 chapters)
│   ├── exp2_ablation_final.json      # Final E0–E5 chapters + Stage-4 patch logs
│   ├── exp3_council_ablation.json    # Exp 3: C0–C2 macro council anti-loop ablation (3x16 ch)
│   ├── exp4_longitudinal.json        # Exp 4: 101-chapter (311,698-word) real production telemetry
│   └── stats_summary.json            # Permutation p-values (10k resamples) & 95% bootstrap CIs
└── paper/
    ├── main.tex              # Complete two-column ACL/EMNLP/arXiv LaTeX manuscript
    ├── tables_generated.tex  # Auto-generated LaTeX tables synced directly from JSON results
    ├── references.bib        # Verified BibTeX bibliography
    └── figures/
        ├── fig1_architecture.{pdf,png}
        ├── fig2_pink_elephant.{pdf,png}
        ├── fig3_ablation_e0_e5.{pdf,png}
        └── fig4_council_and_longitudinal.{pdf,png}
```

---

## Reproducing All Experiments on a Single Consumer GPU (8 GB VRAM, $0 API Cost)

### Hardware & Models Verified
- **GPU**: 1x NVIDIA GeForce RTX 5060 (8 GB VRAM) running local `llama-server` (`llama.cpp`)
- **Stage 1–2 / Stage 4 (Planning, Blind Rehearsal, Surgical Audit)**: `Qwen3.5-9B-Q4_K_M.gguf`
- **Stage 3 (Shielded Prose Drafting)**: `Qwen3.5-9B-Writing-DPO-Q4_K_S.gguf`
- **Deterministic Seed Base**: `2026056`

### Step 1: Run All 4 Experiments (Resumable Checkpoints)
```powershell
python -B -X utf8 D:\MyMidleAi\counter_era_paper\run_ablation.py
```
*Measured end-to-end runtime on 1x RTX 5060: **33.6 minutes** (`$0` API cost).*

### Step 2: Regenerate All Vector Figures & LaTeX Tables
```powershell
python -B -X utf8 D:\MyMidleAi\counter_era_paper\plot_figures.py
```
Outputs vector PDF + 300-DPI PNG figures under `paper/figures/` and regenerates `paper/tables_generated.tex` and `results/stats_summary.json`.

### Step 3: Compile the LaTeX Manuscript (Overleaf / arXiv / Local TeX Live)
Upload the `paper/` directory (`main.tex`, `tables_generated.tex`, `references.bib`, and `figures/*.pdf`) directly to **Overleaf** or **arXiv** (`pdflatex` + `bibtex`).
- For official **ACL Rolling Review (ARR) / EMNLP System Demonstrations** submission, place `acl.sty` and `acl_natbib.bst` in `paper/`, switch `\documentclass[11pt,a4paper,twocolumn]{article}` to `\documentclass[11pt]{article}` + `\usepackage[review]{acl}`, and set `\bibliographystyle{acl_natbib}`.

---

## Headline Verified Findings

| Benchmark | Key Comparison | Result | Significance |
| --- | --- | --- | --- |
| **Exp 1 (n=45)** | Closed-CoT + Shield vs. Neutral | Simile `-95.1%` (`2.65 -> 0.13/1k`), Em-Dash `-83.0%` | `p = 0.0002` / `0.0003` |
| **Exp 1 (n=45)** | Neg-Ban Prompt vs. Neutral / Shield | **Voice Collapse** `-66.9%` dialogue (`28.4% -> 9.4%` vs `46.8%`) | `p = 0.0001` |
| **Exp 2 (54 ch)** | E2 Unshielded vs. E3–E5 Shielded | CC0 Anchor Leaks `6 -> 0/27` (`0.0%`), Em-Dash `5.55 -> 0.94` | `p = 0.0001` |
| **Exp 2 (54 ch)** | E5 Full V5.6 vs. E0 Vanilla | Simile `-86.5%`, Not-But `-93.1%`, Walls `-100%`, Glitch `-95.9%` | `p <= 0.0027` |
| **Exp 3 (3x16 ch)** | C2 COUNTER-ERA vs. C1 Naive Committee | Loop Pairs `3.67 -> 0.00`, Coverage `100%`, Cast `100%` | All 3 genres |
| **Exp 4 (101 ch)** | V5.6 (Ch 99–101) vs. V5.4.2 (Ch 1–98) | Simile `-94.1%`, Wrist `-85.3%`, Walls `196 -> 0`, Hooks `1 -> 3/3` | 311,698 pure words |

---

## License
- **Benchmarks (`benchmarks.py`) & Cadence Anchors (`cc0_cadence.py`)**: CC0 1.0 Universal (Public Domain).
- **Evaluation Harness & Plotting Scripts**: MIT License.
