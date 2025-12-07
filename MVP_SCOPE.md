# Sales Voice Agent - Alcance MVP (Primera Versión)

Este documento define el alcance de la primera versión (MVP) del Sales Voice Agent.

## ✅ Funcionalidades Incluidas en MVP

### 1. Canal de Entrada: Web

- ✅ Endpoint web para iniciar conversaciones de voz
- ✅ Integración con LiveKit para comunicación en tiempo real
- ✅ Generación de tokens seguros para acceso a rooms

### 2. Conversación de Voz Multi-idioma

- ✅ Soporte para español, inglés y portugués
- ✅ Detección automática de idioma
- ✅ STT (Speech-to-Text) con AssemblyAI
- ✅ TTS (Text-to-Speech) con Cartesia
- ✅ LLM con Google Gemini

### 3. Workflow de Calificación

- ✅ Saludo inicial en el idioma detectado
- ✅ Recopilación de datos obligatorios:
  - Nombre de empresa
  - País/ciudad
  - Nombre y rol del contacto
  - Necesidad principal
- ✅ Clasificación automática de necesidad (ERP, CRM, TMS, HEALTH, HR, OTHER)
- ✅ Preguntas de descubrimiento específicas por dominio
- ✅ Resumen y propuesta de próximos pasos
- ✅ Cálculo automático de qualification score (0-100)

### 4. Persistencia de Datos

- ✅ Base de datos Supabase con PostgreSQL
- ✅ Almacenamiento de oportunidades con todos los campos
- ✅ Almacenamiento de transcripciones completas
- ✅ Metadata de conversaciones

### 5. Testing

- ✅ Tests unitarios para clasificación de necesidades
- ✅ Tests unitarios para scoring de calificación
- ✅ Tests unitarios para modelos de datos
- ✅ Tests de workflow de LangGraph
- ✅ Property-based tests para validación

## ❌ Funcionalidades NO Incluidas en MVP (Futuras Versiones)

### 1. Canal WhatsApp

- ❌ Webhook handler para WhatsApp
- ❌ Integración con WhatsApp Cloud API
- ❌ Envío de mensajes de voz por WhatsApp
- ❌ Validación de firmas de webhook

**Razón**: Enfoque en validar el flujo conversacional primero con web

### 2. Fallback PSTN/Telefonía

- ❌ Integración con SIP trunk
- ❌ Llamadas telefónicas salientes
- ❌ Validación de números telefónicos internacionales

**Razón**: Requiere configuración adicional de infraestructura telefónica

### 3. Admin Panel

- ❌ Interfaz web de administración
- ❌ Gestión de documentos de contexto
- ❌ Búsqueda semántica de documentos
- ❌ Dashboard de oportunidades
- ❌ Visor de conversaciones

**Razón**: Prioridad en el core del agente conversacional

### 4. Context Management Backend

- ❌ Procesamiento de documentos (PDF, DOCX, etc.)
- ❌ Generación de embeddings
- ❌ Almacenamiento vectorial
- ❌ Búsqueda semántica durante conversación

**Razón**: El agente puede funcionar con instrucciones estáticas inicialmente

### 5. Error Recovery Avanzado

- ❌ Retry logic con exponential backoff
- ❌ Fallback providers para TTS
- ❌ Caching local para fallos de base de datos
- ❌ Notificaciones de errores críticos

**Razón**: Implementar después de validar flujo básico

## 🎯 Objetivos del MVP

1. **Validar el flujo conversacional**: Confirmar que el agente puede mantener conversaciones naturales y efectivas en 3 idiomas
2. **Probar la clasificación**: Verificar que el sistema clasifica correctamente las necesidades
3. **Validar el scoring**: Confirmar que el algoritmo de calificación produce resultados útiles
4. **Establecer la base técnica**: Tener una arquitectura sólida para agregar funcionalidades

## 📋 Tareas Prioritarias para MVP

