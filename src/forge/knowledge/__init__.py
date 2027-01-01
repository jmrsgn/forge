"""Validated project knowledge drafts derived from approved discovery."""

from forge.knowledge.architecture_generation import generate_architecture_proposal
from forge.knowledge.documents import KnowledgeDocumentDrafts, render_knowledge_document_drafts
from forge.knowledge.models import (
    ArchitectureComponent,
    ArchitectureProposal,
    DevelopmentRoadmapEntry,
    ProjectKnowledgeDraft,
    TechnicalTradeoff,
    TechnologyCandidate,
    TechnologyReference,
    TradeoffOptionAssessment,
    generate_component_id,
)
from forge.knowledge.stack_evaluation import evaluate_technology_stack
from forge.knowledge.tradeoff_analysis import analyze_technical_tradeoffs
from forge.knowledge.workflow import initialize_project_knowledge

__all__ = [
    "ArchitectureComponent",
    "ArchitectureProposal",
    "DevelopmentRoadmapEntry",
    "KnowledgeDocumentDrafts",
    "ProjectKnowledgeDraft",
    "TechnicalTradeoff",
    "TechnologyCandidate",
    "TechnologyReference",
    "TradeoffOptionAssessment",
    "analyze_technical_tradeoffs",
    "evaluate_technology_stack",
    "generate_architecture_proposal",
    "generate_component_id",
    "initialize_project_knowledge",
    "render_knowledge_document_drafts",
]
