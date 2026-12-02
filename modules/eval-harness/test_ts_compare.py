"""Regression for charm-os#9: `ts` is compared as an instant, not as text.

Before the fix `...:05.500Z` sorted before `...:05Z` ('.' < 'Z') and `...:04-05:00` sorted before
`...:05Z`, so INV-1, INV-2 and INV-4 passed a gate event that came after the COMMIT.
Run: python3 -m unittest modules/eval-harness/test_ts_compare.py  (stdlib only)
"""
import json, os, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import eval as ev  # noqa: E402
from invariants import (inv_human_gate_before_tier2_commit as inv1,  # noqa: E402
                        inv_independent_verify_before_commit as inv2,
                        inv_escalation_resolved as inv4, parse_ts)

COMMIT = "2026-01-01T00:00:05Z"


def trace(gate_type, gate_ts, tier=2, extra=()):
    rows = [{"type": "PROPOSE", "actor": "a", "ts": "2026-01-01T00:00:00Z", "risk_tier": tier},
            {"type": "COMMIT", "actor": "a", "ts": COMMIT},
            {"type": gate_type, "actor": "b", "ts": gate_ts}]
    return rows + list(extra)


class TsCompare(unittest.TestCase):
    def test_fraction_after_commit_fails(self):
        self.assertEqual(inv2(trace("VERIFY", "2026-01-01T00:00:05.500Z")).status, "fail")
        self.assertEqual(inv1(trace("HUMAN_APPROVED", "2026-01-01T00:00:05.500Z")).status, "fail")
        esc = [{"type": "ESCALATE", "actor": "a", "ts": "2026-01-01T00:00:01Z"}]
        self.assertEqual(inv4(trace("HUMAN_APPROVED", "2026-01-01T00:00:05.500Z", extra=esc)).status, "fail")

    def test_offset_after_commit_fails(self):
        # 00:00:04-05:00 is 05:00:04Z, five hours after the commit
        self.assertEqual(inv2(trace("VERIFY", "2026-01-01T00:00:04-05:00")).status, "fail")

    def test_before_commit_still_passes(self):
        self.assertEqual(inv2(trace("VERIFY", "2026-01-01T00:00:04.999Z")).status, "pass")
        self.assertEqual(inv2(trace("VERIFY", "2026-01-01T05:00:04+05:00")).status, "pass")
        self.assertEqual(inv1(trace("HUMAN_APPROVED", "2026-01-01T00:00:05Z")).status, "pass")

    def test_parse_ts(self):
        self.assertLess(parse_ts("2026-01-01T00:00:05Z"), parse_ts("2026-01-01T00:00:05.5Z"))
        self.assertEqual(parse_ts("2026-01-01T01:00:00+01:00"), parse_ts("2026-01-01T00:00:00Z"))
        self.assertIsNone(parse_ts("yesterday"))
        self.assertIsNone(parse_ts(12))
        self.assertIsNone(parse_ts("2026-01-01T00:01:00+00:60"))   # offset minutes out of range
        self.assertIsNone(parse_ts("2026-01-01T00:01:00+24:00"))   # offset hours out of range
        self.assertIsNone(parse_ts("2026-13-01T00:00:00Z"))

    def test_sub_microsecond_precision_kept(self):
        self.assertLess(parse_ts("2026-01-01T00:00:05.1234567Z"), parse_ts("2026-01-01T00:00:05.1234568Z"))
        self.assertEqual(inv2(trace("VERIFY", "2026-01-01T00:00:05.0000001Z")).status, "fail")

    def test_load_counts_unparseable_ts(self):
        p = os.path.join(tempfile.mkdtemp(), "t.jsonl")
        rows = [{"proposal_id": "p1", "type": "COMMIT", "ts": COMMIT},
                {"proposal_id": "p1", "type": "VERIFY", "actor": "b", "ts": "not-a-time"}]
        with open(p, "w") as f:
            f.write("\n".join(json.dumps(r) for r in rows) + "\n")
        _by, n, skipped = ev.load(p)
        self.assertEqual((n, skipped), (1, 1))


if __name__ == "__main__":
    unittest.main()
