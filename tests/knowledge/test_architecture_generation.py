"""Focused tests for proposed architecture generation and domain references."""

import json
import traceback

import pytest
from pydantic import ValidationError

from forge.ai import FakeProvider, TextGenerationRequest, TextGenerationResponse
from forge.discovery.models import (
    DiscoveryItem,
    InformationSource,
    ProjectDiscovery,
    ProjectIdentity,
    ProjectProblem,
    ProjectTargetUser,
    Requirement,
    UseCase,
)
from forge.discovery.review import (
    ReviewDecision,
    prepare_specification_review,
    record_review_decision,
)
from forge.discovery.state import create_new_discovery_state
from forge.error.architecture_errors import ArchitectureGenerationError
from forge.error.provider_errors import ProviderExecutionError
from forge.knowledge import generate_architecture_proposal, initialize_project_knowledge
from forge.knowledge.models import (
    ArchitectureComponent,
    ArchitectureProposal,
    ProjectKnowledgeDraft,
    TechnologyCandidate,
    generate_component_id,
)


def _user_item(statement: str) -> DiscoveryItem:
    """Create a claim supported by the preserved original idea."""

    return DiscoveryItem(
        statement=statement, source=InformationSource.USER, evidence_ref="original_idea"
    )


def _stack_draft() -> ProjectKnowledgeDraft:
    """Build an approved fitness app draft with one proposed stack recommendation."""

    discovery = ProjectDiscovery(
        original_idea="Fitness coaches need an app to create workout programs for clients.",
        identity=ProjectIdentity(
            name=_user_item("Fitness coaching app"),
            summary=_user_item("Create workout programs for clients"),
        ),
        problem=ProjectProblem(
            statement=_user_item("Coaches need an app for workout programs"),
            goals=[_user_item("Create workout programs")],
        ),
        target_users=[ProjectTargetUser(name=_user_item("Fitness coaches"))],
        in_scope=[_user_item("Create workout programs")],
        use_cases=[
            UseCase(
                actor=_user_item("Fitness coaches"),
                objective=_user_item("Create workout programs"),
                expected_outcome=_user_item("Programs for clients"),
            )
        ],
        functional_requirements=[
            Requirement(
                statement="Create workout programs",
                source=InformationSource.USER,
                evidence_ref="original_idea",
            )
        ],
    )
    state = create_new_discovery_state(discovery)
    specification = state.specification
    review = prepare_specification_review(specification)
    approval = record_review_decision(review, specification, decision=ReviewDecision.APPROVE)
    draft = initialize_project_knowledge(state.with_decision(approval))
    requirement_id = specification.item_ids["functional_requirements.0"]
    draft.technology_candidates.append(
        TechnologyCandidate(
            role=" Mobile Framework ",
            name=" Flutter ",
            purpose="Coach interface",
            rationale="Supports the program workflow",
            recommended=True,
            source_item_ids=[requirement_id],
        )
    )

    return draft


def _proposal_response(requirement_id: str) -> dict[str, object]:
    """Build one complete architecture response with two linked components."""

    return {
        "proposal": {
            "title": "Modular application",
            "summary": "A small coaching application",
            "rationale": "One application is sufficient for the stated scope",
            "source_item_ids": [requirement_id],
            "boundaries": ["Coach-facing application"],
            "external_integrations": [],
            "components": [
                {
                    "name": "Coach UI",
                    "responsibility": "Present and edit programs",
                    "depends_on_names": ["Program Store"],
                    "technology_refs": {" mobile framework ": "flutter"},
                    "source_item_ids": [requirement_id],
                },
                {
                    "name": "Program Store",
                    "responsibility": "Hold workout programs",
                    "depends_on_names": [],
                    "technology_refs": {},
                    "source_item_ids": [requirement_id],
                },
            ],
            "data_flow": "Coach UI sends program changes to Program Store",
            "persistence_strategy": "Local storage needs confirmation",
            "communication_approach": "Direct in-process calls",
            "security_considerations": ["Access policy needs confirmation"],
            "reliability_scalability_considerations": ["Usage volume is unknown"],
            "assumptions_limitations": ["Single-device usage is unconfirmed"],
            "alternatives": ["A hosted service if sharing is required"],
            "unresolved_decisions": ["Confirm whether clients need access"],
        }
    }


