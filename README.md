# COUNTER-ERA (V5.8) — Dual-Brain Cognitive Long-Horizon Fiction Engine for Local 9B LLMs

<p align="center">
  <a href="https://doi.org/10.5281/zenodo.25835998"><img src="https://zenodo.org/badge/DOI/10.5281/zenodo.25835998.svg" alt="DOI V5.7"></a>
  <a href="https://doi.org/10.5281/zenodo.25836031"><img src="https://zenodo.org/badge/DOI/10.5281/zenodo.25836031.svg" alt="DOI V5.8"></a>
  <a href="https://github.com/catcoffee0113/counter-era/releases/tag/v5.8.0"><img src="https://img.shields.io/badge/Release-v5.8.0-2563eb" alt="Release v5.8.0"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT%20%2B%20CC0-059669" alt="License MIT + CC0"></a>
</p>

<p align="center">
  <img src="assets/fig1_architecture.png" width="96%" alt="COUNTER-ERA V5.7/V5.8 Single-GPU Dual-9B Cognitive Architecture">
</p>

> **Author & Maintainer:** **Junzhuo Wan** (Independent Researcher · `2807460786@qq.com` · GitHub: [@catcoffee0113](https://github.com/catcoffee0113))  
> **Primary Paper (V5.7):** *COUNTER-ERA: Overcoming Long-Horizon Prose Collapse in 9B Local LLMs via Closed-CoT Cadence Injection, Pink-Elephant Logit Shielding, and Asymmetric Blind Actor Rehearsal* — [Zenodo Preprint (`10.5281/zenodo.25835998`)](https://doi.org/10.5281/zenodo.25835998) · [PDF](counter_era_paper/paper/COUNTER_ERA_2026_Wan.pdf)  
> **V5.8 Dual-Brain Extension Report:** *COUNTER-ERA V5.8: Cerebellar Cross-Brain Control Vectors, Book-Init Corpus Forging, and Irreversible Emotional Arc Ledgers for Long-Form Fiction* — [Zenodo Preprint (`10.5281/zenodo.25836031`)](https://doi.org/10.5281/zenodo.25836031) · [PDF](counter_era_paper/paper/COUNTER_ERA_V58_DualBrain_2026_Wan.pdf)

Run book-scale ($100{,}000+$ to $350{,}000+$ character) serial fiction entirely on a **single 8 GB consumer GPU (RTX 5060)** at **\$0 marginal API cost** (`33.8 s/chapter`), without succumbing to long-horizon simile drift, negative-prompt voice collapse, emotional plateauing, macro plot-looping, or mono-model dialogue flattening.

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
| **Exp 5 (`108 calls`)** | 3-Family Position-Debiased Judges + Pilot Human | Naturalness **`12W-1L` (`96.3%` non-loss)**, Pacing **`15W-4L`**; Human **`0/18` losses** | `p = 0.0034` / `0.0192` |

### What's New in V5.8 (Dual-Brain Cerebellar Steering + Emotional Vitality Architecture)
- **Cross-Brain Cerebellar Control Vectors (`book_corpus_forger.py` + `pipeline.py`)**: Projects style/emotion representations from an independent 12-layer BERT-based Chinese literary critic (`768d -> 4096d`, overdetermined ridge bridge `N=749`, 5-fold OOS cosine **`0.7587`**) into lightweight (`<150 KB`) native `llama.cpp` GGUF v3 control vectors (`Layers 22–30`) via our Golden-Ratio Triple-Latent-Shield formula (`0.55 v_deai + 0.25 v_book + 0.20 v_scene_contrast`). On Classical Xianxia (`scale=2.6`), adding the 9B cerebellar vector orthogonally boosts genre fidelity **4.5x** (`0.091 -> 0.413`), cuts `Q/1k` by **`-63%`**, and eliminates rhetorical questions (`1 -> 0`) and dialogue stiffness (`2 -> 0`).
- **Book-Init LLM Corpus Forger & BPE Character-Disjoint Shield Law (`book_corpus_forger.py`)**: Forges book-specific micro-scene cadence slices and `-12.0` shield lists once at book init (`31.5 s`), strictly enforcing zero single-character overlap between dummy shield anchors and target `cast_cards` so BPE sub-token protection never nullifies the Pink-Elephant shield.
- **Rough-Emotional Voice & Irreversible `EmotionalArcLedger` (`emotional_arc_ledger.py` + `cot_writer.py`)**: Applies gentle `-1.9` cooling on manicured AI micro-poses (`指尖/垂着眼/顿了顿/...`), cutting ornate poses **`-71.6%` (`4.12 -> 1.17/1k`, `0.00/1k` at emotional climax)** while breaking the 101-chapter `97% door_kick_in` emotional plateau with irreversible relationship milestones and an explicit **Intimacy-Target Boundary Lock**.
- **Tone-Aware Multi-Dimensional Catalyst Engine (`catalyst_engine.py` + `genesis_council.py`)**: Routes solemn survival/emotional novels (`epic_emotional`) to `moral_dilemma`, `physical_omen`, and `emotional_spark` sparks instead of anomaly-comedy rule exploits, validated across a full 22-chapter (`73,131`-word) autonomous live volume with **`0/22` anchor leaks (`0.0%`)**, **`0.18/1k` em-dashes**, **`0.12/1k` ornate poses**, and **`10.9` warmth + `4.3` vulnerability beats/chapter**.

### What's New in V5.7 (Closed-Loop Fixes from Paper Error Analysis)
- **Stage-1 Prefix-Copy Dominance Guard (`dramatic_plan.py` + `lorebook_rehearsal.py`)**: Automatically extracts 3-character base prop triggers (e.g., `碎裂引魂铃 -> 引魂铃`) and clears Block 1's `opening_seed` at `0 ms` whenever an unrequested retired prop leaks into the opening prefix—preventing prefix copy-attention from overriding Stage 3's `-2.8` logit cooling.
- **0ms Beat-Instruction Meta-Leak Scrubber (`humanfeel_patch.py` + `cot_writer.py`)**: Hard-blocks and deterministically strips leaked beat-scaffolding lines (`先接住...钩子`, `上一拍`, `【第2拍】`) without touching narrative voice or dialogue.

---

## Quickstart

### 1. Launch the Local Desktop Studio (Zero GPU Needed for Demo Preview!)
```bash
pip install -r requirements.txt
python v5_studio/server.py --host 127.0.0.1 --port 5055
```
Open `http://127.0.0.1:5055` in your browser to explore the pre-loaded **100% CC0 Demo Workspace** (`examples/echo_archive_demo`, 3 chapters + live Dynamic Lorebook + Blind Actor Rehearsal transcript + chapter diffs & REST API for AI agents at `/api/agent/schema`).

### 2. Run Standalone Unit Tests (`< 0.2 s`)
```bash
python -m unittest discover -s tests -v
```

### 3. Double-Blind Human Evaluation Kit (2–3+ Independent Readers)
Send the zero-install, single-file questionnaire `counter_era_paper/blind_eval/blind_eval_app.html` (18 randomized anonymized pairs across 3 genres, `E5 vs. E0` and `E5 vs. E1`, 0 model-label leaks in DOM) to 2–3 external readers. Each reader opens it in any browser (~6 min) and exports a JSON response. Score all returned JSONs against your local answer key:
```bash
# Build fresh randomized questionnaire + private answer key (keep key local!)
python counter_era_paper/blind_eval.py build

# Score 2-3+ returned reader JSONs -> Win/Tie/Loss, Binomial p, Cohen's & Fleiss' kappa + LaTeX table
python counter_era_paper/blind_eval.py score --key counter_era_paper/blind_eval/blind_eval_key.json r1.json r2.json r3.json
```

### 4. Regenerate All 4 Publication Figures & LaTeX Tables
```bash
python counter_era_paper/plot_figures.py
```
Outputs vector `.pdf` and 300-DPI `.png` plots under `counter_era_paper/paper/figures/` and syncs `counter_era_paper/paper/tables_generated.tex`.

### 5. Reproduce Full Single-GPU Benchmarks (1x 8 GB Consumer GPU, ~33.6 min)
Place `Qwen3.5-9B-Q4_K_M.gguf` and `Qwen3.5-9B-Writing-DPO-Q4_K_S.gguf` alongside `llama-server` under `storage/runtime144/`, then run:
```bash
python counter_era_paper/run_ablation.py
```

### 6. Compile the Manuscript
Upload `counter_era_paper/paper/` (`main.tex`, `tables_generated.tex`, `references.bib`, and `figures/*.pdf`) directly to **Overleaf** or **arXiv** (`pdflatex` + `bibtex`).

---

## Copyright & Clean-Room Hygiene
Every cadence anchor in `counter_era_paper/cc0_cadence.py` (wired directly as the default bank in `multimind/v5/cot_writer.py`) and every genre benchmark in `counter_era_paper/benchmarks.py` is **100% original CC0 public-domain text**. Zero third-party copyrighted novels, private keys, or platform credentials are included.

## Citation
```bibtex
@misc{wan2026counterera,
  title     = {COUNTER-ERA: Overcoming Long-Horizon Prose Collapse in 9B Local LLMs via Closed-CoT Cadence Injection, Pink-Elephant Logit Shielding, and Asymmetric Blind Actor Rehearsal},
  author    = {Wan, Junzhuo},
  year      = {2026},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.25835998},
  url       = {https://doi.org/10.5281/zenodo.25835998}
}

@misc{wan2026countererav58,
  title     = {COUNTER-ERA V5.8: Cerebellar Cross-Brain Control Vectors, Book-Init Corpus Forging, and Irreversible Emotional Arc Ledgers for Long-Form Fiction},
  author    = {Wan, Junzhuo},
  year      = {2026},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.25836031},
  url       = {https://doi.org/10.5281/zenodo.25836031}
}
```

## License
- **Engine & Scripts**: MIT License ([LICENSE](LICENSE))
- **Original Benchmarks & CC0 Cadence Anchors**: CC0 1.0 Universal ([LICENSE-CC0](LICENSE-CC0))
