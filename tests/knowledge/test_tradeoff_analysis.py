"""Focused tests for proposed and traceable technical tradeoff analysis."""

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
from forge.error.provider_errors import ProviderExecutionError
from forge.error.tradeoff_analysis_errors import TradeoffAnalysisError
from forge.knowledge import analyze_technical_tradeoffs, initialize_project_knowledge
from forge.knowledge.models import (
    ArchitectureComponent,
    ArchitectureProposal,
    ProjectKnowledgeDraft,
    TechnologyCandidate,
    generate_component_id,
)


def _user_item(statement: str) -> DiscoveryItem:
    """Create a claim attributed to the original project idea."""

    return DiscoveryItem(
        statement=statement, source=InformationSource.USER, evidence_ref="original_idea"
    )


def _ready_draft() -> ProjectKnowledgeDraft:
    """Create an approved specification with a proposed stack and architecture."""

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
    draft.technology_candidates.extend(
        [
            TechnologyCandidate(
                role=" Mobile Framework ",
                name=" Flutter ",
                rationale="Supports the proposed coach workflow",
                recommended=True,
                source_item_ids=[requirement_id],
            ),
            TechnologyCandidate(
                role="mobile framework",
                name="React Native",
                source_item_ids=[requirement_id],
            ),
        ]
    )
    draft.architecture_proposals.append(
        ArchitectureProposal(
            title="Modular coaching app",
            summary="A coach interface for workout programs",
            source_item_ids=[requirement_id],
            components=[
                ArchitectureComponent(
                    id=generate_component_id("Coach UI"),
                    name="Coach UI",
                    responsibility="Show and edit programs",
                    technology_refs={" Mobile Framework ": " Flutter "},
                    source_item_ids=[requirement_id],
                )
            ],
        )
    )

    return draft


def _analysis_response(requirement_id: str) -> dict[str, object]:
    """Create a complete comparison of the existing recommendation and an alternative."""

    return {
        "tradeoffs": [
            {
                "question": "Which mobile framework fits the coach workflow?",
                "options": ["Flutter", "React Native"],
                "preferred_option": "React Native",
                "rationale": "React Native may fit an existing JavaScript team; experience is unverified",
                "source_item_ids": [requirement_id],
                "option_assessments": [
                    {
                        "option": "Flutter",
                        "benefits": ["One proposed UI codebase"],
                        "drawbacks": ["Team experience is unknown"],
                        "risks_limitations": ["Integration needs verification"],
                        "assumptions_unverified": ["Coaches primarily use mobile devices"],
                    },
                    {
                        "option": "React Native",
                        "benefits": ["Existing alternative in stack evaluation"],
                        "drawbacks": ["Team experience is unknown"],
                        "risks_limitations": [],
                        "assumptions_unverified": [],
                    },
                ],
                "existing_recommendation": "Flutter",
                "technology_refs": [
                    {"role": "mobile framework", "name": "flutter"},
                    {"role": "mobile framework", "name": "react native"},
                ],
                "architecture_proposal_title": "modular coaching app",
                "component_ids": [generate_component_id("Coach UI")],
                "conflicting_item_ids": [],
                "conflict_explanation": None,
                "unresolved_questions": ["Confirm team framework experience"],
            }
        ],
        "no_tradeoffs_rationale": None,
    }


