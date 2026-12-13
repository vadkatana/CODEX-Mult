"""Optional future AI Director boundary. Studio has no external provider."""

from typing import Protocol

from . import adapter


class StoryProvider(Protocol):
    def draft(self, text: str, catalog: dict) -> dict:
        """Return Story JSON data only. No shell, file paths or render operations."""
        ...


def propose(provider: StoryProvider, text: str) -> dict:
    """Return a validated draft for author review. Never save or queue it here."""
    story = provider.draft(text, adapter.catalog())
    adapter.validate(story)
    return story
