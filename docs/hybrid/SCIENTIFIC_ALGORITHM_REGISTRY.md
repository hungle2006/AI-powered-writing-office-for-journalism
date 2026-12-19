# Scientific algorithm registry — statistics increment

Baseline: 7a499e1cb98fc05ac37e2cdce0e19532bf8ee217. The existing Statistical Engine is the only execution entrypoint. No new package, server, model call, schema migration, or paid resource.

| Algorithm | Method | Implementation | Input and scope |
|---|---|---|---|
| Spearman | spearman | scientific_stats.additional_statistics / average_ranks | >=3 nonconstant paired observations, ties averaged, descriptive rho only |
| Fisher exact | fisher_exact | scientific_stats.fisher_exact | 2×2 integer counts, positive margins, total <=1000; two-sided probability ordering |
| Cohen d | cohen_d | scientific_stats.additional_statistics | independent groups, pooled sample SD, effect y−x; no small-sample correction |
| Holm | holm | scientific_stats.adjust_p_values | complete family of 1–1000 p-values; original order; FWER |
| Benjamini–Hochberg | benjamini_hochberg | scientific_stats.adjust_p_values | complete family of 1–1000 p-values; original order; FDR under independence or appropriate positive dependence |
| Mann–Whitney U | mann_whitney_u | scientific_stats.mann_whitney_u | independent groups, at most 24 observations and 20,000 distinct index allocations; exact two-sided p with tied midranks |
| Wilcoxon signed-rank | wilcoxon_signed_rank | scientific_stats.wilcoxon_signed_rank | exact two-sided, paired; at most 100 pairs, 2–14 nonzero differences |
| Kruskal–Wallis | kruskal_wallis | scientific_inference.kruskal_wallis | 3–10 independent groups, at least five observations per group and up to 3,000 pooled; tie-adjusted H, chi-square approximation |
| Levene (median) | levene_median | scientific_inference.levene_median | 2–10 independent groups, at least three observations per group, up to 3,000 pooled; omnibus F test for spread |

Existing methods are retained: descriptive, paired sign, Pearson, linear regression, paired t, Welch t, ANOVA, chi-square. Cloud and Harness expose explicit method selection; Harness accepts the established paired_values input rather than requiring an unrelated field. The role context compiler preserves Kruskal–Wallis aggregate output and the existing Wilcoxon W, rank sums and pair counts, without raw sample values. All calculations are candidate results subject to scientific review. No algorithm chooses a study design or a test automatically. No output token budget is changed.

For paired and Welch t tests, when the test statistic is near zero, the
complementary incomplete-beta form uses a small argument instead of rounding
an argument near one. The far-tail calculation and output schema are unchanged.
Older saved outputs are not rewritten; offline replay can flag a numerical
difference for review. Reference: [SciPy paired t test](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ttest_rel.html)
and [SciPy independent Welch t test](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ttest_ind.html).

Tests: fixed numerical reference cases, ties, zero cells, invalid/degenerate input, bounded samples, exact-approved Harness execution and context preservation. CI results and live deployment must be checked separately.

Not implemented in this increment: normality testing, logistic regression, bootstrap, meta-analysis, other retrieval algorithms and targeted revision. Existing BM25/validation/coordination functionality should not be duplicated. Require justified use cases, numerical references and existing approval contracts for further additions.

Mann–Whitney reports U for the first group and uses twice the smaller inclusive permutation tail (capped at 1). Identical values retain separate observation indices. It tests under independent exchangeability and by itself does not test medians or show causality. There is no asymptotic fallback. See the [SciPy Mann–Whitney reference](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.mannwhitneyu.html) and [exact independent permutation convention](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.permutation_test.html).

Wilcoxon signed-rank uses the second value minus the first at each index. It conditions on the nonzero magnitudes, uses midranks for ties, and excludes zero differences. The test assumes independent pairs and a symmetric difference distribution under the null. Paired differences use the decimal representation of parsed inputs to avoid spurious binary subtraction ties; do not substitute approximate p-values. See the [SciPy signed-rank reference](https://docs.scipy.org/doc/scipy-1.17.0/reference/generated/scipy.stats.wilcoxon.html).

Kruskal–Wallis is selected explicitly on the same Statistics surfaces. It uses
pooled midranks and adjusts H for ties before evaluating the chi-square
survival function with \(k-1\) degrees of freedom. All-identical, missing and
invalid observations are refused, not silently omitted. Equal-shaped
distributions are needed for a median interpretation. The omnibus test does
not identify which groups differ or prove an experimental design. No post-hoc,
exact small-sample, or automatic fallback is performed. See the
[NIST handbook](https://www.itl.nist.gov/div898/handbook/prc/section4/prc41.htm)
and [SciPy reference and approximation guidance](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.kruskal.html).


Median-centered Levene (Brown–Forsythe) applies the same one-way F calculation
to absolute deviations from each group's median. Undefined zero-variation
deviations are refused rather than reported as an infinite test statistic.
The work is bounded by sorting group medians, at most O(N log N) time and O(N)
storage. A large p-value does not establish equal variances; no automatic
model or test selection follows. Reference: [NIST](https://www.itl.nist.gov/div898/handbook/eda/section3/eda35a.htm)
and [SciPy](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.levene.html).

### Welch and pooled Cohen’s d at extreme input scales

For very small or large within-group variation, normalize the two independent
samples in the same power-of-two unit before evaluating the affected variance
formulas. Retain each group's original offset when comparing means. Welch's
statistic and degrees of freedom and the standardized effect are unitless;
the reported difference and pooled deviation stay in the original units.
Truly constant groups and unrepresentable results do not acquire a result.
The ordinary calculation path, explicit method choice and printed assumptions
are unchanged.

Offline comparison on the same synthetic samples in safe reference units:
SciPy 1.17.0 Welch and NumPy 2.3.5 pooled-variance references matched 1,200
extreme-scale calls. Largest absolute differences were 1.78e−15 for t,
7.11e−15 for degrees of freedom, 3.22e−15 for p, and 4.45e−16 for d.
A separate 240-call normal-scale comparison was byte-identical to the prior
release. This is not validation of a real dataset or of statistical assumptions.
