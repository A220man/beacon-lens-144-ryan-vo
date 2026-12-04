"""Agent API routes with RAG + wiki tool use."""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from ...database import get_db
from ...services.wiki_service import WikiService
from ...services.document_service import DocumentService

router = APIRouter(prefix="/agent", tags=["agent"])


class AgentQueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000, description="User question or search query")


class CitedChunk(BaseModel):
    id: str
    document_id: str
    content: str
    chunk_index: int
    similarity: float = 0.0


class CitedWikiSection(BaseModel):
    wiki_id: str
    title: str
    section_heading: str
    content: str


class AgentQueryResponse(BaseModel):
    query: str
    answer: str
    citations: List[CitedChunk | CitedWikiSection]
    source_count: int


@router.post("/query", response_model=AgentQueryResponse)
async def agent_query(
    request: AgentQueryRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Answer a user question using RAG + wiki tools.

    Performs semantic search across documents and wiki pages,
    then combines results with citations linking back to source chunks/pages.
    """
    # Search documents for relevant chunks
    doc_service = DocumentService(db)
    wiki_service = WikiService(db)

    # Search documents for relevant chunks
    doc_chunks = await doc_service.search(
        query=request.query,
        limit=5,
    )

    # Search wiki pages for relevant sections
    wiki_results = await wiki_service.search_wiki_pages(query=request.query, limit=5)

    # Build cited chunks from document search
    cited_chunks: List[CitedChunk] = []
    for chunk in doc_chunks:
        cited_chunks.append(CitedChunk(
            id=str(chunk.id),
            document_id=str(chunk.document_id),
            content=chunk.content,
            chunk_index=chunk.chunk_index,
            similarity=getattr(chunk, 'similarity', 0.0),
        ))

    # Build cited wiki sections from wiki search
    cited_wiki: List[CitedWikiSection] = []
    for wiki_page in wiki_results:
        # Split content into sections by heading
        sections = []
        current_section: Optional[str] = None
        current_content: List[str] = []
        
        for line in wiki_page.content.split('\n'):
            if line.startswith('## '):
                if current_section is not None and current_content:
                    sections.append(CitedWikiSection(
                        wiki_id=str(wiki_page.id),
                        title=str(wiki_page.title),
                        section_heading=current_section,
                        content='\n'.join(current_content).strip(),
                    ))
                current_section = line[3:].strip()
                current_content = []
            else:
                current_content.append(line)
        
        # Add last section
        if current_section is not None and current_content:
            sections.append(CitedWikiSection(
                wiki_id=str(wiki_page.id),
                title=str(wiki_page.title),
                section_heading=current_section,
                content='\n'.join(current_content).strip(),
            ))
        
        cited_wiki.extend(sections)

    # Build answer from combined citations
    all_citations = cited_chunks + cited_wiki

    if not all_citations:
        return AgentQueryResponse(
            query=request.query,
            answer="I couldn't find any relevant information in the documents or wiki pages to answer your question.",
            citations=[],
            source_count=0,
        )

    # Generate a simple answer by referencing the most relevant citations
    answer_parts = []
    for citation in all_citations[:5]:  # Top 5 citations
        if isinstance(citation, CitedChunk):
            answer_parts.append(f"- From document {citation.document_id}: {citation.content[:200]}...")
        else:
            answer_parts.append(f"- From wiki '{citation.title}', {citation.section_heading}: {citation.content[:200]}...")

    answer = "Based on the available knowledge:\n" + "\n".join(answer_parts)

    return AgentQueryResponse(
        query=request.query,
        answer=answer,
        citations=all_citations,
        source_count=len(all_citations),
    )
