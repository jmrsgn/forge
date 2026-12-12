"""Focused tests for approved discovery to project knowledge handoff."""

import pytest
from pydantic import ValidationError

from forge.discovery.models import (
    DiscoveryItem,
    InformationSource,
    OpenQuestion,
    ProjectDiscovery,
    ProjectIdentity,
    ProjectProblem,
    ProjectTargetUser,
    QuestionStatus,
    Requirement,
    UseCase,
)
from forge.discovery.review import (
    ReviewDecision,
    generate_specification_revision_id,
    prepare_specification_review,
    record_review_decision,
)
from forge.discovery.state import DiscoveryState, create_new_discovery_state
from forge.error.knowledge_errors import KnowledgeHandoffError
from forge.knowledge import (
    ProjectKnowledgeDraft,
    TechnicalTradeoff,
    TechnologyCandidate,
    initialize_project_knowledge,
    render_knowledge_document_drafts,
)


def _user_item(statement: str) -> DiscoveryItem:
    """Create a claim attributed to the original project idea."""

    return DiscoveryItem(
        statement=statement, source=InformationSource.USER, evidence_ref="original_idea"
    )


def _discovery() -> ProjectDiscovery:
    """Build a reviewable discovery containing requirements and source claims."""

    return ProjectDiscovery(
        original_idea=(
            "I want to build a Fitness coaching app where fitness coaches need to manage clients "
            "and create workout programs on mobile devices."
        ),
        identity=ProjectIdentity(
            name=_user_item("Fitness coaching app"),
            summary=_user_item(
                "Fitness coaches need to manage clients and create workout programs on mobile devices"
            ),
        ),
        problem=ProjectProblem(
            statement=_user_item("Fitness coaches need to manage clients"),
            goals=[_user_item("Manage clients")],
        ),
        target_users=[ProjectTargetUser(name=_user_item("Fitness coaches"))],
        in_scope=[_user_item("Create workout programs")],
        use_cases=[
            UseCase(
                actor=_user_item("Fitness coaches"),
                objective=_user_item("Create workout programs"),
                expected_outcome=DiscoveryItem(
                    statement="A workout program is saved", source=InformationSource.INFERRED
                ),
            )
        ],
        functional_requirements=[
            Requirement(
                statement="Create workout programs",
                source=InformationSource.USER,
                evidence_ref="original_idea",
            )
        ],
        quality_requirements=[
            Requirement(statement="Respond quickly", source=InformationSource.INFERRED)
        ],
        constraints=[_user_item("Use mobile devices")],
        assumptions=[
            DiscoveryItem(statement="Clients have accounts", source=InformationSource.INFERRED)
        ],
    )


def _approved_state(discovery: ProjectDiscovery | None = None) -> DiscoveryState:
    """Record an explicit approval for the current discovery revision."""

    source_discovery = discovery if discovery is not None else _discovery()
    state = create_new_discovery_state(source_discovery)
    specification = state.specification
    review = prepare_specification_review(specification)
    approval = record_review_decision(review, specification, decision=ReviewDecision.APPROVE)

    return state.with_decision(approval)


def test_initialize_knowledge_preserves_approved_source_and_provenance() -> None:
    """Keep requirement IDs and original claims in an initially empty draft."""

    state = _approved_state()
    draft = initialize_project_knowledge(state)
    functional_requirement_id = state.specification.item_ids["functional_requirements.0"]
    quality_requirement_id = state.specification.item_ids["quality_requirements.0"]

    assert draft.schema_version == 1
    assert draft.source_revision_id == state.specification_revision
    assert draft.source_revision_id == generate_specification_revision_id(
        draft.source_specification
    )
    assert draft.source_approval == state.current_decision
    assert draft.source_specification.item_ids["functional_requirements.0"] == (
        functional_requirement_id
    )
    assert draft.source_specification.item_ids["quality_requirements.0"] == quality_requirement_id
    assert draft.source_specification.discovery.original_idea == state.discovery.original_idea
    assert draft.source_specification.discovery.functional_requirements[0].evidence_ref == (
        "original_idea"
    )
    assert draft.source_specification.discovery.quality_requirements[0].source is (
        InformationSource.INFERRED
    )
    assert draft.source_specification.discovery.constraints == state.discovery.constraints
    assert draft.source_specification.discovery.assumptions == state.discovery.assumptions
    assert not draft.technology_candidates
    assert not draft.architecture_proposals
    assert not draft.technical_tradeoffs
    assert not draft.roadmap_entries
    assert ProjectKnowledgeDraft.model_validate_json(draft.model_dump_json()) == draft


