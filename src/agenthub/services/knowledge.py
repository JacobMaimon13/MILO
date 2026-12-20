"""Deterministic document retrieval for the Phase 1 mock knowledge base."""

import re

from agenthub.domain.models import DocumentMatch
from agenthub.repositories.data import CompanyDataRepository

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
_STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "for",
    "how",
    "i",
    "in",
    "is",
    "of",
    "on",
    "the",
    "to",
    "what",
}


class KnowledgeService:
    """Rank company documents using transparent weighted keyword matching."""

    def __init__(self, repository: CompanyDataRepository) -> None:
        self._repository = repository

    def search(
        self,
        query: str,
        *,
        department: str | None = None,
        limit: int = 5,
    ) -> list[DocumentMatch]:
        tokens = _tokens(query)
        if not tokens:
            raise ValueError("Search query must contain meaningful terms.")
        if not 1 <= limit <= 10:
            raise ValueError("Limit must be between 1 and 10.")

        matches: list[DocumentMatch] = []
        for document in self._repository.documents():
            if department and document.department.casefold() != department.casefold():
                continue
            title_tokens = _tokens(document.title)
            department_tokens = _tokens(document.department)
            content_tokens = _tokens(document.content)
            score = sum(
                (3.0 if token in title_tokens else 0.0)
                + (2.0 if token in department_tokens else 0.0)
                + min(content_tokens.count(token), 3)
                for token in tokens
            )
            phrase = query.strip().casefold()
            if phrase and phrase in document.content.casefold():
                score += 4.0
            if score:
                matches.append(
                    DocumentMatch(
                        document_id=document.id,
                        title=document.title,
                        department=document.department,
                        snippet=_snippet(document.content, tokens),
                        source=document.source,
                        score=score,
                    )
                )
        return sorted(matches, key=lambda match: (-match.score, match.title))[:limit]


def _tokens(value: str) -> list[str]:
    return [
        token
        for token in _TOKEN_PATTERN.findall(value.casefold())
        if token not in _STOP_WORDS
    ]


def _snippet(content: str, tokens: list[str], length: int = 240) -> str:
    lowered = content.casefold()
    positions = [lowered.find(token) for token in tokens if token in lowered]
    start = max(0, min(positions, default=0) - 60)
    end = min(len(content), start + length)
    prefix = "…" if start else ""
    suffix = "…" if end < len(content) else ""
    return f"{prefix}{content[start:end].strip()}{suffix}"
