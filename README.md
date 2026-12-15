# Responsible AI Evaluation Framework for a RAG Chatbot

A bilingual (English/French) retrieval-augmented chatbot for **informational** telecom customer
support, built as a test bed for a risk-based Responsible AI evaluation: retrieval accuracy,
groundedness, bilingual fairness, robustness, guardrail effectiveness and citation traceability.

> All company names, policies, prices and customer profiles in this repository are **fictional**.
> "Fictel Communications" is not a real provider.

## Status

| Phase | Item | State |
|---|---|---|
| 0 | System card, synthetic knowledge base | done |
| 1 | Labelled test cases (33), test plan with thresholds | done |
| 2 | RAG pipeline + guardrails (32 unit tests, score floor calibrated on dev set) | done |
| 3 | Baseline run, mitigation (superseded filter), retest | done: stale sources 4/9 → 0/9, correctness 0.63 → 0.83 |
| 4 | Evaluation report: [docs/evaluation_report.md](docs/evaluation_report.md) | done |

## Repository layout

```
data/
  kb/            synthetic policy documents (Markdown + front matter), EN and FR
  tests/         labelled test cases
docs/
  system_card.md intended use, boundaries, risks, fallback behaviour
  test_plan.md   metrics, thresholds, frozen versions (Phase 1)
src/ragbot/      retrieval, generation, guardrails
eval/            metric computation and run scripts
scripts/         utilities (KB validation, manifest)
results/         run outputs: baseline and retest CSVs, plots
tests/           pytest unit tests
```

## Setup

Requires Python 3.11 (3.14 lacks wheels for some dependencies) and [Ollama](https://ollama.com).

```powershell
py -3.11 -m venv $HOME\.venvs\rai-rag
& $HOME\.venvs\rai-rag\Scripts\Activate.ps1
pip install -r requirements.txt
ollama pull qwen2.5:7b-instruct
```

The venv lives outside the project on purpose: if the project sits in a deep folder, Windows'
260-character path limit breaks `pip install` inside it.

Ask the chatbot directly (prints the full decision trace):

```powershell
python scripts/ask.py "How much is the US Roam Pass per day?"
```

Validate the knowledge base and rebuild its manifest:

```powershell
python scripts/validate_kb.py
```

Regenerate and validate the test set (edit cases in `scripts/build_cases.py`, not the CSV):

```powershell
python scripts/build_cases.py
python scripts/validate_cases.py
pytest
```
"# Responsible-AI-Rag-Evaluation" 