def test_missing_and_nonapproval_decisions_block_initialization() -> None:
    """Only a current explicit approval authorizes knowledge initialization."""

    state = create_new_discovery_state(_discovery())

    with pytest.raises(KnowledgeHandoffError, match="explicit approval"):
        initialize_project_knowledge(state)

    for decision in (ReviewDecision.REQUEST_CHANGES, ReviewDecision.REJECT):
        specification = state.specification
        review = prepare_specification_review(specification)
        record = record_review_decision(review, specification, decision=decision)

        with pytest.raises(KnowledgeHandoffError, match="explicit approval"):
            initialize_project_knowledge(state.with_decision(record))


def test_stale_approval_and_newer_rejection_block_initialization() -> None:
    """Use the current revision and latest recorded decision in the supplied state."""

    approved_state = _approved_state()
    updated_discovery = ProjectDiscovery.model_validate(approved_state.discovery.model_dump())
    updated_discovery.assumptions.append(
        DiscoveryItem(statement="Coaches use tablets", source=InformationSource.INFERRED)
    )
    changed_state = approved_state.with_discovery(updated_discovery)

    with pytest.raises(KnowledgeHandoffError, match="explicit approval"):
        initialize_project_knowledge(changed_state)

    specification = approved_state.specification
    review = prepare_specification_review(specification)
    rejection = record_review_decision(review, specification, decision=ReviewDecision.REJECT)
    rejected_state = approved_state.with_decision(rejection)

    with pytest.raises(KnowledgeHandoffError, match="explicit approval"):
        initialize_project_knowledge(rejected_state)


def test_knowledge_contracts_reject_invalid_sources_and_references() -> None:
    """Reject malformed revisions, approvals, and technical source references."""

    draft = initialize_project_knowledge(_approved_state())
    draft_data = draft.model_dump()
    requirement_id = draft.source_specification.item_ids["functional_requirements.0"]

    with pytest.raises(ValidationError, match="revision"):
        ProjectKnowledgeDraft.model_validate({**draft_data, "source_revision_id": "rev-stale"})

    with pytest.raises(ValidationError, match="eligible approval"):
        ProjectKnowledgeDraft.model_validate(
            {
                **draft_data,
                "source_approval": {
                    "revision_id": draft.source_revision_id,
                    "decision": ReviewDecision.REJECT,
                },
            }
        )

    for source_item_ids in (["unknown-id"], [requirement_id, requirement_id]):
        with pytest.raises(ValidationError, match="source item reference"):
            ProjectKnowledgeDraft.model_validate(
                {
                    **draft_data,
                    "technology_candidates": [
                        {
                            "role": "backend",
                            "name": "Python",
                            "source_item_ids": source_item_ids,
                        }
                    ],
                }
            )

    with pytest.raises(ValidationError):
        ProjectKnowledgeDraft.model_validate({**draft_data, "schema_version": 2})

    with pytest.raises(ValidationError, match="rationale"):
        TechnologyCandidate(role="backend", name="Python", recommended=True)

    with pytest.raises(ValidationError, match="Preferred option"):
        TechnicalTradeoff(
            question="Storage?", options=["files", "database"], preferred_option="cache"
        )


