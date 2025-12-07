# Configuración de Gemini para Sales Voice Agent

Este proyecto está configurado para usar **Google Gemini** como modelo de lenguaje (LLM) en lugar de OpenAI.

## Configuración Requerida

### Variables de Entorno

Asegúrate de tener las siguientes variables configuradas en tu archivo `.env`:

```bash
# Google Gemini API
GOOGLE_API_KEY=tu_api_key_de_gemini

# LiveKit (para STT/TTS/infraestructura)
LIVEKIT_URL=wss://your-project.livekit.cloud
LIVEKIT_API_KEY=tu_livekit_api_key
LIVEKIT_API_SECRET=tu_livekit_api_secret

# Supabase
SUPABASE_URL=https://tu-proyecto.supabase.co
SUPABASE_KEY=tu_supabase_anon_key
SUPABASE_SERVICE_ROLE_KEY=tu_supabase_service_role_key

# WhatsApp (OPCIONAL - No requerido para la primera versión)
# WHATSAPP_API_TOKEN=tu_whatsapp_token
# WHATSAPP_WEBHOOK_SECRET=tu_webhook_secret

# SIP/PSTN (OPCIONAL - No requerido para la primera versión)
# SIP_TRUNK_ID=tu_sip_trunk_id
```

## Configuración del Agente con Gemini

### Opción 1: Usar Gemini vía LiveKit Inference

LiveKit Inference soporta Gemini. Configura el agente así:

```python
from livekit.agents import AgentSession, inference

session = AgentSession(
    # STT multi-idioma
    stt=inference.STT(
        model="assemblyai/universal-streaming",
        language="auto"  # Detecta es/en/pt
    ),

    # LLM usando Gemini vía LiveKit Inference
    llm=inference.LLM(
        model="google/gemini-1.5-flash",  # o gemini-1.5-pro
        api_key=os.getenv("GOOGLE_API_KEY")
    ),

    # TTS multi-idioma
    tts=inference.TTS(
        model="cartesia/sonic-3",
        voice=get_voice_for_language(detected_language)
    ),

    # Detección de turnos
    turn_detection=MultilingualModel(),
    vad=silero.VAD.load(),

    # Generación preventiva para menor latencia
    preemptive_generation=True
)
```

### Opción 2: Usar Gemini directamente con LangChain

Si prefieres usar Gemini directamente:

```python
from langchain_google_genai import ChatGoogleGenerativeAI
from livekit.plugins import langchain

# Crear el modelo Gemini
gemini_llm = ChatGoogleGenerativeAI(
    model="gemini-1.5-flash",
    google_api_key=os.getenv("GOOGLE_API_KEY"),
    temperature=0.7,
    max_tokens=None,
    timeout=None,
    max_retries=2,
)

# Usar con LangGraph workflow
session = AgentSession(
    llm=langchain.LLMAdapter(
        graph=sales_workflow,
        llm=gemini_llm,
        config={
            "configurable": {
                "thread_id": opportunity_id
            }
        }
    ),
    stt=inference.STT(model="assemblyai/universal-streaming", language="auto"),
    tts=inference.TTS(model="cartesia/sonic-3", voice=voice_id),
    vad=silero.VAD.load(),
    turn_detection=MultilingualModel(),
    preemptive_generation=True
)
```

## Modelos Gemini Recomendados

### Para Producción

- **gemini-1.5-flash**: Rápido y eficiente, ideal para conversaciones en tiempo real
- **gemini-1.5-pro**: Más potente, mejor para casos complejos

### Características

- Soporte nativo para español, inglés y portugués
- Contexto largo (hasta 1M tokens en gemini-1.5-pro)
- Multimodal (texto, imágenes, audio)
- Latencia optimizada para aplicaciones en tiempo real

## Embeddings para Context Management

Para el sistema de gestión de contexto (admin panel), usa embeddings de Gemini:

```python
from langchain_google_genai import GoogleGenerativeAIEmbeddings

class ContextDocumentProcessor:
    def __init__(self):
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200
        )
        # Usar embeddings de Gemini
        self.embeddings = GoogleGenerativeAIEmbeddings(
            model="models/embedding-001",
            google_api_key=os.getenv("GOOGLE_API_KEY")
        )
        self.vector_store = SupabaseVectorStore(
            client=supabase,
            embedding=self.embeddings,
            table_name="context_embeddings"
        )
```

**Nota**: Los embeddings de Gemini tienen 768 dimensiones, así que actualiza el esquema de la base de datos:

```sql
-- Actualizar de 1536 (OpenAI) a 768 (Gemini)
ALTER TABLE context_embeddings
ALTER COLUMN embedding TYPE vector(768);
```

## Instalación de Dependencias

Asegúrate de tener instaladas las dependencias necesarias:

```bash
# Para usar Gemini con LangChain
uv add langchain-google-genai

# O si usas pip
pip install langchain-google-genai
```

## Consideraciones de Rendimiento

1. **Latencia**: Gemini Flash tiene latencia comparable a GPT-4-mini
2. **Costo**: Generalmente más económico que OpenAI
3. **Rate Limits**: Verifica los límites de tu plan de Google Cloud
4. **Streaming**: Gemini soporta streaming para respuestas más fluidas

## Instrucciones del Agente

Las instrucciones del agente en `src/workflow.py` ya están optimizadas para funcionar con cualquier LLM, incluyendo Gemini. No requieren cambios específicos.

## Testing

Los tests existentes funcionan con cualquier LLM. Para tests que requieren un LLM real, asegúrate de tener `GOOGLE_API_KEY` configurado.

## Troubleshooting

### Error: "API key not found"

- Verifica que `GOOGLE_API_KEY` esté en tu `.env`
- Asegúrate de que el archivo `.env` se carga correctamente

### Error: "Rate limit exceeded"

- Verifica tu cuota en Google Cloud Console
- Considera usar gemini-1.5-flash en lugar de pro para mayor throughput

### Latencia alta

- Usa gemini-1.5-flash para mejor rendimiento
- Habilita `preemptive_generation=True` en AgentSession
- Considera usar streaming responses

## Referencias

- [Gemini API Documentation](https://ai.google.dev/docs)
- [LangChain Google GenAI](https://python.langchain.com/docs/integrations/llms/google_ai)
- [LiveKit Agents Models](https://docs.livekit.io/agents/models/)
