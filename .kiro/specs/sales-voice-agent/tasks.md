# Implementation Plan: Sales Voice Agent

## Overview

Este plan de implementación convierte el diseño del Sales Voice Agent en tareas ejecutables. Cada tarea construye incrementalmente sobre las anteriores, terminando con un sistema completamente integrado.

## Task List

- [x] 1. Setup project structure and dependencies

  - Create Python project with uv package manager
  - Install LiveKit Agents SDK, LangGraph, FastAPI, Supabase client
  - Configure environment variables and .env.example
  - Set up basic project structure (src/, tests/, etc.)
  - _Requirements: All_

- [x] 2. Create Supabase database schema

  - [x] 2.1 Create opportunities table with all required fields

    - Implement SQL schema for opportunities
    - Add indexes for performance
    - Configure RLS policies
    - _Requirements: 13.1, 13.4, 13.5_

  - [x] 2.2 Create conversations table

    - Implement SQL schema for conversations
    - Link to opportunities with foreign key
    - Add indexes
    - _Requirements: 14.1, 14.3_

  - [x] 2.3 Create context management tables

    - Implement context_documents table
    - Implement context_embeddings table with pgvector
    - Create HNSW index for vector similarity search
    - _Requirements: 21.2, 21.3_

  - [ ] 2.4 Write property test for database schema
    - **Property 25: Required Opportunity Fields**
    - **Validates: Requirements 13.4**

- [ ] 3. Implement Supabase client and data models

  - [ ] 3.1 Create Supabase client wrapper

    - Initialize Supabase client with credentials
    - Implement connection pooling
    - Add error handling and retry logic
    - _Requirements: 16.4_

  - [ ] 3.2 Implement OpportunityData model

    - Create dataclass with all fields
    - Add validation methods
    - Implement CRUD operations
    - _Requirements: 13.1, 13.2, 13.4_

  - [ ] 3.3 Implement ConversationData model

    - Create dataclass with all fields
    - Implement CRUD operations
    - Add transcript accumulation logic
    - _Requirements: 14.1, 14.2, 14.3_

  - [ ]\* 3.4 Write property test for opportunity persistence

    - **Property 22: Opportunity Record Creation**
    - **Validates: Requirements 13.1**

  - [ ]\* 3.5 Write property test for conversation persistence
    - **Property 27: Conversation Record Creation**
    - **Validates: Requirements 14.1**

- [ ] 4. Implement qualification scoring logic

  - [ ] 4.1 Create calculate_qualification_score function

    - Implement scoring algorithm based on requirements 17.1-17.8
    - Add points for company_name (10 points)
    - Add points for pain_points (20 points)
    - Add points for current_software (15 points)
    - Add points for user count > 10 (20 points)
    - Add points for high urgency (15 points)
    - Add points for agreed next_step (20 points)
    - _Requirements: 17.1, 17.2, 17.3, 17.4, 17.5, 17.6, 17.7, 17.8_

  - [ ]\* 4.2 Write property test for scoring algorithm
    - **Property 24: Qualification Score Calculation**
    - **Validates: Requirements 13.3, 17.1-17.8**

- [ ] 5. Implement need domain classification

  - [ ] 5.1 Create classify_need_domain function

    - Implement keyword-based classification
    - Add LLM-based classification for ambiguous cases
    - Return one of: ERP, CRM, TMS, HEALTH, HR, OTHER
    - _Requirements: 6.1, 6.2_

  - [ ]\* 5.2 Write property test for classification

    - **Property 14: Need Domain Classification**
    - **Validates: Requirements 6.1**

  - [ ]\* 5.3 Write property test for ambiguity resolution
    - **Property 15: Ambiguity Resolution**
    - **Validates: Requirements 6.2**

