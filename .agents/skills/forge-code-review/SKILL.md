---
name: forge-code-review
description: Review, correct, and validate Forge implementations against approved requirements, architecture, and coding standards before human code review.
---

# Forge Code Review

Use this skill when the developer explicitly requests code review of a Forge implementation, refactor, bug fix, or milestone. This is a corrective quality-control pass after implementation, before human review. Read and enforce [Forge Coding Standards](../forge-coding-standards/SKILL.md) in full; it is the authoritative source for code style and readability. Explicit invocation authorizes confirmed corrections within the approved implementation scope, without intermediate approval. It does not authorize a new feature, milestone, commit, or push.

## Establish the review context

1. Read the approved requirements and relevant `AGENTS.md` and `FORGE.md` sections. Identify the intended behavior, acceptance criteria, and scope; seek missing requirements rather than guessing.
2. Inspect Git status and relevant staged, unstaged, and untracked changes. Read affected source, tests, callers, and dependencies, including unchanged code needed to understand execution paths.
3. Separate issues introduced by the reviewed implementation from pre-existing issues and unrelated developer changes. Preserve all unrelated work.
4. Review the implementation independently of the original implementation rationale. Do not assume that previously generated code is correct simply because the agent implemented it or its tests pass.

## Inspect the implementation

- **Correctness:** Trace business logic, validation, control flow, state transitions, boundaries, and failure paths against approved requirements. Check for omissions, incorrect assumptions, unintended behavior, and regressions.
- **Architecture:** Check Forge's feature boundaries, dependency direction, responsibilities, provider independence, and human approval gates. Flag avoidable coupling, abstractions, layers, and work outside the approved milestone. Apply SOLID, DRY, KISS, and YAGNI in context.
- **Coding standards:** Apply the linked skill to naming, contextual variables, class and function responsibilities, module layout, constants, types, validation, errors, docstrings, guard clauses, and vertical spacing. Inspect project-specific rules directly; passing Ruff is insufficient.
- **Security and reliability:** Check trust boundaries, sensitive information, filesystem and persistence safety, exceptions, recovery, data integrity, unsafe mutation, and side effects. Check concurrency and atomicity where relevant. Ensure failures are explicit and safeguards remain intact.
- **Performance and maintainability:** Look for unnecessary computation, copying, repeated validation or I/O, duplicate logic, dependencies, complexity, and deep nesting. Require a concrete path or evidence for performance concerns; do not trade readability for speculative gains.
- **Tests:** Inspect meaningful success, failure, and regression coverage. Correct ineffective assertions and add focused tests for critical gaps. Do not weaken tests to pass or add exhaustive matrices. Passing tests do not prove correctness.
- **Scope and compatibility:** Identify unrelated changes, unauthorized dependencies, and future-milestone work. Preserve public contracts, persistence formats, stable identifiers, and approval semantics unless a change was explicitly approved.

## Correct confirmed issues

Correct clear, in-scope functional bugs, standards violations, naming and documentation gaps, readability problems, unnecessary complexity or duplication, validation and exception defects, unambiguous security or reliability defects, missing essential regression tests, and broken imports, callers, or references. Update affected tests when necessary. Do not request intermediate approval for these corrections.

Do not automatically make changes that require new or ambiguous business requirements, architectural redesign, new dependencies, breaking public contracts, persistence schema changes, changes to established security or approval policy, significant unrelated refactoring, or work outside the approved milestone. Report these for developer review. When intended behavior is uncertain, do not guess.

Review the corrected code and complete diff, validate, and address any remaining confirmed in-scope issues. Revalidate affected behavior. Stop when those issues are resolved and checks pass, or when further progress requires developer input or out-of-scope changes; report pre-existing validation failures separately. Avoid endless cycles of subjective refactoring.

## Record findings

Classify confirmed findings by impact and likelihood: **Critical** for severe security vulnerabilities, data loss, or fundamental failure; **High** for broken critical behavior, contracts, or approval gates; **Medium** for meaningful correctness, reliability, performance, or maintainability risk; **Low** for minor readability, documentation, or standards violations.

For each meaningful finding, record severity, file and line, issue, evidence, impact, and the applied correction or reason it remains unresolved. Group repetitive minor standards violations when helpful. Keep optional suggestions and pre-existing issues separate. Do not invent findings or report unsupported hypothetical risks.

## Validate and report

Run the relevant repository checks and any focused checks justified by the implementation:

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
git diff --check
```

Inspect the complete final diff, including review corrections. Report actual passes, failures, skips, and unexecuted checks; distinguish environment failures and pre-existing failures from regressions. Never claim a check passed without running it.

Give a concise final report covering review scope, verdict, confirmed findings and corrections, modified files, coding standards compliance, functional and architectural compliance, validation, unresolved issues needing developer input, and pre-existing issues or limitations. Use one verdict:

- **PASS:** No actionable findings remain and required validation passes.
- **PASS WITH OBSERVATIONS:** Required validation passes, and only non-blocking observations or optional improvements remain.
- **CHANGES REQUIRED:** Unresolved actionable findings prevent approval.
- **INCONCLUSIVE:** Missing information or incomplete validation prevents a reliable verdict.

Automated review does not replace human review or approval. Do not commit, push, or proceed to the next task or milestone; stop after the report.