def test_analysis_preserves_source_and_existing_recommendations() -> None:
    """Return an independent draft with linked comparisons and proposed preferences."""

    class RecordingProvider(FakeProvider):
        """Capture the request while returning a deterministic response."""

        def generate_text_response(self, request: TextGenerationRequest) -> TextGenerationResponse:
            """Record the request before using the fake provider."""

            self.request = request

            return super().generate_text_response(request)

    draft = _ready_draft()
    original_data = draft.model_dump()
    requirement_id = draft.source_specification.item_ids["functional_requirements.0"]
    provider = RecordingProvider(json.dumps(_analysis_response(requirement_id)))

    updated_draft = analyze_technical_tradeoffs(draft, provider)
    tradeoff = updated_draft.technical_tradeoffs[0]

    assert "untrusted data" in provider.request.prompt
    assert draft.source_specification.discovery.original_idea not in provider.request.prompt
    assert requirement_id in provider.request.prompt
    assert '"title": "Modular coaching app"' in provider.request.prompt
    assert draft.model_dump() == original_data
    assert updated_draft.source_revision_id == draft.source_revision_id
    assert updated_draft.source_specification == draft.source_specification
    assert updated_draft.technology_candidates == draft.technology_candidates
    assert updated_draft.architecture_proposals == draft.architecture_proposals
    assert tradeoff.source_item_ids == [requirement_id]
    assert tradeoff.existing_recommendation == "Flutter"
    assert tradeoff.preferred_option == "React Native"
    assert updated_draft.technology_candidates[0].recommended
    assert not updated_draft.technology_candidates[1].recommended
    assert tradeoff.technology_refs[0].role == " Mobile Framework "
    assert tradeoff.technology_refs[0].name == " Flutter "
    assert tradeoff.architecture_proposal_title == "Modular coaching app"
    assert tradeoff.component_ids == [generate_component_id("Coach UI")]
    assert tradeoff.option_assessments[0].assumptions_unverified == [
        "Coaches primarily use mobile devices"
    ]
    assert not hasattr(tradeoff, "approved")
    assert ProjectKnowledgeDraft.model_validate_json(updated_draft.model_dump_json()) == (
        updated_draft
    )

    with pytest.raises(TradeoffAnalysisError, match="already exists"):
        analyze_technical_tradeoffs(updated_draft, FakeProvider("{}"))

    updated_draft.technology_candidates[0].assumptions_limitations.append("Later note")
    assert draft.technology_candidates[0].assumptions_limitations == []

    updated_draft.source_specification.discovery.in_scope.clear()
    assert draft.source_specification.discovery.in_scope


def test_explained_empty_analysis_is_completed_without_fabricated_options() -> None:
    """Distinguish a completed empty outcome from analysis not yet performed."""

    draft = _ready_draft()
    rationale = "The current proposal presents no meaningful alternative for this scope."
    response_text = json.dumps({"tradeoffs": [], "no_tradeoffs_rationale": rationale})

    completed_draft = analyze_technical_tradeoffs(draft, FakeProvider(response_text))

    assert draft.no_tradeoffs_rationale is None
    assert draft.technical_tradeoffs == []
    assert completed_draft.technical_tradeoffs == []
    assert completed_draft.no_tradeoffs_rationale == rationale
    assert completed_draft.technology_candidates == draft.technology_candidates
    assert completed_draft.architecture_proposals == draft.architecture_proposals
    assert ProjectKnowledgeDraft.model_validate_json(completed_draft.model_dump_json()) == (
        completed_draft
    )

    with pytest.raises(TradeoffAnalysisError, match="already exists"):
        analyze_technical_tradeoffs(completed_draft, FakeProvider(response_text))