- [ ] 6. Create LangGraph workflow for conversation flow

  - [ ] 6.1 Define ConversationState TypedDict

    - Add all required state fields
    - Include metadata, collected data, and flow control
    - _Requirements: 4.1, 5.1, 5.2, 5.3, 5.4, 6.1_

  - [ ] 6.2 Implement greeting_node

    - Detect language from state
    - Return appropriate greeting in es/en/pt
    - Update state with current_phase
    - _Requirements: 4.1, 4.2, 4.3, 4.4_

  - [ ] 6.3 Implement data_collection_node

    - Request company_name, country, contact info, primary need
    - Track attempts for each field
    - Handle missing data gracefully after 2 attempts
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5_

  - [ ] 6.4 Implement classification_node

    - Call classify_need_domain function
    - Store result in state
    - Handle ambiguous classifications
    - _Requirements: 6.1, 6.2, 6.3_

  - [ ] 6.5 Implement discovery nodes for each domain

    - Create discovery_crm_node with CRM-specific questions
    - Create discovery_erp_node with ERP-specific questions
    - Create discovery_tms_node with TMS-specific questions
    - Create discovery_health_node with Health-specific questions
    - Create discovery_hr_node with HR-specific questions
    - _Requirements: 7.1-7.7, 8.1-8.5, 9.1-9.5, 10.1-10.5, 11.1-11.5_

  - [ ] 6.6 Implement closing_node

    - Generate summary of understood needs (20-30 seconds)
    - Propose next steps (demo, meeting, materials)
    - Confirm contact method
    - Ask about availability
    - _Requirements: 12.1, 12.2, 12.3, 12.4_

  - [ ] 6.7 Implement complete_node

    - Calculate qualification score
    - Save opportunity to Supabase
    - Save conversation to Supabase
    - Thank lead and end gracefully
    - _Requirements: 12.5, 13.3, 13.2_

  - [ ] 6.8 Create workflow graph with edges

    - Define all nodes and transitions
    - Add conditional routing based on classification
    - Compile workflow
    - _Requirements: All workflow requirements_

  - [ ]\* 6.9 Write property test for workflow state transitions
    - **Property 12: Mandatory Data Collection Sequence**
    - **Validates: Requirements 5.1, 5.2, 5.3, 5.4**

- [ ] 7. Implement Fail Fast context and agent instructions

  - [ ] 7.1 Create FAIL_FAST_CONTEXT constant

    - Add company value proposition
    - Add solutions offered
    - Add key differentiators
    - Add sales philosophy
    - _Requirements: 15.3, 15.4_

  - [ ] 7.2 Implement get_agent_instructions function

    - Create instructions in Spanish
    - Create instructions in English
    - Create instructions in Portuguese
    - Include role, communication style, process, and important notes
    - _Requirements: 4.2, 4.3, 4.4, 15.1, 15.2, 15.3, 15.4, 15.5_

  - [ ]\* 7.3 Write property test for absolute promise avoidance
    - **Property 32: Absolute Promise Avoidance**
    - **Validates: Requirements 15.5**

- [ ] 8. Implement LiveKit room management

  - [ ] 8.1 Create LiveKitRoomManager class

    - Implement create_room method
    - Implement generate_token method
    - Add room cleanup logic
    - _Requirements: 1.2, 1.3, 3.1, 3.6_

  - [ ]\* 8.2 Write property test for room uniqueness

    - **Property 5: Room Uniqueness**
    - **Validates: Requirements 3.1**

  - [ ]\* 8.3 Write property test for token generation

    - **Property 1: LiveKit Room Creation on Voice Acceptance**
    - **Validates: Requirements 1.2, 1.3**

  - [ ]\* 8.4 Write property test for resource cleanup
    - **Property 10: Resource Cleanup on Session End**
    - **Validates: Requirements 3.6**

- [ ] 9. Implement Agent Orchestrator

  - [ ] 9.1 Create AgentOrchestrator class

    - Implement create_voice_session method
    - Implement handle_session_end method
    - Add session lifecycle management
    - _Requirements: 1.2, 3.1, 12.5_

  - [ ] 9.2 Configure AgentSession with LangGraph

    - Initialize LangGraph workflow
    - Configure STT for multi-language (es/en/pt)
    - Configure TTS with appropriate voices
    - Configure VAD and turn detection
    - Enable preemptive generation
    - _Requirements: 3.2, 3.3, 3.4, 3.5, 4.1_

  - [ ]\* 9.3 Write property test for multi-language STT configuration

    - **Property 6: Multi-language STT Configuration**
    - **Validates: Requirements 3.2**

  - [ ]\* 9.4 Write property test for multi-language TTS configuration
    - **Property 7: Multi-language TTS Configuration**
    - **Validates: Requirements 3.3**

- [ ] 10. Implement agent tools

  - [ ] 10.1 Create classify_need_domain_tool

    - Wrap classify_need_domain function as FunctionTool
    - Add proper description for LLM
    - _Requirements: 6.1_

  - [ ] 10.2 Create calculate_qualification_score_tool

    - Wrap calculate_qualification_score as FunctionTool
    - Add proper description
    - _Requirements: 13.3, 17.1-17.8_

  - [ ] 10.3 Create save_to_supabase_tool
    - Implement opportunity saving logic
    - Implement conversation saving logic
    - Add error handling
    - _Requirements: 13.1, 13.2, 14.3_

