"""Domain contracts for a proposed project knowledge draft."""

from hashlib import sha256
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator, model_validator

from forge.discovery.review import (
    ReviewDecisionRecord,
    can_handoff,
    generate_specification_revision_id,
)
from forge.discovery.specification import DiscoverySpecification
from forge.utils.text_utils import NonBlankText, normalize_text

KNOWLEDGE_SCHEMA_VERSION = 1


def generate_component_id(name: str) -> str:
    """Derive a stable ID; changing the normalized component name changes the ID."""

    return f"CMP-{sha256(normalize_text(name).encode('utf-8')).hexdigest()[:16]}"


class TechnologyCandidate(BaseModel):
    """A proposed technology for one stack role, with evaluation notes when known."""

    model_config = ConfigDict(extra="forbid")

    role: NonBlankText
    name: NonBlankText
    purpose: NonBlankText | None = None
    rationale: NonBlankText | None = None
    compatibility_notes: NonBlankText | None = None
    cost_complexity_notes: NonBlankText | None = None
    assumptions_limitations: list[NonBlankText] = Field(default_factory=list)
    recommended: StrictBool = False
    source_item_ids: list[NonBlankText] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_recommendation(self) -> Self:
        """Require a reason when a candidate is recommended."""

        if self.recommended and self.rationale is None:
            raise ValueError("Recommended technology requires a rationale")

        return self


class ArchitectureComponent(BaseModel):
    """A proposed component linked to requirements and selected stack candidates.

    Dependencies reference IDs of components this one relies on or communicates with.
    They do not encode build order; runtime interaction cycles may be valid.
    """

    model_config = ConfigDict(extra="forbid")

    id: NonBlankText
    name: NonBlankText
    responsibility: NonBlankText
    depends_on_ids: list[NonBlankText] = Field(default_factory=list)
    technology_refs: dict[NonBlankText, NonBlankText] = Field(default_factory=dict)
    source_item_ids: list[NonBlankText] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_component_identity(self) -> Self:
        """Require a name-derived ID and unique normalized technology roles."""

        if self.id != generate_component_id(self.name):
            raise ValueError("Component ID must match its normalized name")

        normalized_roles = [normalize_text(role) for role in self.technology_refs]

        if len(normalized_roles) != len(set(normalized_roles)):
            raise ValueError("Component technology roles must be unique")

        return self


class ArchitectureProposal(BaseModel):
    """A proposed high-level architecture with linked components and discovery claims."""

    model_config = ConfigDict(extra="forbid")

    title: NonBlankText
    summary: NonBlankText
    rationale: NonBlankText | None = None
    source_item_ids: list[NonBlankText] = Field(default_factory=list)
    boundaries: list[NonBlankText] = Field(default_factory=list)
    external_integrations: list[NonBlankText] = Field(default_factory=list)
    components: list[ArchitectureComponent] = Field(default_factory=list)
    data_flow: NonBlankText | None = None
    persistence_strategy: NonBlankText | None = None
    communication_approach: NonBlankText | None = None
    security_considerations: list[NonBlankText] = Field(default_factory=list)
    reliability_scalability_considerations: list[NonBlankText] = Field(default_factory=list)
    assumptions_limitations: list[NonBlankText] = Field(default_factory=list)
    alternatives: list[NonBlankText] = Field(default_factory=list)
    unresolved_decisions: list[NonBlankText] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_component_references(self) -> Self:
        """Reject duplicate, unknown, or self dependencies while permitting cycles."""

        component_ids = {component.id for component in self.components}
        normalized_names = {normalize_text(component.name) for component in self.components}

        if len(component_ids) != len(self.components) or len(normalized_names) != len(
            self.components
        ):
            raise ValueError("Architecture components must have unique normalized names")

        for component in self.components:
            if len(component.depends_on_ids) != len(set(component.depends_on_ids)):
                raise ValueError("Component dependencies must be unique")

            if component.id in component.depends_on_ids:
                raise ValueError("Component cannot depend on itself")

            if not set(component.depends_on_ids).issubset(component_ids):
                raise ValueError("Component dependency references an unknown component")

        return self


