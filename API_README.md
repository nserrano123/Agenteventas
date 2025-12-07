# Sales Voice Agent Admin API

FastAPI-based admin panel API for managing context documents and viewing opportunities.

## Features

- **Document Management**: Upload, list, update, and delete context documents
- **Authentication**: Bearer token authentication for admin operations
- **CORS Support**: Configured for frontend access
- **File Processing**: Supports PDF, DOCX, TXT, and MD files
- **Vector Search**: Automatic embedding generation and semantic search
- **Health Checks**: Monitor API and database connectivity

## Running the API

### Development Mode

```bash
# Using the run script
python run_api.py

# Or directly with uvicorn
uv run uvicorn src.api:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at:

- API: http://localhost:8000
- Interactive docs: http://localhost:8000/docs
- Alternative docs: http://localhost:8000/redoc

### Environment Variables

Required environment variables:

```bash
# Supabase Configuration
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-anon-key
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key  # Optional, for admin operations

# OpenAI Configuration (for embeddings)
OPENAI_API_KEY=your-openai-api-key

# Admin Authentication
ADMIN_API_TOKEN=your-secure-admin-token

# CORS Configuration (optional)
ADMIN_PANEL_ORIGINS=http://localhost:3000,http://localhost:3001
```

## API Endpoints

### Health & Info

#### GET /

Returns API information and available endpoints.

#### GET /health

Health check endpoint that verifies database connectivity.

**Response:**

```json
{
  "status": "healthy",
  "database": "connected",
  "timestamp": "2024-01-01T00:00:00Z"
}
```

### Context Management

All context management endpoints require authentication via Bearer token:

```
Authorization: Bearer your-admin-token
```

#### POST /api/admin/context/upload

Upload and process a context document.

**Request:**

- Content-Type: `multipart/form-data`
- Body:
  - `file`: Document file (PDF, DOCX, TXT, or MD)
  - `title`: Document title (required)
  - `description`: Document description (optional)
  - `category`: Document category (default: "general")

**Response:**

```json
{
  "document_id": "uuid",
  "status": "processed",
  "message": "Document 'Title' uploaded and processed successfully"
}
```

**Example:**

```bash
curl -X POST http://localhost:8000/api/admin/context/upload \
  -H "Authorization: Bearer your-admin-token" \
  -F "file=@document.pdf" \
  -F "title=Product Documentation" \
  -F "description=Latest product features" \
  -F "category=product"
```

#### GET /api/admin/context/documents

List all context documents with optional filtering.

**Query Parameters:**

- `category`: Filter by category (optional)
- `status_filter`: Filter by status: active, archived, deleted (optional, default: active)

**Response:**

```json
[
  {
    "id": "uuid",
    "title": "Document Title",
    "description": "Document description",
    "category": "general",
    "filename": "document.pdf",
    "file_size": 1024,
    "file_type": ".pdf",
    "uploaded_by": "admin",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z",
    "status": "active",
    "version": 1
  }
]
```

**Example:**

```bash
curl -X GET "http://localhost:8000/api/admin/context/documents?category=product" \
  -H "Authorization: Bearer your-admin-token"
```

#### DELETE /api/admin/context/documents/{document_id}

Delete a context document and all its embeddings.

**Response:**

```json
{
  "status": "deleted",
  "message": "Document 'Title' deleted successfully",
  "document_id": "uuid"
}
```

**Example:**

```bash
curl -X DELETE http://localhost:8000/api/admin/context/documents/uuid \
  -H "Authorization: Bearer your-admin-token"
```

#### PUT /api/admin/context/documents/{document_id}

Update a context document's metadata and optionally reprocess content.

**Request:**

- Content-Type: `multipart/form-data`
- Body:
  - `file`: New document file (optional)
  - `title`: Updated title (optional)
  - `description`: Updated description (optional)
  - `category`: Updated category (optional)

**Response:**

```json
{
  "id": "uuid",
  "title": "Updated Title",
  "description": "Updated description",
  "category": "updated-category",
  "filename": "document.pdf",
  "file_size": 1024,
  "file_type": ".pdf",
  "uploaded_by": "admin",
  "created_at": "2024-01-01T00:00:00Z",
  "updated_at": "2024-01-02T00:00:00Z",
  "status": "active",
  "version": 2
}
```

**Example:**

```bash
# Update metadata only
curl -X PUT http://localhost:8000/api/admin/context/documents/uuid \
  -H "Authorization: Bearer your-admin-token" \
  -F "title=New Title" \
  -F "description=New description"

# Update with new file (reprocesses content)
curl -X PUT http://localhost:8000/api/admin/context/documents/uuid \
  -H "Authorization: Bearer your-admin-token" \
  -F "file=@new-document.pdf" \
  -F "title=Updated Title"
```

## Testing

Run the test suite:

```bash
# Run all API tests
uv run pytest tests/test_api.py -v

# Run specific test class
uv run pytest tests/test_api.py::TestDocumentUpload -v

# Run with coverage
uv run pytest tests/test_api.py --cov=src/api --cov-report=html
```

## Architecture

### Document Processing Pipeline

1. **Upload**: File is uploaded via multipart form data
2. **Validation**: File type is validated (PDF, DOCX, TXT, MD)
3. **Extraction**: Text is extracted from the document
4. **Chunking**: Text is split into chunks with overlap
5. **Embedding**: OpenAI embeddings are generated for each chunk
6. **Storage**: Embeddings and metadata are stored in Supabase
7. **Indexing**: Vector similarity index enables semantic search

### Authentication

The API uses Bearer token authentication. In production, replace the simple token check with a proper authentication service (e.g., Supabase Auth, Auth0, etc.).

### CORS Configuration

CORS is configured to allow requests from specified origins. Update the `ADMIN_PANEL_ORIGINS` environment variable to include your frontend domain.

## Error Handling

The API returns standard HTTP status codes:

- `200 OK`: Successful request
- `201 Created`: Resource created successfully
- `400 Bad Request`: Invalid request parameters
- `401 Unauthorized`: Missing or invalid authentication token
- `404 Not Found`: Resource not found
- `500 Internal Server Error`: Server error

Error responses include a detail message:

```json
{
  "error": "Error type",
  "detail": "Detailed error message"
}
```

## Integration with Voice Agent

The context documents uploaded through this API are automatically available to the voice agent through the `search_knowledge_base` tool. The agent can search for relevant information during conversations and cite sources in its responses.

## Security Considerations

1. **Authentication**: Use strong, unique tokens for admin access
2. **HTTPS**: Always use HTTPS in production
3. **File Validation**: Only allowed file types are processed
4. **Rate Limiting**: Consider adding rate limiting for production
5. **Input Validation**: All inputs are validated before processing
6. **SQL Injection**: Using Supabase client prevents SQL injection
7. **File Size Limits**: Consider adding file size limits for uploads

## Monitoring

The API includes structured logging for:

- Request processing
- Document operations
- Error conditions
- Performance metrics

Logs include correlation IDs for tracing requests across the system.

## Future Enhancements

- [ ] Add pagination for document listing
- [ ] Implement document versioning UI
- [ ] Add bulk document operations
- [ ] Implement document search by content
- [ ] Add document preview generation
- [ ] Implement role-based access control
- [ ] Add audit logging for all operations
- [ ] Implement rate limiting
- [ ] Add file size limits and validation
- [ ] Support additional file formats (HTML, RTF, etc.)