- [ ] 11. Implement context management backend

  - [ ] 11.1 Create ContextDocumentProcessor class

    - Implement text extraction for PDF, DOCX, TXT, MD
    - Implement text chunking with RecursiveCharacterTextSplitter
    - Implement embedding generation with OpenAI
    - Implement vector storage in Supabase
    - _Requirements: 21.2, 21.7_

  - [ ] 11.2 Implement semantic search

    - Create search_context method
    - Use vector similarity search with pgvector
    - Return top-k results with scores
    - _Requirements: 21.6_

  - [ ] 11.3 Create search_knowledge_base tool

    - Wrap search functionality as FunctionTool
    - Format results with citations
    - Add to agent tools
    - _Requirements: 21.6, 21.8_

  - [ ]\* 11.4 Write unit tests for document processing
    - Test PDF extraction
    - Test DOCX extraction
    - Test text chunking
    - _Requirements: 21.7_

- [ ] 12. Implement admin panel API endpoints

  - [ ] 12.1 Create FastAPI app structure

    - Set up FastAPI application
    - Configure CORS for admin panel
    - Add authentication middleware
    - _Requirements: 21.1_

  - [ ] 12.2 Implement POST /api/admin/context/upload

    - Handle file upload
    - Process document with ContextDocumentProcessor
    - Store metadata in Supabase
    - Return document ID
    - _Requirements: 21.2_

  - [ ] 12.3 Implement GET /api/admin/context/documents

    - Query all documents from Supabase
    - Return with metadata
    - _Requirements: 21.3_

  - [ ] 12.4 Implement DELETE /api/admin/context/documents/{id}

    - Delete embeddings
    - Delete document metadata
    - _Requirements: 21.4_

  - [ ] 12.5 Implement PUT /api/admin/context/documents/{id}

    - Update document metadata
    - Reprocess if content changed
    - _Requirements: 21.5_

  - [ ]\* 12.6 Write unit tests for API endpoints
    - Test upload endpoint
    - Test list endpoint
    - Test delete endpoint
    - Test update endpoint
    - _Requirements: 21.2, 21.3, 21.4, 21.5_

- [ ] 13. Implement web intake endpoint

  - [ ] 13.1 Create POST /api/leads/web endpoint

    - Accept lead data (name, email, company, message)
    - Create lead record in Supabase
    - Return voice offer message
    - Generate LiveKit room token if accepted
    - _Requirements: 1.1, 1.2, 1.3_

  - [ ]\* 13.2 Write property test for channel metadata

    - **Property 2: Channel Metadata Persistence**
    - **Validates: Requirements 1.4**

  - [ ]\* 13.3 Write unit test for web greeting
    - Test that endpoint returns expected greeting
    - _Requirements: 1.1_

- [ ] 14. Implement WhatsApp webhook handler

  - [ ] 14.1 Create POST /api/webhooks/whatsapp endpoint

    - Validate webhook signature
    - Extract phone number and message
    - Create/update lead in Supabase
    - Send voice offer via WhatsApp API
    - _Requirements: 2.1, 19.1, 19.2, 19.3, 19.4_

  - [ ] 14.2 Implement WhatsApp API client

    - Send message function
    - Retry logic with exponential backoff (3 attempts)
    - _Requirements: 19.4, 19.5_

  - [ ]\* 14.3 Write property test for webhook signature validation

    - **Property 38: Webhook Signature Validation**
    - **Validates: Requirements 19.1**

  - [ ]\* 14.4 Write property test for WhatsApp retry logic

    - **Property 42: WhatsApp API Retry Logic**
    - **Validates: Requirements 19.5**

  - [ ]\* 14.5 Write property test for response time
    - **Property 3: WhatsApp Response Time**
    - **Validates: Requirements 2.1**

- [ ] 15. Implement PSTN fallback for WhatsApp

  - [ ] 15.1 Create phone number validation function

    - Validate international phone format
    - _Requirements: 2.5_

  - [ ] 15.2 Implement PSTN call initiation

    - Create SIP participant via LiveKit API
    - Connect to LiveKit room
    - Handle call answered event
    - _Requirements: 2.2, 2.3_

  - [ ]\* 15.3 Write property test for phone validation
    - **Property 4: Phone Number Validation**
    - **Validates: Requirements 2.5**

