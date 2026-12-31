# COUNTER-ERA (V5.7) — Cognitive Long-Horizon Fiction Engine for Local 9B LLMs

<p align="center">
  <img src="assets/fig1_architecture.png" width="96%" alt="COUNTER-ERA V5.6/V5.7 Single-GPU Dual-9B Cognitive Architecture">
</p>

> **Official Code, CC0 Benchmarks, and Paper Artifacts for:**  
> *COUNTER-ERA: Overcoming Long-Horizon Prose Collapse in 9B Local LLMs via Closed-CoT Cadence Injection, Pink-Elephant Logit Shielding, and Asymmetric Blind Actor Rehearsal*

Run book-scale ($100{,}000+$ to $350{,}000+$ character) serial fiction entirely on a **single 8 GB consumer GPU (RTX 5060)** at **\$0 marginal API cost** (`33.8 s/chapter`), without succumbing to long-horizon simile drift, negative-prompt voice collapse, macro plot-looping, or mono-model dialogue flattening.

---

## Key Scientific Findings & Verified Results

| Experiment | Comparison | Headline Result | Significance |
| --- | --- | --- | --- |
| **Exp 1 (`n=45`)** | Closed-CoT + Shield vs. Neutral | Simile **`-95.1%`** (`2.65 -> 0.13/1k`), Em-Dash **`-83.0%`**, **`0`** anchor leaks | `p = 0.0002` / `0.0003` |
| **Exp 1 (`n=45`)** | Negative-Ban Prompt vs. Neutral / Shield | **Negative-Prompt Voice Collapse**: dialogue crashes **`-66.9%`** (`28.4% -> 9.4%` vs `46.8%`) | `p = 0.0001` |
| **Exp 2 (`54 ch`)** | E2 Unshielded vs. E3–E5 Shielded | CC0 Anchor Leaks **`6 -> 0/27` (`0.0%`)**, Em-Dash `5.55 -> 0.94/1k` | `p = 0.0001` |
| **Exp 2 (`54 ch`)** | **E5 Full COUNTER-ERA** vs. E0 Vanilla | Simile **`-86.5%`**, Not-But **`-93.1%`**, Brick Walls **`-100%`**, Glitches **`-95.9%`** | `p <= 0.0027` |
| **Exp 3 (`3x16 ch`)** | C2 COUNTER-ERA vs. C1 Naive Committee | Plot-Loop Pairs **`3.67 -> 0.00`**, Coverage **`100%`**, Cast Retention **`100%`** | All 3 genres |
| **Exp 4 (`101 ch`)** | Live V5.6 (Ch 99–101) vs. V5.4.2 (Ch 1–98) | Simile **`-94.1%`**, Wrist **`-85.3%`**, Walls **`196 -> 0`**, Hooks `1 -> 3/3` | `311,698` pure words |

### What's New in V5.7 (Closed-Loop Fixes from Paper Error Analysis)
- **Stage-1 Prefix-Copy Dominance Guard (`dramatic_plan.py` + `lorebook_rehearsal.py`)**: Automatically extracts 3-character base prop triggers (e.g., `碎裂引魂铃 -> 引魂铃`) and clears Block 1's `opening_seed` at `0 ms` whenever an unrequested retired prop leaks into the opening prefix—preventing prefix copy-attention from overriding Stage 3's `-2.8` logit cooling.
- **0ms Beat-Instruction Meta-Leak Scrubber (`humanfeel_patch.py` + `cot_writer.py`)**: Hard-blocks and deterministically strips leaked beat-scaffolding lines (`先接住...钩子`, `上一拍`, `【第2拍】`) without touching narrative voice or dialogue.

---

## Quickstart

### 1. Run Standalone Unit Tests (No GPU Required, `< 0.1 s`)
```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

### 2. Regenerate All 4 Publication Figures & LaTeX Tables
```bash
python counter_era_paper/plot_figures.py
```
Outputs vector `.pdf` and 300-DPI `.png` plots under `counter_era_paper/paper/figures/` and syncs `counter_era_paper/paper/tables_generated.tex`.

### 3. Reproduce Full Single-GPU Benchmarks (1x 8 GB Consumer GPU, ~33.6 min)
Place `Qwen3.5-9B-Q4_K_M.gguf` and `Qwen3.5-9B-Writing-DPO-Q4_K_S.gguf` alongside `llama-server` under `storage/runtime144/`, then run:
```bash
python counter_era_paper/run_ablation.py
```

### 4. Compile the Manuscript
Upload `counter_era_paper/paper/` (`main.tex`, `tables_generated.tex`, `references.bib`, and `figures/*.pdf`) directly to **Overleaf** or **arXiv** (`pdflatex` + `bibtex`).

---

## Copyright & Clean-Room Hygiene
Every cadence anchor in `counter_era_paper/cc0_cadence.py` (wired directly as the default bank in `multimind/v5/cot_writer.py`) and every genre benchmark in `counter_era_paper/benchmarks.py` is **100% original CC0 public-domain text**. Zero third-party copyrighted novels, private keys, or platform credentials are included.

## Citation
```bibtex
@misc{counter-era-2026,
  title  = {COUNTER-ERA: Overcoming Long-Horizon Prose Collapse in 9B Local LLMs via Closed-CoT Cadence Injection, Pink-Elephant Logit Shielding, and Asymmetric Blind Actor Rehearsal},
  author = {COUNTER-ERA Research Team},
  year   = {2026},
  url    = {https://github.com/catcoffee0113/counter-era}
}
```

## License
- **Engine & Scripts**: MIT License ([LICENSE](LICENSE))
- **Original Benchmarks & CC0 Cadence Anchors**: CC0 1.0 Universal ([LICENSE-CC0](LICENSE-CC0))
