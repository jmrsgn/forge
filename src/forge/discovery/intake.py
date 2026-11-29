"""Capture the original idea for a new project discovery."""

from forge.discovery.models import ProjectDiscovery


def create_initial_discovery(idea: str) -> ProjectDiscovery:
    """Create an initial discovery from the user's unmodified idea."""

    return ProjectDiscovery(original_idea=idea)
