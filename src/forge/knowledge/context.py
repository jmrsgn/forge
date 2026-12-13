"""Shared claim context for project knowledge AI requests."""

from forge.discovery.models import DiscoveryItem
from forge.knowledge.models import ProjectKnowledgeDraft

_CONTEXT_CATEGORIES = (
    "functional_requirements",
    "quality_requirements",
    "constraints",
    "assumptions",
    "in_scope",
    "out_of_scope",
)


def _claim_context(item: DiscoveryItem, item_id: str, category: str) -> dict[str, str | None]:
    """Represent a discovery claim with its existing ID and provenance."""

    return {
        "id": item_id,
        "category": category,
        "statement": item.statement,
        "source": item.source.value,
        "evidence_ref": item.evidence_ref,
    }


def build_evaluation_context(draft: ProjectKnowledgeDraft) -> dict[str, object]:
    """Select relevant approved-specification claims without the raw original idea."""

    specification = draft.source_specification
    discovery = specification.discovery
    item_ids = specification.item_ids
    claims: list[dict[str, str | None]] = []

    for field in ("name", "summary"):
        item = getattr(discovery.identity, field)

        if item is not None:
            claims.append(_claim_context(item, item_ids[f"identity.{field}"], f"identity.{field}"))

    if discovery.problem is not None:
        if discovery.problem.statement is not None:
            claims.append(
                _claim_context(
                    discovery.problem.statement,
                    item_ids["problem.statement"],
                    "problem.statement",
                )
            )

        for index, goal in enumerate(discovery.problem.goals):
            claims.append(_claim_context(goal, item_ids[f"problem.goals.{index}"], "goal"))

    for index, target_user in enumerate(discovery.target_users):
        claims.append(
            _claim_context(target_user.name, item_ids[f"target_users.{index}.name"], "target_user")
        )

    for category in _CONTEXT_CATEGORIES:
        for index, item in enumerate(getattr(discovery, category)):
            claims.append(_claim_context(item, item_ids[f"{category}.{index}"], category))

    use_cases: list[dict[str, object]] = []

    for index, use_case in enumerate(discovery.use_cases):
        use_case_fields = []

        for field in ("actor", "objective", "expected_outcome"):
            use_case_fields.append(
                _claim_context(
                    getattr(use_case, field),
                    item_ids[f"use_cases.{index}.{field}"],
                    field,
                )
            )

        use_cases.append({"id": item_ids[f"use_cases.{index}"], "claims": use_case_fields})

    return {
        "source_revision_id": draft.source_revision_id,
        "claims": claims,
        "use_cases": use_cases,
    }