def test_valid_technical_proposals_reference_approved_discovery_items() -> None:
    """Keep recommendations and roadmap entries proposed and traceable."""

    draft = initialize_project_knowledge(_approved_state())
    draft_data = draft.model_dump()
    requirement_id = draft.source_specification.item_ids["functional_requirements.0"]
    constraint_id = draft.source_specification.item_ids["constraints.0"]
    assumption_id = draft.source_specification.item_ids["assumptions.0"]
    draft_data["technology_candidates"] = [
        {
            "role": "backend",
            "name": "Python",
            "recommended": True,
            "rationale": "Supports the proposed program workflow",
            "source_item_ids": [requirement_id],
        }
    ]
    draft_data["architecture_proposals"] = [
        {
            "title": "Mobile client and backend",
            "summary": "Separate the mobile interface from program management",
            "source_item_ids": [constraint_id],
        }
    ]
    draft_data["technical_tradeoffs"] = [
        {
            "question": "How should client accounts be stored?",
            "options": ["files", "database"],
            "preferred_option": "database",
            "rationale": "Supports account queries",
            "source_item_ids": [assumption_id],
        }
    ]
    draft_data["roadmap_entries"] = [
        {
            "title": "Program management",
            "outcome": "Coaches can create programs",
            "source_item_ids": [requirement_id],
        }
    ]

    proposed_draft = ProjectKnowledgeDraft.model_validate(draft_data)

    assert proposed_draft.technology_candidates[0].recommended
    assert proposed_draft.architecture_proposals[0].source_item_ids == [constraint_id]
    assert proposed_draft.technical_tradeoffs[0].source_item_ids == [assumption_id]
    assert proposed_draft.roadmap_entries[0].source_item_ids == [requirement_id]
    assert proposed_draft.source_specification.discovery.functional_requirements[0].source is (
        InformationSource.USER
    )


def test_knowledge_snapshot_is_independent_of_source_state() -> None:
    """Prevent later mutations of either object from changing the other."""

    state = _approved_state()
    original_specification = state.specification
    original_specification_data = original_specification.model_dump()
    original_state_data = state.model_dump()
    draft = initialize_project_knowledge(state)

    assert state.model_dump() == original_state_data
    assert original_specification.model_dump() == original_specification_data

    state.discovery.constraints.append(
        DiscoveryItem(statement="Offline operation", source=InformationSource.INFERRED)
    )
    assert len(draft.source_specification.discovery.constraints) == 1

    draft.source_specification.discovery.assumptions.append(
        DiscoveryItem(statement="Coaches use tablets", source=InformationSource.INFERRED)
    )
    assert len(state.discovery.assumptions) == 1
    assert original_specification.model_dump() == original_specification_data

    direct_draft = ProjectKnowledgeDraft(
        schema_version=1,
        source_specification=original_specification,
        source_revision_id=state.specification_revision,
        source_approval=draft.source_approval,
    )
    original_specification.discovery.constraints.append(
        DiscoveryItem(statement="Offline operation", source=InformationSource.INFERRED)
    )
    assert len(direct_draft.source_specification.discovery.constraints) == 1


