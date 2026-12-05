"""Test offline untuk validator_health.py — tanpa jaringan, tanpa RPC.

Jalankan: python3 -m unittest discover -s tests -v
"""
import unittest

import validator_health as vh


def v(stake, commission=0, key="x"):
    return {"activatedStake": stake, "commission": commission, "votePubkey": key}


class TestConcentration(unittest.TestCase):
    def test_single_dominant_validator(self):
        # satu validator memegang semuanya -> 33%, 50%, 66% semua cukup 1
        self.assertEqual(vh.concentration([100], 1 / 3), 1)
        self.assertEqual(vh.concentration([100], 0.5), 1)
        self.assertEqual(vh.concentration([100], 2 / 3), 1)

    def test_perfectly_even_distribution(self):
        # 10 validator @100 stake = 1000 total. 33% butuh 4 (400 >= 333),
        # 50% butuh 5, 66% butuh 7 (700 >= 666.7)
        stakes = [100] * 10
        self.assertEqual(vh.concentration(stakes, 1 / 3), 4)
        self.assertEqual(vh.concentration(stakes, 0.5), 5)
        self.assertEqual(vh.concentration(stakes, 2 / 3), 7)

    def test_monotonic_in_threshold(self):
        # ambang lebih tinggi tidak boleh butuh validator lebih sedikit
        stakes = [500, 250, 125, 62, 31, 16, 8, 4, 2, 1]
        a = vh.concentration(stakes, 1 / 3)
        b = vh.concentration(stakes, 0.5)
        c = vh.concentration(stakes, 2 / 3)
        self.assertLessEqual(a, b)
        self.assertLessEqual(b, c)

    def test_zero_total_does_not_crash(self):
        self.assertEqual(vh.concentration([], 0.5), 0)
        self.assertEqual(vh.concentration([0, 0, 0], 1 / 3), 0)

    def test_returns_at_most_validator_count(self):
        stakes = [1, 1, 1]
        self.assertLessEqual(vh.concentration(stakes, 0.99), 3)


class TestAnalyze(unittest.TestCase):
    def setUp(self):
        # lamports realistis (1 SOL = 1e9 lamports) supaya pembulatan tidak memotong nilai
        self.vote = {
            "current": [v(1_000 * vh.SOL, 0, "a"), v(500 * vh.SOL, 100, "b"),
                        v(500 * vh.SOL, 5, "c")],
            "delinquent": [v(200 * vh.SOL, 10, "d")],
        }
        self.epoch = {"epoch": 42, "blockHeight": 100, "slotIndex": 50, "slotsInEpoch": 200}

    def test_stake_totals(self):
        m = vh.analyze(self.vote, self.epoch, "ok", 12345)
        self.assertEqual(m["validators_active"], 3)
        self.assertEqual(m["validators_delinquent"], 1)
        # 1000 + 500 + 500 = 2000 SOL
        self.assertAlmostEqual(m["total_stake_sol"], 2000.0, places=4)
        self.assertAlmostEqual(m["delinquent_stake_sol"], 200.0, places=4)

    def test_commission_counts(self):
        m = vh.analyze(self.vote, self.epoch, "ok", 1)
        self.assertEqual(m["commission_zero"], 1)   # hanya 'a'
        self.assertEqual(m["commission_full"], 1)   # hanya 'b'
        self.assertEqual(m["commission_above_10"], 1)  # hanya 'b'
        self.assertEqual(m["commission_median"], 5)  # median dari [0,100,5] = 5

    def test_epoch_progress(self):
        m = vh.analyze(self.vote, self.epoch, "ok", 1)
        self.assertEqual(m["epoch_progress_pct"], 25.0)
        self.assertEqual(m["epoch"], 42)
        self.assertEqual(m["slot"], 1)

    def test_delinquent_sorted_desc(self):
        m = vh.analyze(self.vote, self.epoch, "ok", 1)
        self.assertEqual(m["worst_delinquent"][0]["vote_account"], "d")

    def test_health_passthrough(self):
        m = vh.analyze(self.vote, self.epoch, "behind", 1)
        self.assertEqual(m["rpc_health"], "behind")

    def test_empty_vote_accounts(self):
        m = vh.analyze({"current": [], "delinquent": []}, self.epoch, "ok", 1)
        self.assertEqual(m["validators_active"], 0)
        self.assertEqual(m["total_stake_sol"], 0)
        self.assertEqual(m["commission_median"], 0)


class TestRender(unittest.TestCase):
    def test_text_and_html_render_without_error(self):
        vote = {"current": [v(1000, 0, "a")], "delinquent": []}
        epoch = {"epoch": 1, "blockHeight": 1, "slotIndex": 1, "slotsInEpoch": 10}
        m = vh.analyze(vote, epoch, "ok", 1)
        self.assertIn("Solana validator health", vh.render_text(m))
        self.assertIn("<title>", vh.render_html(m))
        self.assertIn("<!doctype html>", vh.render_html(m))


if __name__ == "__main__":
    unittest.main()
