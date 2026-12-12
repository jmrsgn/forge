"""Shared Markdown rendering for provenance-bearing discovery claims."""

from forge.discovery.models import DiscoveryItem, InformationSource
from forge.utils.text_utils import escape_inline_markdown


def render_claim(path: str, item: DiscoveryItem, ids: dict[str, str]) -> str:
    """Render one claim with its stable ID, provenance, and evidence reference.

    PROPOSED is the display label for an INFERRED claim; its source is unchanged.
    """

    status = "PROPOSED" if item.source is InformationSource.INFERRED else item.source.value.upper()
    evidence = (
        f"; evidence: {escape_inline_markdown(item.evidence_ref)}" if item.evidence_ref else ""
    )

    return f"- **{escape_inline_markdown(ids[path])}** {escape_inline_markdown(item.statement)} — {status}{evidence}"


def render_claim_section(
    title: str, category: str, items: list[DiscoveryItem], ids: dict[str, str]
) -> list[str]:
    """Render claims or an empty marker beneath a trusted static heading."""

    lines = [f"## {title}", ""]
    lines.extend(render_claim(f"{category}.{index}", item, ids) for index, item in enumerate(items))

    if not items:
        lines.append("_Not specified._")

    return [*lines, ""]
