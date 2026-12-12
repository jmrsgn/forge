"""Initialize knowledge drafts from the current approved discovery state."""

from pydantic import ValidationError

from forge.discovery.review import can_handoff
from forge.discovery.state import DiscoveryState
from forge.error.knowledge_errors import KnowledgeHandoffError
from forge.knowledge.models import KNOWLEDGE_SCHEMA_VERSION, ProjectKnowledgeDraft


def initialize_project_knowledge(state: DiscoveryState) -> ProjectKnowledgeDraft:
    """Create a draft only when the supplied state has a current approval.

    The caller must provide the latest DiscoveryState. This workflow does not
    access the filesystem to determine whether a newer state exists.
    """

    if not isinstance(state, DiscoveryState):
        raise KnowledgeHandoffError("A valid discovery state is required")

    try:
        validated_state = DiscoveryState.model_validate(state.model_dump())
    except (ValidationError, ValueError) as exc:
        raise KnowledgeHandoffError("Discovery state is invalid") from exc

    specification = validated_state.specification
    current_decision = validated_state.current_decision

    if current_decision is None or not can_handoff(specification, current_decision):
        raise KnowledgeHandoffError("Current specification requires explicit approval")

    return ProjectKnowledgeDraft(
        schema_version=KNOWLEDGE_SCHEMA_VERSION,
        source_specification=specification,
        source_revision_id=validated_state.specification_revision,
        source_approval=current_decision,
    )
