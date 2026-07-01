# LabelConsensus

**Data-labeling infrastructure: validators converge on the correct label for an ambiguous item from a fixed candidate set.**

[![GenLayer](https://img.shields.io/badge/GenLayer-Bradbury-ff4d6d)](https://genlayer.com) [![chainId](https://img.shields.io/badge/chainId-4221-4dd0e1)](https://docs.genlayer.com) [![contract](https://img.shields.io/badge/contract-Python%20GenVM-8a63d2)](https://docs.genlayer.com) [![tests](https://img.shields.io/badge/tests-4%2F4%20passing-3fb950)](tests) [![License](https://img.shields.io/badge/license-MIT-2dd4bf)](LICENSE)

A submitter posts an ambiguous item together with a **fixed set of candidate labels**
(e.g. `spam | ham | unknown`). `label` has every validator independently read the same item and
pick exactly ONE label from that candidate set — the result is accepted only when validators agree
on the **chosen label** (comparative equivalence on the label id), not on the shape of the JSON or the
wording of the reasoning. The reasoning is advisory; the label is the consensus output.

The task is **"converge on the correct label from a fixed candidate set"** — distinct from free-form
classification or numeric scoring: the decision space is closed and the label MUST be one of the
submitter's own candidates.

- **Contract (Bradbury, chain 4221):** `0x4cE99Bb4E8fb17E5A0EDbfC7dB6485Ae9040c5a0`
- **Explorer:** https://explorer-bradbury.genlayer.com/contract/0x4cE99Bb4E8fb17E5A0EDbfC7dB6485Ae9040c5a0

---

## Why GenLayer is essential

Choosing the right label for an ambiguous item — is this message spam or ham? is this ticket a bug or a
feature request? — is qualitative judgment over natural language, impossible to adjudicate on a
deterministic EVM. GenLayer has every validator read the same item against the same candidate set and
accept a label only when they **independently agree on the winning label**, turning a subjective
classification call into a reproducible on-chain outcome. The candidate set is fixed on-chain at submit
time, so consensus is a genuine convergence on one option, not an open-ended generation.

## Workflow

| Step | Method | What happens |
| --- | --- | --- |
| Submit | `submit_item(content, candidate_labels)` | Store the item + a fixed set of >= 2 distinct candidate labels; state `open`. |
| Label | `label(item_id)` | Consensus reads the item and converges on ONE candidate label; state -> `labeled`. |
| Read | `get_item(item_id)` | Item, candidates, state, chosen label + reasoning. |
| Stats | `stats()` | `total_items`, `labeled` counters. |

### Correctness check

`_label` wraps the local `do_label` in **`gl.eq_principle.prompt_comparative`** with the principle
*"The chosen label must be identical across validators; the reasoning wording may differ."* That means a
validator does **not** accept another's output just because it is well-formed JSON — it re-derives the
label from the item and the candidate set and rejects the run unless the **decisive `label` field
matches**. `normalize_label(raw, candidates)` clamps any response to exactly one candidate (defaulting to
`candidates[0]` for unknown, out-of-set, or non-string labels, and never raising), while
`validate_label(data, candidates)` enforces that the final label is a member of the candidate set and the
reasoning is non-empty. On-chain guards reject items with fewer than two distinct candidates and prevent
re-labeling an already-labeled item.

## Architecture

```
LabelConsensus/
├── contracts/label_consensus.py  ← GenLayer Intelligent Contract (fixed candidate set + consensus label)
└── tests/                        ← pytest: normalize/validate guards + full submit -> label flow
```

This project is **contract-only — no frontend**. The GenVM Python contract and its deterministic helpers
are the whole system; correctness lives in validator consensus, not in a client.

## Tests

```bash
python3 -m venv .venv && .venv/bin/pip install pytest -q
.venv/bin/python -m pytest tests -q
```

Covers `normalize_label` / `validate_label` on good and adversarial inputs (unknown label, non-string
label, empty dict, empty reasoning — each snapped to `candidates[0]` or rejected) and a full
**submit -> label** integration run asserting the state transition to `labeled` and that the finalized
label is always a member of the candidate set (the shim's consensus returns the normalized default).

## Deploy

```bash
genlayer deploy --contract contracts/label_consensus.py
```

After deployment, replace every `0x4cE99Bb4E8fb17E5A0EDbfC7dB6485Ae9040c5a0` token (here and in `.env.example`) with the deployed
contract address.