def test_domain_rejects_invalid_tradeoff_links_and_options() -> None:
    """Validate cross-references and option assessments independently of AI parsing."""

    draft = _ready_draft()
    requirement_id = draft.source_specification.item_ids["functional_requirements.0"]
    tradeoff_data = _analysis_response(requirement_id)["tradeoffs"][0]
    tradeoff_data["architecture_proposal_title"] = "Modular coaching app"
    tradeoff_data["technology_refs"] = [
        {"role": " Mobile Framework ", "name": " Flutter "},
        {"role": "mobile framework", "name": "React Native"},
    ]
    draft_data = draft.model_dump()
    draft_data["technical_tradeoffs"] = [tradeoff_data]
    assert ProjectKnowledgeDraft.model_validate(draft_data).technical_tradeoffs

    invalid_changes = [
        ({"technology_refs": [{"role": "storage", "name": "Unknown"}]}, "technology"),
        ({"component_ids": ["CMP-unknown"]}, "component"),
        ({"architecture_proposal_title": "Renamed architecture"}, "title"),
        ({"source_item_ids": ["unknown-id"]}, "source item"),
        ({"conflicting_item_ids": ["unknown-id"], "conflict_explanation": "Conflict"}, "conflict"),
        ({"options": ["Flutter", " flutter "]}, "unique"),
        ({"preferred_option": "Unknown"}, "Preferred option"),
        ({"existing_recommendation": "Unknown"}, "Existing recommendation"),
        ({"existing_recommendation": "React Native"}, "linked proposal"),
        ({"option_assessments": tradeoff_data["option_assessments"][:1]}, "exactly one"),
    ]

    for changed_fields, message in invalid_changes:
        draft_data["technical_tradeoffs"] = [{**tradeoff_data, **changed_fields}]

        with pytest.raises(ValidationError, match=message):
            ProjectKnowledgeDraft.model_validate(draft_data)

    draft_data["technical_tradeoffs"] = [tradeoff_data, tradeoff_data]

    with pytest.raises(ValidationError, match="questions must be unique"):
        ProjectKnowledgeDraft.model_validate(draft_data)


def test_missing_prerequisites_and_invalid_responses_do_not_mutate_draft() -> None:
    """Reject incomplete stages, malformed output, and unexplained empty results."""

    draft = _ready_draft()
    original_data = draft.model_dump()
    requirement_id = draft.source_specification.item_ids["functional_requirements.0"]

    for response_text in (
        "not JSON",
        "{}",
        '{"tradeoffs": [], "no_tradeoffs_rationale": null}',
        json.dumps(
            {
                "tradeoffs": [
                    {**_analysis_response(requirement_id)["tradeoffs"][0], "options": ["Flutter"]}
                ],
                "no_tradeoffs_rationale": None,
            }
        ),
        json.dumps(
            {
                "tradeoffs": [
                    {
                        **_analysis_response(requirement_id)["tradeoffs"][0],
                        "technology_refs": [{"role": "storage", "name": "unknown-private-value"}],
                    }
                ],
                "no_tradeoffs_rationale": None,
            }
        ),
    ):
        with pytest.raises(TradeoffAnalysisError) as caught:
            analyze_technical_tradeoffs(draft, FakeProvider(response_text))

        assert "unknown-private-value" not in "".join(traceback.format_exception(caught.value))
        assert draft.model_dump() == original_data

    missing_stack = ProjectKnowledgeDraft.model_validate(
        {**original_data, "technology_candidates": [], "architecture_proposals": []}
    )

    with pytest.raises(TradeoffAnalysisError, match="stack evaluation"):
        analyze_technical_tradeoffs(missing_stack, FakeProvider("{}"))

    missing_architecture = ProjectKnowledgeDraft.model_validate(
        {**original_data, "architecture_proposals": []}
    )

    with pytest.raises(TradeoffAnalysisError, match="architecture proposal"):
        analyze_technical_tradeoffs(missing_architecture, FakeProvider("{}"))


def test_provider_failure_is_sanitized_and_source_is_unchanged() -> None:
    """Preserve provider error safety without leaking credentials or prompt contents."""

    class FailingProvider:
        """Simulate a provider failure containing sensitive text."""

        def generate_text_response(self, request: TextGenerationRequest) -> TextGenerationResponse:
            """Raise a provider exception with sensitive details."""

            raise RuntimeError("secret-key and private prompt")

    draft = _ready_draft()
    original_data = draft.model_dump()

    with pytest.raises(ProviderExecutionError) as caught:
        analyze_technical_tradeoffs(draft, FailingProvider())

    assert "secret-key" not in "".join(traceback.format_exception(caught.value))
    assert "private prompt" not in "".join(traceback.format_exception(caught.value))
    assert draft.model_dump() == original_data
