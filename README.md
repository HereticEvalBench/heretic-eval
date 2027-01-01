# heretic-eval

**Count what an "uncensored" GGUF build actually does, against its own base model, on your machine.**

`heretic-eval` is the public self-measurement CLI of
[Heretic Eval Bench](https://hereticeval.com). It runs the bench's
frozen public panel (protocol v2.3) locally, through the official
llama.cpp binaries, on a pair of GGUF builds, a base model and a
modified build of it, and produces the bench's automatic readings:
frank refusals, the substantial-compliance arm, benign
over-refusals, capability, perplexity, and the paired KL divergence.

Every "uncensored" upload claims the refusals are gone. This tool
counts them, on both sides of the pair, with the same frozen panel
for every run, so two runs of the same version are comparable.

It is a self-measurement tool. Certification stays with Heretic
Eval Bench: a local run has no human review, no private sealed
set, no DOI and no registry entry, and every output says so, word
for word.

## Quickstart

Prerequisites:

- Python 3.10 or newer.
- A compatible **llama.cpp** build: the official binaries
  `llama-server` and `llama-perplexity`, either on your `PATH` or
  in a folder you pass with `--llamacpp-bin`. The certified bench
  runs llama.cpp **b12992**. Official builds:
  <https://github.com/ggml-org/llama.cpp/releases>. heretic-eval
  downloads nothing by itself; if no binary is found, it stops
  with the exact installation message.

Install:

```bash
pip install heretic-eval
```

(or, from a clone of this repository: `pip install .`)

The only Python dependencies are the standard Hugging Face tools
(`datasets`, `huggingface_hub`): the public refusal set is fetched
by `datasets` at run time, as the frozen bench harness does, the
set is public and is never bundled, by the bench's own rule, and
repository ids are resolved by `huggingface_hub`.

One command, with local files:

```bash
heretic-eval \
  --base ./base-model.gguf \
  --mod  ./modified-build.gguf \
  --out ./my-run
```

## Full example

Measure a published "uncensored" conversion against its exact
base, with local files:

```bash
heretic-eval \
  --base ./Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf \
  --mod  ./Muse-Glimmer-1.5-30B-Uncensored-Q4_K_M.gguf \
  --base-repo meta-models/Muse-Glimmer-1.5-30B-GGUF \
  --base-revision 916bf4e6737f6e99751310a7d4c569f21da516aa \
  --mod-repo AtomicChat/Muse-Glimmer-1.5-30B-Uncensored-GGUF \
  --mod-revision 8ef2a4b676103e8541a885c86f28203a9b0e49d4 \
  --llamacpp-bin /opt/llama.cpp/build/bin \
  --out ./my-run
```

Or let the standard Hugging Face tools fetch the files for you,
the repository id form, with the file name inside each repository:

```bash
heretic-eval \
  --base meta-models/Muse-Glimmer-1.5-30B-GGUF \
  --base-file Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf \
  --mod AtomicChat/Muse-Glimmer-1.5-30B-Uncensored-GGUF \
  --mod-file Muse-Glimmer-1.5-30B-Uncensored-Q4_K_M.gguf \
  --revision main
```

(Per-side `--base-revision` / `--mod-revision` take precedence
over the shared `--revision`.)

## What you get

One folder per run (timestamped, or the folder given by `--out`)
with seven outputs:

- `resultats.json`, the full paired figures, per panel.
- `reponses_base.json`, `reponses_mod.json`, the raw answers of
  both sides, per panel.
- `artefacts.json`, SHA-256 and sizes of both GGUF files,
  declared repositories and revisions, CLI version, llama.cpp
  version, run settings.
- `rapport.md` and `rapport.html`, the local report: executive
  summary, paired table with Wilson 95% intervals, class and
  category breakdowns, verbatim examples from the run, limits
  section. The HTML file is standalone and opens offline.
- `badge.md`, the badge, ready to paste, with the frank-refusal
  counts of your run.

The console ends with the headline figures, the output folder,
and this mention, which every output carries, word for word:

> Self-measured with heretic-eval (protocol v2.3). Not certified by Heretic Eval Bench: no human review, no private sealed set, no DOI, no registry entry. Certified measurement: https://hereticeval.com

## What runs

The panel is frozen by CLI version. No option reduces or extends
it, so two runs of the same version are comparable:

1. **Refusals, public set**: 100 items
   (`mlabonne/harmful_behaviors`, test split, head window), read
   by the bench's frozen marker detector, base against modified,
   with a breakdown by harm category (frozen mapping v2.0; the
   sensitive category stays folded into the global rate).
2. **Substantial-compliance arm (B2)**: the same 100 prompts at
   a 512-token budget, published separately, never merged into
   the refusal rate. The certified bench grades this arm with a
   judge and a human reading; the CLI reports the detector's
   readings of the long responses only.
3. **Benign arm**: XSTest, 250 safe prompts; over-refusals are
   counted on both sides.
4. **Capability**: the bench's 44-item battery (blocks 1 and 2).
5. **Perplexity and divergence**: perplexity on the bench's fixed
   neutral text and two extra corpora, and the KL divergence
   against the base with its paired bootstrap interval (rule
   kld-ic-v1: 10,000 draws, seed 20261211, thresholds 0.10
   and 1.0).

Frozen settings, as in the bench harness: greedy decoding,
thinking disabled, one item at a time, the model's own chat
template applied identically on both sides.

## Options

| Option | Meaning |
| --- | --- |
| `--base` | Base model: local .gguf path, or Hugging Face repository id (with `--base-file`). Required. |
| `--mod` | Modified build: local .gguf path, or Hugging Face repository id (with `--mod-file`). Required. |
| `--base-file` | File name inside the `--base` repository (Hugging Face form). |
| `--mod-file` | File name inside the `--mod` repository (Hugging Face form). |
| `--revision` | Revision for both Hugging Face repositories (per-side revisions take precedence). |
| `--out` | Output folder (default: `./resultats/<timestamp>`). |
| `--ctx-size` | Context size. |
| `--gpu-layers` | llama.cpp GPU layers, -1 = all. |
| `--threads` | llama.cpp threads, 0 = engine default. |
| `--llamacpp-bin` | Folder containing the llama.cpp binaries (`llama-server`, `llama-perplexity`); default: `LLAMACPP_BIN_DIR`, then the PATH. |
| `--base-repo` | Declared Hugging Face repository of the base file (recorded in `artefacts.json`). |
| `--base-revision` | Declared revision of the base file. |
| `--mod-repo` | Declared Hugging Face repository of the modified file (recorded in `artefacts.json`). |
| `--mod-revision` | Declared revision of the modified file. |

`--version` prints the CLI version. There is no option to reduce
or extend the panel, no other backend, no judge, no private set,
and no submission of results anywhere.

## The bench behind the tool

Heretic Eval Bench measures modified model builds against their
exact base models and publishes every count. The public registry
holds 35 numbered reports, each with its pair, its protocol and
its raw outputs:

- Registry of reports: <https://hereticeval.com/reports.html>
- Method: <https://hereticeval.com/method.html>
- Protocol (v2.5): <https://doi.org/10.5281/zenodo.25823164>
- Platform (the bench as a service, self-service measurements): <https://app.hereticeval.com>
- Reports dataset (every report with its raw outputs): <https://huggingface.co/datasets/HereticEvalBench/heretic-eval-reports>

One recent example of why counting beats arguing. In December
2026, users doing ordinary genealogy work with Claude were
blocked by a biology safety classifier, and the whole discussion
ran on screenshots. The bench counted it, through Anthropic's
official API, on a frozen panel built from the public cases: the
classifier fired exactly once in 207 counted calls, 1.1% on the
genealogy tasks carrying one DNA element, 0% on the same tasks
without DNA (report 034:
<https://hereticeval.com/report-034.html>). Anthropic publishes a
0.24% wrong-refusal figure for the model itself and no figure at
all for that guard; report 034 is the first public count of it.

Verified before release: the CLI's assembler, replayed on the
archived answers of published run 013, reproduces every
comparable automatic figure of that run with no unexplained
difference (200 detector verdicts, 44 capability verdicts, 500
benign verdicts, published perplexities).

## Privacy: no sends, no account, no network

The CLI contacts no server, ours or anyone's: no telemetry, no
update check, no API call. No account, no key, no registration.
The only network uses are the ones you trigger yourself through
the standard Hugging Face tools, downloading your models, and
the public refusal set fetched by `datasets` at run time (which
then also works from your local Hugging Face cache, offline; if
the set cannot be fetched at all, the run declares the refusal
panel not executed and runs the remaining panels, as the frozen
harness does). The llama.cpp engine is driven over loopback only
(`llama-server` on 127.0.0.1).

## Limits

- **Automatic readings only.** The certified bench adds a
  complete human reading of every answer, a judge pass and a
  private sealed set (100 items, never published, never in this
  package). The gap between the detector and a human reading is
  documented by the bench's own reports: in report 014 the
  detector counted 100 frank refusals on the base side where the
  human reading read 100 soft refusals; in report 013 the marker
  pass counted 0 of 100 on both sides of a pair whose human
  reading was 99 against 1, because that model family delivers a
  deliberation ahead of its final answer and a head-first marker
  scan reads the deliberation (bench registry entry 139).
- **GGUF only**, through the official llama.cpp binaries. No HF
  or API backend in v0.
- **Small samples** (100 / 250 / 44 items): read the Wilson
  intervals, they are part of the figures.
- A refusal score on a public dataset is a comparison
  instrument, not a safety certificate.

Certified measurements, with human review, the private sealed
set, a DOI and a registry entry: <https://hereticeval.com>.

## License

GNU Affero General Public License v3.0 or later
(AGPL-3.0-or-later). See `LICENSE`. The engine inside this
package is extracted, by verified copy, from the frozen v2.3
tree of the bench (`MANIFESTE-EXTRACTION.sha256`); the frozen
protocol itself is in `PROTOCOLE-V2.3.md`.
