# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
"""
LabelConsensus — data-labeling infrastructure judged by GenLayer validator consensus.

A submitter posts an ambiguous item together with a *fixed* set of candidate
labels (e.g. `spam | ham | unknown`). `label` has every validator independently
read the same item and pick exactly ONE label from that candidate set — the
result is accepted only when validators agree on the CHOSEN LABEL (comparative
equivalence on the label id), not on the shape of the JSON or the wording of the
reasoning. The reasoning is advisory; the label is the consensus output.

The task is "converge on the correct label from a fixed candidate set" — distinct
from free-form classification or scoring: the decision space is closed, and the
label MUST be one of the submitter's candidates.
"""
import json
from genlayer import *

MAX_CANDIDATES = 12


def _clean_candidates(candidates) -> list:
    """Deterministically trim/de-duplicate a candidate list, preserving order."""
    out = []
    if isinstance(candidates, (list, tuple)):
        for c in candidates:
            s = str(c).strip()
            if s and s not in out:
                out.append(s)
    return out[:MAX_CANDIDATES]


def normalize_label(raw, candidates) -> dict:
    """Clamp a model response to exactly one candidate label; never raises.

    Invalid / unknown / non-string labels fall back to ``candidates[0]`` (the
    conservative default). Reasoning is trimmed to a non-empty string.
    """
    cands = _clean_candidates(candidates)
    default = cands[0] if cands else "unlabeled"
    if not isinstance(raw, dict):
        raw = {}

    label = raw.get("label", "")
    if not isinstance(label, str):
        label = ""
    label = label.strip()

    chosen = default
    if label:
        if label in cands:
            chosen = label
        else:
            lowered = {c.lower(): c for c in cands}
            chosen = lowered.get(label.lower(), default)

    reasoning = raw.get("reasoning")
    if not isinstance(reasoning, str) or not reasoning.strip():
        reasoning = "no reasoning"
    return {"label": chosen, "reasoning": reasoning.strip()[:600]}


def validate_label(data, candidates) -> bool:
    """True iff the label is one of the candidates and reasoning is non-empty."""
    cands = _clean_candidates(candidates)
    if not isinstance(data, dict):
        return False
    label = data.get("label")
    if not isinstance(label, str) or label not in cands:
        return False
    r = data.get("reasoning")
    return isinstance(r, str) and bool(r.strip())


class LabelConsensus(gl.Contract):
    items: TreeMap[str, str]
    item_count: u256
    labeled_count: u256

    def __init__(self):
        self.item_count = u256(0)
        self.labeled_count = u256(0)

    # -------------------------------------------------------------- submit
    @gl.public.write
    def submit_item(self, content: str, candidate_labels: list) -> str:
        """Post an ambiguous item plus a fixed set of >= 2 distinct candidate labels."""
        content = str(content).strip()
        if not content:
            raise Exception("content required")
        cands = _clean_candidates(candidate_labels)
        if len(cands) < 2:
            raise Exception("need at least 2 distinct candidate labels")
        key = str(int(self.item_count))
        rec = {
            "submitter": str(gl.message.sender_address),
            "content": content[:2000],
            "candidates": cands,
            "state": "open",          # open -> labeled
            "label": "",
            "reasoning": "",
        }
        self.items[key] = json.dumps(rec)
        self.item_count += u256(1)
        return key

    # -------------------------------------------------------------- label
    @gl.public.write
    def label(self, item_id: str) -> dict:
        """Consensus reads the item and converges on ONE candidate label."""
        item_id = str(item_id)
        if item_id not in self.items:
            raise Exception("unknown item")
        it = json.loads(self.items[item_id])
        if it["state"] != "open":
            raise Exception("item already labeled")

        result = self._label(it["content"], it["candidates"])
        it["label"] = result["label"]
        it["reasoning"] = result["reasoning"]
        it["state"] = "labeled"
        self.items[item_id] = json.dumps(it)
        self.labeled_count += u256(1)
        return {"item": item_id, "label": result["label"]}

    def _label(self, content: str, candidates) -> dict:
        cand_list = _clean_candidates(candidates)
        options = " | ".join(cand_list)

        def do_label() -> str:
            prompt = f"""You label an ambiguous item by choosing exactly ONE label from a fixed candidate set.

ITEM:
{content}

CANDIDATE LABELS (choose exactly one, copy it verbatim):
{options}

Pick the single best-fitting label. Reply ONLY JSON:
{{"label":"<one of the candidates above>","reasoning":"<short justification>"}}"""
            raw = gl.nondet.exec_prompt(prompt, response_format="json")
            if not isinstance(raw, dict):
                try:
                    raw = json.loads(str(raw))
                except Exception:
                    raw = {}
            return json.dumps(normalize_label(raw, cand_list))

        result = gl.eq_principle.prompt_comparative(
            do_label,
            principle="The chosen label must be identical across validators; the reasoning wording may differ.",
        )
        data = json.loads(result) if isinstance(result, str) else result
        if not validate_label(data, cand_list):
            data = normalize_label(data if isinstance(data, dict) else {}, cand_list)
        return data

    # -------------------------------------------------------------- views
    @gl.public.view
    def get_item(self, item_id: str) -> dict:
        item_id = str(item_id)
        if item_id not in self.items:
            return {"exists": False}
        it = json.loads(self.items[item_id])
        it["exists"] = True
        return it

    @gl.public.view
    def stats(self) -> dict:
        return {"total_items": int(self.item_count), "labeled": int(self.labeled_count)}
