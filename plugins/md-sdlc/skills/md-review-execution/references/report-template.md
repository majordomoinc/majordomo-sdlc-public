# Review Report: Execution (Cross-Cutting)

**Repository**: [path or name of the repository being evaluated]

**Reviewed Artifacts**: [paths to spec.md, plan.md, the unit test case list,
the implementation summary, and the final test execution report, as
resolved during Artifact Discovery]

**Rubric**: `references/rubric.yaml` (rubric_name: Execution Quality)

**Date**: [DATE]

**Review Skill**: `md-review-execution`

**Status**: [COMPLETED | NOT AVAILABLE]

<!--
If Status is NOT AVAILABLE, stop here and fill in only the "Artifact Not
Available" section below — do not fill in Executive Summary or Engineering
Metrics, and do not invent scores for a criterion you could not actually
evaluate.
-->

## Artifact Not Available

**Missing**: [which required artifact(s) could not be located]

**Reason this review could not proceed**: [explanation — this review is
cross-cutting and requires all five upstream artifacts together; it cannot
partially run on a subset of them]

<!-- Everything below this line applies only when Status is COMPLETED. -->

## Executive Summary

**Overall Engineering Assessment**: [2-4 sentence summary of the review]

**Overall Strengths**:

- [Cross-cutting strength observed across metrics]

**Overall Weaknesses**:

- [Cross-cutting weakness observed across metrics]

**High Priority Recommendations**:

- [Most actionable, highest-impact recommendation]

> This report intentionally contains no overall/aggregate score. Each metric
> below is scored independently on the rubric's 1-5 scale. Combining these
> into a single weighted result is a deliberate design choice left to
> whatever process consumes this report — it is not computed here. See this
> package's top-level README for why.

## Engineering Metrics

<!-- Repeat this block once per rubric criterion, in rubric order. -->

### [Metric Name] — Weight [W] — Score [1-5]

**Observations**:

- [Detailed engineering observation: what was found, why it matters, the
  engineering implication]

**Evidence**:

- [Concise, objective, traceable fact backing an observation above, e.g.
  "FR-003 has no corresponding task in plan.md", "spec.md calls the entity
  `WeatherAlert`, the implementation summary calls it `SevereAlert`",
  "coverage 84% ≥ 80% threshold"]

<!-- end repeat -->