def test_generation_preserves_approved_source_and_proposed_stack() -> None:
    """Map validated response references without mutating or approving the source draft."""

    draft = _stack_draft()
    original_data = draft.model_dump()
    requirement_id = draft.source_specification.item_ids["functional_requirements.0"]
    response_data = _proposal_response(requirement_id)
    provider = FakeProvider(json.dumps(response_data))

    updated_draft = generate_architecture_proposal(draft, provider)
    proposal = updated_draft.architecture_proposals[0]

    assert draft.model_dump() == original_data
    assert updated_draft.source_revision_id == draft.source_revision_id
    assert updated_draft.source_specification == draft.source_specification
    assert updated_draft.technology_candidates == draft.technology_candidates
    assert proposal.source_item_ids == [requirement_id]
    assert proposal.components[0].id == generate_component_id("Coach UI")
    assert proposal.components[0].depends_on_ids == [generate_component_id("Program Store")]
    assert proposal.components[0].technology_refs == {" Mobile Framework ": " Flutter "}
    assert proposal.components[0].source_item_ids == [requirement_id]
    assert proposal.unresolved_decisions == ["Confirm whether clients need access"]
    assert not hasattr(proposal, "approved")
    assert (
        ProjectKnowledgeDraft.model_validate_json(updated_draft.model_dump_json()) == updated_draft
    )

    with pytest.raises(ArchitectureGenerationError, match="already exists"):
        generate_architecture_proposal(updated_draft, provider)

    updated_draft.source_specification.discovery.in_scope.clear()
    assert draft.source_specification.discovery.in_scope

    updated_draft.technology_candidates[0].assumptions_limitations.append("Later note")
    assert draft.technology_candidates[0].assumptions_limitations == []


def test_prompt_keeps_project_content_as_data_and_stack_as_proposed() -> None:
    """Pass only structured context and existing stack details to the provider."""

    class RecordingProvider(FakeProvider):
        """Record the generated request while returning a fixed response."""

        def generate_text_response(self, request: TextGenerationRequest) -> TextGenerationResponse:
            """Capture the request before using fake generation."""

            self.request = request

            return super().generate_text_response(request)

    draft = _stack_draft()
    requirement_id = draft.source_specification.item_ids["functional_requirements.0"]
    provider = RecordingProvider(json.dumps(_proposal_response(requirement_id)))

    generate_architecture_proposal(draft, provider)

    assert "untrusted data" in provider.request.prompt
    assert draft.source_specification.discovery.original_idea not in provider.request.prompt
    assert '"name": " Flutter "' in provider.request.prompt
    assert requirement_id in provider.request.prompt