- [ ] 16. Implement error handling and recovery

  - [ ] 16.1 Create ErrorRecoveryManager class

    - Implement handle_stt_failure with retry logic
    - Implement handle_tts_failure with fallback provider
    - Implement handle_llm_failure with graceful degradation
    - Implement handle_database_failure with caching and retry
    - Implement handle_room_creation_failure with notification
    - _Requirements: 16.1, 16.2, 16.3, 16.4, 16.5_

  - [ ]\* 16.2 Write property tests for error recovery
    - **Property 33: STT Failure Recovery**
    - **Property 34: TTS Fallback Mechanism**
    - **Property 35: LLM Failure Graceful Degradation**
    - **Property 36: Database Failure Resilience**
    - **Property 37: Room Creation Failure Notification**
    - **Validates: Requirements 16.1, 16.2, 16.3, 16.4, 16.5**

- [ ] 17. Implement logging and observability

  - [ ] 17.1 Configure structured logging

    - Set up JSON logging format
    - Add correlation IDs to all logs
    - Configure log levels
    - _Requirements: 20.1_

  - [ ] 17.2 Add request logging

    - Log all API requests with timestamp, component, correlation ID
    - _Requirements: 20.1_

  - [ ] 17.3 Add error logging

    - Log errors with stack trace, context, severity
    - _Requirements: 20.2_

  - [ ] 17.4 Add session lifecycle logging

    - Log session start with ID, channel, participant info
    - Log session end with duration, transcript length, score
    - _Requirements: 20.3, 20.4_

  - [ ] 17.5 Add opportunity audit logging

    - Log create/update operations with ID and changed fields
    - _Requirements: 20.5_

  - [ ]\* 17.6 Write property tests for logging
    - **Property 43: Request Logging**
    - **Property 44: Error Logging Detail**
    - **Property 45: Session Start Logging**
    - **Property 46: Session End Metrics Logging**
    - **Property 47: Opportunity Audit Logging**
    - **Validates: Requirements 20.1, 20.2, 20.3, 20.4, 20.5**

- [ ] 18. Create admin panel frontend

  - [ ] 18.1 Set up Next.js project with Fail Fast branding

    - Initialize Next.js app
    - Configure Fail Fast colors (#FF6B35, #004E89, #00D9FF)
    - Set up Tailwind CSS with brand colors
    - _Requirements: 21.1_

  - [ ] 18.2 Implement Context Library page

    - Create document grid view
    - Implement upload button and modal
    - Add document card component
    - _Requirements: 21.2, 21.3_

  - [ ] 18.3 Implement document viewer

    - Create preview component
    - Add edit functionality
    - Add delete confirmation
    - _Requirements: 21.4, 21.5_

  - [ ] 18.4 Implement Opportunities dashboard

    - List all opportunities
    - Show qualification scores
    - Filter by domain, source, score
    - _Requirements: 13.1, 13.3_

  - [ ] 18.5 Implement Conversations viewer

    - List conversations by opportunity
    - Show transcripts
    - Display summaries and extracted entities
    - _Requirements: 14.3, 14.4, 14.5_

  - [ ]\* 18.6 Write unit tests for React components
    - Test document upload flow
    - Test document list rendering
    - Test document viewer
    - _Requirements: 21.2, 21.3, 21.4, 21.5_

- [ ] 19. Integration and end-to-end testing

  - [ ] 19.1 Test complete web flow

    - Lead visits web → accepts voice → completes discovery → data persisted
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 5.1-5.5, 6.1-6.4, 12.1-12.5, 13.1-13.5, 14.1-14.5_

  - [ ] 19.2 Test complete WhatsApp flow

    - Message received → webhook processed → voice offered → session completed
    - _Requirements: 2.1, 2.2, 2.4, 19.1-19.5_

  - [ ] 19.3 Test PSTN fallback flow

    - WhatsApp voice unavailable → PSTN offered → call connected → discovery completed
    - _Requirements: 2.3, 2.5_

  - [ ] 19.4 Test multi-language flows

    - Test Spanish conversation end-to-end
    - Test English conversation end-to-end
    - Test Portuguese conversation end-to-end
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 18.1-18.7_

  - [ ] 19.5 Test context retrieval during conversation
    - Upload test documents
    - Trigger knowledge base search during conversation
    - Verify citations in responses
    - _Requirements: 21.6, 21.8_

- [ ] 20. Deployment preparation

  - [ ] 20.1 Create Dockerfile

    - Multi-stage build for optimization
    - Include all dependencies
    - Configure for LiveKit Cloud deployment
    - _Requirements: All_

  - [ ] 20.2 Create deployment documentation

    - Document environment variables
    - Document deployment steps
    - Document monitoring setup
    - _Requirements: All_

  - [ ] 20.3 Set up CI/CD pipeline
    - Configure GitHub Actions
    - Run tests on every commit
    - Deploy to staging on merge to main
    - _Requirements: All_

- [ ] 21. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.
