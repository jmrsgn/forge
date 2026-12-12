"""Deterministic draft documents from an approved discovery specification."""

from dataclasses import dataclass

from forge.discovery.markdown import render_claim, render_claim_section
from forge.discovery.models import QuestionStatus
from forge.discovery.specification import DiscoverySpecification
from forge.knowledge.models import ProjectKnowledgeDraft
from forge.utils.text_utils import escape_inline_markdown


@dataclass(frozen=True, slots=True)
class KnowledgeDocumentDrafts:
    """The two unpublished document drafts for one specification revision."""

    source_revision_id: str
    project_markdown: str
    requirements_markdown: str


def _render_document_header(title: str, source_revision_id: str) -> list[str]:
    """Identify a draft revision beneath a trusted static document title."""

    return [
        f"# {title} (Draft)",
        "",
        f"Source specification revision: `{escape_inline_markdown(source_revision_id)}`",
        "",
        "Status: Project knowledge draft; final knowledge approval is pending.",
        "",
        (
            "Provenance: USER comes from the original idea; CLARIFIED comes from developer "
            "answers; PROPOSED displays an INFERRED, unconfirmed claim."
        ),
        "Assumptions remain assumptions regardless of their provenance.",
        "",
    ]


def _render_unresolved_questions(specification: DiscoverySpecification) -> list[str]:
    """Render unanswered and deferred questions with their existing IDs."""

    lines = ["## Unresolved Questions", ""]
    unresolved_count = 0

    for index, question in enumerate(specification.discovery.open_questions):
        if question.status is QuestionStatus.RESOLVED:
            continue

        question_id = specification.item_ids[f"open_questions.{index}"]
        priority = "BLOCKING" if question.blocking else "optional"
        lines.append(
            f"- **{escape_inline_markdown(question_id)}** "
            f"{escape_inline_markdown(question.question)} "
            f"— {question.status.value.upper()}, {priority}"
        )
        unresolved_count += 1

    if unresolved_count == 0:
        lines.append("_None unresolved._")

    return [*lines, ""]


def _render_project_markdown(specification: DiscoverySpecification, source_revision_id: str) -> str:
    """Render the approved discovery's overview without adding project facts."""

    discovery = specification.discovery
    item_ids = specification.item_ids
    lines = _render_document_header("Project Overview", source_revision_id)
    lines.extend(("## Project Identity", ""))

    for field, label in (("name", "Name"), ("summary", "Summary")):
        identity_item = getattr(discovery.identity, field)
        lines.append(f"**{label}:**")
        lines.append(
            render_claim(f"identity.{field}", identity_item, item_ids)
            if identity_item is not None
            else "_Not specified._"
        )
        lines.append("")

    lines.extend(("## Problem", ""))

    if discovery.problem is None or discovery.problem.statement is None:
        lines.append("_Not specified._")
    else:
        lines.append(render_claim("problem.statement", discovery.problem.statement, item_ids))

    lines.extend(("", "## Objectives", ""))
    objectives = discovery.problem.goals if discovery.problem is not None else []

    for index, objective in enumerate(objectives):
        lines.append(render_claim(f"problem.goals.{index}", objective, item_ids))

    if not objectives:
        lines.append("_Not specified._")

    lines.extend(("", "## Target Users", ""))

    for index, target_user in enumerate(discovery.target_users):
        lines.append(render_claim(f"target_users.{index}.name", target_user.name, item_ids))

        if target_user.description is not None:
            lines.append(
                "  "
                + render_claim(
                    f"target_users.{index}.description", target_user.description, item_ids
                )
            )

        for goal_index, goal in enumerate(target_user.goals):
            lines.append(
                "  " + render_claim(f"target_users.{index}.goals.{goal_index}", goal, item_ids)
            )

    if not discovery.target_users:
        lines.append("_Not specified._")

    lines.append("")

    for title, category in (
        ("In Scope", "in_scope"),
        ("Out of Scope", "out_of_scope"),
        ("Constraints", "constraints"),
        ("Assumptions", "assumptions"),
    ):
        lines.extend(render_claim_section(title, category, getattr(discovery, category), item_ids))

    lines.extend(_render_unresolved_questions(specification))

    return "\n".join(lines) + "\n"


def _render_requirements_markdown(
    specification: DiscoverySpecification, source_revision_id: str
) -> str:
    """Render requirements and use cases using their original identifiers."""

    discovery = specification.discovery
    item_ids = specification.item_ids
    lines = _render_document_header("Requirements", source_revision_id)

    for title, category in (
        ("Functional Requirements", "functional_requirements"),
        ("Quality Requirements", "quality_requirements"),
    ):
        lines.extend(render_claim_section(title, category, getattr(discovery, category), item_ids))

    lines.extend(("## Use Cases", ""))

    for index, use_case in enumerate(discovery.use_cases):
        use_case_id = item_ids[f"use_cases.{index}"]
        lines.extend((f"### {escape_inline_markdown(use_case_id)}", ""))

        for field, label in (
            ("actor", "Actor"),
            ("objective", "Objective"),
            ("expected_outcome", "Expected outcome"),
        ):
            lines.append(f"**{label}:**")
            lines.append(
                render_claim(f"use_cases.{index}.{field}", getattr(use_case, field), item_ids)
            )
            lines.append("")

    if not discovery.use_cases:
        lines.extend(("_Not specified._", ""))

    for title, category in (("Constraints", "constraints"), ("Assumptions", "assumptions")):
        lines.extend(render_claim_section(title, category, getattr(discovery, category), item_ids))

    lines.extend(_render_unresolved_questions(specification))

    return "\n".join(lines) + "\n"


def render_knowledge_document_drafts(draft: ProjectKnowledgeDraft) -> KnowledgeDocumentDrafts:
    """Validate once and render both unpublished documents from one snapshot."""

    if not isinstance(draft, ProjectKnowledgeDraft):
        raise TypeError("A ProjectKnowledgeDraft is required")

    validated_draft = ProjectKnowledgeDraft.model_validate(draft.model_dump())
    source_specification = validated_draft.source_specification
    source_revision_id = validated_draft.source_revision_id

    return KnowledgeDocumentDrafts(
        source_revision_id=source_revision_id,
        project_markdown=_render_project_markdown(source_specification, source_revision_id),
        requirements_markdown=_render_requirements_markdown(
            source_specification, source_revision_id
        ),
    )
