# N05 – Stress-Testing FlowPrint: Artifact

**Course:** ECE 424, Fall 2026, Rutgers University
**Team:** Tolu Osinaike, Alex Tornopsky, Jordan Furtado
**Paper:** T. van Ede et al., "FlowPrint: Semi-Supervised Mobile-App Fingerprinting on Encrypted Network Traffic," NDSS 2020. doi: [10.14722/ndss.2020.24412](https://doi.org/10.14722/ndss.2020.24412) · [PDF](https://www.ndss-symposium.org/wp-content/uploads/2020/02/24412-paper.pdf)

This archive contains the code, environment details, run commands and logs behind every number in our final report. It has three experiments:

| # | Experiment | Owner | Section |
|---|---|---|---|
| 1 | Baseline reproduction and dataset preparation | Tolu Osinaike | [§5](#5-experiment-1-baseline-reproduction-tolu) |
| 2 | Observation window | Alex Tornopsky | [§6](#6-experiment-2-observation-window-alex) |
| 3 | Training-set size | Jordan Furtado | [§7](#7-experiment-3-training-set-size-jordan) |

> **TO DO before zipping:** every block marked **TODO** must be filled in or deleted. Search this file for `TODO`.

---

## 1. Version and sources

| Item | Location and version |
|---|---|
| This artifact | https://github.com/toluwanimiosinaike-alt/flowprint-ece424, branch `NDSS`, tag `n05-final` (commit hash: see the submission form, or run `git rev-parse n05-final`) |
| Upstream code | https://github.com/Thijsvanede/FlowPrint, branch `NDSS`, commit `8e088db` (the authors' own README is there) |
| Dataset | Andrubis subset linked in the authors' [`datasets/README.md`](https://github.com/Thijsvanede/FlowPrint/blob/master/datasets/README.md): https://drive.google.com/drive/folders/1IXa3IJS9zJS4vggpyU7yda8f7jZjz4gB (not redistributed here) |
| License | Upstream FlowPrint code is MIT-licensed (`LICENSE`); our additions follow the same license |

The tag `n05-final` marks the exact commit this ZIP was built from (a README cannot contain the hash of the commit it is part of). To rebuild the ZIP:

```powershell
git archive --format=zip -o N05_artifact.zip n05-final
```

## 2. Environment

All experiments ran CPU-only on a laptop. No GPU or cloud resources are needed.

| Item | Version |
|---|---|
| OS | Windows 11 (64-bit) |
| CPU / RAM | Intel i7-1255U, 16 GB |
| Python | 3.15.1 |
| tshark (Wireshark) | 4.6.9 (only needed to convert raw captures; not needed to rerun from the included `.p` files) |
| Python packages | see `requirements_n05.txt` |

Install:

```powershell
pip install -r requirements_n05.txt
# Only if you convert raw captures: install Wireshark (with TShark), then
$env:Path += ";C:\Program Files\Wireshark"
tshark --version
```

> **TODO (Tolu):** create `requirements_n05.txt` with the exact versions used, from the environment that ran the experiments:
> `pip freeze > requirements_n05.txt`
> The upstream `requirements.txt` pins old versions (e.g. `numpy==1.22.0`, `scikit_learn==0.23.2`) that do not match our Python 3.15 environment, so it is not the right file to install from.
>
The observation-window experiment was also prepared in a separate Python 3.13 environment. Alex's setup used Python 3.13.14 with the dependencies pinned in `requirements-member-b.txt`; TShark 4.6.9 was used for bounded archive preprocessing. The reported canonical metrics used `PYTHONHASHSEED=0`.

**Reproducibility setting.** FlowPrint's clustering iterates over Python sets, whose order depends on Python's hash seed. Set it before every run to get the reported numbers exactly:

```powershell
$env:PYTHONHASHSEED = "0"
```

## 3. Repository layout

```
.
├── README.md                        <- this file (the only README)
├── LICENSE                          <- upstream MIT license
├── flowprint/                       <- FlowPrint core code (upstream, with fixes in §4)
├── experiments/
│   ├── recognition/
│   │   ├── recognition.py           <- authors' recognition script, unchanged except as noted in §4
│   │   ├── recognition_split.py     <- Experiment 1: recognition with the train/test split restored
│   │   ├── observation_window.py    <- Experiment 2: paired 30-s/10-s held-out evaluation
│   │   ├── preprocess_andrubis_sample.py <- Experiment 2: bounded Andrubis archive preprocessing
│   │   ├── member_b_contribution.md <- Experiment 2 evidence and implementation summary
│   │   └── observation_window_protocol.md <- Experiment 2 protocol and reproducibility details
│   └── training_size/               <- Experiment 3 files (TODO Jordan: list them)
├── prep_andrubis_ndss.py            <- Experiment 1: Andrubis captures -> labelled flows
├── results/
│   ├── flows_ndss.p                 <- Experiment 1 input: 1,405 labelled flows (62 apps)
│   ├── used_captures.tsv            <- exact captures and labels used
│   └── logs/                        <- Experiment 1 output logs
└── ...
```


> **TODO (Jordan):** replace the remaining `...` lines with your files and a one-line purpose for each.

## 4. Changes to the upstream code

| File | Change | Why | Affects results? |
|---|---|---|---|
| `flowprint/reader.py` | Create the asyncio event loop explicitly | pyshark fails on current Python ("no current event loop") | No (compatibility) |
| `flowprint/reader.py` | Read IP/TCP/UDP layers by name, skip ICMP, check for `TLS` instead of `SSL` | Reading layers by position crashed on ICMP packets; `SSL` is the old layer name | Only lets the code run on current tshark |
| `experiments/recognition/jaccard.py` | Removed the import of `tcluster` | Unpublished library, not used | No |
| `flowprint/preprocessor.py` | Print the full traceback on read errors | Errors were hidden | No |
| `flowprint/split.py` | `Splitter.split_labels()`: `np.unique(labels)` → `np.unique(y)` | Undefined name (`NameError`) | No: not called by any reported run |
| `flowprint/*.py` | Explanatory comments and docstrings | Study notes | No |
| `experiments/recognition/recognition_split.py` (new) | Copy of `recognition.py` with the three-line early `return` (marked `# TODO remove`) commented out | The released script trains and tests on the same flows | **Yes**: this is the fix behind the reported baseline (see §5) |


> **TODO (Jordan):** add a row for any change you made to upstream files. New files you added don't need a row; list them in §3.

## 5. Experiment 1: Baseline reproduction (Tolu)

**Question.** Does FlowPrint's app recognition reproduce on an Andrubis subset with the authors' NDSS code?

**Data.** 62 Andrubis apps, 2 sandbox runs each (124 captures), 1,405 flows. Captures are stored as `experiments/data/Andrubis/<app hash>/<run hash>/allowed_traffic.dump`; because every capture has the same file name, each is labelled by its top-level app-hash folder. The download did not include the authors' `appdict.p` / `vt.p`, so labels are hashes, not app names. Exact files and labels: `results/used_captures.tsv`.

**Run (about 1 minute, from the repository root):**

```powershell
# Optional: rebuild the flows from raw captures (needs tshark and the Andrubis download)
python prep_andrubis_ndss.py experiments\data\Andrubis results\flows_ndss.p --max-apps 62

cd experiments\recognition
$env:PYTHONHASHSEED = "0"
# Baseline with the train/test split restored (the reported result)
python recognition_split.py -l ..\..\results\flows_ndss.p -b 300 -w 30 -c 0.1 -s 0.9 -k 1
# Script as released (trains and tests on the same flows)
python recognition.py       -l ..\..\results\flows_ndss.p -b 300 -w 30 -c 0.1 -s 0.9 -k 1
cd ..\..
```

Parameters are the paper's defaults: batch 300 s, activity window 30 s, correlation 0.1, similarity 0.9. Use `-k 1`; `-k` ≥ 2 fails on current scikit-learn.

**Expected output.**

| Run | `Flows:` line | Accuracy | Precision | Recall | F1 | Log |
|---|---|---|---|---|---|---|
| `recognition_split.py` | 1405 | 0.7328 | 0.7291 | 0.7328 | 0.7189 | `results/logs/ndss_baseline_split.log`, repeat in `ndss_baseline_split_check.log` |
| `recognition.py` (as released) | 2810 | 0.9744 | 0.9755 | 0.9744 | 0.9745 | `results/logs/ndss_baseline.log` (run without a fixed seed) |

`Flows: 2810` = 2 × 1,405 shows that the released script uses every flow for both training and testing. The paper reports 0.5871 accuracy on Andrubis (apps with ≥1 flow, Table IV). Our 0.7328 is higher mainly because we choose among 62 apps rather than thousands and the script trains on 67% of flows rather than 50%; it is inside the paper's own Andrubis range across minimum-flow filters (0.503 to 0.811).

## 6. Experiment 2: Observation window (Alex)

**Question.** Does shortening FlowPrint's activity-correlation window from 30 seconds to 10 seconds reduce app-recognition accuracy and weighted F1?

**Data.** We used a bounded sample of 32 Andrubis captures preprocessed with TShark into 885 flows across 32 APK-hash labels. We excluded labels with fewer than three flows, leaving 881 flows across 30 labels. Per-label flows were sorted chronologically and divided into a 60/20/20 train, validation, and test split:

| Partition | Flows |
|---|---:|
| Training | 517 |
| Validation | 164 |
| Test | 200 |

The input was `experiments/recognition/results/member_b_submission_data_flows.p`.

**What was varied.** We varied only FlowPrint's activity-correlation window (`-w`) from 30 seconds to 10 seconds. This is the "observation window" because it defines the time interval used to correlate destination-cluster activity. We held the following parameters constant:

- Batch length: `-b 300`
- Correlation threshold: `-c 0.1`
- Similarity threshold: `-s 0.9`

**Run.** From the NDSS repository root:

```powershell
python experiments\recognition\preprocess_andrubis_sample.py `
  --max-apps-per-archive 8 `
  --max-captures-per-app 1 `
  --output experiments\recognition\results\member_b_submission_data_flows.p
```

```powershell
$env:PYTHONHASHSEED = "0"
python experiments\recognition\observation_window.py `
  --load experiments\recognition\results\member_b_submission_data_flows.p `
  --output experiments\recognition\results\member_b_submission_metrics.csv
Remove-Item Env:\PYTHONHASHSEED
```

**Expected output.** The canonical seeded run should produce:

| Split | Window | Accuracy | Weighted F1 | Evaluation flows |
|---|---:|---:|---:|---:|
| Validation | 30 s | 78.66% | 75.61% | 164 |
| Validation | 10 s | 78.66% | 75.61% | 164 |
| Test | 30 s | 77.50% | 76.78% | 200 |
| Test | 10 s | 75.00% | 73.15% | 200 |

Reducing the window did not change validation accuracy or weighted F1. On the held-out test set, accuracy decreased by 2.50 percentage points and weighted F1 decreased by 3.63 percentage points.

The metrics come from:

- `experiments/recognition/results/member_b_submission_metrics.csv`
- `experiments/recognition/results/member_b_submission_metrics.log`

**Self-test.** Run the synthetic protocol check with:

```powershell
python experiments\recognition\observation_window.py --self-test
```

The check verifies that the synthetic flows receive disjoint chronological train, validation, and test assignments, that the split covers all eligible flows, and that the baseline window is 30 seconds while the reduced window is 10 seconds. It validates the experiment harness but does not establish FlowPrint accuracy.

## 7. Experiment 3: Training-set size (Jordan)

> **TODO (Jordan):** fill in each item below.
>
> - **Question.** One sentence.
> - **Data.** Input flows file, apps and flows after minimum-flow filtering, the fixed split (e.g. stratified 60/20/20, with counts).
> - **What was varied.** Training fractions (e.g. 100/75/50/25%, nested) and resulting flow counts.
> - **Run.** Exact commands from the repository root (e.g. `experiments/training_size/train_size.py ...`), seed settings.
> - **Expected output.** Table of the numbers in the report (training flows, test accuracy, weighted F1 per fraction), with the file each comes from (e.g. `training_size_results.csv`, `training_size_run.log`).

## 8. Where each reported number comes from

| Report item | File |
|---|---|
| Baseline accuracy 0.7328 (Table 1) | `results/logs/ndss_baseline_split.log` |
| Released script 0.9744, `Flows: 2810` (Table 1, §4.3) | `results/logs/ndss_baseline.log` |
| 62 apps, 124 captures | `results/used_captures.tsv` |
| 1,405 flows | `results/logs/ndss_baseline_split.log` (`Number of flows`) |
| Observation-window results | `experiments/recognition/results/member_b_submission_metrics.csv`, `experiments/recognition/results/member_b_submission_metrics.log` |
| Training-set-size results | **TODO (Jordan)** |

## 9. Other files in the repository

These are kept for completeness and are **not** part of the reported results:

- `prep_andrubis.py`, `run_experiments.py`, `compute_metrics.py`, `results/flows.p`, `results/metrics.csv`: early exploratory runs with the pip `flowprint` package.
- `experiments/data/processed.p`: the midpoint sanity-check run, on two traces captured on a team member's own laptop (flow metadata only).
- Additional observation-window evidence is kept for completeness but is not part of the canonical final result: `experiments/recognition/results/member_b_32_captures_*`, `member_b_user_data_*`, `member_b_observation_window_processed_p_*`, `member_b_62app_flows_*`, and `member_b_evidence_snapshot_2026-11-24/`.
- **TODO (Jordan):** list any of your files that are not part of the final results.

## 10. Known limitations

- 62 Andrubis apps, against thousands in the paper. The Andrubis captures are not included; rerunning from raw captures needs the download linked in §1.
- Experiment 1 is a single seeded run (`PYTHONHASHSEED=0`).
- The three experiments use different splits, so absolute numbers should be compared within an experiment, not across experiments.
- Unseen-app detection (the proposal's extension) was not run.
- **Observation window (Alex).** This run used 32 bounded, archive-ordered Andrubis captures and 881 retained flows across 30 APK-hash labels. Captures were selected in archive order, and the chronological split was flow-level rather than capture-independent. Labels were APK hashes, incomplete VirusTotal annotations were not used, and only 30-s and 10-s windows were evaluated in one seeded run. The 2.5-point test accuracy decrease is not a capture-independent generalization estimate or a reproduction of the paper's full dataset.
- **TODO (Jordan):** add the limitations of your experiment.