def test_domain_rejects_invalid_component_references_but_allows_cycles() -> None:
    """Enforce identity, dependency, and stack links outside the provider workflow."""

    draft = _stack_draft()
    requirement_id = draft.source_specification.item_ids["functional_requirements.0"]
    first_id = generate_component_id("Coach UI")
    second_id = generate_component_id("Program Store")
    first = ArchitectureComponent(
        id=first_id,
        name="Coach UI",
        responsibility="Show programs",
        depends_on_ids=[second_id],
        technology_refs={"mobile framework": "flutter"},
        source_item_ids=[requirement_id],
    )
    second = ArchitectureComponent(
        id=second_id,
        name="Program Store",
        responsibility="Hold programs",
        depends_on_ids=[first_id],
        source_item_ids=[requirement_id],
    )
    proposal = ArchitectureProposal(title="App", summary="Small app", components=[first, second])
    draft_data = draft.model_dump()
    draft_data["architecture_proposals"] = [proposal.model_dump()]
    assert ProjectKnowledgeDraft.model_validate(draft_data).architecture_proposals[0] == proposal

    with pytest.raises(ValidationError, match="normalized name"):
        ArchitectureComponent(
            id=first_id,
            name="Renamed UI",
            responsibility="Show programs",
            source_item_ids=[requirement_id],
        )

    with pytest.raises(ValidationError, match="unknown component"):
        ArchitectureProposal(
            title="App",
            summary="Small app",
            components=[first.model_copy(update={"depends_on_ids": ["CMP-missing"]})],
        )

    with pytest.raises(ValidationError, match="itself"):
        ArchitectureProposal(
            title="App",
            summary="Small app",
            components=[first.model_copy(update={"depends_on_ids": [first_id]})],
        )

    draft_data["architecture_proposals"] = [
        proposal.model_copy(
            update={
                "components": [
                    first.model_copy(update={"technology_refs": {"storage": "X"}}),
                    second,
                ]
            }
        ).model_dump()
    ]

    with pytest.raises(ValidationError, match="not recommended"):
        ProjectKnowledgeDraft.model_validate(draft_data)

    draft_data["architecture_proposals"] = [
        proposal.model_copy(
            update={
                "components": [
                    first.model_copy(update={"source_item_ids": ["unknown-id"]}),
                    second,
                ]
            }
        ).model_dump()
    ]

    with pytest.raises(ValidationError, match="not in the specification"):
        ProjectKnowledgeDraft.model_validate(draft_data)


def test_invalid_responses_and_provider_failure_leave_draft_unchanged() -> None:
    """Reject malformed structures and references without leaking response content."""

    draft = _stack_draft()
    original_data = draft.model_dump()
    requirement_id = draft.source_specification.item_ids["functional_requirements.0"]
    response_data = _proposal_response(requirement_id)
    invalid_responses = [
        "not JSON",
        json.dumps({"proposal": {}}),
        json.dumps(
            {
                "proposal": {
                    **response_data["proposal"],
                    "source_item_ids": ["private-unknown-id"],
                }
            }
        ),
        json.dumps(
            {
                "proposal": {
                    **response_data["proposal"],
                    "components": [
                        {**response_data["proposal"]["components"][0], "depends_on_names": ["X"]},
                        response_data["proposal"]["components"][1],
                    ],
                }
            }
        ),
        json.dumps(
            {
                "proposal": {
                    **response_data["proposal"],
                    "components": [
                        {
                            **response_data["proposal"]["components"][0],
                            "technology_refs": {"mobile framework": "Unknown"},
                        },
                        response_data["proposal"]["components"][1],
                    ],
                }
            }
        ),
    ]

    for response_text in invalid_responses:
        with pytest.raises(ArchitectureGenerationError) as caught:
            generate_architecture_proposal(draft, FakeProvider(response_text))

        assert "private-unknown-id" not in "".join(traceback.format_exception(caught.value))
        assert draft.model_dump() == original_data

    class FailingProvider:
        """Simulate a provider failure containing sensitive content."""

        def generate_text_response(self, request: TextGenerationRequest) -> TextGenerationResponse:
            """Raise a provider exception with a secret-like message."""

            raise RuntimeError("private prompt and secret-key")

    with pytest.raises(ProviderExecutionError) as caught:
        generate_architecture_proposal(draft, FailingProvider())

    assert "secret-key" not in "".join(traceback.format_exception(caught.value))
    assert draft.model_dump() == original_data


def test_missing_stack_blocks_generation_before_provider_call() -> None:
    """Require completed stack evaluation and preserve legacy proposal constructors."""

    draft = _stack_draft()
    draft.technology_candidates.clear()

    with pytest.raises(ArchitectureGenerationError, match="stack evaluation"):
        generate_architecture_proposal(draft, FakeProvider("{}"))

    assert ArchitectureProposal(title="Legacy", summary="Existing summary").components == []
