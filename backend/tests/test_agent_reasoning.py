"""Tests for agent reasoning with RAG + wiki tools."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from app.api.v1.agent import AgentQueryRequest, AgentQueryResponse, CitedChunk, CitedWikiSection


class TestAgentQueryModels:
    """Test Pydantic models for agent query."""

    def test_agent_query_request_min_length(self):
        """Query must have minimum length."""
        with pytest.raises(Exception):
            AgentQueryRequest(query="")  # Should fail validation

    def test_agent_query_request_valid(self):
        """Valid query passes validation."""
        req = AgentQueryRequest(query="What is PostgreSQL?")
        assert req.query == "What is PostgreSQL?"

    def test_cited_chunk_model(self):
        """CitedChunk model works correctly."""
        chunk = CitedChunk(
            id=str(uuid4()),
            document_id=str(uuid4()),
            content="Test chunk content",
            chunk_index=0,
        )
        assert chunk.content == "Test chunk content"
        assert chunk.chunk_index == 0

    def test_cited_wiki_section_model(self):
        """CitedWikiSection model works correctly."""
        section = CitedWikiSection(
            wiki_id=str(uuid4()),
            title="Test Wiki",
            section_heading="Introduction",
            content="Some content",
        )
        assert section.title == "Test Wiki"
        assert section.section_heading == "Introduction"


class TestAgentQueryResponse:
    """Test AgentQueryResponse model."""

    def test_response_minimal(self):
        """Response with minimal fields."""
        response = AgentQueryResponse(
            query="test query",
            answer="test answer",
            citations=[],
            source_count=0,
        )
        assert response.query == "test query"
        assert response.answer == "test answer"
        assert response.source_count == 0

    def test_response_with_citations(self):
        """Response with citations."""
        chunk = CitedChunk(
            id="chunk-1",
            document_id="doc-1",
            content="Relevant info",
            chunk_index=0,
        )
        response = AgentQueryResponse(
            query="test query",
            answer="Based on the available knowledge:",
            citations=[chunk],
            source_count=1,
        )
        assert len(response.citations) == 1
        assert response.source_count == 1
