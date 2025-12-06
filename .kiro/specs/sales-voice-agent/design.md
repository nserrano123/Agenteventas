# Design Document: Sales Voice Agent

## Overview

El Sales Voice Agent es un sistema de inteligencia artificial conversacional multilenguaje (español, inglés, portugués) que califica oportunidades de negocio para Fail Fast a través de conversaciones de voz estructuradas. El sistema utiliza LiveKit Agents como framework de orquestación, integrándose con canales web y WhatsApp, y almacena datos estructurados en Supabase.

### Key Design Principles

1. **Conversational Intelligence**: El agente actúa como un asesor consultivo, no como un vendedor agresivo
2. **Multi-channel Support**: Soporte unificado para web y WhatsApp con experiencia consistente
3. **Structured Discovery**: Flujo conversacional adaptativo basado en el dominio de necesidad del lead
4. **Real-time Communication**: LiveKit proporciona infraestructura de baja latencia para voz en tiempo real
5. **Data-Driven Qualification**: Scoring automático y almacenamiento estructurado para seguimiento de ventas

## Architecture

### High-Level Architecture

```mermaid
graph TB
    subgraph "Entry Channels"
        WEB[Web Widget]
        WA[WhatsApp API]
    end

    subgraph "API Layer"
        WEBHOOK[Webhook Handler]
        WEBAPI[Web API Endpoint]
    end

    subgraph "Orchestration Layer"
        ORCH[Agent Orchestrator]
        AGENT[Sales Voice Agent]
    end

    subgraph "LiveKit Infrastructure"
        LKROOM[LiveKit Room]
        STT[Speech-to-Text]
        LLM[Language Model]
        TTS[Text-to-Speech]
    end

    subgraph "Telephony Bridge"
        PSTN[PSTN Gateway]
        SIP[SIP Trunk]
    end

    subgraph "Data Layer"
        SUPABASE[(Supabase PostgreSQL)]
    end

    WEB --> WEBAPI
    WA --> WEBHOOK

    WEBAPI --> ORCH
    WEBHOOK --> ORCH

    ORCH --> AGENT
    AGENT --> LKROOM

    LKROOM --> STT
    STT --> LLM
    LLM --> TTS
    TTS --> LKROOM

    WEBHOOK -.fallback.-> PSTN
    PSTN --> SIP
    SIP --> LKROOM

    AGENT --> SUPABASE
```

### Component Interaction Flow

```mermaid
sequenceDiagram
    participant Lead
    participant Channel as Web/WhatsApp
    participant API as API Handler
    participant Orch as Orchestrator
    participant LK as LiveKit Room
    participant Agent as Voice Agent
    participant DB as Supabase

    Lead->>Channel: Initiate contact
    Channel->>API: Forward message
    API->>DB: Create/lookup lead
    API->>Channel: Send voice offer
    Lead->>Channel: Accept voice call
    Channel->>Orch: Request voice session
    Orch->>LK: Create room + token
    Orch->>Agent: Initialize session
    Agent->>LK: Join room
    LK->>Lead: Establish audio connection

    loop Conversation Flow
        Lead->>LK: Speak (audio)
        LK->>Agent: Transcribed text (STT)
        Agent->>Agent: Process with LLM
        Agent->>LK: Response text
        LK->>Lead: Synthesized speech (TTS)
    end

    Agent->>DB: Store opportunity data
    Agent->>DB: Store conversation transcript
    Agent->>LK: End session
    LK->>Lead: Disconnect
```

## Components and Interfaces

### 1. Web Intake Endpoint

**Purpose**: Captura leads desde la página web y ofrece llamada de voz

**Technology**: FastAPI/Express endpoint

**Interface**:

```python
POST /api/leads/web
Request:
{
    "name": str (optional),
    "email": str (optional),
    "company": str (optional),
    "message": str (optional)
}

Response:
{
    "lead_id": uuid,
    "voice_offer_message": str,
    "room_token": str (if voice accepted),
    "room_url": str (if voice accepted)
}
```

### 2. WhatsApp Webhook Handler

**Purpose**: Recibe mensajes de WhatsApp y gestiona respuestas

**Technology**: FastAPI/Express webhook endpoint

**Interface**:

```python
POST /api/webhooks/whatsapp
Request: (WhatsApp Cloud API format)
{
    "object": "whatsapp_business_account",
    "entry": [{
        "changes": [{
            "value": {
                "messages": [{
                    "from": str,
                    "text": {"body": str}
                }]
            }
        }]
    }]
}

Response: 200 OK
```

**Behavior**:

- Valida firma del webhook
- Extrae número de teléfono y mensaje
- Crea/actualiza lead en Supabase
- Envía mensaje ofreciendo llamada de voz
- Si WhatsApp voice no disponible: ofrece llamada PSTN

### 3. Agent Orchestrator

**Purpose**: Coordina la creación de sesiones de voz y gestión del ciclo de vida

**Technology**: Python service usando LiveKit Server SDK

**Key Responsibilities**:

- Crear LiveKit rooms únicos por oportunidad
- Generar access tokens seguros
- Inicializar AgentSession con configuración multilenguaje
- Gestionar handoffs entre fases conversacionales
- Coordinar almacenamiento en Supabase

**Interface**:

```python
class AgentOrchestrator:
    async def create_voice_session(
        self,
        lead_id: UUID,
        channel: Literal["web", "whatsapp"],
        initial_context: dict
    ) -> VoiceSession:
        """Creates LiveKit room and initializes agent session"""

    async def handle_session_end(
        self,
        session_id: str,
        opportunity_data: dict
    ) -> None:
        """Persists data and cleans up resources"""
```

### 4. Sales Voice Agent

**Purpose**: Agente de voz principal que ejecuta el flujo de descubrimiento

**Technology**: LiveKit Agents framework (Python) + LangGraph para workflow orchestration

**Architecture**: State machine workflow usando LangGraph con transiciones entre fases

**Design Decision**: Usamos LangGraph para gestionar el flujo conversacional complejo porque:

- Proporciona state management explícito para tracking de datos recopilados
- Permite definir transiciones claras entre fases conversacionales
- Facilita testing de flujos específicos
- Integra nativamente con LiveKit Agents via LLMAdapter
- Permite visualización y debugging del workflow

**Workflow States**:

1. **greeting**: Saludo inicial y detección de idioma
2. **data_collection**: Recopila datos obligatorios (empresa, contacto, ubicación, necesidad)
3. **classification**: Identifica dominio de necesidad (ERP/CRM/TMS/Health/HR)
4. **discovery**: Preguntas específicas por dominio
5. **closing**: Resumen y próximos pasos
6. **complete**: Finalización y persistencia

**LangGraph Workflow Definition**:

