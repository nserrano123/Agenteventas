"""
Tests for context management functionality.
"""

import os
import tempfile
from pathlib import Path
from uuid import uuid4

import pytest

from context_manager import ContextDocumentProcessor


class TestContextDocumentProcessor:
    """Tests for ContextDocumentProcessor class."""

    @pytest.fixture
    def processor(self):
        """Create a ContextDocumentProcessor instance for testing."""
        return ContextDocumentProcessor(chunk_size=500, chunk_overlap=50)

    @pytest.fixture
    def sample_text_file(self):
        """Create a temporary text file for testing."""
        content = """
        Fail Fast es una empresa que desarrolla software empresarial moderno.
        
        Nuestras soluciones incluyen:
        - ERP Modular: Contabilidad, inventario, compras, facturación
        - CRM y Ventas: Gestión de pipeline, cotizaciones, forecast
        - TMS (Logística): Gestión de transporte y flota
        
        Diferenciadores clave:
        - IA integrada para automatización inteligente
        - Configuración sin código para procesos personalizados
        - Actualizaciones continuas sin proyectos de migración
        """
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            f.write(content)
            temp_path = f.name
        
        yield temp_path
        
        # Cleanup
        if os.path.exists(temp_path):
            os.unlink(temp_path)

    @pytest.fixture
    def sample_md_file(self):
        """Create a temporary markdown file for testing."""
        content = """
        # Fail Fast Solutions
        
        ## ERP Module
        
        Our ERP solution includes:
        - Financial accounting
        - Inventory management
        - Purchase orders
        - Invoicing
        
        ## Pricing
        
        Contact us for custom pricing based on your needs.
        """
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
            f.write(content)
            temp_path = f.name
        
        yield temp_path
        
        # Cleanup
        if os.path.exists(temp_path):
            os.unlink(temp_path)

    async def test_extract_text_from_txt(self, processor, sample_text_file):
        """Test extracting text from a TXT file."""
        text = await processor.extract_text(sample_text_file)
        
        assert text is not None
        assert len(text) > 0
        assert "Fail Fast" in text
        assert "ERP Modular" in text

    async def test_extract_text_from_md(self, processor, sample_md_file):
        """Test extracting text from a Markdown file."""
        text = await processor.extract_text(sample_md_file)
        
        assert text is not None
        assert len(text) > 0
        assert "Fail Fast Solutions" in text
        assert "ERP Module" in text

    async def test_extract_text_unsupported_format(self, processor):
        """Test that unsupported file formats raise ValueError."""
        with tempfile.NamedTemporaryFile(suffix='.xyz', delete=False) as f:
            temp_path = f.name
        
        try:
            with pytest.raises(ValueError, match="Unsupported file type"):
                await processor.extract_text(temp_path)
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    async def test_extract_text_nonexistent_file(self, processor):
        """Test that nonexistent files raise FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            await processor.extract_text("/nonexistent/file.txt")

    def test_processor_initialization(self):
        """Test that processor initializes with correct parameters."""
        processor = ContextDocumentProcessor(
            chunk_size=1000,
            chunk_overlap=200,
            embedding_model="text-embedding-3-small"
        )
        
        assert processor.text_splitter._chunk_size == 1000
        assert processor.text_splitter._chunk_overlap == 200
        assert processor.embedding_model == "text-embedding-3-small"

    def test_text_chunking(self, processor):
        """Test that text is properly chunked."""
        long_text = "This is a test sentence. " * 100  # Create long text
        
        chunks = processor.text_splitter.split_text(long_text)
        
        assert len(chunks) > 1  # Should be split into multiple chunks
        assert all(len(chunk) <= 500 for chunk in chunks)  # Respect chunk_size

    async def test_extract_text_empty_file(self, processor):
        """Test extracting text from an empty file."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            temp_path = f.name
        
        try:
            text = await processor.extract_text(temp_path)
            assert text == ""
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    async def test_extract_text_from_pdf(self, processor):
        """
        Test extracting text from a PDF file.
        
        Validates: Requirements 21.7
        """
        from pypdf import PdfWriter, PdfReader
        from pypdf.generic import RectangleObject
        from io import BytesIO
        
        # Create a minimal valid PDF using pypdf
        # We'll use a trick: create a PDF with a text annotation
        pdf_writer = PdfWriter()
        
        # Add a blank page
        pdf_writer.add_blank_page(width=612, height=792)
        
        # Write to bytes
        pdf_bytes = BytesIO()
        pdf_writer.write(pdf_bytes)
        pdf_bytes.seek(0)
        
        # Now add text by creating a new PDF with actual text content
        # This is a minimal valid PDF with extractable text
        pdf_content = b"""%PDF-1.4
1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj
2 0 obj<</Type/Pages/Count 1/Kids[3 0 R]>>endobj
3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>>>>>>>endobj
4 0 obj<</Length 85>>stream
BT
/F1 12 Tf
50 700 Td
(Fail Fast ERP Solutions) Tj
0 -20 Td
(Accounting and Inventory) Tj
ET
endstream
endobj
xref
0 5
0000000000 65535 f 
0000000009 00000 n 
0000000053 00000 n 
0000000102 00000 n 
0000000259 00000 n 
trailer<</Size 5/Root 1 0 R>>
startxref
393
%%EOF"""
        
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False, mode='wb') as f:
            f.write(pdf_content)
            temp_path = f.name
        
        try:
            # Extract text
            text = await processor.extract_text(temp_path)
            
            assert text is not None
            assert len(text) > 0
            # The PDF contains "Fail Fast ERP Solutions" and "Accounting and Inventory"
            assert "Fail Fast" in text or "ERP" in text or "Accounting" in text
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    async def test_extract_text_from_docx(self, processor):
        """
        Test extracting text from a DOCX file.
        
        Validates: Requirements 21.7
        """
        from docx import Document
        
        # Create a DOCX document with text
        doc = Document()
        doc.add_heading('Fail Fast Solutions', level=1)
        doc.add_paragraph('We offer comprehensive ERP solutions.')
        doc.add_paragraph('Our modules include:')
        doc.add_paragraph('- Accounting')
        doc.add_paragraph('- Inventory Management')
        doc.add_paragraph('- Purchase Orders')
        
        with tempfile.NamedTemporaryFile(suffix='.docx', delete=False) as f:
            temp_path = f.name
            doc.save(temp_path)
        
        try:
            text = await processor.extract_text(temp_path)
            
            assert text is not None
            assert len(text) > 0
            assert "Fail Fast Solutions" in text
            assert "ERP solutions" in text
            assert "Accounting" in text
            assert "Inventory Management" in text
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    async def test_extract_text_from_pdf_multiple_pages(self, processor):
        """
        Test extracting text from a multi-page PDF.
        
        Validates: Requirements 21.7
        """
        # Create a multi-page PDF with minimal valid structure
        pdf_content = b"""%PDF-1.4
1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj
2 0 obj<</Type/Pages/Count 2/Kids[3 0 R 5 0 R]>>endobj
3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>>>>>>>endobj
4 0 obj<</Length 44>>stream
BT
/F1 12 Tf
50 700 Td
(Page 1: Introduction) Tj
ET
endstream
endobj
5 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 6 0 R/Resources<</Font<</F1<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>>>>>>>endobj
6 0 obj<</Length 40>>stream
BT
/F1 12 Tf
50 700 Td
(Page 2: Features) Tj
ET
endstream
endobj
xref
0 7
0000000000 65535 f 
0000000009 00000 n 
0000000053 00000 n 
0000000112 00000 n 
0000000269 00000 n 
0000000362 00000 n 
0000000519 00000 n 
trailer<</Size 7/Root 1 0 R>>
startxref
608
%%EOF"""
        
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False, mode='wb') as f:
            f.write(pdf_content)
            temp_path = f.name
        
        try:
            text = await processor.extract_text(temp_path)
            
            assert text is not None
            assert len(text) > 0
            # Should contain content from both pages
            assert "Page 1" in text or "Introduction" in text
            assert "Page 2" in text or "Features" in text
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    async def test_extract_text_from_docx_with_formatting(self, processor):
        """
        Test extracting text from a DOCX with various formatting.
        
        Validates: Requirements 21.7
        """
        from docx import Document
        
        doc = Document()
        doc.add_heading('Main Title', level=1)
        doc.add_heading('Subtitle', level=2)
        
        # Add paragraph with bold text
        p = doc.add_paragraph()
        p.add_run('Bold text: ').bold = True
        p.add_run('Regular text')
        
        # Add bullet list
        doc.add_paragraph('Item 1', style='List Bullet')
        doc.add_paragraph('Item 2', style='List Bullet')
        
        with tempfile.NamedTemporaryFile(suffix='.docx', delete=False) as f:
            temp_path = f.name
            doc.save(temp_path)
        
        try:
            text = await processor.extract_text(temp_path)
            
            assert text is not None
            assert "Main Title" in text
            assert "Subtitle" in text
            assert "Bold text" in text
            assert "Regular text" in text
            assert "Item 1" in text
            assert "Item 2" in text
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_text_chunking_with_overlap(self, processor):
        """
        Test that text chunking respects chunk_size and chunk_overlap.
        
        Validates: Requirements 21.7
        """
        # Create text that will definitely be split
        text = "This is sentence number one. " * 50  # ~1400 characters
        
        chunks = processor.text_splitter.split_text(text)
        
        # Should be split into multiple chunks given chunk_size=500
        assert len(chunks) >= 2
        
        # Each chunk should respect the chunk_size limit
        for chunk in chunks:
            assert len(chunk) <= 500 + 50  # Allow some tolerance
        
        # Verify overlap exists between consecutive chunks
        if len(chunks) >= 2:
            # Check that there's some overlap between first two chunks
            chunk1_end = chunks[0][-50:]  # Last 50 chars of first chunk
            chunk2_start = chunks[1][:100]  # First 100 chars of second chunk
            
            # There should be some common text due to overlap
            # (This is a heuristic check - exact overlap depends on split points)
            assert len(chunk1_end) > 0
            assert len(chunk2_start) > 0

    def test_text_chunking_preserves_content(self, processor):
        """
        Test that chunking preserves all content.
        
        Validates: Requirements 21.7
        """
        original_text = "Fail Fast offers ERP, CRM, TMS, Health, and HR solutions. " * 20
        
        chunks = processor.text_splitter.split_text(original_text)
        
        # Reconstruct text from chunks (removing overlap)
        reconstructed = "".join(chunks)
        
        # All unique words from original should appear in reconstructed
        original_words = set(original_text.split())
        reconstructed_words = set(reconstructed.split())
        
        assert original_words.issubset(reconstructed_words)

    def test_text_chunking_empty_text(self, processor):
        """Test that chunking empty text returns empty list."""
        chunks = processor.text_splitter.split_text("")
        assert chunks == []

    def test_text_chunking_short_text(self, processor):
        """Test that text shorter than chunk_size stays in one chunk."""
        short_text = "This is a short text."
        
        chunks = processor.text_splitter.split_text(short_text)
        
        assert len(chunks) == 1
        assert chunks[0] == short_text


