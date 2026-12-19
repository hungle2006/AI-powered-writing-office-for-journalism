import unittest
from unittest.mock import patch
from scientific_runtime import run, EngineProblem

class ScientificRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.project={"revision":2,"sources":[{"title":"Study","text":"AI improved scores. Other results were mixed."}],
                      "draft":"# Methods\nAI improved scores [S1]. Unknown [S9]."}
    def invoke(self, operation, **parameters):
        result=run(self.project,{"operation":operation,"parameters":parameters})
        self.assertEqual(result["llm_calls"],0)
        self.assertEqual(result["ai_tokens"],0)
        return result
    def test_additional_deterministic_statistics(self):
        cases = [
            ("spearman", {"values":[1,2,2,4], "paired_values":[4,1,1,3]}, "spearman_rho", -1/3),
            ("fisher_exact", {"groups":[[1,9],[11,3]]}, "p_value", 0.0027594561852200836),
            ("fisher_exact", {"groups":[[0,5],[5,0]]}, "p_value", 2/252),
            ("cohen_d", {"values":[1,2,3], "paired_values":[3,4,5]}, "cohen_d", 2.0),
        ]
        for method, params, key, expected in cases:
            with self.subTest(method=method, params=params):
                result = self.invoke("statistics", method=method, **params)
                self.assertAlmostEqual(result[key], expected, places=12)
                self.assertFalse(result["network_used"])
                self.assertTrue(result["limitation"])
        for method, expected in (("holm",[.03,.06,.06,.008]),
                                 ("benjamini_hochberg",[.02,.04,.04,.008])):
            result = self.invoke("statistics", method=method, values=[.01,.04,.03,.002])
            for actual, target in zip(result["adjusted_p_values"],expected):
                self.assertAlmostEqual(actual,target,places=12)
            self.assertEqual(result["n"],4)
            self.assertFalse(result["network_used"])
            self.assertEqual(self.invoke("statistics",method=method,values=[0.5])["adjusted_p_values"],[0.5])

    def test_additional_statistics_reject_invalid_inputs(self):
        cases = [
            ("spearman", {"values":[1,1,1], "paired_values":[1,2,3]}),
            ("spearman", {"values":[1,2,3], "paired_values":[2,3]}),
            ("cohen_d", {"values":[1,1], "paired_values":[2,2]}),
            ("fisher_exact", {"groups":[[1,2,3],[1,2,3]]}),
            ("fisher_exact", {"groups":[[1,0],[2,0]]}),
            ("fisher_exact", {"groups":[[500,1],[500,1]]}),
            ("fisher_exact", {"groups":[[1.0,2],[3,4]]}),
            ("holm", {"values":[.01,1.1]}),
            ("benjamini_hochberg", {"values":[True,.2]}),
            ("holm", {"values":[float("nan")]}),
            ("holm", {"values":[.1]*1001}),
            ("holm", {"values":[.1], "paired_values":[.2]}),
        ]
        for method, params in cases:
            with self.subTest(method=method), self.assertRaises(EngineProblem):
                self.invoke("statistics", method=method, **params)

    def test_exact_mann_whitney_matches_independent_pair_count_oracle(self):
        fixtures = (
            ([1, 2, 3], [4, 5, 6], 0, 20, 2/20),
            ([1, 2, 2], [2, 3, 4, 5], 1, 35, 6/35),
            ([2, 3, 4, 5], [2, 1, 2], 11, 35, 6/35),
            ([5, 5], [5, 5, 5], 3, 10, 1),
            ([1, 1, 1], [1, 2, 2, 2, 3], 1.5, 56, 8/56),
            ([1, 4], [2, 2, 3, 5], 3, 15, 10/15),
            ([7, 9, 11], [5, 6, 8, 10, 12], 9, 56, 44/56),
        )
        for x, y, u, partitions, p in fixtures:
            with self.subTest(x=x, y=y):
                result = self.invoke("statistics", method="mann_whitney_u", values=x, paired_values=y)
                self.assertEqual(result["method"], "mann_whitney_u_permutation_exact_two_sided")
                self.assertEqual((result["u_statistic"], result["permutations"], result["p_value"]),
                                 (u, partitions, p))
                self.assertEqual((result["n_x"], result["n_y"]), (len(x), len(y)))
                self.assertFalse(result["network_used"])

    def test_exact_mann_whitney_rejects_invalid_or_unbounded_samples(self):
        for x, y in (([1], [2, 3]), ([True, 1], [2, 3]), ([float("nan"), 1], [2, 3]),
                     ([1] * 2, [1] * 23), ([1] * 9, [2] * 9)):
            with self.subTest(n_x=len(x), n_y=len(y)), self.assertRaises(EngineProblem):
                self.invoke("statistics", method="mann_whitney_u", values=x, paired_values=y)

    def test_exact_wilcoxon_matches_signed_rank_fixtures(self):
        for x, y, expected in (
            ([0]*6, [1,2,3,4,5,6], (0, 21, 0, 64, 2/64)),
            ([0]*4, [0,1,-1,2], (1.5, 4.5, 1.5, 8, 6/8)),
            ([.2,.1,.4], [.3,.2,.3], (2, 4, 2, 8, 1)),
            ([0]*100, [1,-1]+[0]*98, (1.5, 1.5, 1.5, 4, 1)),
            ([0]*14, list(range(1,15)), (0, 105, 0, 16384, 2/16384)),
        ):
            with self.subTest(x=x, y=y):
                result = self.invoke("statistics", method="wilcoxon_signed_rank", values=x, paired_values=y)
                metrics = ("w_statistic", "rank_sum_positive", "rank_sum_negative", "permutations", "p_value")
                self.assertEqual(tuple(result[k] for k in metrics), expected)
                self.assertEqual(result["n"], len(x))
                self.assertEqual(result["n_nonzero"], expected[3].bit_length()-1)
                self.assertEqual(result["n_zero"] + result["n_nonzero"], len(x))
                self.assertFalse(result["network_used"])

    def test_exact_wilcoxon_statistics_checkpoint_compact_projection(self):
        from harness_profiles import _science
        result = self.invoke("statistics", method="wilcoxon_signed_rank",
                             values=[0,0,0,0], paired_values=[0,1,-1,2])
        projected = _science({"scientific": result}, "statistics")
        self.assertEqual({k:projected[k] for k in (
            "n_nonzero", "n_zero", "w_statistic", "rank_sum_positive", "rank_sum_negative"
        )}, {"n_nonzero":3, "n_zero":1, "w_statistic":1.5, "rank_sum_positive":4.5,
             "rank_sum_negative":1.5})
        self.assertNotIn("values", projected)
        self.assertNotIn("paired_values", projected)

    def test_exact_wilcoxon_rejects_invalid_pairs(self):
        for x, y in (([0]*3,[1,2]), ([0]*2,[0,1]), ([0]*15,[1]*15),
                     ([0]*101,[1,-1]+[0]*99), ([0, False],[1,2]), ([0, float("inf")],[1,2])):
            with self.subTest(x=x, y=y), self.assertRaises(EngineProblem):
                self.invoke("statistics", method="wilcoxon_signed_rank", values=x, paired_values=y)

    def test_levene_median_known_reference_and_order_invariance(self):
        groups = [[0,1,2],[0,2,4],[0,4,8]]
        for rows in (groups, groups[::-1], [g[::-1] for g in groups]):
            result = self.invoke("statistics", method="levene_median", groups=rows)
            self.assertEqual(result["method"], "levene_median_brown_forsythe")
            self.assertAlmostEqual(result["f"], 4/3, places=12)
            self.assertAlmostEqual(result["p_value"], (9/13)**3, places=12)
            self.assertEqual((result["df_between"], result["df_within"]), (2,6))
            self.assertEqual(result["group_sizes"], [3,3,3])
            self.assertFalse(result["network_used"])
            self.assertEqual(result["llm_calls"], 0)

    def test_anova_and_levene_preserve_variation_on_large_common_offsets(self):
        cases = [
            ("anova", [[0, 2, 4], [2, 4, 8], [8, 10, 12]], 112 / 13, "eta_squared"),
            ("levene_median", [[0, 2, 4, 10], [0, 2, 8, 14], [0, 4, 8, 16]], 12 / 23, None),
        ]
        for method, groups, f_ratio, effect in cases:
            expected = self.invoke("statistics", method=method, groups=groups)
            self.assertAlmostEqual(expected["f"], f_ratio, places=12)
            for offset in (10 ** 16, -(10 ** 16)):
                # Every translated observation is still exactly representable.
                shifted = [[float(offset + value) for value in group] for group in groups]
                with self.subTest(method=method, offset=offset):
                    actual = self.invoke("statistics", method=method, groups=shifted)
                    self.assertAlmostEqual(actual["f"], expected["f"], places=12)
                    self.assertAlmostEqual(actual["p_value"], expected["p_value"], places=12)
                    if effect:
                        self.assertAlmostEqual(actual[effect], expected[effect], places=12)

    def test_independent_mean_comparisons_keep_small_difference_on_large_offset(self):
        # Means 1.5 and 1.75 can round to the same value when calculated
        # in the original coordinates, even though every input is exact.
        x, y = [0.0, 2.0, 2.0, 2.0], [1.0, 2.0, 2.0, 2.0]
        for method in ("cohen_d", "welch_t"):
            base = self.invoke("statistics", method=method, values=x, paired_values=y)
            for offset in (float(2**52), -float(2**53)):
                for first, second, direction in ((x, y, 1), (y, x, -1)):
                    with self.subTest(method=method, offset=offset, direction=direction):
                        actual = self.invoke("statistics", method=method,
                            values=[offset+v for v in first], paired_values=[offset+v for v in second])
                        for key in (("cohen_d",) if method == "cohen_d"
                                    else ("mean_difference_y_minus_x", "t")):
                            self.assertAlmostEqual(actual[key], direction*base[key], places=14)
                        for key in (("pooled_sd",) if method == "cohen_d" else ("df", "p_value")):
                            self.assertAlmostEqual(actual[key], base[key], places=14)

    def test_independent_statistics_preserve_extreme_unit_rescaling(self):
        import math
        # The smaller fixtures underflow when variances are represented in the
        # input units; the largest overflow when Welch squares those variances.
        for x, y in (([0, 2, 4], [4, 6, 8]), ([2, 2, 2], [-4, 0, 2, 10])):
            for method in ("welch_t", "cohen_d"):
                base = self.invoke("statistics", method=method, values=x, paired_values=y)
                for exponent in (-1074, -1000, -550, -300, 275, 320):
                    with self.subTest(method=method, exponent=exponent, x=x, y=y):
                        result = self.invoke("statistics", method=method,
                            values=[math.ldexp(v, exponent) for v in x],
                            paired_values=[math.ldexp(v, exponent) for v in y])
                        keys = ("t", "df", "p_value") if method == "welch_t" else ("cohen_d",)
                        for key in keys:
                            self.assertAlmostEqual(result[key], base[key], places=13)
                        # Unit-bearing output is rounded to binary64 on rescale,
                        # including the smallest subnormal values.
                        dimensional = "mean_difference_y_minus_x" if method == "welch_t" else "pooled_sd"
                        expected = math.ldexp(base[dimensional], exponent)
                        self.assertLessEqual(abs(result[dimensional] - expected), 4 * math.ulp(expected))
                        self.assertFalse(result["network_used"])

    def test_ordinary_welch_keeps_integer_mean_difference_in_receipt(self):
        result = self.invoke("statistics", method="welch_t",
                             values=[1, 2, 3], paired_values=[3, 4, 5])
        self.assertIs(type(result["mean_difference_y_minus_x"]), int)
        self.assertEqual(result["mean_difference_y_minus_x"], 2)

    def test_independent_statistics_still_reject_constant_groups_at_tiny_scale(self):
        import math
        unit = math.ldexp(1, -1074)
        for method in ("welch_t", "cohen_d"):
            with self.subTest(method=method), self.assertRaises(EngineProblem) as error:
                self.invoke("statistics", method=method, values=[unit, unit], paired_values=[2 * unit, 2 * unit])
            self.assertEqual(error.exception.status, 400)

    def test_levene_median_fails_closed_on_invalid_or_undefined_input(self):
        for groups in ([[1,2],[3,4,5]], [[1]*3,[2]*3], [[1,2,False],[1,2,3]],
                       [[1,2,3]], [[1,2,3]]*11, [[1,2,3]*501]*2,
                       [[1,2,None],[1,2,3]]):
            with self.subTest(group_lengths=list(map(len,groups))), self.assertRaises(EngineProblem):
                self.invoke("statistics", method="levene_median", groups=groups)
        with self.assertRaises(EngineProblem):
            self.invoke("statistics", method="levene_median", groups=[[0,1,2],[0,2,4]], values=[1,2])

    def test_kruskal_wallis_matches_independent_scipy_fixtures(self):
        fixtures = (
            ([[1,1,2,3,3], [2,3,4,5,5,5], [1,2,4,5,6,7,8]], 5.166062619550985, 0.07554465732977828),
            ([list(range(1,6)), list(range(6,11)), list(range(11,16))], 12.5, 0.0019304541362277095),
            ([list(range(5))]*3, 0, 1),
        )
        for groups, h, p in fixtures:
            with self.subTest(groups=groups):
                result = self.invoke("statistics", method="kruskal_wallis", groups=groups)
                self.assertEqual(result["method"], "kruskal_wallis_chi_square_approx")
                self.assertAlmostEqual(result["h_statistic"], h, places=12)
                self.assertAlmostEqual(result["p_value"], p, places=12)
                self.assertEqual(result["df"], 2)
                self.assertEqual(result["group_sizes"], list(map(len, groups)))
                self.assertFalse(result["network_used"])
                from harness_profiles import _science
                projected = _science({"scientific": result}, "statistics")
                self.assertEqual(projected["h_statistic"], result["h_statistic"])
                self.assertEqual(projected["group_sizes"], result["group_sizes"])
                order = self.invoke("statistics", method="kruskal_wallis", groups=groups[::-1])
                self.assertEqual((order["h_statistic"], order["p_value"]),
                                 (result["h_statistic"], result["p_value"]))

    def test_kruskal_wallis_rejects_unbounded_and_degenerate_inputs(self):
        good = [list(range(5))]*3
        for groups in (good[:2], good+[[]], good*4, [[1]*5]*3, [[False]*5]+good[:2],
                       [[float("nan")]*5]+good[:2], [[float("inf")]*5]+good[:2],
                       [[1e101]*5]+good[:2], [[0]*1001]*3):
            with self.subTest(sizes=list(map(len,groups))), self.assertRaises(EngineProblem):
                self.invoke("statistics", method="kruskal_wallis", groups=groups)
        with self.assertRaises(EngineProblem):
            self.invoke("statistics", method="kruskal_wallis", groups=good, values=[1,2])

    def test_fisher_exact_probability_ordering_matches_direct_integer_weights(self):
        from itertools import product
        from math import comb

        tables = list(product(range(4), repeat=4)) + [(249, 251, 251, 249), (0, 1, 999, 0),
                                                       (1, 2, 994, 3), (12, 96, 5, 887)]
        for a, b, c, d in tables:
            row, column, total = a+b, a+c, a+b+c+d
            if min(row, total-row, column, total-column) == 0:
                continue
            weights = {k: comb(column, k) * comb(total-column, row-k)
                       for k in range(max(0, row-(total-column)), min(row, column)+1)}
            expected = sum(weight for weight in weights.values() if weight <= weights[a]) / comb(total, row)
            with self.subTest(table=(a, b, c, d)):
                result = self.invoke("statistics", method="fisher_exact", groups=[[a,b],[c,d]])
                self.assertEqual(result["p_value"], expected)
                self.assertEqual(result["method"], "fisher_exact_two_sided")
                self.assertEqual(result["n"], total)

    def test_one_sample_normal_z_power_is_prospective_and_uses_both_tails(self):
        data = {"method":"normal_z_power_one_sample", "planned_sample_size":25,
                "standardized_effect":0.5, "alpha":0.05}
        result = self.invoke("statistics", **data)
        self.assertAlmostEqual(result["power_estimate"], 0.7054180011138002, places=13)
        self.assertEqual(result["planned_sample_size"], 25)
        self.assertEqual(result["assumed_distribution"], "one_sample_normal_known_population_sd")
        self.assertFalse(result["network_used"])
        self.assertNotIn("n", result)
        self.assertNotIn("p_value", result)
        self.assertEqual(self.invoke("statistics", **{**data,"standardized_effect":-0.5})["power_estimate"],
                         result["power_estimate"])
        self.assertAlmostEqual(self.invoke("statistics", **{**data,"standardized_effect":0})["power_estimate"],
                               data["alpha"], places=13)
        self.assertGreater(self.invoke("statistics", **{**data,"planned_sample_size":50})["power_estimate"],
                           result["power_estimate"])

    def test_one_sample_normal_z_power_rejects_observed_data_and_bad_assumptions(self):
        data = {"method":"normal_z_power_one_sample", "planned_sample_size":25,
                "standardized_effect":0.5, "alpha":0.05}
        for changes in ({"planned_sample_size":True}, {"planned_sample_size":2.5}, {"planned_sample_size":100001},
                        {"standardized_effect":float("inf")}, {"standardized_effect":11},
                        {"alpha":False}, {"alpha":0}, {"alpha":0.3}, {"values":[1,2]}):
            with self.subTest(changes=changes), self.assertRaises(EngineProblem):
                self.invoke("statistics", **{**data, **changes})
        for key in ("planned_sample_size", "standardized_effect", "alpha"):
            with self.subTest(missing=key), self.assertRaises(EngineProblem):
                self.invoke("statistics", **{k:v for k,v in data.items() if k != key})

    def test_harness_power_planning_parameters_are_typed_and_role_scoped(self):
        from harness_contract import parameters, public_tools
        data = {"method":"normal_z_power_one_sample", "planned_sample_size":25,
                "standardized_effect":0.5, "alpha":0.05}
        self.assertEqual(parameters("leo", "statistics", data), data)
        props = next(row["input_schema"]["properties"] for row in public_tools()
                     if row["tool_id"] == "statistics")
        self.assertEqual(props["planned_sample_size"]["type"], "integer")
        self.assertEqual(props["standardized_effect"]["type"], "number")
        for role, change in (("mia", {}), ("leo", {"planned_sample_size":False}),
                             ("leo", {"values":[1,2]})):
            with self.subTest(role=role, change=change), self.assertRaises(EngineProblem):
                parameters(role, "statistics", {**data, **change})

    def test_evidence_and_knowledge(self):
        for op in ("evidence","knowledge"):
            hit=self.invoke(op,query="AI scores")["matches"][0]
            self.assertEqual(hit["text"],self.project["sources"][0]["text"][hit["start"]:hit["end"]])
            self.assertEqual(hit["source_id"],"S1")
    def test_knowledge_bm25_ranks_vietnamese_project_passages(self):
        import unicodedata
        relevant = "Điều tra thực địa tại Đà Nẵng ghi nhận 101.112.656 người."
        self.project["sources"] = [
            {"title":"Báo cáo khác","text":"Điều khoản địa phương có hiệu lực năm 2024."},
            {"title":"Điều tra Đà Nẵng","text":"Tổng quan tài liệu.\r\n\r\n" + relevant},
            {"title":"Điều tra Đà Nẵng","text":"Tựa đề khớp nhưng đoạn này không có từ cần tìm."},
        ]
        query = "điều tra đà nẵng"
        result = self.invoke("knowledge", query=query)
        plain = self.invoke("knowledge", query="dieu tra da nang")
        nfd = self.invoke("knowledge", query=unicodedata.normalize("NFD",query))
        self.assertEqual(result["matches"],plain["matches"])
        self.assertEqual(result["matches"],nfd["matches"])
        self.assertEqual(result["retrieval_policy"],"office.knowledge-passage-bm25.v12")
        self.assertEqual(result["project_revision"],2)
        self.assertFalse(result["network_used"])
        self.assertEqual([h["source_id"] for h in result["matches"]],["S2"])
        hit=result["matches"][0]
        self.assertEqual(hit["text"],relevant)
        self.assertEqual(hit["matched_terms"],4)
        self.assertEqual(hit["query_coverage"],1.0)
        text=self.project["sources"][1]["text"]
        self.assertEqual(text[hit["start"]:hit["end"]],relevant)
        import hashlib
        digest=hashlib.sha256(text.encode()).hexdigest()
        self.assertEqual(hit["source_sha256"],digest)
        receipt=f"S2:{digest}:{hit['start']}:{hit['end']}"
        self.assertEqual(hit["evidence_id"],"ev-"+hashlib.sha256(receipt.encode()).hexdigest())

    def test_knowledge_search_is_bounded_and_cannot_read_other_project_data(self):
        sources=[{"title":"Fixture","text":"\n".join("mẫu quan sát " + str(i) for i in range(20))}]
        self.project["sources"]=sources
        self.project["draft"]="secret not in selected sources: canary_secret"
        self.project["scientific_records"]=[{"text":"canary_secret"}]
        self.assertEqual(self.invoke("knowledge",query="canary_secret")["matches"],[])
        hits=self.invoke("knowledge",query="mau")["matches"]
        self.assertEqual(len(hits),10)
        self.assertEqual([h["start"] for h in hits],sorted(h["start"] for h in hits))
        self.assertTrue(all(len(h["text"])<=500 for h in hits))
        self.assertEqual(self.invoke("knowledge",query="q")["matches"],[])
        with self.assertRaises(EngineProblem):
            self.invoke("knowledge",query="???")

    def test_knowledge_source_scope_excludes_hits_and_corpus_statistics(self):
        self.project["sources"] = [
            {"title":"Other source","text":"Đà Nẵng xuất hiện nhiều lần. " * 15},
            {"title":"Reviewed source","text":"Giới thiệu.\n\nTại Đà Nẵng đo được 12 kg."},
            {"title":"Third source","text":"Đà Nẵng có 32 quan sát."},
        ]
        original = self.project["sources"][1]["text"]
        unfiltered = self.invoke("knowledge",query="da nang")
        self.assertNotIn("source_scope",unfiltered)
        self.assertIn("S1",{hit["source_id"] for hit in unfiltered["matches"]})
        result = self.invoke("knowledge",query="da nang",source_ids=["S2"])
        self.assertEqual(result["source_scope"],["S2"])
        self.assertEqual(result["project_revision"],2)
        self.assertFalse(result["network_used"])
        hit, = result["matches"]
        self.assertEqual((hit["source_id"],hit["start"],hit["end"]),("S2",13,len(original)))
        self.assertEqual(hit["text"],original[hit["start"]:hit["end"]])
        import hashlib
        receipt=f"S2:{hashlib.sha256(original.encode()).hexdigest()}:{hit['start']}:{hit['end']}"
        self.assertEqual(hit["evidence_id"],"ev-"+hashlib.sha256(receipt.encode()).hexdigest())
        self.project["sources"][0]["text"] = "Một đoạn khác với corpus ban đầu " * 50
        self.assertEqual(self.invoke("knowledge",query="da nang",source_ids=["S2"]),result)
        left = self.invoke("knowledge",query="da nang",source_ids=["S2","S3"])
        right = self.invoke("knowledge",query="da nang",source_ids=["S3","S2"])
        self.assertEqual(left,right)
        self.assertEqual(right["source_scope"],["S2","S3"])

    def test_knowledge_source_scope_rejects_invalid_or_stale_ids_without_fallback(self):
        self.project["sources"] = [{"title":"Reviewed source","text":"Đà Nẵng"}]
        for invalid in (None,[], "S1",["S1","S1"],["S1","S2"],["S99"],[{}],[True],
                        ["S1"]*13):
            with self.subTest(source_ids=invalid), self.assertRaises(EngineProblem):
                self.invoke("knowledge",query="da nang",source_ids=invalid)
        self.assertEqual(self.invoke("knowledge",query="absent",source_ids=["S1"])["matches"],[])

    def test_knowledge_top_k_preserves_preoptimization_ties_and_corpus_scores(self):
        from scientific_knowledge import retrieve_passages
        sources = [
            ("S1", "Đất", "đất đai!\nđất đai?"),
            ("S2", "Đất", "\n".join("đất đai" + chr(0x1f600 + i) for i in range(10))),
            ("S3", "Biển", "phương pháp đánh giá nghiên cứu môi trường"),
        ]
        hits = retrieve_passages(iter(sources), "dat dai")
        self.assertEqual([(h["source_id"], h["start"]) for h in hits],
                         [("S1", 0), ("S1", 9)] + [("S2", i * 9) for i in range(8)])
        # The nonmatching passage still affects corpus length and IDF.
        self.assertEqual({h["relevance"] for h in hits}, {0.27381954})

    def test_knowledge_duplicate_passages_do_not_hide_other_evidence(self):
        repeated = "Đà Nẵng: quan sát được 12 mẫu."
        different = "Đà Nẵng: quan sát được 24 mẫu."
        first = "\n".join([repeated] * 15 + [different])
        self.project["sources"] = [
            {"title": "Đà Nẵng", "text": first},
            {"title": "Báo cáo thứ hai", "text": repeated},
        ]
        result = self.invoke("knowledge", query="đà nẵng quan sát")
        self.assertCountEqual([(h["source_id"], h["text"]) for h in result["matches"]],
                              [("S1", repeated), ("S1", different), ("S2", repeated)])
        for hit in result["matches"]:
            source = first if hit["source_id"] == "S1" else repeated
            self.assertEqual(hit["start"], source.index(hit["text"]))
            self.assertEqual(hit["text"], source[hit["start"]:hit["end"]])
        self.assertEqual(len({h["evidence_id"] for h in result["matches"]}), 3)
        scoped = self.invoke("knowledge", query="đà nẵng quan sát", source_ids=["S2"])
        self.assertEqual([(h["source_id"], h["text"]) for h in scoped["matches"]], [("S2", repeated)])

    def test_knowledge_long_line_preserves_unicode_offsets_and_complete_words(self):
        text = "🙂 " + "nội dung " * 160 + " " + "z"*501 + "  Đà Nẵng đạt 1.03%."
        self.project["sources"]=[{"title":"Báo cáo","text":text}]
        matches=self.invoke("knowledge",query="da nang")["matches"]
        self.assertEqual(len(matches),1)
        hit=matches[0]
        self.assertEqual(text[hit["start"]:hit["end"]],"Đà Nẵng đạt 1.03%.")
        self.assertEqual(hit["start"],text.index("Đà Nẵng"))
        self.assertEqual(self.invoke("knowledge",query="z"*100)["matches"],[])
    def test_retrieval_keeps_grouped_numbers_and_decimal_values_intact(self):
        text = "Dân số là 101.112.656 người. Tỷ lệ tăng là 1.03%\nNguồn kết thúc"
        self.project["sources"] = [{"title":"Public data","text":text}]
        matches = self.invoke("evidence", query="101.112.656 người 1.03%")["matches"]
        self.assertEqual([m["text"] for m in matches],
                         ["Dân số là 101.112.656 người.", "Tỷ lệ tăng là 1.03%"])
        for match in matches:
            self.assertEqual(text[match["start"]:match["end"]], match["text"])
    def test_evidence_reuses_excerpt_tokens_and_skips_unused_weights(self):
        import scientific_runtime as runtime

        project = {"sources": [
            {"title": "A", "text": "Café alpha. Café only."},
            {"title": "B", "text": "Café beta."},
        ]}
        for query, count, expected in (
            ("café alpha beta", 6, [("S1", 0, 0.87546874), ("S2", 0, 0.87546874), ("S1", 12, 0.18232156)]),
            ("unseenword", 4, []),
        ):
            with self.subTest(query=query), patch.object(runtime, "tokens", wraps=runtime.tokens) as tokens, \
                    patch.object(runtime, "sources", wraps=runtime.sources) as sources:
                hits = runtime.retrieve(project, query)
                self.assertEqual([(row["source_id"], row["start"], row["relevance"]) for row in hits], expected)
                self.assertEqual(tokens.call_count, count)
                sources.assert_called_once_with(project)

    def test_evidence_only_fingerprints_returned_hits_with_stable_ties(self):
        import scientific_runtime as runtime

        text = "Café. Café."
        project = {"sources": [{"title": f"Source {i}", "text": text} for i in range(1, 13)]}
        digest = runtime.fingerprint(text)
        with patch.object(runtime, "fingerprint", wraps=runtime.fingerprint) as fingerprint:
            hits = runtime.retrieve(project, "café")
        expected_order = [(f"S{i}", start, end) for i in (1, 10, 11, 12, 2)
                          for start, end in ((0, 5), (6, 11))]
        self.assertEqual([(h["source_id"], h["start"], h["end"]) for h in hits], expected_order)
        for hit, (ident, start, end) in zip(hits, expected_order):
            self.assertEqual(hit["evidence_id"], "ev-" + runtime.fingerprint(f"{ident}:{digest}:{start}:{end}"))
            self.assertEqual(hit["source_sha256"], digest)
            self.assertEqual(hit["text"], text[start:end])
        self.assertEqual(fingerprint.call_count, 12 + len(hits))

    def test_stats(self):
        r=self.invoke("statistics",values=[1,2,3])
        self.assertEqual(r["mean"],2)
        self.assertEqual(r["sample_sd"],1)
        for values in ([True,2],[float("nan"),2],[1],[10**400,2]):
            with self.assertRaises(EngineProblem):
                self.invoke("statistics",values=values)
    def test_descriptive_variance_is_opt_in_and_uses_sample_denominator(self):
        values = [1, 2, 4]
        old = self.invoke("statistics", values=values)
        self.assertNotIn("sample_variance", old)
        self.assertEqual(self.invoke("statistics", values=values, include_variance=False), old)
        new = self.invoke("statistics", values=values, include_variance=True)
        self.assertEqual(new.pop("sample_variance"), 7 / 3)
        self.assertEqual(new, old)
        self.assertEqual(self.invoke("statistics", values=[3, 3], include_variance=True)["sample_variance"], 0)
        for options in ({"include_variance": 1}, {"include_variance": None},
                        {"method": "paired_sign", "include_variance": True}):
            with self.assertRaisesRegex(EngineProblem, "include_variance"):
                self.invoke("statistics", values=values, **options)

    def test_search_consent_and_dedup(self):
        with patch("scientific_runtime.registry") as registry:
            with self.assertRaises(EngineProblem):
                self.invoke("search",query="AI")
            registry.assert_not_called()
            item={"DOI":"10.1234/test","title":["Study"]}
            registry.return_value=({"items":[item,item]},"a"*64)
            r=self.invoke("search",query="AI",approved_public_value="AI")
            self.assertEqual(len(r["records"]),1)
            self.assertTrue(r["network_used"])
    def test_citation_keeps_notice_direction_without_another_request(self):
        item = {"DOI":"10.1234/test", "title":["Synthetic paper"],
                "updated-by":[{"DOI":"10.1234/NOTICE", "type":"retraction", "source":"retraction-watch"}],
                "update-to":[{"DOI":"10.1234/earlier", "type":"correction", "source":"publisher"}]}
        with patch("scientific_runtime.registry", return_value=(item, "a"*64)) as registry:
            r = self.invoke("citation", doi="10.1234/test", approved_public_value="10.1234/test")
        registry.assert_called_once_with("/10.1234/test")
        self.assertEqual(r["editorial_updates"], {"notices":[
            {"direction":"updated_by", "type":"retraction", "doi":"10.1234/notice", "source":"retraction-watch"},
            {"direction":"update_to", "type":"correction", "doi":"10.1234/earlier", "source":"publisher"}],
            "limited":False})
        self.assertEqual(r["records"][0]["verification"],"registry_metadata_only")
        self.assertEqual(r["status"],"candidate")

    def test_citation_metadata_only_does_not_certify_absence_of_notices(self):
        item = {"DOI":"10.1234/test", "title":["Retracted is present only in title"]}
        with patch("scientific_runtime.registry", return_value=(item, "b"*64)):
            r = self.invoke("citation", doi="10.1234/test", approved_public_value="10.1234/test")
        self.assertEqual(r["editorial_updates"], {"notices":[], "limited":False})
        self.assertIn("does not establish current validity",r["limitation"])
        self.assertNotIn("is_retracted",r["records"][0])

    def test_citation_bounded_and_malformed_notice_metadata(self):
        notices = [{"DOI":"https://other.invalid/", "type":"retraction", "source":"unknown",
                    "label":"<markup>"},
                   {"DOI":"10.1234/test", "type":"correction", "source":[]},
                   {"type":"nonstandard-type"}, None, *[{"type":"correction","DOI":f"10.1234/d-{i}"}
                                                      for i in range(9)]]
        item={"DOI":"10.1234/test", "title":["Synthetic paper"], "updated-by":notices, "update-to":"invalid"}
        with patch("scientific_runtime.registry", return_value=(item,"c"*64)) as registry:
            r=self.invoke("citation", doi="10.1234/test", approved_public_value="10.1234/test")
            registry.assert_called_once()
        updates=r["editorial_updates"]
        self.assertTrue(updates["limited"])
        self.assertEqual(updates["notices"][0],{"direction":"updated_by","type":"retraction","doi":None,"source":None})
        self.assertEqual(updates["notices"][1]["type"],"other_update")
        self.assertLessEqual(len(updates["notices"]),8)
        self.assertNotIn("markup",str(updates))

    def test_citation_mismatch(self):
        with patch("scientific_runtime.registry",return_value=({"DOI":"10.1234/other","title":["Study"]},"a"*64)):
            with self.assertRaises(EngineProblem):
                self.invoke("citation",doi="10.1234/test",approved_public_value="10.1234/test")
    def test_review_and_export(self):
        self.assertEqual(self.invoke("review")["checks"]["unknown_source_ids"],["S9"])
        self.assertEqual(self.invoke("publication")["content"],self.project["draft"])
    def test_review_summary_uses_the_same_citation_scope_as_claim_audit(self):
        self.project["sources"].append({"title":"Second", "text":"AI improved scores."})
        self.project["draft"] = ("# Nhãn minh họa [S8]\nAI improved scores [S1; S2].\n"
                                 "Một phát biểu [S3, S9].\n```text\n[S7]\n```")
        result = self.invoke("review")
        self.assertTrue(result["checks"]["source_reference_present"])
        self.assertEqual(result["checks"]["unknown_source_ids"], ["S3", "S9"])
        self.assertTrue(result["requires_human_review"])
        self.assertEqual([row["source_ids"] for row in result["citation_audit"]["claim_audit"]["claims"]],
                         [["S1", "S2"], ["S3", "S9"]])
        self.project["draft"] = "# Ví dụ [S1]\nKhông dẫn nguồn.\n~~~text\n[S2]\n~~~"
        self.assertFalse(self.invoke("review")["checks"]["source_reference_present"])

    def test_editorial_warning_lines_distinguish_missing_labels_and_excerpts(self):
        from scientific_tools import context
        self.project["sources"].append({"title":"Metadata only","text":""})
        self.project["draft"] = (
            "# Năm 2026\nKết quả 20% [S1].\nChi phí 12 đồng.\nCỡ mẫu 9 [S9].\n"
            "Bản ghi DOI [S2].\n```\nvalue = 42\n```\n1. Gạch đầu dòng\n"
        )
        result = self.invoke("review")
        self.assertEqual(result["checks"]["unknown_source_ids"], ["S9"])
        self.assertTrue(result["requires_human_review"])
        audit = result["citation_audit"]
        self.assertEqual(audit["warnings"], [
            {"line":3,"reasons":["numeric_line_without_source_id"]},
            {"line":4,"reasons":["unknown_source_id"]},
            {"line":5,"reasons":["source_missing_excerpt"]},
        ])
        self.project["draft"] += "Thử thêm 12 dòng.\n" * 100
        audit = self.invoke("review")["citation_audit"]
        self.assertTrue(audit["truncated"])
        self.assertEqual(len(audit["warnings"]), 30)
        self.assertNotIn("citation_audit", context("atlas", self.project, {"revision":2,"operation":"review"}))
    def test_editorial_summary_flags_uncited_numbers_on_a_line_with_citations(self):
        from scientific_review import citation_audit, numeric_trace
        from harness_citations import audit_indexed_draft
        draft = (
            "1. Đo được 74.736 năm. [S1] Đoạn khác ghi 12 kg; mẫu có 20 người [S2].\n"
            "Trích dẫn sau câu: 20 người. [S2] Không có số nào ở đây.\n"
            "Thiếu nguồn cho 12 kg;; [S2] kết quả ở ý kế là 20 người.\n"
            "Nêu 9 ngày [S9]; nêu 12 kg.\n"
        )
        sources = [("S1", "", "74.736 năm; 12 kg."), ("S2", "", "20 người.")]
        self.assertEqual(citation_audit(draft, sources)["warnings"], [
            {"line":1,"reasons":["numeric_clause_without_source_id"]},
            {"line":3,"reasons":["numeric_clause_without_source_id"]},
            {"line":4,"reasons":["unknown_source_id","numeric_clause_without_source_id"]},
        ])
        rows = numeric_trace(draft, sources)["items"]
        self.assertEqual([(x["value"], x["status"]) for x in rows if x["line"] == 3],
                         [("12", "no_cited_excerpt"), ("20", "literal_match")])

        # Harness uses opaque evidence labels instead of project S1/S2 labels.
        label = "[web-" + "a"*24 + "-1]"
        from harness_citations import REFERENCE
        self.assertIsNotNone(REFERENCE.fullmatch(label))
        audit = audit_indexed_draft("Đo được 74.736 năm " + label + ". Có thêm 12 kg.", {label})
        self.assertTrue(audit["has_matching_reference"])
        self.assertEqual(audit["warnings"], [{"line":1, "reasons":["numeric_clause_without_source_id"]}])

    def test_numeric_traces_detect_swapped_and_modified_values(self):
        from scientific_tools import context
        first = "Đà Nẵng: 101.112.656 người tại 01/04/2024."
        self.project["sources"] = [{"title":"A","text":first},
                                   {"title":"B","text":"Báo cáo 101,3 triệu người, tăng 20%."}]
        self.project["draft"] = (
            "# Năm 2024\nThời điểm: 101.112.656 người [S1].\n"
            "Gán nhầm: 101.112.656 người [S2].\n"
            "Sửa số: 101.112.657 người [S1].\n"
            "Không dẫn nguồn: 101,3 triệu người.\nTăng 20% [S2].\n"
            "Nhỏ hơn: 20 [S2]."
        )
        result = self.invoke("review")
        audit = result["numeric_trace"]
        self.assertEqual([(x["line"],x["status"]) for x in audit["items"]], [
            (2,"literal_match"), (3,"not_found_in_cited_excerpts"),
            (4,"not_found_in_cited_excerpts"), (5,"no_cited_excerpt"),
            (6,"literal_match"), (7,"numeric_context_requires_review")])
        self.assertEqual(audit["items"][-1]["context_warnings"], ["missing_explicit_percent_unit"])
        match = audit["items"][0]["matches"][0]
        self.assertEqual(first[match["start"]:match["end"]], match["text"])
        self.assertEqual(first[match["value_start"]:match["value_end"]], "101.112.656")
        self.assertTrue(result["requires_human_review"])
        self.assertNotIn("numeric_trace", context("atlas",self.project,{"revision":2,"operation":"review"}))
        self.project["draft"] = "Số 42 [S1].\n" * 100
        short = self.invoke("review")["numeric_trace"]
        self.assertTrue(short["truncated"])
        self.assertEqual(len(short["items"]),24)
    def test_numeric_trace_flags_different_unit_and_year_with_valid_citation(self):
        from hashlib import sha256
        source = "For 2024, estimated life expectancy was 74.736 years."
        self.project["sources"] = [{"title":"Unit test source", "text":source}]
        self.project["draft"] = "Năm 2025, tuổi thọ 74.736 ngày [S1]."
        result = self.invoke("review")
        self.assertEqual(result["citation_audit"]["warning_lines"], 0)
        self.assertTrue(result["requires_human_review"])
        trace = result["numeric_trace"]
        self.assertEqual(trace["status"], "manual_review_required")
        row = next(x for x in trace["items"] if x["value"] == "74.736")
        self.assertEqual(row["status"], "numeric_context_requires_review")
        self.assertEqual(row["context_warnings"],
                         ["different_explicit_unit", "different_nearby_explicit_year"])
        self.assertEqual((row["explicit_unit"],row["nearby_explicit_year"]), ("days", "2025"))
        match = row["matches"][0]
        self.assertEqual((match["source_id"],match["explicit_unit"],match["nearby_explicit_year"]),
                         ("S1", "years", "2024"))
        self.assertEqual(match["source_sha256"], sha256(source.encode()).hexdigest())
        self.assertEqual(source[match["start"]:match["end"]], match["text"])
        self.assertEqual(source[match["value_start"]:match["value_end"]], "74.736")

    def test_numeric_trace_warns_on_explicit_as_of_date_mismatch(self):
        source = "Dân số Việt Nam tại ngày 1/4/2024: 101112656 người."
        self.project["sources"] = [{"title": "Test excerpt", "text": source}]
        self.project["draft"] = "Tại thời điểm ngày 4/1/2024: 101112656 người [S1]."
        report = self.invoke("review")
        self.assertEqual(report["citation_audit"]["warning_lines"], 0)
        self.assertTrue(report["requires_human_review"])
        row = next(x for x in report["numeric_trace"]["items"] if x["value"] == "101112656")
        self.assertEqual(row["status"], "numeric_context_requires_review")
        self.assertEqual(row["context_warnings"], ["different_explicit_as_of_date"])
        self.assertEqual(row["explicit_as_of_date"], "2024-01-04")
        match, = row["matches"]
        self.assertEqual(match["explicit_as_of_date"], "2024-04-01")
        self.assertEqual(source[match["value_start"]:match["value_end"]], "101112656")

    def test_as_of_date_requires_two_unambiguous_local_cues(self):
        from scientific_review import numeric_trace
        source = "Tính đến ngày 1/4/2024: 101112656 người."
        examples = [
            ("As of 2024-04-01: 101112656 people [S1].", source),
            ("Tại ngày 01/04/2024: 101112656 người [S1].", source),
            ("As of 4/1/2024: 101112656 people [S1].", source),
            ("Tại ngày 31/4/2024: 101112656 người [S1].", source),
            ("Tại ngày 2/4/2024; 101112656 người [S1].", source),
            ("Tại ngày 2/4/2024 và tại ngày 3/4/2024: 101112656 người [S1].", source),
            ("Tại ngày 2/4/2024: 101112656 người [S1].", "Năm 2024: 101112656 người."),
            ("As of 2024-02-30: 101112656 people [S1].", source),
        ]
        for draft, snippet in examples:
            with self.subTest(draft=draft, snippet=snippet):
                row = next(x for x in numeric_trace(draft, [("S1", "", snippet)])["items"]
                           if x["value"] == "101112656")
                self.assertEqual(row["status"], "literal_match")
                self.assertNotIn("explicit_as_of_date", row)

    def test_numeric_trace_repeated_values_do_not_mask_a_warning(self):
        from scientific_review import numeric_trace
        sources = [("S1", "", "20 kg. 20 days."), ("S2", "", "20 kg.")]
        rows = numeric_trace("20 kg [S1] [S2]; 20 ngày [S1].", sources)["items"]
        self.assertEqual([row["status"] for row in rows], ["numeric_context_requires_review"]*2)
        self.assertEqual(rows[0]["matches"][0]["explicit_unit"], "days")
        self.assertEqual(rows[1]["matches"][0]["explicit_unit"], "kg")
        self.assertEqual([row["explicit_unit"] for row in rows], ["kg", "days"])

    def test_numeric_trace_does_not_borrow_a_citation_from_adjacent_claim(self):
        from scientific_review import numeric_trace
        draft = "1. Đo được 74.736 năm. [S1] Bài viết khác nêu 12 kg; mẫu có 20 người [S2]."
        sources = [("S1", "", "Giá trị 74.736 năm; 12 kg."),
                   ("S2", "", "Giá trị 20 người.")]
        rows = numeric_trace(draft, sources)["items"]
        self.assertEqual([(r["value"], r["status"]) for r in rows], [
            ("74.736", "literal_match"), ("12", "no_cited_excerpt"), ("20", "literal_match")])
        self.assertEqual([m["source_id"] for m in rows[0]["matches"]], ["S1"])
        self.assertEqual([m["source_id"] for m in rows[2]["matches"]], ["S2"])
        self.assertEqual([draft[r["column_start"]:r["column_end"]] for r in rows],
                         ["74.736", "12", "20"])

    def test_numeric_trace_limits_year_and_unit_comparison_to_explicit_context(self):
        from scientific_review import numeric_trace
        source = "In 2024. Tuổi thọ là 74.736 năm."
        rows = numeric_trace("Năm 2025, tuổi thọ là 74.736 years [S1].",
                             [("S1", "", source)])["items"]
        row = next(x for x in rows if x["value"] == "74.736")
        self.assertEqual(row["status"], "literal_match")
        self.assertNotIn("context_warnings", row)
        trace = numeric_trace("20 triệu người [S1].", [("S1", "", "20 people")])
        self.assertEqual(trace["items"][0]["context_warnings"], ["different_explicit_unit"])

    def test_review_distinguishes_adjusted_from_raw_p_values_without_changing_offsets(self):
        from hashlib import sha256
        cases = (
            ("Adjusted p-value ≤ 0.05.", "p-value ≤ 0.05 [S1].",
             "different_statistical_quantity", "adjusted_p_value", "p_value"),
            ("p = 0.05.", "P đã hiệu chỉnh = 0.05 [S1].",
             "different_statistical_quantity", "p_value", "adjusted_p_value"),
            ("p-value hiệu chỉnh <= 0.05.", "Adjusted p-value > 0.05 [S1].",
             "different_statistical_comparator", "adjusted_p_value", "adjusted_p_value"),
        )
        for source, draft, warning, source_quantity, draft_quantity in cases:
            with self.subTest(source=source, draft=draft):
                self.project.update(sources=[{"title": "Fixture", "text": source}], draft=draft)
                result = self.invoke("review")
                self.assertTrue(result["requires_human_review"])
                item, = result["numeric_trace"]["items"]
                self.assertEqual(item["status"], "numeric_context_requires_review")
                self.assertEqual(item["context_warnings"], [warning])
                self.assertEqual(item["statistical_qualifier"]["quantity"], draft_quantity)
                witness, = item["matches"]
                self.assertEqual(witness["statistical_qualifier"]["quantity"], source_quantity)
                self.assertEqual(witness["source_sha256"], sha256(source.encode()).hexdigest())
                self.assertEqual(source[witness["value_start"]:witness["value_end"]], "0.05")
                self.assertEqual(witness["text"], source[witness["start"]:witness["end"]])

        # Equivalent explicit operators and ordinary p-values remain literal
        # matches, never statistical validity or semantic verification.
        for source, draft in (
            ("Adjusted p <= 0.05.", "p-value hiệu chỉnh ≤ 0.05 [S1]."),
            ("p = 0.05.", "Unadjusted p-value = 0.05 [S1]."),
        ):
            self.project.update(sources=[{"title": "Fixture", "text": source}], draft=draft)
            result = self.invoke("review")
            self.assertTrue(result["requires_human_review"])
            item, = result["numeric_trace"]["items"]
            self.assertEqual(item["status"], "literal_match")
            self.assertNotIn("context_warnings", item)

    def test_review_flags_explicit_statistical_quantity_and_comparator_mismatches(self):
        from hashlib import sha256
        source = "Tham số p <= 0.05; cỡ mẫu = 25."
        draft = "Kết quả p > 0.05 [S1]; p-value = 25 [S1]."
        self.project.update(sources=[{"title": "Fixture", "text": source}], draft=draft)
        result = self.invoke("review")
        self.assertTrue(result["requires_human_review"])
        self.assertEqual(result["citation_audit"]["warning_lines"], 0)
        first, second = result["numeric_trace"]["items"]
        self.assertEqual(first["context_warnings"], ["different_statistical_comparator"])
        self.assertEqual(second["context_warnings"], ["different_statistical_quantity"])
        for row, expected_source, literal in [
            (first, {"quantity": "p_value", "comparator": "≤"}, "0.05"),
            (second, {"quantity": "sample_size", "comparator": "="}, "25"),
        ]:
            self.assertEqual(row["status"], "numeric_context_requires_review")
            self.assertEqual(draft[row["column_start"]:row["column_end"]], literal)
            witness = row["matches"][0]
            self.assertEqual(witness["statistical_qualifier"], expected_source)
            self.assertEqual(witness["source_sha256"], sha256(source.encode()).hexdigest())
            self.assertEqual(source[witness["value_start"]:witness["value_end"]], literal)

    def test_review_percentage_notation_preserves_witness_offsets_and_units(self):
        from hashlib import sha256
        cases = [
            ("20 %", "20 percent", "literal_match", None, "20"),
            ("20 phần trăm", "20%", "literal_match", None, "20%"),
            ("20%", "20 điểm phần trăm", "numeric_context_requires_review", "different_explicit_unit", "20"),
            ("20 điểm phần trăm", "20%", "numeric_context_requires_review", "different_explicit_unit", "20%"),
            ("20%", "20 people", "numeric_context_requires_review", "different_explicit_unit", "20"),
            ("20%", "20", "numeric_context_requires_review", "missing_explicit_percent_unit", "20"),
            ("20", "20%", "numeric_context_requires_review", "missing_explicit_percent_unit", "20%"),
            ("5%", "0.05", "not_found_in_cited_excerpts", None, None),
            ("2,5%", "2.5 percent", "not_found_in_cited_excerpts", None, None),
        ]
        for claim, witness, status, warning, literal in cases:
            with self.subTest(claim=claim, witness=witness):
                source = "Measured change: " + witness + "."
                draft = "Mức thay đổi là " + claim + " [S1]."
                self.project.update(sources=[{"title": "Fixture", "text": source}], draft=draft)
                result = self.invoke("review")
                self.assertTrue(result["requires_human_review"])
                self.assertEqual(result["citation_audit"]["warning_lines"], 0)
                row, = result["numeric_trace"]["items"]
                self.assertEqual(row["status"], status)
                self.assertEqual(row.get("context_warnings", []), [warning] if warning else [])
                self.assertTrue(claim.startswith(draft[row["column_start"]:row["column_end"]]))
                if literal is None:
                    self.assertEqual(row["matches"], [])
                    continue
                hit, = row["matches"]
                self.assertEqual(hit["source_sha256"], sha256(source.encode()).hexdigest())
                self.assertEqual(source[hit["value_start"]:hit["value_end"]], literal)
                self.assertEqual(source[hit["start"]:hit["end"]], hit["text"])

    def test_review_preserves_aliases_and_does_not_infer_implicit_qualifiers(self):
        from scientific_review import numeric_trace
        sources = [("S1", "", "p-value >= 0.05; n = 25; a bare 42")]
        draft = "p ≥ 0.05 [S1]; sample size = 25 [S1]; p = 42 [S1]."
        rows = numeric_trace(draft, sources)["items"]
        self.assertEqual([row["status"] for row in rows], ["literal_match"] * 3)
        self.assertTrue(all("context_warnings" not in row for row in rows))
        # A p suffix in another identifier is not a p-value.
        self.assertEqual(numeric_trace("p < 0.05 [S1]", [("S1", "", "step > 0.05")])
                         ["items"][0]["status"], "literal_match")

    def test_unknown_operation(self):
        with self.assertRaises(EngineProblem):
            self.invoke("shell")

    def test_docx_export_bytes_and_receipt_do_not_depend_on_wall_clock(self):
        import base64
        import hashlib
        import io
        import zipfile

        self.project["draft"] = "Tiếng Việt\tSố liệu [S1].\r\nDòng thứ hai.\n"
        with patch("zipfile.time.time", return_value=1700000000):
            first = self.invoke("publication", format="docx")
        with patch("zipfile.time.time", return_value=1800000000):
            second = self.invoke("publication", format="docx")
            self.project["draft"] += "Sửa bản thảo."
            changed = self.invoke("publication", format="docx")
        self.assertEqual(first, second)
        self.assertNotEqual(first["sha256"], changed["sha256"])
        raw = base64.b64decode(first["content_base64"])
        self.assertEqual(first["sha256"], hashlib.sha256(raw).hexdigest())
        with zipfile.ZipFile(io.BytesIO(raw)) as doc:
            self.assertIsNone(doc.testzip())
            self.assertEqual({p.compress_type for p in doc.infolist()}, {zipfile.ZIP_DEFLATED})

    def test_docx_export_preserves_manuscript_text_and_whitespace(self):
        import base64
        import hashlib
        import io
        import zipfile
        from xml.etree import ElementTree

        self.project["draft"] = (
            "  Bản thảo [S1]\tDOI: 10.1234/demo & <nguồn>  \r\n\r\n"
            "Giữ\u2028dòng\u0085này\r\tMục [S2]\t\t\n\n"
        )
        result = self.invoke("publication", format="docx")
        raw = base64.b64decode(result["content_base64"], validate=True)
        self.assertEqual(result["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertFalse(result["network_used"])
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            root = ElementTree.fromstring(archive.read("word/document.xml"))
        w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        texts = []
        for paragraph in root.findall(f"{w}body/{w}p"):
            parts = []
            for child in paragraph.findall(f"{w}r/*"):
                if child.tag == w + "tab":
                    parts.append("\t")
                else:
                    self.assertEqual(child.tag, w + "t")
                    self.assertEqual(child.get("{http://www.w3.org/XML/1998/namespace}space"), "preserve")
                    self.assertNotIn("\t", child.text or "")
                    parts.append(child.text or "")
            texts.append("".join(parts))
        self.assertEqual(texts, [
            "  Bản thảo [S1]\tDOI: 10.1234/demo & <nguồn>  ", "",
            "Giữ\u2028dòng\u0085này", "\tMục [S2]\t\t", "", "",
        ])

    def test_latex_export_preserves_line_boundaries_in_compiled_draft(self):
        import base64
        import hashlib

        self.project["draft"] = "Cỡ mẫu [S1].\r\nDòng thứ hai 5%.\r\n\r\nĐoạn kết.\r"
        result = self.invoke("publication", format="latex")
        raw = base64.b64decode(result["content_base64"], validate=True)
        self.assertEqual(result["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertFalse(result["network_used"])
        body = raw.decode().split(r"\begin{document}", 1)[1].split(r"\end{document}", 1)[0]
        self.assertEqual(body.strip().splitlines(), [
            r"Cỡ mẫu [S1].\par",
            r"Dòng thứ hai 5\%.\par",
            r"\vspace{\baselineskip}",
            r"Đoạn kết.\par",
        ])

    def test_latex_plain_draft_keeps_indentation_and_field_separation(self):
        import base64

        self.project["draft"] = "  Nhóm [S1]  n = 25\tTỷ lệ 5%.\nDòng kế."
        result = self.invoke("publication", format="latex")
        tex = base64.b64decode(result["content_base64"], validate=True).decode()
        body = tex.split(r"\begin{document}", 1)[1].split(r"\end{document}", 1)[0]
        self.assertEqual(body.strip().splitlines(), [
            r"\hspace*{2\fontdimen2\font}Nhóm [S1]\hspace*{2\fontdimen2\font}n = 25"
            r"\hspace*{4\fontdimen2\font}Tỷ lệ 5\%.\par",
            r"Dòng kế.\par",
        ])
        self.assertFalse(result["network_used"])

    def test_latex_disables_typographic_replacements_for_literal_manuscripts(self):
        import base64

        draft = "Dữ liệu: 74--75. \"Trích dẫn\" `` '' [S1], DOI: 10.1234/a--b; & 5%."
        self.project["draft"] = draft
        result = self.invoke("publication", format="latex")
        tex = base64.b64decode(result["content_base64"], validate=True).decode()
        preamble, body = tex.split(r"\begin{document}", 1)
        self.assertIn(r"\defaultfontfeatures[\rmfamily]{}", preamble)
        self.assertIn(r"\setmainfont{Latin Modern Roman}", preamble)
        self.assertIn(draft.replace("&", r"\&").replace("%", r"\%") + r"\par", body)
        self.assertFalse(result["network_used"])

    def test_pearson_and_regression_keep_small_spreads_at_large_offsets(self):
        base = 10**16
        # Exact centered moments: Sxx=8, Syy=8/3, Sxy=4. The
        # unshifted regression intercept is base/2 + 1/3.
        x, y = [base, base + 2, base + 4], [base, base + 2, base + 2]
        for method in ("pearson", "linear_regression"):
            for convert in (int, float):
                with self.subTest(method=method, input_type=convert.__name__):
                    result = self.invoke("statistics", method=method,
                                         values=list(map(convert, x)), paired_values=list(map(convert, y)))
                    self.assertAlmostEqual(result["pearson_r"], (3/4)**0.5, places=15)
                    self.assertFalse(result["network_used"])
                    if method == "linear_regression":
                        self.assertEqual(result["slope"], 0.5)
                        self.assertEqual(result["intercept"], 5e15)
                        self.assertAlmostEqual(result["r_squared"], 0.75, places=15)
        # This line has slope 1 and a small nonzero original intercept,
        # despite the huge coordinates.
        fit = self.invoke("statistics", method="linear_regression",
                          values=x, paired_values=[value + 2 for value in x])
        self.assertEqual((fit["slope"], fit["intercept"], fit["r_squared"]), (1, 2, 1))

    def test_pearson_and_regression_are_stable_across_extreme_scales(self):
        from math import ldexp

        # Centered moments: Sxx=8, Syy=8/3, Sxy=4 before scaling.
        for x_exp, y_exp in ((260, 260), (-600, -600), (-600, 0), (0, -600), (0, 0)):
            for direction in (-1, 1):
                x = [ldexp(v, x_exp) for v in (2, 4, 6)]
                y = [direction * ldexp(v, y_exp) for v in (4, 6, 6)]
                for method in ("pearson", "linear_regression"):
                    with self.subTest(method=method, x_exp=x_exp, y_exp=y_exp, direction=direction):
                        result = self.invoke("statistics", method=method, values=x, paired_values=y)
                        self.assertAlmostEqual(result["pearson_r"], direction * (3/4)**0.5, places=15)
                        self.assertFalse(result["network_used"])
                        if method == "linear_regression":
                            self.assertAlmostEqual(ldexp(result["slope"], x_exp-y_exp), direction/2, places=15)
                            self.assertAlmostEqual(ldexp(result["intercept"], -y_exp), direction*10/3, places=14)
                            self.assertAlmostEqual(result["r_squared"], .75, places=15)

    def test_pearson_keeps_small_correlation_when_its_square_underflows(self):
        base, delta = 10**16, 2.0**-560
        result = self.invoke("statistics", method="linear_regression",
                             values=[base, base + 2, base + 4, base + 6],
                             paired_values=[0, 1, 1, delta])
        self.assertAlmostEqual(result["pearson_r"] / delta, 3 / 20**0.5, places=15)
        self.assertEqual(result["r_squared"], 0.0)  # Not representable as a float.

    def test_advanced_statistics_and_exports(self):
        import base64,io,zipfile
        self.assertEqual(self.invoke("statistics",method="paired_sign",values=[1,2,3,4],paired_values=[2,3,4,5])["p_value"],0.125)
        self.assertAlmostEqual(self.invoke("statistics",method="linear_regression",values=[1,2,3],paired_values=[3,5,7])["slope"],2)
        doc=self.invoke("publication",format="docx")
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(doc["content_base64"]))) as z:
            self.assertIn(b"AI improved scores",z.read("word/document.xml"))
        latex=base64.b64decode(self.invoke("publication",format="latex")["content_base64"]).decode()
        self.assertIn(r"\# Methods",latex)
        with self.assertRaises(EngineProblem):self.invoke("evidence",pdf_base64="invalid")
    def test_doaj_defaults_off_without_touching_network(self):
        with patch.dict("os.environ",{},clear=True),patch("scientific_runtime.registry") as network:
            with self.assertRaises(EngineProblem) as error:
                self.invoke("search",registry="doaj",query="wind energy",approved_public_value="wind energy")
            self.assertEqual(error.exception.status,503)
            network.assert_not_called()

    @patch.dict("os.environ",{"OFFICE_SCIENTIFIC_DOAJ_ENABLED":"1"})
    def test_doaj_only_sends_approved_title_phrase_to_fixed_registry(self):
        from urllib.parse import unquote
        query = "năng lượng / (gió)"
        article = {"bibjson": {
            "title": "Wind power", "year": "2024", "author": [{"name": "Test Author"}],
            "journal": {"title": "Test Journal"},
            "identifier": [{"type": "DOI", "id": "https://doi.org/10.1234/one"}],
            "link": [{"url": "https://example.org/not-fetched"}],
        }}
        def request(path, **kw):
            self.assertEqual(kw, {"service":"doaj"})
            self.assertEqual(path.count("/"), 1)
            self.assertEqual(unquote(path), '/bibjson.title:"năng lượng / (gió)"?pageSize=3')
            return {"results":[article, {"bibjson":{"title":"no DOI"}}, {"bibjson":None}]}, "a"*64
        with patch("scientific_runtime.registry", side_effect=request) as registry:
            result = self.invoke("search",registry="doaj",query=query,approved_public_value=query,limit=3)
        registry.assert_called_once()
        self.assertTrue(result["network_used"])
        self.assertEqual(result["registry"],"doaj")
        self.assertEqual(result["response_sha256"],"a"*64)
        self.assertEqual(result["records"],[{
            "doi":"10.1234/one","title":"Wind power","url":"https://doi.org/10.1234/one",
            "authors":["Test Author"],"year":2024,"journal":"Test Journal","verification":"registry_metadata_only",
        }])

    @patch.dict("os.environ",{"OFFICE_SCIENTIFIC_DOAJ_ENABLED":"1"})
    def test_doaj_does_not_retry_or_fallback(self):
        with patch("scientific_runtime.registry",side_effect=EngineProblem(429,"limited")) as registry:
            with self.assertRaises(EngineProblem) as caught:
                self.invoke("search",registry="doaj",query="wind",approved_public_value="wind")
        self.assertEqual(caught.exception.status,429)
        registry.assert_called_once()

    @patch.dict("os.environ",{"OFFICE_SCIENTIFIC_DOAJ_ENABLED":"1"})
    def test_doaj_rejects_unapproved_query_or_query_syntax_before_network(self):
        with patch("scientific_runtime.registry") as registry:
            for query, approved in [("wind", "solar"), ('wind" OR title:solar', 'wind" OR title:solar'),
                                    ("wind\nsolar","wind\nsolar"), ("wind","wind ")]:
                with self.assertRaises(EngineProblem):
                    self.invoke("search",registry="doaj",query=query,approved_public_value=approved)
        registry.assert_not_called()

    def test_openalex_opt_in(self):
        with patch.dict("os.environ",{},clear=True),patch("scientific_runtime.registry") as registry:
            with self.assertRaises(EngineProblem):self.invoke("search",registry="openalex",query="AI",approved_public_value="AI")
            registry.assert_not_called()
        with patch.dict("os.environ",{"OFFICE_OPENALEX_ENABLED":"1","OFFICE_OPENALEX_KEY":"test-key"}),patch("scientific_runtime.registry",return_value=({"results":[{"doi":"https://doi.org/10.1234/test","title":"Study","publication_year":2025,"is_retracted":False}]},"a"*64)):
            r=self.invoke("search",registry="openalex",query="AI",approved_public_value="AI")
            self.assertEqual(r["records"][0]["year"],2025)
            self.assertNotIn("test-key",str(r))
    def test_t_tests_preserve_near_one_probability(self):
        # Independent SciPy ttest_rel and ttest_ind(equal_var=False) fixtures.
        values = [0.0, 0.0, 0.0, 0.0]
        cases = [
            ([-1.0, 1.0, -2.0, 2.0], 1.0),
            ([-1.0, 1.0, -2.0, 2.00000001], 0.9999999979868315),
            ([-1.0, 1.0, -2.0, 1.99999999], 0.9999999979868315),
        ]
        for method in ("paired_t", "welch_t"):
            for paired, expected in cases:
                with self.subTest(method=method, paired=paired):
                    result = self.invoke("statistics", method=method, values=values,
                                         paired_values=paired)
                    self.assertAlmostEqual(result["p_value"], expected, places=14)
                    self.assertFalse(result["network_used"])
                    if expected < 1:
                        self.assertLess(result["p_value"], 1)

    def test_saved_near_one_t_test_mismatch_is_read_only(self):
        from scientific_factory import reconcile_statistics

        parameters = {"method": "paired_t", "values": [0, 0, 0, 0],
                      "paired_values": [-1, 1, -2, 2.00000001]}
        current = self.invoke("statistics", **parameters)
        saved = {**current, "p_value": 1.0}
        node = {"task_id": "stats", "kind": "tool", "tool": "statistics",
                "state": "completed", "version": 1, "input": {"parameters": parameters},
                "result": {"schema": "office.harness-result.v1",
                           "provider_outcome": "completed", "scientific": saved}}
        workflow = {"project_revision": self.project["revision"], "nodes": [node]}
        draft = {"input": {"deps": ["stats"]}}
        check = reconcile_statistics(workflow, draft)
        self.assertEqual(check["status"], "FAIL")
        self.assertEqual(check["receipt"]["differing_fields"], ["p_value"])
        self.assertEqual(node["result"]["scientific"]["p_value"], 1.0)
        self.assertEqual(node["version"], 1)

    def test_inference_reference_values(self):
        cases=[
          ("paired_t",{"values":[1,2,3,4,5],"paired_values":[2,4,4,5,8]},0.016130089900092546),
          ("welch_t",{"values":[1,2,3,4,5],"paired_values":[3,5,7,9]},0.10008380903500758),
          ("anova",{"groups":[[1,2,3],[2,3,4],[5,6,7]]},0.006591796875),
          ("chi_square",{"groups":[[10,20],[20,10]]},0.009823274507519235)]
        for method,params,expected in cases:
            with self.subTest(method=method):
                self.assertAlmostEqual(self.invoke("statistics",method=method,**params)["p_value"],expected,places=11)
        with self.assertRaises(EngineProblem):self.invoke("statistics",method="chi_square",groups=[[1,1],[1,1]])
    def test_pdf_export_has_stable_bytes_and_no_real_export_timestamp(self):
        import base64
        import hashlib
        import io
        from datetime import datetime, timezone
        from fpdf import FPDF
        from pypdf import PdfReader

        init = FPDF.__init__
        instant = datetime(2026, 1, 1, tzinfo=timezone.utc)

        def initialize_at_clock(pdf, *args, **kwargs):
            init(pdf, *args, **kwargs)
            pdf.set_creation_date(instant)

        draft = "# Methods\nTiếng Việt [S1].\nCỡ mẫu là 42."
        self.project["draft"] = draft
        with patch.object(FPDF, "__init__", initialize_at_clock):
            first = self.invoke("publication", format="pdf")
            instant = datetime(2026, 12, 31, tzinfo=timezone.utc)
            second = self.invoke("publication", format="pdf")
            self.project["draft"] = draft.replace("42", "43")
            changed = self.invoke("publication", format="pdf")
        self.assertEqual(first, second)
        self.assertNotEqual(first["sha256"], changed["sha256"])
        self.assertFalse(first["network_used"])
        raw = base64.b64decode(first["content_base64"], validate=True)
        self.assertEqual(first["sha256"], hashlib.sha256(raw).hexdigest())
        document = PdfReader(io.BytesIO(raw), strict=True)
        self.assertIn("not the export date", document.metadata.subject)
        self.assertEqual(document.metadata.creation_date, datetime(1980, 1, 1, tzinfo=timezone.utc))
        self.assertEqual(len(document.pages), 1)
        text = document.pages[0].extract_text()
        for line in ("Methods", "Tiếng Việt [S1].", "Cỡ mẫu là 42."):
            self.assertIn(line, text)

    def test_pdf_export_real_bytes(self):
        import base64,io
        from pypdf import PdfReader
        from fontTools.ttLib import TTFont
        from pathlib import Path
        draft=self.project["draft"]
        with TTFont(Path(__file__).with_name("public")/"fonts"/"studio-sans-400.woff2") as font:
            if all(ord(c) in font.getBestCmap() for c in "Tiếng Việt"):
                draft+="\nTiếng Việt"
        self.project["draft"]=draft
        raw=base64.b64decode(self.invoke("publication",format="pdf")["content_base64"])
        self.assertTrue(raw.startswith(b"%PDF-"))
        text=" ".join(page.extract_text() for page in PdfReader(io.BytesIO(raw)).pages)
        self.assertIn("AI improved scores",text)
        if "Tiếng Việt" in draft:self.assertIn("Tiếng Việt",text)
    def test_records_and_historical_context(self):
        import scientific_records as rec
        from scientific_tools import context
        request={"operation":"statistics","parameters":{"values":[1,2,3]},"retain":True}
        rec.before_run(self.project,request)
        rows,record=rec.append(self.project,request,run(self.project,request))
        self.project["scientific_records"]=rows
        self.assertEqual(rec.preserve(self.project,{})["scientific_records"],rows)
        spec={"id":"fixture","revision":2,"operation":"record","record_id":record["record_id"]}
        self.assertIn('"mean":2',context("leo",self.project,spec))
        with self.assertRaises(EngineProblem):context("sofia",self.project,spec)
        self.assertEqual(rec.remove(self.project,record["record_id"]),[])
    def test_real_small_pdf_worker(self):
        import base64,os
        if os.name!="posix":self.skipTest("POSIX worker only")
        stream=b"BT /F1 12 Tf 10 50 Td (Scientific evidence) Tj ET"
        objects=[b"<< /Type /Catalog /Pages 2 0 R >>",b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 100] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",b"<< /Length "+str(len(stream)).encode()+b" >>\nstream\n"+stream+b"\nendstream"]
        raw=b"%PDF-1.4\n";offsets=[0]
        for i,obj in enumerate(objects,1):
            offsets.append(len(raw));raw+=f"{i} 0 obj\n".encode()+obj+b"\nendobj\n"
        start=len(raw);raw+=b"xref\n0 6\n0000000000 65535 f \n"
        for off in offsets[1:]:raw+=f"{off:010d} 00000 n \n".encode()
        raw+=f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
        import subprocess
        actual_run = subprocess.run
        def simulate_host(command, **kwargs):
            self.assertIn("-I", command)
            self.assertNotIn("PYTHONPATH", kwargs["env"])
            # No standard site packages; only the explicit dependency path works.
            return actual_run([command[0], "-S", *command[1:]], **kwargs)
        with patch("scientific_formats.subprocess.run", side_effect=simulate_host):
            result=self.invoke("evidence",pdf_base64=base64.b64encode(raw).decode())
        self.assertIn("Scientific evidence",result["pages"][0]["text"])
        self.assertEqual(result["pages"][0]["page"],1)
    def test_image_only_vietnamese_pdf_ocr(self):
        import base64, io, os
        from pathlib import Path
        from fontTools.ttLib import TTFont
        from PIL import Image, ImageDraw, ImageFont
        if os.name!="posix":
            self.skipTest("POSIX worker only")
        fonts=Path(__file__).with_name("public")/"fonts"
        true_type=io.BytesIO()
        with TTFont(fonts/"studio-sans-400.woff2") as font:
            font.flavor=None
            font.save(true_type)
        true_type.seek(0)
        content="Dân số Việt Nam năm 2024\nDân số: 101.112.656 người\nĐà Nẵng, tháng tư"
        with Image.new("RGB",(1450,1500),"white") as image:
            ImageDraw.Draw(image).multiline_text((90,150),content,
                font=ImageFont.truetype(true_type,46),fill="black",spacing=35)
            pdf=io.BytesIO()
            image.save(pdf,"PDF",resolution=150,save_all=True,append_images=[image]*4)
        encoded=base64.b64encode(pdf.getvalue()).decode()
        with self.assertRaises(EngineProblem) as input_error:
            self.invoke("evidence",pdf_base64=encoded)
        self.assertEqual(input_error.exception.status,422)
        report=self.invoke("evidence",pdf_base64=encoded,pdf_ocr=True)
        self.assertEqual((report["language"],report["extraction_method"],report["last_page"],report["next_page"]),("vie","ocr",4,5))
        self.assertFalse(report["network_used"])
        self.assertEqual([x["page"] for x in report["pages"]],[1,2,3,4])
        self.assertIn("Dân số: 101.112.656 người",report["pages"][0]["text"])
        self.assertIn("Đà Nẵng",report["pages"][0]["text"])
        final=self.invoke("evidence",pdf_base64=encoded,pdf_ocr=True,ocr_page_start=5)
        self.assertEqual([x["page"] for x in final["pages"]],[5])
        self.assertIsNone(final["next_page"])
        with self.assertRaises(EngineProblem):
            self.invoke("evidence",pdf_base64=encoded,pdf_ocr=True,ocr_page_start=6)
    def test_image_only_pdf_ocr_continues_past_empty_batch(self):
        import base64, hashlib, io, os
        from PIL import Image, ImageDraw, ImageFont
        if os.name != "posix":
            self.skipTest("POSIX worker only")
        pdf = io.BytesIO()
        with Image.new("RGB", (1000, 1200), "white") as blank, blank.copy() as text:
            ImageDraw.Draw(text).text((80, 100), "Kết quả: 24 người",
                                      font=ImageFont.load_default(size=54), fill="black")
            blank.save(pdf, "PDF", resolution=130, save_all=True,
                       append_images=[blank] * 3 + [text] + [blank] * 4)
        raw = pdf.getvalue()
        encoded = base64.b64encode(raw).decode()
        def ocr(start):
            return self.invoke("evidence", pdf_base64=encoded, pdf_ocr=True, ocr_page_start=start)

        first = ocr(1)
        self.assertEqual((first["first_page"], first["last_page"], first["next_page"]), (1, 4, 5))
        self.assertEqual(first["pages"], [])
        self.assertEqual(first["source_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertFalse(first["network_used"])
        self.assertEqual(first["ai_tokens"], 0)
        middle = ocr(first["next_page"])
        self.assertEqual((middle["first_page"], middle["last_page"], middle["next_page"]), (5, 8, 9))
        self.assertEqual([x["page"] for x in middle["pages"]], [5])
        self.assertIn("24", middle["pages"][0]["text"])
        end = ocr(middle["next_page"])
        self.assertEqual((end["first_page"], end["last_page"], end["next_page"]), (9, 9, None))
        self.assertEqual(end["pages"], [])
        with self.assertRaises(EngineProblem) as error:
            ocr(10)
        self.assertEqual(error.exception.status, 422)

    def test_role_context_permissions(self):
        from scientific_tools import context,ROLE_TOOLS
        self.assertEqual(len(ROLE_TOOLS),12)
        spec={"id":"fixture","revision":2,"operation":"evidence","query":"AI"}
        self.assertIn("AI improved scores",context("sofia",self.project,spec))
        with self.assertRaises(EngineProblem):context("iris",self.project,spec)
        with self.assertRaises(EngineProblem):context("sofia",self.project,{**spec,"revision":3})

if __name__=="__main__":
    unittest.main()
