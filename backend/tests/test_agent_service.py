"""Tests for AgentService."""
import pytest
from unittest.mock import AsyncMock

from app.services.agent_service import AgentService


def test_agent_service_instantiation():
    mock_db = AsyncMock()
    service = AgentService(mock_db)
    assert service.db is mock_db
    assert hasattr(service, "answer_question")


@pytest.mark.asyncio
async def test_answer_question_returns_answer_when_chunks_found():
    """Agent can answer questions when relevant chunks are found."""
    from app.models import Chunk
    import uuid

    mock_db = AsyncMock()
    service = AgentService(mock_db)

    # Set up document service before calling answer_question
    from app.services.document_service import DocumentService
    service.document_service = DocumentService(mock_db)

    # Create mock chunks with content
    mock_chunk1 = Chunk(
        id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        content="API authentication uses OAuth2 tokens for secure access",
        chunk_index=0,
        token_count=10,
        embedding=None,
    )

    # Mock the document service search to return relevant chunks
    async def mock_search(query, limit=5):
        return [mock_chunk1]

    service.document_service.search = mock_search

    result = await service.answer_question("How do I authenticate with OAuth2?")

    # Verify answer is not the "not found" message
    assert "No relevant information found" not in result

    # Verify answer contains relevant content
    assert "OAuth2" in result or "authenticate" in result.lower()

    # Verify citations section exists
    assert "References:" in result

    # Clean up
    service.document_service.search = mock_search  # restore


@pytest.mark.asyncio
async def test_answer_question_returns_no_info_when_no_chunks():
    """Agent returns appropriate message when no relevant chunks found."""
    mock_db = AsyncMock()
    service = AgentService(mock_db)

    # Set up document service
    from app.services.document_service import DocumentService
    service.document_service = DocumentService(mock_db)

    # Mock search returning empty list
    async def mock_search(query, limit=5):
        return []

    service.document_service.search = mock_search

    result = await service.answer_question("Random question about nothing")

    # Verify it returns the not-found message
    assert "No relevant information found" in result

    # Clean up
    service.document_service.search = mock_search  # restore