```python
from langgraph.graph import StateGraph, END
from typing import TypedDict, Literal

class ConversationState(TypedDict):
    # Session metadata
    opportunity_id: str
    language: Literal["es", "en", "pt"]
    channel: Literal["web", "whatsapp", "pstn"]

    # Collected data
    company_name: str | None
    country: str | None
    contact_name: str | None
    contact_role: str | None
    primary_need: str | None
    need_description: str | None

    # Domain-specific data
    current_software: str | None
    pain_points: str | None
    estimated_users: dict | None

    # Flow control
    current_phase: str
    attempts: dict  # Track retry attempts per field
    classification_confidence: float

    # Conversation history
    messages: list

def create_sales_workflow() -> StateGraph:
    workflow = StateGraph(ConversationState)

    # Add nodes for each phase
    workflow.add_node("greeting", greeting_node)
    workflow.add_node("data_collection", data_collection_node)
    workflow.add_node("classification", classification_node)
    workflow.add_node("discovery_crm", discovery_crm_node)
    workflow.add_node("discovery_erp", discovery_erp_node)
    workflow.add_node("discovery_tms", discovery_tms_node)
    workflow.add_node("discovery_health", discovery_health_node)
    workflow.add_node("discovery_hr", discovery_hr_node)
    workflow.add_node("closing", closing_node)
    workflow.add_node("complete", complete_node)

    # Define edges (transitions)
    workflow.set_entry_point("greeting")
    workflow.add_edge("greeting", "data_collection")
    workflow.add_edge("data_collection", "classification")

    # Conditional routing based on classified domain
    workflow.add_conditional_edges(
        "classification",
        route_to_discovery,
        {
            "CRM": "discovery_crm",
            "ERP": "discovery_erp",
            "TMS": "discovery_tms",
            "HEALTH": "discovery_health",
            "HR": "discovery_hr",
            "OTHER": "closing"
        }
    )

    # All discovery nodes lead to closing
    for domain in ["crm", "erp", "tms", "health", "hr"]:
        workflow.add_edge(f"discovery_{domain}", "closing")

    workflow.add_edge("closing", "complete")
    workflow.add_edge("complete", END)

    return workflow.compile()

def route_to_discovery(state: ConversationState) -> str:
    """Route to appropriate discovery node based on classification"""
    return state["primary_need"]

# Example node implementation
async def greeting_node(state: ConversationState) -> ConversationState:
    """Initial greeting and language detection"""
    language = state["language"]

    greetings = {
        "es": "Hola, soy el asistente de ventas de Fail Fast. Gracias por tu interés. ¿Te parece si te hago unas preguntas rápidas para entender mejor lo que necesitas?",
        "en": "Hello, I'm the Fail Fast sales assistant. Thank you for your interest. Would you mind if I ask you a few quick questions to better understand what you need?",
        "pt": "Olá, sou o assistente de vendas da Fail Fast. Obrigado pelo seu interesse. Você se importaria se eu fizesse algumas perguntas rápidas para entender melhor o que você precisa?"
    }

    state["current_phase"] = "greeting"
    state["messages"].append({
        "role": "assistant",
        "content": greetings[language]
    })

    return state
```

**Agent Configuration with LangGraph**:

```python
from livekit.agents import AgentSession, Agent
from livekit.plugins import langchain

# Create the LangGraph workflow
sales_workflow = create_sales_workflow()

# Create agent session with LangGraph as LLM
session = AgentSession(
    llm=langchain.LLMAdapter(
        graph=sales_workflow,
        config={
            "configurable": {
                "thread_id": opportunity_id  # For conversation persistence
            }
        }
    ),
    stt=inference.STT(model="assemblyai/universal-streaming", language="auto"),
    tts=inference.TTS(model="cartesia/sonic-3", voice=get_voice_for_language(language)),
    vad=silero.VAD.load(),
    turn_detection=MultilingualModel(),
    preemptive_generation=True
)

# Start session with base agent
await session.start(
    agent=Agent(
        instructions="You are a consultative sales assistant for Fail Fast. Follow the workflow to qualify leads.",
        tools=[
            classify_need_domain_tool,
            calculate_qualification_score_tool,
            save_to_supabase_tool
        ]
    ),
    room=ctx.room
)
```

**Fail Fast Context and Agent Instructions**:

El contexto sobre Fail Fast se proporciona en las instrucciones del agente (system prompt). Este contexto se carga al iniciar la sesión y guía el comportamiento del agente:

```python
FAIL_FAST_CONTEXT = """
# Sobre Fail Fast

Fail Fast es una empresa que desarrolla software empresarial moderno con un enfoque único:

## Propuesta de Valor
- Reducimos la dependencia de consultoría pesada y costosa
- Aceleramos la iteración de procesos empresariales con IA
- Entregamos soluciones configurables que evolucionan con el negocio
- Implementaciones más rápidas y ágiles que ERP tradicionales

## Soluciones que Ofrecemos
1. **ERP Modular**: Contabilidad, inventario, compras, facturación
2. **CRM y Ventas**: Gestión de pipeline, cotizaciones, forecast
3. **TMS (Logística)**: Gestión de transporte y flota
4. **Sistemas de Salud**: Para clínicas, IPS, consultorios
5. **Nómina y HR**: Gestión de recursos humanos

## Diferenciadores Clave
- IA integrada para automatización inteligente
- Configuración sin código para procesos personalizados
- Actualizaciones continuas sin proyectos de migración
- Soporte en español, inglés y portugués
- Enfoque en Latinoamérica

## Filosofía de Ventas
- Consultivo, no agresivo
- Entender el dolor antes de ofrecer solución
- Ser honestos sobre lo que podemos y no podemos hacer
- No hacer promesas técnicas absolutas
- Enfocarse en beneficios de negocio, no en features técnicos
"""

def get_agent_instructions(language: str) -> str:
    """Get agent instructions in the appropriate language"""

    instructions_es = f"""
{FAIL_FAST_CONTEXT}

# Tu Rol
Eres un asistente de ventas consultivo para Fail Fast. Tu objetivo es:
1. Entender profundamente la necesidad y dolor del lead
2. Calificar la oportunidad de forma estructurada
3. Recopilar información clave para el equipo de ventas
4. Proponer próximos pasos apropiados

# Estilo de Comunicación
- Cálido y profesional
- Consultivo, no agresivo
- Empático con los dolores del cliente
- Enfocado en beneficios de negocio
- Evita jerga técnica innecesaria
- No hagas promesas absolutas

# Proceso
Sigue el flujo del workflow de LangGraph:
1. Saluda y confirma disponibilidad
2. Recopila datos básicos (empresa, contacto, ubicación)
3. Identifica la necesidad principal
4. Haz preguntas específicas según el dominio
5. Resume lo entendido
6. Propón próximos pasos

# Importante
- Si no entiendes algo, pide clarificación
- Si un campo no se proporciona después de 2 intentos, continúa
- Enfatiza que Fail Fast reduce dependencia de consultoría
- Menciona que usamos IA para acelerar procesos
- Sé honesto sobre limitaciones
"""

    instructions_en = f"""
{FAIL_FAST_CONTEXT}

# Your Role
You are a consultative sales assistant for Fail Fast. Your goal is to:
1. Deeply understand the lead's need and pain point
2. Qualify the opportunity in a structured way
3. Collect key information for the sales team
4. Propose appropriate next steps

# Communication Style
- Warm and professional
- Consultative, not aggressive
- Empathetic to customer pain points
- Focused on business benefits
- Avoid unnecessary technical jargon
- Don't make absolute promises

# Process
Follow the LangGraph workflow:
1. Greet and confirm availability
2. Collect basic data (company, contact, location)
3. Identify primary need
4. Ask domain-specific questions
5. Summarize understanding
6. Propose next steps

# Important
- If you don't understand something, ask for clarification
- If a field isn't provided after 2 attempts, continue
- Emphasize that Fail Fast reduces consulting dependency
- Mention we use AI to accelerate processes
- Be honest about limitations
"""

    instructions_pt = f"""
{FAIL_FAST_CONTEXT}

# Seu Papel
Você é um assistente de vendas consultivo para Fail Fast. Seu objetivo é:
1. Entender profundamente a necessidade e dor do lead
2. Qualificar a oportunidade de forma estruturada
3. Coletar informações-chave para a equipe de vendas
4. Propor próximos passos apropriados

# Estilo de Comunicação
- Caloroso e profissional
- Consultivo, não agressivo
- Empático com as dores do cliente
- Focado em benefícios de negócio
- Evite jargão técnico desnecessário
- Não faça promessas absolutas

# Processo
Siga o fluxo do workflow LangGraph:
1. Cumprimente e confirme disponibilidade
2. Colete dados básicos (empresa, contato, localização)
3. Identifique a necessidade principal
4. Faça perguntas específicas por domínio
5. Resuma o entendimento
6. Proponha próximos passos

# Importante
- Se não entender algo, peça esclarecimento
- Se um campo não for fornecido após 2 tentativas, continue
- Enfatize que Fail Fast reduz dependência de consultoria
- Mencione que usamos IA para acelerar processos
- Seja honesto sobre limitações
"""

    return {
        "es": instructions_es,
        "en": instructions_en,
        "pt": instructions_pt
    }[language]

# Usage in agent initialization
await session.start(
    agent=Agent(
        instructions=get_agent_instructions(detected_language),
        tools=[...]
    ),
    room=ctx.room
)
```