def test_document_drafts_preserve_source_sections_ids_and_provenance() -> None:
    """Render project and requirements drafts from the same approved revision."""

    discovery = _discovery()
    clarified_summary = DiscoveryItem(
        statement="Coaches plan and track programs",
        source=InformationSource.CLARIFIED,
        evidence_ref="clarification:q-summary",
    )
    discovery.identity.summary = clarified_summary
    discovery.out_of_scope.append(
        DiscoveryItem(statement="Process payments", source=InformationSource.INFERRED)
    )
    discovery.open_questions.append(
        OpenQuestion(question="Do clients need accounts?", id="q-accounts")
    )
    discovery.open_questions.append(
        OpenQuestion(
            question="How should the project be described?",
            id="q-summary",
            status=QuestionStatus.RESOLVED,
            answer=clarified_summary,
        )
    )
    draft = initialize_project_knowledge(_approved_state(discovery))
    documents = render_knowledge_document_drafts(draft)
    item_ids = draft.source_specification.item_ids

    assert documents == render_knowledge_document_drafts(draft)
    assert documents.source_revision_id == draft.source_revision_id

    for markdown in (documents.project_markdown, documents.requirements_markdown):
        assert f"Source specification revision: `{draft.source_revision_id}`" in markdown
        assert "(Draft)" in markdown
        assert "PROPOSED displays an INFERRED, unconfirmed claim" in markdown
        assert "Assumptions remain assumptions" in markdown
        assert "q-accounts" in markdown
        assert "Do clients need accounts?" in markdown
        assert item_ids["constraints.0"] in markdown
        assert item_ids["assumptions.0"] in markdown

    project_markdown = documents.project_markdown
    assert "## Project Identity" in project_markdown
    assert "## Problem" in project_markdown
    assert "## Objectives" in project_markdown
    assert "## Target Users" in project_markdown
    assert "## In Scope" in project_markdown
    assert "## Out of Scope" in project_markdown
    assert "Process payments — PROPOSED" in project_markdown
    assert "Coaches plan and track programs — CLARIFIED; evidence: clarification:q-summary" in (
        project_markdown
    )
    assert "How should the project be described?" not in project_markdown
    assert "Use mobile devices — USER; evidence: original\\_idea" in project_markdown

    requirements_markdown = documents.requirements_markdown
    assert "## Functional Requirements" in requirements_markdown
    assert "## Quality Requirements" in requirements_markdown
    assert "## Use Cases" in requirements_markdown
    assert item_ids["functional_requirements.0"] in requirements_markdown
    assert item_ids["quality_requirements.0"] in requirements_markdown
    assert item_ids["use_cases.0"] in requirements_markdown
    assert item_ids["use_cases.0.actor"] in requirements_markdown
    assert "Create workout programs — USER; evidence: original\\_idea" in requirements_markdown
    assert "Respond quickly — PROPOSED" in requirements_markdown
    assert "Clients have accounts — PROPOSED" in requirements_markdown

    documents_without_optional_items = render_knowledge_document_drafts(
        initialize_project_knowledge(_approved_state())
    )
    assert (
        "## Out of Scope\n\n_Not specified._" in documents_without_optional_items.project_markdown
    )
    assert "## Unresolved Questions\n\n_None unresolved._" in (
        documents_without_optional_items.project_markdown
    )


def test_document_rendering_escapes_user_content_without_mutation() -> None:
    """Escape Markdown and HTML in claims and questions while leaving the draft intact."""

    unsafe_name = "Coach #1 <script>alert(1)</script>\n[Read me](https://example.test)"
    unsafe_requirement = "Show [plans](https://example.test)\n# Summary <b>here</b>"
    discovery_data = _discovery().model_dump()
    discovery_data["original_idea"] += (
        f"\nCall it {unsafe_name}. The app must {unsafe_requirement}."
    )
    discovery = ProjectDiscovery.model_validate(discovery_data)
    discovery.identity.name = _user_item(unsafe_name)
    discovery.functional_requirements.append(
        Requirement(
            statement=unsafe_requirement,
            source=InformationSource.USER,
            evidence_ref="original_idea",
        )
    )
    discovery.open_questions.append(
        OpenQuestion(question="Which <platform>?\n# Decide", id="q-platform")
    )
    draft = initialize_project_knowledge(_approved_state(discovery))
    original_draft_data = draft.model_dump()

    documents = render_knowledge_document_drafts(draft)

    assert "Coach \\#1 &lt;script&gt;alert(1)&lt;/script&gt;<br>" in documents.project_markdown
    assert "\\[Read me\\](https://example.test)" in documents.project_markdown
    assert "Show \\[plans\\](https://example.test)<br>\\# Summary &lt;b&gt;here&lt;/b&gt;" in (
        documents.requirements_markdown
    )
    assert "Which &lt;platform&gt;?<br>\\# Decide" in documents.project_markdown
    assert "Which &lt;platform&gt;?<br>\\# Decide" in documents.requirements_markdown
    assert "<script>" not in documents.project_markdown
    assert "<b>" not in documents.requirements_markdown
    assert draft.model_dump() == original_draft_data