Basado en el archivo `tasks.md`, estas son las tareas críticas para el MVP:

### Completadas ✅

- [x] 1. Setup project structure and dependencies
- [x] 2. Create Supabase database schema
- [x] 3. Implement Supabase client and data models
- [x] 4. Implement qualification scoring logic
- [x] 5. Implement need domain classification
- [x] 6. Create LangGraph workflow for conversation flow

### Pendientes para MVP 🔄

- [ ] 7. Implement Fail Fast context and agent instructions
- [ ] 8. Implement LiveKit room management
- [ ] 9. Implement Agent Orchestrator
- [ ] 10. Implement agent tools
- [ ] 13. Implement web intake endpoint (solo web, sin WhatsApp)
- [ ] 16. Implement error handling and recovery (básico)
- [ ] 17. Implement logging and observability

### Pospuestas para V2 ⏸️

- [ ] 11. Implement context management backend
- [ ] 12. Implement admin panel API endpoints
- [ ] 14. Implement WhatsApp webhook handler
- [ ] 15. Implement PSTN fallback for WhatsApp
- [ ] 18. Create admin panel frontend
- [ ] 19. Integration and end-to-end testing (completo)
- [ ] 20. Deployment preparation

## 🚀 Roadmap

### Fase 1: MVP (Actual)

- Conversaciones web con voz
- Workflow completo de calificación
- Persistencia en Supabase
- Testing básico

### Fase 2: Canales Adicionales

- Integración WhatsApp
- Fallback PSTN
- Testing de integración completo

### Fase 3: Admin Panel

- Interfaz de administración
- Gestión de contexto
- Dashboard de oportunidades
- Analytics

### Fase 4: Optimización

- Context management con RAG
- Error recovery avanzado
- Métricas y monitoreo
- Optimización de costos

## 📝 Notas de Configuración

### Variables de Entorno Requeridas para MVP

```bash
# LiveKit (REQUERIDO)
LIVEKIT_URL=
LIVEKIT_API_KEY=
LIVEKIT_API_SECRET=

# Google Gemini (REQUERIDO)
GOOGLE_API_KEY=

# Supabase (REQUERIDO)
SUPABASE_URL=
SUPABASE_KEY=
SUPABASE_SERVICE_ROLE_KEY=

# FastAPI (REQUERIDO)
API_HOST=0.0.0.0
API_PORT=8000

# Logging (REQUERIDO)
LOG_LEVEL=INFO
```

### Variables de Entorno Opcionales (No en MVP)

```bash
# WhatsApp (V2)
# WHATSAPP_API_TOKEN=
# WHATSAPP_PHONE_NUMBER_ID=
# WHATSAPP_WEBHOOK_VERIFY_TOKEN=

# PSTN/SIP (V2)
# LIVEKIT_SIP_TRUNK_ID=
```

## ✅ Criterios de Éxito del MVP

1. **Funcionalidad**:

   - ✅ El agente puede mantener conversaciones completas en español, inglés y portugués
   - ✅ La clasificación de necesidades es precisa (>80% accuracy en tests)
   - ✅ El scoring de calificación es consistente y útil
   - ✅ Los datos se persisten correctamente en Supabase

2. **Calidad**:

   - ✅ Todos los tests unitarios pasan
   - ✅ Todos los property tests pasan
   - ✅ No hay errores de linting
   - ✅ El código sigue las convenciones del proyecto

3. **Experiencia**:
   - ✅ La latencia de respuesta es aceptable (<2 segundos)
   - ✅ Las conversaciones se sienten naturales
   - ✅ El agente maneja errores de forma elegante

## 🔄 Próximos Pasos

1. Completar tareas 7-10 (core del agente)
2. Implementar endpoint web (tarea 13, solo web)
3. Agregar logging básico (tarea 17)
4. Testing manual con usuarios reales
5. Ajustar prompts y flujo basado en feedback
6. Planificar Fase 2 (WhatsApp + PSTN)