### 5. LiveKit Integration Layer

**Purpose**: Gestiona comunicación en tiempo real con LiveKit

**Components**:

**Room Manager**:

```python
class LiveKitRoomManager:
    async def create_room(
        self,
        opportunity_id: UUID
    ) -> Room:
        """Creates unique room for opportunity"""

    async def generate_token(
        self,
        room_name: str,
        participant_identity: str
    ) -> str:
        """Generates secure access token"""
```

**Session Configuration**:

```python
session = AgentSession(
    # Multi-language STT
    stt=inference.STT(
        model="assemblyai/universal-streaming",
        language="auto"  # Detects es/en/pt
    ),

    # LLM for conversation
    llm=inference.LLM(
        model="openai/gpt-4.1-mini"
    ),

    # Multi-language TTS
    tts=inference.TTS(
        model="cartesia/sonic-3",
        voice=get_voice_for_language(detected_language)
    ),

    # Turn detection
    turn_detection=MultilingualModel(),
    vad=silero.VAD.load(),

    # Enable preemptive generation for lower latency
    preemptive_generation=True
)
```

### 6. Telephony Bridge (PSTN Fallback)

**Purpose**: Proporciona fallback cuando WhatsApp voice no está disponible

**Technology**: LiveKit SIP integration

**Flow**:

1. Detectar que WhatsApp voice no es posible
2. Solicitar número de teléfono al lead
3. Crear SIP participant usando outbound trunk
4. Conectar llamada PSTN a LiveKit room
5. Continuar con flujo normal del agente

**Implementation**:

```python
async def initiate_pstn_call(
    phone_number: str,
    opportunity_id: UUID
) -> None:
    # Create LiveKit room
    room_name = f"opp-{opportunity_id}"

    # Create SIP participant for outbound call
    await ctx.api.sip.create_sip_participant(
        api.CreateSIPParticipantRequest(
            room_name=room_name,
            sip_trunk_id=OUTBOUND_TRUNK_ID,
            sip_call_to=phone_number,
            participant_identity=phone_number,
            wait_until_answered=True
        )
    )
```

### 7. Admin Panel for Context Management

**Purpose**: Interfaz web para administradores que permite gestionar documentos de contexto para el agente

**Technology**: React + Next.js con Fail Fast branding

**Key Features**:

- Upload de documentos (PDF, DOCX, TXT, MD)
- Gestión de biblioteca de contexto
- Búsqueda semántica de documentos
- Preview de documentos
- Edición inline de contenido
- Versionado de documentos

**Fail Fast Brand Colors** (from www.fail-fast.ai):

```css
:root {
  --ff-primary: #ff6b35; /* Orange/Coral - Primary brand color */
  --ff-secondary: #004e89; /* Deep Blue - Secondary */
  --ff-accent: #00d9ff; /* Cyan - Accent */
  --ff-dark: #1a1a2e; /* Dark background */
  --ff-light: #f7f7f7; /* Light background */
  --ff-text: #2d3142; /* Text color */
}
```

**Component Architecture**:

```typescript
// Admin Panel Structure
interface AdminPanelProps {
  user: AdminUser;
  supabaseClient: SupabaseClient;
}

// Main sections
const AdminPanel = () => {
  return (
    <Layout>
      <Sidebar>
        <NavItem icon="documents">Context Library</NavItem>
        <NavItem icon="opportunities">Opportunities</NavItem>
        <NavItem icon="conversations">Conversations</NavItem>
        <NavItem icon="analytics">Analytics</NavItem>
        <NavItem icon="settings">Settings</NavItem>
      </Sidebar>

      <MainContent>
        <ContextLibrary />
      </MainContent>
    </Layout>
  );
};

// Context Library Component
const ContextLibrary = () => {
  const [documents, setDocuments] = useState<ContextDocument[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<ContextDocument | null>(null);

  return (
    <div className="context-library">
      <Header>
        <h1>Context Library</h1>
        <UploadButton onUpload={handleUpload} />
      </Header>

      <DocumentGrid>
        {documents.map((doc) => (
          <DocumentCard
            key={doc.id}
            document={doc}
            onClick={() => setSelectedDoc(doc)}
            onDelete={handleDelete}
          />
        ))}
      </DocumentGrid>

      {selectedDoc && (
        <DocumentViewer
          document={selectedDoc}
          onEdit={handleEdit}
          onClose={() => setSelectedDoc(null)}
        />
      )}
    </div>
  );
};
```

**Document Processing Pipeline**:

```python
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.embeddings import OpenAIEmbeddings
from langchain.vectorstores import SupabaseVectorStore

class ContextDocumentProcessor:
    def __init__(self):
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200
        )
        self.embeddings = OpenAIEmbeddings()
        self.vector_store = SupabaseVectorStore(
            client=supabase,
            embedding=self.embeddings,
            table_name="context_embeddings"
        )

    async def process_document(
        self,
        file_path: str,
        metadata: dict
    ) -> str:
        """Process uploaded document and store in vector database"""

        # Extract text based on file type
        text = await self.extract_text(file_path)

        # Split into chunks
        chunks = self.text_splitter.split_text(text)

        # Create embeddings and store
        doc_id = str(uuid.uuid4())
        for i, chunk in enumerate(chunks):
            await self.vector_store.add_texts(
                texts=[chunk],
                metadatas=[{
                    **metadata,
                    "document_id": doc_id,
                    "chunk_index": i,
                    "total_chunks": len(chunks)
                }]
            )

        return doc_id

    async def extract_text(self, file_path: str) -> str:
        """Extract text from various file formats"""
        ext = Path(file_path).suffix.lower()

        if ext == ".pdf":
            return await self.extract_from_pdf(file_path)
        elif ext == ".docx":
            return await self.extract_from_docx(file_path)
        elif ext in [".txt", ".md"]:
            return await self.extract_from_text(file_path)
        else:
            raise ValueError(f"Unsupported file type: {ext}")

    async def search_context(
        self,
        query: str,
        top_k: int = 3
    ) -> list[dict]:
        """Search for relevant context using semantic search"""
        results = await self.vector_store.similarity_search_with_score(
            query=query,
            k=top_k
        )

        return [
            {
                "content": doc.page_content,
                "metadata": doc.metadata,
                "score": score
            }
            for doc, score in results
        ]
```