class TechnicalTradeoff(BaseModel):
    """Options for a technical decision and any reasoned preference."""

    model_config = ConfigDict(extra="forbid")

    question: NonBlankText
    options: list[NonBlankText] = Field(min_length=2)
    preferred_option: NonBlankText | None = None
    rationale: NonBlankText | None = None
    source_item_ids: list[NonBlankText] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_preference(self) -> Self:
        """Keep a proposed preference within distinct options and explain it."""

        if len(self.options) != len(set(self.options)):
            raise ValueError("Technical tradeoff options must be unique")

        if self.preferred_option is not None:
            if self.preferred_option not in self.options:
                raise ValueError("Preferred option must be one of the tradeoff options")

            if self.rationale is None:
                raise ValueError("Preferred option requires a rationale")

        return self


class DevelopmentRoadmapEntry(BaseModel):
    """A proposed development phase or outcome linked to discovery claims."""

    model_config = ConfigDict(extra="forbid")

    title: NonBlankText
    outcome: NonBlankText
    source_item_ids: list[NonBlankText] = Field(default_factory=list)


class ProjectKnowledgeDraft(BaseModel):
    """A proposed technical draft sourced from one approved specification snapshot.

    Approval is checked against the supplied discovery state by the initializer.
    Recommendations and preferences in this draft are not approved decisions.
    Callers must supply the latest state; this draft does not establish that an
    approval remains current after it is created.
    """

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    source_specification: DiscoverySpecification
    source_revision_id: NonBlankText
    source_approval: ReviewDecisionRecord
    technology_candidates: list[TechnologyCandidate] = Field(default_factory=list)
    architecture_proposals: list[ArchitectureProposal] = Field(default_factory=list)
    technical_tradeoffs: list[TechnicalTradeoff] = Field(default_factory=list)
    roadmap_entries: list[DevelopmentRoadmapEntry] = Field(default_factory=list)

    @field_validator("source_specification", mode="before")
    @classmethod
    def validate_source_specification_snapshot(cls, value: object) -> object:
        """Revalidate model inputs as independent specification snapshots."""

        if isinstance(value, DiscoverySpecification):
            return value.model_dump()

        return value

    @model_validator(mode="after")
    def validate_source_and_references(self) -> Self:
        """Require eligible source, known item IDs, and selected technology references."""

        expected_revision_id = generate_specification_revision_id(self.source_specification)

        if self.source_revision_id != expected_revision_id:
            raise ValueError("Knowledge source revision does not match its specification")

        if not can_handoff(self.source_specification, self.source_approval):
            raise ValueError("Knowledge source requires an eligible approval")

        valid_item_ids = set(self.source_specification.item_ids.values())
        proposal_groups = (
            self.technology_candidates,
            self.architecture_proposals,
            self.technical_tradeoffs,
            self.roadmap_entries,
        )

        for proposals in proposal_groups:
            for proposal in proposals:
                source_item_ids = proposal.source_item_ids

                if len(source_item_ids) != len(set(source_item_ids)):
                    raise ValueError("Knowledge source item references must be unique")

                if not set(source_item_ids).issubset(valid_item_ids):
                    raise ValueError("Knowledge source item reference is not in the specification")

        recommended_technologies = {
            (normalize_text(candidate.role), normalize_text(candidate.name))
            for candidate in self.technology_candidates
            if candidate.recommended
        }

        for architecture in self.architecture_proposals:
            for component in architecture.components:
                if len(component.source_item_ids) != len(set(component.source_item_ids)):
                    raise ValueError("Component source item references must be unique")

                if not set(component.source_item_ids).issubset(valid_item_ids):
                    raise ValueError("Component source item reference is not in the specification")

                for role, name in component.technology_refs.items():
                    technology_key = (normalize_text(role), normalize_text(name))

                    if technology_key not in recommended_technologies:
                        raise ValueError("Component technology reference is not recommended")

        return self
