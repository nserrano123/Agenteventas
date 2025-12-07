"""
Context management backend for document processing and semantic search.

This module provides functionality for:
- Extracting text from various document formats (PDF, DOCX, TXT, MD)
- Chunking text for embedding generation
- Generating embeddings using OpenAI
- Storing embeddings in Supabase with pgvector
- Semantic search over stored documents
"""

import logging
import os
from pathlib import Path
from typing import Any, Optional
from uuid import uuid4

from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings

from database import get_supabase_client

logger = logging.getLogger(__name__)


class ContextDocumentProcessor:
    """
    Processes documents for the agent's knowledge base.

    This class handles:
    - Text extraction from PDF, DOCX, TXT, and MD files
    - Text chunking with overlap for better context
    - Embedding generation using OpenAI
    - Vector storage in Supabase with pgvector
    - Semantic search using vector similarity

    Validates:
        Requirements 21.2, 21.6, 21.7, 21.8
    """

    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        embedding_model: str = "text-embedding-3-small",
    ):
        """
        Initialize the document processor.

        Args:
            chunk_size: Maximum size of text chunks in characters
            chunk_overlap: Number of characters to overlap between chunks
            embedding_model: OpenAI embedding model to use
        """
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", " ", ""],
        )

        self.embedding_model = embedding_model
        self._embeddings = None  # Lazy initialization
        self._supabase = None  # Lazy initialization

        logger.info(
            "ContextDocumentProcessor initialized",
            extra={
                "chunk_size": chunk_size,
                "chunk_overlap": chunk_overlap,
                "embedding_model": embedding_model,
            },
        )

    @property
    def embeddings(self) -> OpenAIEmbeddings:
        """Lazy initialization of embeddings."""
        if self._embeddings is None:
            self._embeddings = OpenAIEmbeddings(
                model=self.embedding_model,
                openai_api_key=os.getenv("OPENAI_API_KEY"),
            )
        return self._embeddings

    @property
    def supabase(self):
        """Lazy initialization of Supabase client."""
        if self._supabase is None:
            self._supabase = get_supabase_client()
        return self._supabase

    async def extract_text(self, file_path: str) -> str:
        """
        Extract text from various file formats.

        Supports: PDF, DOCX, TXT, MD

        Args:
            file_path: Path to the file to extract text from

        Returns:
            Extracted text content

        Raises:
            ValueError: If file type is not supported
            FileNotFoundError: If file does not exist

        Validates:
            Requirements 21.7
        """
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        ext = path.suffix.lower()

        logger.info(
            f"Extracting text from {ext} file",
            extra={"file_path": file_path, "file_type": ext},
        )

        if ext == ".pdf":
            return await self._extract_from_pdf(file_path)
        elif ext == ".docx":
            return await self._extract_from_docx(file_path)
        elif ext in [".txt", ".md"]:
            return await self._extract_from_text(file_path)
        else:
            raise ValueError(
                f"Unsupported file type: {ext}. Supported types: .pdf, .docx, .txt, .md"
            )

    async def _extract_from_pdf(self, file_path: str) -> str:
        """Extract text from PDF file."""
        try:
            from pypdf import PdfReader

            reader = PdfReader(file_path)
            text_parts = []

            for _page_num, page in enumerate(reader.pages):
                text = page.extract_text()
                if text.strip():
                    text_parts.append(text)

            extracted_text = "\n\n".join(text_parts)

            logger.info(
                f"Extracted {len(extracted_text)} characters from PDF",
                extra={
                    "file_path": file_path,
                    "num_pages": len(reader.pages),
                    "text_length": len(extracted_text),
                },
            )

            return extracted_text

        except Exception as e:
            logger.error(
                f"Failed to extract text from PDF: {e}",
                extra={"file_path": file_path, "error_type": type(e).__name__},
            )
            raise

    async def _extract_from_docx(self, file_path: str) -> str:
        """Extract text from DOCX file."""
        try:
            from docx import Document

            doc = Document(file_path)
            text_parts = []

            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text_parts.append(paragraph.text)

            extracted_text = "\n\n".join(text_parts)

            logger.info(
                f"Extracted {len(extracted_text)} characters from DOCX",
                extra={
                    "file_path": file_path,
                    "num_paragraphs": len(doc.paragraphs),
                    "text_length": len(extracted_text),
                },
            )

            return extracted_text

        except Exception as e:
            logger.error(
                f"Failed to extract text from DOCX: {e}",
                extra={"file_path": file_path, "error_type": type(e).__name__},
            )
            raise

    async def _extract_from_text(self, file_path: str) -> str:
        """Extract text from TXT or MD file."""
        try:
            with open(file_path, encoding="utf-8") as f:
                text = f.read()

            logger.info(
                f"Extracted {len(text)} characters from text file",
                extra={"file_path": file_path, "text_length": len(text)},
            )

            return text

        except Exception as e:
            logger.error(
                f"Failed to extract text from file: {e}",
                extra={"file_path": file_path, "error_type": type(e).__name__},
            )
            raise

    async def process_document(
        self,
        file_path: str,
        metadata: dict[str, Any],
    ) -> str:
        """
        Process uploaded document and store in vector database.

        This method:
        1. Extracts text from the document
        2. Splits text into chunks
        3. Generates embeddings for each chunk
        4. Stores embeddings in Supabase

        Args:
            file_path: Path to the document file
            metadata: Metadata about the document (title, description, etc.)

        Returns:
            Document ID (UUID as string)

        Validates:
            Requirements 21.2, 21.7
        """
        try:
            # Extract text from document
            text = await self.extract_text(file_path)

            if not text.strip():
                raise ValueError("Extracted text is empty")

            # Split into chunks
            chunks = self.text_splitter.split_text(text)

            logger.info(
                f"Split document into {len(chunks)} chunks",
                extra={
                    "file_path": file_path,
                    "num_chunks": len(chunks),
                    "total_chars": len(text),
                },
            )

            # Generate document ID
            doc_id = str(uuid4())

            # Process each chunk
            for i, chunk in enumerate(chunks):
                # Generate embedding
                embedding = await self.embeddings.aembed_query(chunk)

                # Prepare chunk metadata
                chunk_metadata = {
                    **metadata,
                    "document_id": doc_id,
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                }

                # Prepare data for insertion
                chunk_data = {
                    "document_id": doc_id,
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "content": chunk,
                    "embedding": embedding,
                    "metadata": chunk_metadata,
                }

                # Store in Supabase
                await self.supabase.execute_with_retry(
                    lambda data=chunk_data: self.supabase.client.table("context_embeddings")
                    .insert(data)
                    .execute()
                )

                logger.debug(
                    f"Stored chunk {i+1}/{len(chunks)}",
                    extra={
                        "document_id": doc_id,
                        "chunk_index": i,
                        "chunk_length": len(chunk),
                    },
                )

            logger.info(
                "Document processed and stored successfully",
                extra={
                    "document_id": doc_id,
                    "num_chunks": len(chunks),
                    "file_path": file_path,
                },
            )

            return doc_id

        except Exception as e:
            logger.error(
                f"Failed to process document: {e}",
                extra={
                    "file_path": file_path,
                    "error_type": type(e).__name__,
                },
            )
            raise

    async def search_context(
        self,
        query: str,
        top_k: int = 3,
        filter_metadata: Optional[dict[str, Any]] = None,
    ) -> list[dict[str, Any]]:
        """
        Search for relevant context using semantic search.

        This method:
        1. Generates an embedding for the query
        2. Performs vector similarity search in Supabase
        3. Returns top-k most similar chunks with scores

        Args:
            query: The search query
            top_k: Number of results to return
            filter_metadata: Optional metadata filters (e.g., {"category": "pricing"})

        Returns:
            List of dictionaries containing:
                - content: The text chunk
                - metadata: Chunk metadata
                - score: Similarity score (0-1, higher is more similar)

        Validates:
            Requirements 21.6
        """
        try:
            # Generate embedding for query
            query_embedding = await self.embeddings.aembed_query(query)

            logger.info(
                "Performing semantic search",
                extra={
                    "query": query[:100],  # Log first 100 chars
                    "top_k": top_k,
                    "has_filters": filter_metadata is not None,
                },
            )

            # Perform vector similarity search using pgvector
            # Using cosine distance (1 - cosine_similarity)
            # Lower distance = more similar
            rpc_params = {
                "query_embedding": query_embedding,
                "match_count": top_k,
            }

            if filter_metadata:
                rpc_params["filter"] = filter_metadata

            result = await self.supabase.execute_with_retry(
                lambda: self.supabase.client.rpc(
                    "match_context_embeddings",
                    rpc_params
                ).execute()
            )

            # Format results
            results = []
            for item in result.data:
                results.append({
                    "content": item["content"],
                    "metadata": item["metadata"],
                    "score": 1 - item["distance"],  # Convert distance to similarity
                })

            logger.info(
                f"Found {len(results)} relevant chunks",
                extra={
                    "query": query[:100],
                    "num_results": len(results),
                    "top_score": results[0]["score"] if results else None,
                },
            )

            return results

        except Exception as e:
            logger.error(
                f"Failed to search context: {e}",
                extra={
                    "query": query[:100],
                    "error_type": type(e).__name__,
                },
            )
            raise

    async def delete_document(self, document_id: str) -> bool:
        """
        Delete a document and all its embeddings.

        Args:
            document_id: UUID of the document to delete

        Returns:
            True if deleted successfully
        """
        try:
            # Delete embeddings (will cascade from document deletion)
            await self.supabase.execute_with_retry(
                lambda: self.supabase.client.table("context_embeddings")
                .delete()
                .eq("document_id", document_id)
                .execute()
            )

            logger.info(
                "Document embeddings deleted",
                extra={"document_id": document_id},
            )

            return True

        except Exception as e:
            logger.error(
                f"Failed to delete document: {e}",
                extra={
                    "document_id": document_id,
                    "error_type": type(e).__name__,
                },
            )
            raise

    async def update_document(
        self,
        document_id: str,
        file_path: str,
        metadata: dict[str, Any],
    ) -> str:
        """
        Update a document by reprocessing it.

        This method:
        1. Deletes existing embeddings
        2. Reprocesses the document
        3. Stores new embeddings with the same document_id

        Args:
            document_id: UUID of the document to update
            file_path: Path to the new document file
            metadata: Updated metadata

        Returns:
            Document ID (same as input)
        """
        try:
            # Delete existing embeddings
            await self.delete_document(document_id)

            # Extract and process new content
            text = await self.extract_text(file_path)
            chunks = self.text_splitter.split_text(text)

            # Process each chunk with the existing document_id
            for i, chunk in enumerate(chunks):
                embedding = await self.embeddings.aembed_query(chunk)

                chunk_metadata = {
                    **metadata,
                    "document_id": document_id,
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                }

                # Prepare data for insertion
                chunk_data = {
                    "document_id": document_id,
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "content": chunk,
                    "embedding": embedding,
                    "metadata": chunk_metadata,
                }

                await self.supabase.execute_with_retry(
                    lambda data=chunk_data: self.supabase.client.table("context_embeddings")
                    .insert(data)
                    .execute()
                )

            logger.info(
                "Document updated successfully",
                extra={
                    "document_id": document_id,
                    "num_chunks": len(chunks),
                },
            )

            return document_id

        except Exception as e:
            logger.error(
                f"Failed to update document: {e}",
                extra={
                    "document_id": document_id,
                    "error_type": type(e).__name__,
                },
            )
            raise


# Global instance for easy access
_context_processor: Optional[ContextDocumentProcessor] = None


def get_context_processor() -> ContextDocumentProcessor:
    """
    Get or create the global ContextDocumentProcessor instance.

    Returns:
        ContextDocumentProcessor instance
    """
    global _context_processor
    if _context_processor is None:
        _context_processor = ContextDocumentProcessor()
    return _context_processor