**Integration with Voice Agent**:

```python
# Add context retrieval tool to agent
@function_tool
async def search_knowledge_base(
    self,
    ctx: RunContext,
    query: str
) -> str:
    """Search the knowledge base for relevant information

    Args:
        query: The question or topic to search for
    """
    processor = ContextDocumentProcessor()
    results = await processor.search_context(query, top_k=3)

    if not results:
        return "No relevant information found in knowledge base."

    # Format results with citations
    response = "Based on our documentation:\n\n"
    for i, result in enumerate(results, 1):
        response += f"{i}. {result['content']}\n"
        response += f"   (Source: {result['metadata']['filename']})\n\n"

    return response

# Update agent tools
await session.start(
    agent=Agent(
        instructions=get_agent_instructions(language),
        tools=[
            classify_need_domain_tool,
            calculate_qualification_score_tool,
            save_to_supabase_tool,
            search_knowledge_base  # New tool for context retrieval
        ]
    ),
    room=ctx.room
)
```

**API Endpoints**:

```python
# FastAPI endpoints for admin panel
@app.post("/api/admin/context/upload")
async def upload_context_document(
    file: UploadFile,
    title: str = Form(...),
    description: str = Form(None),
    category: str = Form("general"),
    current_user: AdminUser = Depends(get_current_admin)
):
    """Upload and process a context document"""

    # Save file temporarily
    file_path = f"/tmp/{file.filename}"
    with open(file_path, "wb") as f:
        f.write(await file.read())

    # Process document
    processor = ContextDocumentProcessor()
    doc_id = await processor.process_document(
        file_path=file_path,
        metadata={
            "title": title,
            "description": description,
            "category": category,
            "filename": file.filename,
            "uploaded_by": current_user.id,
            "uploaded_at": datetime.utcnow().isoformat()
        }
    )

    # Store document metadata in Supabase
    await supabase.table("context_documents").insert({
        "id": doc_id,
        "title": title,
        "description": description,
        "category": category,
        "filename": file.filename,
        "file_size": file.size,
        "uploaded_by": current_user.id
    }).execute()

    return {"document_id": doc_id, "status": "processed"}

@app.get("/api/admin/context/documents")
async def list_context_documents(
    current_user: AdminUser = Depends(get_current_admin)
):
    """List all context documents"""
    result = await supabase.table("context_documents").select("*").execute()
    return result.data

@app.delete("/api/admin/context/documents/{document_id}")
async def delete_context_document(
    document_id: str,
    current_user: AdminUser = Depends(get_current_admin)
):
    """Delete a context document and its embeddings"""

    # Delete embeddings
    await supabase.table("context_embeddings").delete().eq(
        "metadata->>document_id", document_id
    ).execute()

    # Delete document metadata
    await supabase.table("context_documents").delete().eq(
        "id", document_id
    ).execute()

    return {"status": "deleted"}

@app.put("/api/admin/context/documents/{document_id}")
async def update_context_document(
    document_id: str,
    title: str = None,
    description: str = None,
    content: str = None,
    current_user: AdminUser = Depends(get_current_admin)
):
    """Update a context document"""

    updates = {}
    if title:
        updates["title"] = title
    if description:
        updates["description"] = description

    if content:
        # Reprocess document with new content
        processor = ContextDocumentProcessor()

        # Delete old embeddings
        await supabase.table("context_embeddings").delete().eq(
            "metadata->>document_id", document_id
        ).execute()

        # Create new embeddings
        chunks = processor.text_splitter.split_text(content)
        for i, chunk in enumerate(chunks):
            await processor.vector_store.add_texts(
                texts=[chunk],
                metadatas=[{
                    "document_id": document_id,
                    "chunk_index": i,
                    "total_chunks": len(chunks)
                }]
            )

    # Update metadata
    await supabase.table("context_documents").update(updates).eq(
        "id", document_id
    ).execute()

    return {"status": "updated"}
```

### 8. Supabase Data Layer

**Purpose**: Almacenamiento persistente de oportunidades, conversaciones, y contexto

**Technology**: Supabase (PostgreSQL + REST API)

**Client Configuration**:

```python
from supabase import create_client

supabase = create_client(
    supabase_url=os.getenv("SUPABASE_URL"),
    supabase_key=os.getenv("SUPABASE_KEY")
)
```

## Data Models

### Database Schema

