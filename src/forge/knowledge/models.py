"""Domain contracts for a proposed project knowledge draft."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator, model_validator

from forge.discovery.review import (
    ReviewDecisionRecord,
    can_handoff,
    generate_specification_revision_id,
)
from forge.discovery.specification import DiscoverySpecification
from forge.utils.text_utils import NonBlankText

KNOWLEDGE_SCHEMA_VERSION = 1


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


class ArchitectureProposal(BaseModel):
    """A proposed high-level architecture with links to discovery claims."""

    model_config = ConfigDict(extra="forbid")

    title: NonBlankText
    summary: NonBlankText
    rationale: NonBlankText | None = None
    source_item_ids: list[NonBlankText] = Field(default_factory=list)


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
        """Require an eligible source revision and known, unique item references."""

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

        return self
