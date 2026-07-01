"""LabelConsensus tests: label normalize/validate guards + full submit -> label flow."""

A = "0xAAa0000000000000000000000000000000000001"
B = "0xBBb0000000000000000000000000000000000002"

CANDS = ["spam", "ham", "unknown"]


def test_normalize_label(contract):
    n = contract.normalize_label
    # exact candidate is kept verbatim
    assert n({"label": "ham", "reasoning": "looks legitimate"}, CANDS)["label"] == "ham"
    # case-insensitive match snaps to the canonical candidate
    assert n({"label": "SPAM", "reasoning": "x"}, CANDS)["label"] == "spam"
    # invalid / unknown label -> candidates[0]
    assert n({"label": "phishing", "reasoning": "x"}, CANDS)["label"] == "spam"
    # non-string label -> candidates[0]
    assert n({"label": 123, "reasoning": "x"}, CANDS)["label"] == "spam"
    # empty dict -> conservative default candidates[0] and never raises
    d = n({}, CANDS)
    assert d["label"] == "spam"
    assert isinstance(d["reasoning"], str) and d["reasoning"]
    # empty reasoning is replaced with a placeholder
    assert n({"label": "ham", "reasoning": "   "}, CANDS)["reasoning"] == "no reasoning"


def test_validate_label(contract):
    v = contract.validate_label
    assert v({"label": "ham", "reasoning": "clearly a normal message"}, CANDS)
    assert not v({"label": "phishing", "reasoning": "x"}, CANDS)   # not a candidate
    assert not v({"label": "ham", "reasoning": "   "}, CANDS)      # empty reasoning
    assert not v({"label": 5, "reasoning": "x"}, CANDS)            # non-string label
    assert not v("nope", CANDS)                                   # not a dict


def _new(contract):
    return contract, contract.LabelConsensus()


def test_full_label_flow(contract):
    mod, c = _new(contract)
    mod.gl.message.sender_address = A
    iid = c.submit_item("WIN a FREE prize now!!! click here", ["spam", "ham", "unknown"])

    it = c.get_item(iid)
    assert it["exists"] is True
    assert it["state"] == "open" and it["label"] == ""
    assert it["candidates"] == ["spam", "ham", "unknown"]
    assert it["submitter"] == A

    # label via consensus (shim exec_prompt returns {} -> normalized default = candidates[0])
    out = c.label(iid)
    assert out["item"] == iid
    assert out["label"] in it["candidates"]

    it2 = c.get_item(iid)
    assert it2["state"] == "labeled"
    assert it2["label"] == "spam"                 # candidates[0] under the shim default
    assert it2["label"] in it2["candidates"]
    assert isinstance(it2["reasoning"], str) and it2["reasoning"]

    # cannot label the same item twice
    try:
        c.label(iid)
        assert False, "should not re-label an already-labeled item"
    except Exception:
        pass

    st = c.stats()
    assert st["total_items"] == 1 and st["labeled"] == 1
    mod.gl.message.sender_address = A


def test_submit_requires_two_candidates(contract):
    mod, c = _new(contract)
    mod.gl.message.sender_address = B
    # only one candidate -> raises
    try:
        c.submit_item("ambiguous text", ["only-one"])
        assert False, "must require >= 2 candidate labels"
    except Exception:
        pass
    # empty candidate list -> raises
    try:
        c.submit_item("ambiguous text", [])
        assert False, "must require >= 2 candidate labels"
    except Exception:
        pass
    # duplicates collapse below 2 distinct -> raises
    try:
        c.submit_item("ambiguous text", ["dup", "dup"])
        assert False, "must require >= 2 *distinct* candidate labels"
    except Exception:
        pass
    # unknown item view returns exists False
    assert c.get_item("999") == {"exists": False}
    mod.gl.message.sender_address = B