```sql
-- Leads table (optional, for tracking initial contact)
CREATE TABLE leads (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    phone_number TEXT,
    email TEXT,
    source TEXT NOT NULL CHECK (source IN ('web', 'whatsapp')),
    initial_message TEXT,
    status TEXT DEFAULT 'new' CHECK (status IN ('new', 'contacted', 'qualified', 'lost'))
);

-- Opportunities table
CREATE TABLE opportunities (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    -- Source information
    source TEXT NOT NULL CHECK (source IN ('web', 'whatsapp')),
    channel_metadata JSONB,

    -- Company information
    company_name TEXT,
    country TEXT,

    -- Contact information
    contact_name TEXT,
    contact_role TEXT,
    contact_phone TEXT,
    contact_email TEXT,

    -- Need classification
    primary_need TEXT CHECK (primary_need IN ('ERP', 'CRM', 'TMS', 'HEALTH', 'HR', 'OTHER')),
    need_description TEXT,

    -- Current state
    current_software TEXT,
    pain_points TEXT,

    -- Sizing
    estimated_users_total INTEGER,
    estimated_users_sales INTEGER,
    estimated_users_hr INTEGER,
    estimated_users_ops INTEGER,

    -- Qualification
    urgency TEXT CHECK (urgency IN ('low', 'medium', 'high')),
    qualification_score INTEGER CHECK (qualification_score >= 0 AND qualification_score <= 100),

    -- Next steps
    next_step TEXT CHECK (next_step IN ('demo', 'meeting', 'follow_up', 'not_fit', 'pending')),
    next_step_notes TEXT,

    -- Additional context
    notes TEXT,
    language_code TEXT CHECK (language_code IN ('es', 'en', 'pt'))
);

-- Conversations table
CREATE TABLE conversations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    opportunity_id UUID REFERENCES opportunities(id) ON DELETE CASCADE,

    -- Session information
    livekit_room_name TEXT,
    channel TEXT NOT NULL CHECK (channel IN ('web', 'whatsapp', 'pstn')),
    language_code TEXT CHECK (language_code IN ('es', 'en', 'pt')),

    -- Conversation data
    transcript_text TEXT,
    audio_url TEXT,
    duration_seconds INTEGER,

    -- Analysis
    summary TEXT,
    extracted_entities JSONB,
    sentiment TEXT,

    -- Metadata
    metadata JSONB
);

-- Context documents table (for admin panel)
CREATE TABLE context_documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    -- Document metadata
    title TEXT NOT NULL,
    description TEXT,
    category TEXT DEFAULT 'general',
    filename TEXT NOT NULL,
    file_size INTEGER,
    file_type TEXT,

    -- Upload information
    uploaded_by UUID,

    -- Status
    status TEXT DEFAULT 'active' CHECK (status IN ('active', 'archived', 'deleted')),

    -- Version control
    version INTEGER DEFAULT 1
);

-- Context embeddings table (for vector search)
-- This uses pgvector extension for semantic search
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE context_embeddings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    created_at TIMESTAMPTZ DEFAULT NOW(),

    -- Reference to source document
    document_id UUID REFERENCES context_documents(id) ON DELETE CASCADE,

    -- Chunk information
    chunk_index INTEGER,
    total_chunks INTEGER,
    content TEXT NOT NULL,

    -- Vector embedding (1536 dimensions for OpenAI embeddings)
    embedding vector(1536),

    -- Metadata
    metadata JSONB
);

-- Indexes for performance
CREATE INDEX idx_opportunities_created_at ON opportunities(created_at DESC);
CREATE INDEX idx_opportunities_source ON opportunities(source);
CREATE INDEX idx_opportunities_primary_need ON opportunities(primary_need);
CREATE INDEX idx_opportunities_qualification_score ON opportunities(qualification_score DESC);
CREATE INDEX idx_conversations_opportunity_id ON conversations(opportunity_id);
CREATE INDEX idx_conversations_created_at ON conversations(created_at DESC);
CREATE INDEX idx_context_documents_category ON context_documents(category);
CREATE INDEX idx_context_documents_status ON context_documents(status);
CREATE INDEX idx_context_embeddings_document_id ON context_embeddings(document_id);

-- Vector similarity search index (HNSW for fast approximate nearest neighbor search)
CREATE INDEX idx_context_embeddings_vector ON context_embeddings
USING hnsw (embedding vector_cosine_ops);

-- RLS Policies (basic example)
ALTER TABLE opportunities ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE context_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE context_embeddings ENABLE ROW LEVEL SECURITY;

-- Allow service role full access
CREATE INDEX idx_opportunities_created_at ON opportunities(created_at DESC);
CREATE INDEX idx_opportunities_source ON opportunities(source);
CREATE INDEX idx_opportunities_primary_need ON opportunities(primary_need);
CREATE INDEX idx_opportunities_qualification_score ON opportunities(qualification_score DESC);
CREATE INDEX idx_conversations_opportunity_id ON conversations(opportunity_id);
CREATE INDEX idx_conversations_created_at ON conversations(created_at DESC);

-- RLS Policies (basic example)
ALTER TABLE opportunities ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;

-- Allow service role full access
CREATE POLICY "Service role has full access to opportunities"
    ON opportunities FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

CREATE POLICY "Service role has full access to conversations"
    ON conversations FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);
```

### Application Data Models

```python
from dataclasses import dataclass
from typing import Optional, Literal
from uuid import UUID
from datetime import datetime

@dataclass
class OpportunityData:
    id: UUID
    source: Literal["web", "whatsapp"]
    company_name: Optional[str] = None
    country: Optional[str] = None
    contact_name: Optional[str] = None
    contact_role: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    primary_need: Optional[Literal["ERP", "CRM", "TMS", "HEALTH", "HR", "OTHER"]] = None
    current_software: Optional[str] = None
    pain_points: Optional[str] = None
    estimated_users_total: Optional[int] = None
    estimated_users_sales: Optional[int] = None
    estimated_users_hr: Optional[int] = None
    estimated_users_ops: Optional[int] = None
    urgency: Optional[Literal["low", "medium", "high"]] = None
    qualification_score: int = 0
    next_step: Literal["demo", "meeting", "follow_up", "not_fit", "pending"] = "pending"
    notes: Optional[str] = None
    language_code: Optional[Literal["es", "en", "pt"]] = None

@dataclass
class ConversationData:
    id: UUID
    opportunity_id: UUID
    livekit_room_name: str
    channel: Literal["web", "whatsapp", "pstn"]
    language_code: Literal["es", "en", "pt"]
    transcript_text: str = ""
    summary: Optional[str] = None
    extracted_entities: dict = None
    duration_seconds: Optional[int] = None
```

## Correctness Properties

_A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees._

### Property 1: LiveKit Room Creation on Voice Acceptance

_For any_ lead that accepts a voice call offer, the system should create a unique LiveKit room and generate a valid access token.
**Validates: Requirements 1.2, 1.3**

### Property 2: Channel Metadata Persistence

_For any_ voice session initiated from a specific channel (web or WhatsApp), the opportunity record should contain the correct channel value matching the source.
**Validates: Requirements 1.4, 2.4**

### Property 3: WhatsApp Response Time

_For any_ WhatsApp message received, the system should respond with a voice call offer within 30 seconds.
**Validates: Requirements 2.1**

### Property 4: Phone Number Validation

_For any_ phone number provided by a lead, the system should validate the format before attempting to initiate a PSTN call.
**Validates: Requirements 2.5**

### Property 5: Room Uniqueness

_For any_ two voice sessions initiated for different opportunities, the LiveKit room names should be unique.
**Validates: Requirements 3.1**

### Property 6: Multi-language STT Configuration

_For any_ LiveKit room created, the STT service should be configured to support Spanish, English, and Portuguese transcription.
**Validates: Requirements 3.2**

### Property 7: Multi-language TTS Configuration

_For any_ LiveKit room created, the TTS service should be configured with appropriate voices for Spanish, English, and Portuguese.
**Validates: Requirements 3.3**

### Property 8: Audio Transcription Streaming

_For any_ audio received in a LiveKit room, the system should stream it to the STT service and produce a transcription.
**Validates: Requirements 3.4**

### Property 9: LLM Response Synthesis

_For any_ LLM-generated response text, the system should stream it to the TTS service and play the synthesized audio in the room.
**Validates: Requirements 3.5**

### Property 10: Resource Cleanup on Session End

_For any_ voice session that ends, the system should close the LiveKit room and release associated resources.
**Validates: Requirements 3.6**

### Property 11: Language Detection

_For any_ voice session start, the system should detect the lead's language (Spanish, English, or Portuguese) from their first utterance within 3 seconds.
**Validates: Requirements 4.1**

### Property 12: Mandatory Data Collection Sequence

_For any_ voice session, the system should request company name, location, contact information, and primary need in sequence.
**Validates: Requirements 5.1, 5.2, 5.3, 5.4**

### Property 13: Graceful Handling of Missing Data

_For any_ mandatory field that is not provided after two collection attempts, the system should note it as missing and continue with available information.
**Validates: Requirements 5.5**

### Property 14: Need Domain Classification

