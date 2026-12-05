"""Compare system output with expected answers in kb/cases.yaml.  Run: python -m tests.evaluate"""
import yaml
from pathlib import Path
from src.db import get_driver
from src.inference import evaluate

CASES = Path(__file__).resolve().parent.parent / "kb" / "cases.yaml"


def pairs(d):
    return {(a, x) for a, xs in d.items() for x in xs}


def prf(got, want):
    tp, fp, fn = len(got & want), len(got - want), len(want - got)
    return tp, fp, fn


def main():
    cases = yaml.safe_load(CASES.read_text(encoding="utf-8"))["cases"]
    drv = get_driver()
    tot = {"entitled": [0, 0, 0], "unmet": [0, 0, 0], "missing_docs": [0, 0, 0]}
    exact = 0
    for c in cases:
        out, exp = evaluate(drv, c["id"]), c["expected"]
        got = {
            "entitled": {(a["aid"],) for a in out["entitled"]},
            "unmet": {(u["aid"], u["variable"]) for u in out["unmet"]},
            "missing_docs": {(m["aid"], m["doc"]) for m in out["missing_docs"]},
        }
        want = {
            "entitled": {(a,) for a in exp.get("entitled", [])},
            "unmet": pairs(exp.get("unmet", {})),
            "missing_docs": pairs(exp.get("missing_docs", {})),
        }
        ok = True
        for k in tot:
            tp, fp, fn = prf(got[k], want[k])
            tot[k][0] += tp
            tot[k][1] += fp
            tot[k][2] += fn
            if fp or fn:
                ok = False
                print(f"  {c['id']} {k}: extra={sorted(got[k] - want[k])} missing={sorted(want[k] - got[k])}")
        exact += ok
        print(c["id"], c["kind"], "PASS" if ok else "FAIL")
    print(f"\nexact-match cases: {exact}/{len(cases)}")
    for k, (tp, fp, fn) in tot.items():
        p = tp / (tp + fp) if tp + fp else 1.0
        r = tp / (tp + fn) if tp + fn else 1.0
        print(f"{k:13s} precision={p:.2f} recall={r:.2f}  (tp={tp} fp={fp} fn={fn})")


if __name__ == "__main__":
    main()
