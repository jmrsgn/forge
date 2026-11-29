---
name: forge-coding-standards
description: Apply Forge's Python coding, readability, architecture, and review standards when implementing, refactoring, or reviewing Forge code.
---

# Forge Coding Standards

Use this skill for Forge implementation, refactoring, and code review. Read the relevant repository guidance and nearby code first. Apply these standards to newly created or modified code; report violations in untouched code without broadening the task to fix them. Preserve the requested scope and existing behavior unless a change is explicitly authorized.

These standards are mandatory for newly created and modified code, not optional style suggestions. Do not sacrifice readability for brevity or reduced line count.

## Design and architecture

- Follow SOLID, DRY, KISS, and YAGNI. Prioritize readability, maintainability, and correctness; use idiomatic Python and the smallest coherent design. Avoid speculative functionality and abstractions.
- Keep each function focused. Use guard clauses and early returns when clearer, explicit loops instead of complicated comprehensions, and intermediate variables for complex expressions. Extract helpers for clarity, reuse, or separation of responsibilities; avoid trivial fragmentation.
- Use module-level functions when an instance adds no meaningful state or behavior. Introduce classes for meaningful state, behavior, or contracts; prefer composition over unnecessary inheritance. Use Protocols for structural contracts when a real integration needs one.
- Keep related code in cohesive feature modules. Split modules when responsibilities become difficult to follow; avoid Java-style one-class-per-file structure and circular imports.
- Preserve Forge's feature-oriented boundaries: domain models and rules remain independent of CLI, provider implementations, and filesystem concerns; application workflows orchestrate them, while infrastructure handles integrations. Add layers and shared modules only for demonstrated needs. Preserve provider independence and human review and approval gates. Stay within the assigned milestone.

## Naming and constants

- Use `snake_case` for functions, methods, and variables; `PascalCase` for classes; `UPPER_SNAKE_CASE` for constants; and a leading underscore for internal names.
- Name functions for their actual responsibilities. Use `create_` for construction, `build_` for assembly, `generate_` for derived results, `validate_` for rules, `collect_` for gathering, `render_` for formatting, `load_` and `save_` for persistence, `iter_` for lazy iteration, and `is_`, `has_`, or `can_` for boolean checks. These are semantic guides, not mandatory templates.
- Use contextual variable names such as `validated_state`, `updated_discovery`, `question_index_by_id`, or `temporary_path`. Avoid ambiguous names like `validated`, `current`, `updated`, `selected`, `raw`, or `result` when they obscure the entity. Simple names such as `discovery`, `question`, and `provider` are fine; do not mechanically repeat full type names.
- Keep constants in the narrowest useful scope. Put module-specific constants near the top of the module, use immutable collections for fixed groups where appropriate, and share constants only when genuinely reused. Do not extract obvious isolated literals.
- Use `set_` for operations that modify existing state, `create_` for constructing new objects, and `to_` or `convert_` for transformations. Function names must not imply mutation when the function returns a new object.

## Types, validation, and errors

- Annotate parameters and return values meaningfully; avoid unnecessary `Any`. Use Pydantic for validated domain models and structured external data, and dataclasses for suitable internal structures. Use factories for mutable defaults. Distinguish validation, copying, and immutability; avoid unnecessary deep copies.
- Prefer built-in Pydantic validation. Name custom validators with `validate_`, keep each focused on one rule or related rules, provide meaningful errors, and avoid side effects. Preserve existing validation guarantees.
- Use specific exceptions and actionable messages. Preserve exception causes when useful and safe; suppress chaining only with a reason. Do not silently swallow errors. Never expose credentials, secrets, or sensitive provider data; preserve existing security safeguards.

## Documentation and vertical spacing

- Give every newly created or modified class, function, and method, including private helpers, a short-to-medium docstring describing its purpose and any important contract or constraint. Add **one blank line after the docstring** before the first statement or class attribute.
- Explain non-obvious decisions and security constraints in comments; avoid repeating obvious code. Keep comments and docstrings synchronized with behavior.
- After a completed `try`/`except` block, add one blank line before the next operation. Keep multiple `except` clauses for the same `try` together; separate independent `try`/`except` blocks with one blank line.
- Add one blank line before a final `return` when other operations precede it in the same block. Do not add a blank line when `return` is the first statement of a control-flow block.
- Separate logically distinct validation, construction, transformation, exception handling, persistence, and final-return steps with one blank line. Keep closely related statements together. Favor readable spacing over fewer lines; follow PEP 8 and Ruff without removing intentional readability spacing.
- Add one blank line after a completed guard clause that raises an exception or returns early before continuing with the next logical operation.

## Tests and change discipline

- Write focused, deterministic tests for critical rules, validation, failures, and regressions. Avoid redundant matrices and external services in unit tests. Preserve existing coverage and behavior.
- During refactoring, update affected imports, callers, exports, tests, and documentation. Preserve persistence formats, stable identifiers, approval semantics, and public contracts unless changes are approved. Avoid unrelated edits and refactoring solely to reduce line count.
- Inspect the final diff and run the relevant repository checks. Report failures, limitations, and existing inconsistencies separately from the requested change.