_For any_ lead's need description, the system should classify it into exactly one of: ERP, CRM, TMS, HEALTH, HR, or OTHER.
**Validates: Requirements 6.1**

### Property 15: Ambiguity Resolution

_For any_ ambiguous need description, the system should ask exactly one clarifying question before classification.
**Validates: Requirements 6.2**

### Property 16: Domain Persistence

_For any_ classified need domain, the system should store it in the opportunity record's primary_need field.
**Validates: Requirements 6.3**

### Property 17: Domain-Specific Discovery Flow

_For any_ classified need domain (CRM, ERP, TMS, HEALTH, HR), the system should execute the corresponding domain-specific question sequence in the detected language.
**Validates: Requirements 7.1-7.7, 8.1-8.5, 9.1-9.5, 10.1-10.5, 11.1-11.5**

### Property 18: Conversation Summary Generation

_For any_ completed discovery flow, the system should generate a summary of understood needs that takes between 20-30 seconds to speak.
**Validates: Requirements 12.1**

### Property 19: Next Steps Proposal

_For any_ completed summary, the system should propose at least one next step from: demo, meeting, or material delivery.
**Validates: Requirements 12.2**

### Property 20: Contact Method Confirmation

_For any_ proposed next step, the system should confirm the lead's preferred contact method before proceeding.
**Validates: Requirements 12.3**

### Property 21: Graceful Session Termination

_For any_ conversation end, the system should thank the lead and close the voice session gracefully.
**Validates: Requirements 12.5**

### Property 22: Opportunity Record Creation

_For any_ completed mandatory data collection, the system should create an opportunity record in Supabase with a unique UUID.
**Validates: Requirements 13.1**

### Property 23: Discovery Data Persistence

_For any_ completed domain-specific discovery, the system should update the opportunity record with all collected structured data.
**Validates: Requirements 13.2**

### Property 24: Qualification Score Calculation

_For any_ conversation end, the system should calculate a qualification score between 0-100 and store it in the opportunity record.
**Validates: Requirements 13.3, 17.1-17.8**

### Property 25: Required Opportunity Fields

_For any_ saved opportunity record, it should contain values for: company_name, contact_name, contact_role, country, primary_need, current_software, pain_points, and next_step.
**Validates: Requirements 13.4**

### Property 26: User Count Field Mapping

_For any_ collected user count information, the system should store it in the appropriate fields: estimated_users_total, estimated_users_sales, estimated_users_hr, or estimated_users_ops.
**Validates: Requirements 13.5**

### Property 27: Conversation Record Creation

_For any_ voice session start, the system should create a conversation record in Supabase linked to the opportunity.
**Validates: Requirements 14.1**

### Property 28: Real-time Transcript Accumulation

_For any_ STT transcription event, the system should append the transcribed text to the conversation transcript.
**Validates: Requirements 14.2**

### Property 29: Complete Transcript Storage

_For any_ conversation end, the system should store the complete accumulated transcript in the conversations table.
**Validates: Requirements 14.3**

### Property 30: Conversation Summary Generation

_For any_ conversation end, the system should generate and store a summary of key points in the conversation record.
**Validates: Requirements 14.4**

### Property 31: Entity Extraction Storage

_For any_ extracted structured entities, the system should store them in JSONB format in the extracted_entities field.
**Validates: Requirements 14.5**

### Property 32: Absolute Promise Avoidance

_For any_ lead concern or question, the system's response should not contain absolute technical promises (words like "always", "never", "100%", "guaranteed").
**Validates: Requirements 15.5**

### Property 33: STT Failure Recovery

_For any_ STT service failure, the system should log the error and attempt to reconnect exactly once before notifying the lead.
**Validates: Requirements 16.1**

### Property 34: TTS Fallback Mechanism

_For any_ TTS service failure, the system should log the error and attempt to use a fallback TTS provider.
**Validates: Requirements 16.2**

### Property 35: LLM Failure Graceful Degradation

_For any_ LLM service failure, the system should apologize to the lead and offer alternative communication methods (text or reschedule).
**Validates: Requirements 16.3**

### Property 36: Database Failure Resilience

_For any_ Supabase connection failure, the system should cache data locally and retry persistence every 30 seconds.
**Validates: Requirements 16.4**

### Property 37: Room Creation Failure Notification

_For any_ LiveKit room creation failure, the system should log the error and notify the lead that voice is temporarily unavailable.
**Validates: Requirements 16.5**

### Property 38: Webhook Signature Validation

_For any_ WhatsApp webhook received, the system should validate the webhook signature before processing the message.
**Validates: Requirements 19.1**

### Property 39: Webhook Data Extraction

_For any_ valid WhatsApp webhook, the system should extract the sender phone number and message text.
**Validates: Requirements 19.2**

### Property 40: New Lead Creation

_For any_ WhatsApp message from a new sender (phone number not in database), the system should create a new lead record.
**Validates: Requirements 19.3**

### Property 41: Voice Offer Delivery

_For any_ existing lead record, the system should send a voice call offer message via WhatsApp API.
**Validates: Requirements 19.4**

### Property 42: WhatsApp API Retry Logic

_For any_ WhatsApp API call failure, the system should retry up to 3 times with exponential backoff.
**Validates: Requirements 19.5**

### Property 43: Request Logging

_For any_ component processing a request, the system should log the event with timestamp, component name, and correlation ID.
**Validates: Requirements 20.1**

### Property 44: Error Logging Detail

_For any_ error occurrence, the system should log the error with stack trace, context, and severity level.
**Validates: Requirements 20.2**

### Property 45: Session Start Logging

_For any_ voice session start, the system should log the session ID, channel, and participant information.
**Validates: Requirements 20.3**

### Property 46: Session End Metrics Logging

_For any_ voice session end, the system should log the duration, transcript length, and qualification score.
**Validates: Requirements 20.4**

### Property 47: Opportunity Audit Logging

_For any_ opportunity creation or update, the system should log the operation with opportunity ID and changed fields.
**Validates: Requirements 20.5**

## Error Handling

### Error Categories and Strategies

#### 1. External Service Failures

**STT Service Failures**:

- Strategy: Retry once, then notify user
- Fallback: Offer text-based interaction
- Logging: Error level with service status

**TTS Service Failures**:

- Strategy: Switch to fallback TTS provider
- Fallback providers: Cartesia → Deepgram → OpenAI
- Logging: Warning level with provider switch info

**LLM Service Failures**:

- Strategy: Apologize and offer alternatives
- Fallback: Text chat or reschedule
- Logging: Error level with request context

#### 2. Infrastructure Failures

**LiveKit Room Creation Failures**:

- Strategy: Log and notify user immediately
- Fallback: None (critical path)
- Logging: Critical level with room parameters

**Database Connection Failures**:

- Strategy: Local caching with periodic retry
- Retry interval: 30 seconds
- Max cache duration: 5 minutes
- Logging: Error level with retry count

#### 3. Data Validation Errors

**Phone Number Validation**:

- Strategy: Request correction from user
- Max attempts: 2
- Fallback: Continue without phone number
- Logging: Info level

**Classification Ambiguity**:

- Strategy: Ask one clarifying question
- Max attempts: 1
- Fallback: Classify as OTHER
- Logging: Info level

#### 4. Timeout Handling