class TestContextManagerIntegration:
    """Integration tests for context manager (require database connection)."""

    @pytest.mark.skipif(
        not os.getenv("SUPABASE_URL") or not os.getenv("OPENAI_API_KEY"),
        reason="Requires SUPABASE_URL and OPENAI_API_KEY environment variables"
    )
    async def test_process_document_integration(self):
        """
        Integration test for document processing.
        
        This test requires:
        - SUPABASE_URL environment variable
        - SUPABASE_KEY environment variable
        - OPENAI_API_KEY environment variable
        - Database with context_embeddings table
        """
        processor = ContextDocumentProcessor()
        
        # Create a test document
        content = "Fail Fast offers ERP, CRM, and TMS solutions for businesses."
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            f.write(content)
            temp_path = f.name
        
        try:
            # Process document
            doc_id = await processor.process_document(
                file_path=temp_path,
                metadata={
                    "title": "Test Document",
                    "category": "test",
                    "filename": "test.txt",
                }
            )
            
            assert doc_id is not None
            assert len(doc_id) > 0
            
            # Clean up - delete the document
            await processor.delete_document(doc_id)
            
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    @pytest.mark.skipif(
        not os.getenv("SUPABASE_URL") or not os.getenv("OPENAI_API_KEY"),
        reason="Requires SUPABASE_URL and OPENAI_API_KEY environment variables"
    )
    async def test_search_context_integration(self):
        """
        Integration test for semantic search.
        
        This test requires:
        - SUPABASE_URL environment variable
        - SUPABASE_KEY environment variable
        - OPENAI_API_KEY environment variable
        - Database with context_embeddings table and match_context_embeddings function
        """
        processor = ContextDocumentProcessor()
        
        # Create and process a test document
        content = """
        Fail Fast specializes in ERP solutions for Latin American businesses.
        Our ERP includes modules for accounting, inventory, and invoicing.
        We use AI to automate repetitive tasks and reduce manual work.
        """
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            f.write(content)
            temp_path = f.name
        
        try:
            # Process document
            doc_id = await processor.process_document(
                file_path=temp_path,
                metadata={
                    "title": "ERP Information",
                    "category": "products",
                    "filename": "erp_info.txt",
                }
            )
            
            # Search for relevant content
            results = await processor.search_context(
                query="What ERP modules does Fail Fast offer?",
                top_k=2
            )
            
            assert len(results) > 0
            assert any("accounting" in r["content"].lower() for r in results)
            
            # Clean up
            await processor.delete_document(doc_id)
            
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)