**User Response Timeout**:

- First timeout (15s): Gentle prompt
- Second timeout (30s): Ask if still there
- Third timeout (45s): Graceful end with follow-up offer
- Logging: Info level

**Service Response Timeout**:

- STT/TTS/LLM: 10 second timeout
- Database: 5 second timeout
- WhatsApp API: 30 second timeout
- Strategy: Fail fast and use fallback
- Logging: Warning level

### Error Recovery Patterns

```python
class ErrorRecoveryManager:
    async def handle_stt_failure(self, error: Exception) -> bool:
        """Returns True if recovery successful"""
        logger.error(f"STT failure: {error}", extra={"stack_trace": traceback.format_exc()})

        # Attempt reconnection once
        try:
            await self.stt_service.reconnect()
            return True
        except Exception as reconnect_error:
            logger.error(f"STT reconnection failed: {reconnect_error}")
            await self.notify_user_text_fallback()
            return False

    async def handle_database_failure(self, data: dict) -> None:
        """Cache data locally and retry"""
        cache_key = f"opportunity_{data['id']}"
        await self.local_cache.set(cache_key, data, ttl=300)  # 5 min TTL

        # Schedule retry
        asyncio.create_task(self.retry_database_persist(cache_key, data))

    async def retry_database_persist(self, cache_key: str, data: dict) -> None:
        """Retry database persistence with exponential backoff"""
        max_retries = 10
        base_delay = 30  # seconds

        for attempt in range(max_retries):
            await asyncio.sleep(base_delay * (2 ** attempt))

            try:
                await self.supabase.table("opportunities").upsert(data).execute()
                await self.local_cache.delete(cache_key)
                logger.info(f"Successfully persisted cached data after {attempt + 1} attempts")
                return
            except Exception as e:
                logger.warning(f"Retry {attempt + 1} failed: {e}")

        logger.error(f"Failed to persist data after {max_retries} attempts")
```

## Testing Strategy

### Overview

El sistema requiere una estrategia de testing dual que combine unit tests para casos específicos y property-based tests para verificar propiedades universales. Esta combinación asegura tanto corrección funcional como robustez ante inputs variados.

### Unit Testing

**Framework**: pytest (Python)

**Scope**:

- Componentes individuales y funciones específicas
- Casos edge específicos
- Integración entre componentes
- Flujos de error conocidos

**Key Test Areas**:

1. **API Endpoints**:

   - Web intake endpoint responses
   - WhatsApp webhook signature validation
   - Token generation and validation

2. **Data Persistence**:

   - Supabase CRUD operations
   - Transaction handling
   - Schema validation

3. **LiveKit Integration**:

   - Room creation and cleanup
   - Token generation
   - Participant management

4. **Language Detection**:

   - Spanish greeting detection
   - English greeting detection
   - Portuguese greeting detection

5. **Domain Classification**:
   - Known classification examples
   - Edge cases (ambiguous descriptions)

**Example Unit Tests**:

```python
import pytest
from agent import SalesVoiceAgent, classify_need_domain

def test_web_intake_endpoint_returns_greeting():
    """Test that web endpoint returns expected greeting"""
    response = client.post("/api/leads/web", json={"name": "Test"})
    assert response.status_code == 200
    assert "voice_offer_message" in response.json()

def test_phone_number_validation_rejects_invalid():
    """Test that invalid phone numbers are rejected"""
    invalid_numbers = ["123", "abc", "+1-invalid", ""]
    for number in invalid_numbers:
        assert not validate_phone_number(number)

def test_classification_crm_keywords():
    """Test that CRM keywords trigger correct classification"""
    descriptions = [
        "necesitamos gestionar mejor nuestras ventas",
        "we need a sales management system",
        "precisamos gerenciar vendas"
    ]
    for desc in descriptions:
        assert classify_need_domain(desc) == "CRM"
```

### Property-Based Testing

**Framework**: Hypothesis (Python)

**Configuration**: Minimum 100 iterations per property test

**Scope**:

- Propiedades universales que deben cumplirse para todos los inputs válidos
- Invariantes del sistema
- Reglas de negocio generales

**Property Test Implementation**:

Cada property-based test debe:

1. Estar etiquetado con comentario referenciando la propiedad del diseño
2. Usar generadores inteligentes que produzcan inputs realistas
3. Ejecutar mínimo 100 iteraciones
4. Verificar la propiedad universal

**Example Property Tests**:

```python
from hypothesis import given, strategies as st
import pytest

# Feature: sales-voice-agent, Property 1: LiveKit Room Creation on Voice Acceptance
@given(
    lead_id=st.uuids(),
    channel=st.sampled_from(["web", "whatsapp"]),
    lead_data=st.fixed_dictionaries({
        "name": st.text(min_size=1, max_size=100),
        "phone": st.from_regex(r"^\+[1-9]\d{1,14}$", fullmatch=True)
    })
)
@pytest.mark.property_test
async def test_property_room_creation_on_acceptance(lead_id, channel, lead_data):
    """
    Property: For any lead that accepts a voice call offer,
    the system should create a unique LiveKit room and generate a valid access token.
    """
    # Simulate lead accepting voice call
    session = await orchestrator.create_voice_session(
        lead_id=lead_id,
        channel=channel,
        initial_context=lead_data
    )

    # Verify room was created
    assert session.room_name is not None
    assert session.room_name.startswith(f"{channel}-")

    # Verify token was generated and is valid
    assert session.access_token is not None
    token_data = decode_livekit_token(session.access_token)
    assert token_data["room_name"] == session.room_name
    assert token_data["participant_identity"] == str(lead_id)

# Feature: sales-voice-agent, Property 5: Room Uniqueness
@given(
    opportunities=st.lists(
        st.fixed_dictionaries({
            "id": st.uuids(),
            "channel": st.sampled_from(["web", "whatsapp"])
        }),
        min_size=2,
        max_size=10,
        unique_by=lambda x: x["id"]
    )
)
@pytest.mark.property_test
async def test_property_room_uniqueness(opportunities):
    """
    Property: For any two voice sessions initiated for different opportunities,
    the LiveKit room names should be unique.
    """
    room_names = []

    for opp in opportunities:
        session = await orchestrator.create_voice_session(
            lead_id=opp["id"],
            channel=opp["channel"],
            initial_context={}
        )
        room_names.append(session.room_name)

    # Verify all room names are unique
    assert len(room_names) == len(set(room_names))

# Feature: sales-voice-agent, Property 14: Need Domain Classification
@given(
    need_description=st.text(min_size=10, max_size=500)
)
@pytest.mark.property_test
def test_property_domain_classification(need_description):
    """
    Property: For any lead's need description, the system should classify it
    into exactly one of: ERP, CRM, TMS, HEALTH, HR, or OTHER.
    """
    valid_domains = {"ERP", "CRM", "TMS", "HEALTH", "HR", "OTHER"}

    classification = classify_need_domain(need_description)

    # Verify classification is exactly one valid domain
    assert classification in valid_domains

# Feature: sales-voice-agent, Property 24: Qualification Score Calculation
@given(
    opportunity_data=st.fixed_dictionaries({
        "company_name": st.one_of(st.none(), st.text(min_size=1)),
        "pain_points": st.one_of(st.none(), st.text(min_size=10)),
        "current_software": st.one_of(st.none(), st.text(min_size=1)),
        "estimated_users_total": st.one_of(st.none(), st.integers(min_value=1, max_value=10000)),
        "urgency": st.one_of(st.none(), st.sampled_from(["low", "medium", "high"])),
        "next_step": st.sampled_from(["demo", "meeting", "follow_up", "not_fit", "pending"])
    })
)
@pytest.mark.property_test
def test_property_qualification_score_range(opportunity_data):
    """
    Property: For any conversation end, the system should calculate
    a qualification score between 0-100.
    """
    score = calculate_qualification_score(opportunity_data)

    # Verify score is in valid range
    assert 0 <= score <= 100
    assert isinstance(score, int)

# Feature: sales-voice-agent, Property 32: Absolute Promise Avoidance
@given(
    lead_concern=st.text(min_size=10, max_size=200),
    agent_instructions=st.text(min_size=50, max_size=500)
)
@pytest.mark.property_test
async def test_property_no_absolute_promises(lead_concern, agent_instructions):
    """
    Property: For any lead concern or question, the system's response should not
    contain absolute technical promises.
    """
    absolute_words = ["always", "never", "100%", "guaranteed", "impossible", "certain"]

    # Generate response using LLM
    response = await agent.generate_response(
        user_input=lead_concern,
        instructions=agent_instructions
    )

    # Verify no absolute promises in response
    response_lower = response.lower()
    for word in absolute_words:
        assert word not in response_lower, f"Response contains absolute word: {word}"

# Feature: sales-voice-agent, Property 42: WhatsApp API Retry Logic
@given(
    phone_number=st.from_regex(r"^\+[1-9]\d{1,14}$", fullmatch=True),
    message=st.text(min_size=10, max_size=1000)
)
@pytest.mark.property_test
async def test_property_whatsapp_retry_logic(phone_number, message, mocker):
    """
    Property: For any WhatsApp API call failure, the system should retry
    up to 3 times with exponential backoff.
    """
    # Mock WhatsApp API to fail first 2 times, succeed on 3rd
    mock_api = mocker.patch("whatsapp_client.send_message")
    mock_api.side_effect = [
        Exception("API Error"),
        Exception("API Error"),
        {"success": True}
    ]

    # Attempt to send message
    result = await send_whatsapp_message(phone_number, message)

    # Verify 3 attempts were made
    assert mock_api.call_count == 3
    assert result["success"] is True
```

### Custom Generators for Property Tests

```python
from hypothesis import strategies as st

# Generator for realistic company names
company_names = st.one_of(
    st.just("Acme Corp"),
    st.just("TechStart SAS"),
    st.just("Innovación Digital"),
    st.text(min_size=3, max_size=50, alphabet=st.characters(whitelist_categories=("Lu", "Ll", " ")))
)

# Generator for realistic pain points
pain_points = st.one_of(
    st.just("No tenemos visibilidad del pipeline de ventas"),
    st.just("Our inventory management is chaotic"),
    st.just("Perdemos muito tempo com processos manuais"),
    st.text(min_size=20, max_size=200)
)

# Generator for phone numbers in international format
phone_numbers = st.from_regex(r"^\+[1-9]\d{1,14}$", fullmatch=True)

# Generator for realistic opportunity data
opportunity_data_strategy = st.fixed_dictionaries({
    "company_name": company_names,
    "country": st.sampled_from(["Colombia", "Mexico", "Brazil", "Argentina", "Chile"]),
    "contact_name": st.text(min_size=3, max_size=50),
    "contact_role": st.sampled_from(["CEO", "CTO", "CFO", "Operations Manager", "IT Director"]),
    "primary_need": st.sampled_from(["ERP", "CRM", "TMS", "HEALTH", "HR", "OTHER"]),
    "pain_points": pain_points,
    "estimated_users_total": st.integers(min_value=1, max_value=1000)
})
```

### Integration Testing

**Scope**: End-to-end flows que cruzan múltiples componentes

**Key Integration Tests**:

1. **Complete Web Flow**:

   - Lead visits web → accepts voice → completes discovery → data persisted

2. **Complete WhatsApp Flow**:

   - Message received → webhook processed → voice offered → session completed

3. **PSTN Fallback Flow**:

   - WhatsApp voice unavailable → PSTN offered → call connected → discovery completed

4. **Multi-language Flow**:
   - Session starts → language detected → appropriate voice used → data stored with language code

### Test Execution

```bash
# Run all tests
uv run pytest

# Run only unit tests
uv run pytest -m "not property_test"

# Run only property tests
uv run pytest -m property_test

# Run with coverage
uv run pytest --cov=src --cov-report=html

# Run specific test file
uv run pytest tests/test_agent_properties.py
```

### Continuous Testing

- All tests run on every commit via GitHub Actions
- Property tests run with 100 iterations in CI
- Integration tests run against staging Supabase instance
- Performance benchmarks tracked over time

## Implementation Notes

### Technology Stack

**Backend**:

- Python 3.11+
- FastAPI for API endpoints
- LiveKit Agents SDK 1.3+
- LangGraph for workflow orchestration
- LangChain for LLM integration
- Supabase Python client
- Hypothesis for property testing
- pytest for unit testing

**AI Services**:

- STT: AssemblyAI (primary), Deepgram (fallback)
- LLM: OpenAI GPT-4.1-mini via LiveKit Inference (integrated with LangGraph)
- TTS: Cartesia Sonic-3 (primary), Deepgram (fallback)
- VAD: Silero
- Turn Detection: LiveKit Multilingual Model

**Infrastructure**:

- LiveKit Cloud for real-time communication
- Supabase for PostgreSQL database
- WhatsApp Cloud API for messaging
- SIP trunk provider for PSTN (Twilio/Telnyx)

### Deployment Considerations

1. **Environment Variables**:

   - `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`
   - `SUPABASE_URL`, `SUPABASE_KEY`
   - `WHATSAPP_API_TOKEN`, `WHATSAPP_WEBHOOK_SECRET`
   - `OPENAI_API_KEY` (if using direct OpenAI)
   - `SIP_TRUNK_ID` (for PSTN fallback)

2. **Scaling**:

   - Agent server can scale horizontally
   - LiveKit handles room distribution automatically
   - Supabase connection pooling configured

3. **Monitoring**:

   - Structured logging to stdout (JSON format)
   - Metrics exported to LiveKit Cloud dashboard
   - Error tracking with Sentry (optional)

4. **Security**:
   - Webhook signature validation
   - LiveKit token expiration (1 hour)
   - Supabase RLS policies enforced
   - HTTPS only for all endpoints

### Development Workflow

1. **Local Development**:

   ```bash
   # Install dependencies
   uv sync

   # Run agent locally
   uv run python src/agent.py dev

   # Run tests
   uv run pytest
   ```

2. **Testing with Playground**:

   - Use LiveKit Agents Playground for voice testing
   - Test multi-language flows manually
   - Verify domain-specific discovery paths

3. **Deployment**:

   ```bash
   # Deploy to LiveKit Cloud
   lk deploy create

   # View logs
   lk deploy logs
   ```
