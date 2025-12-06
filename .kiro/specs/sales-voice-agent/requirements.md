# Requirements Document

## Introduction

Este documento especifica los requisitos para un Agente de Voz de Ventas inteligente para Fail Fast que atiende leads entrantes a través de WhatsApp y web. El sistema actúa como un asesor comercial consultivo que califica oportunidades mediante conversaciones de voz estructuradas, utilizando LiveKit como plataforma de comunicación en tiempo real, y almacena información estructurada en Supabase.

## Glossary

- **Sales Voice Agent**: El sistema de inteligencia artificial conversacional que interactúa con leads por voz
- **Lead**: Contacto potencial que inicia una consulta a través de WhatsApp o web
- **Opportunity**: Registro estructurado de una oportunidad de negocio calificada en Supabase
- **LiveKit**: Plataforma de comunicación en tiempo real utilizada para gestionar sesiones de voz
- **Room**: Sala de comunicación de LiveKit donde ocurre la conversación de voz
- **Discovery Flow**: Flujo conversacional estructurado para calificar necesidades del lead
- **Qualification Score**: Puntuación de 0-100 que indica la calidad de la oportunidad
- **Channel**: Medio de entrada del lead (web o WhatsApp)
- **Orchestrator**: Componente que coordina el flujo conversacional del agente
- **STT**: Speech-to-Text, servicio de transcripción de voz a texto
- **TTS**: Text-to-Speech, servicio de síntesis de voz
- **LLM**: Large Language Model, modelo de lenguaje para generar respuestas
- **Supabase**: Base de datos PostgreSQL con API REST para almacenamiento
- **Need Domain**: Categoría de necesidad empresarial (ERP, CRM, TMS, HEALTH, HR, OTHER)

## Requirements

### Requirement 1: Lead Intake via Web Channel

**User Story:** Como lead que visita la página web de Fail Fast, quiero poder iniciar una conversación con un asesor de ventas, para que pueda entender mis necesidades empresariales rápidamente.

#### Acceptance Criteria

1. WHEN a lead visits the web intake endpoint THEN the Sales Voice Agent SHALL display a text greeting offering a voice call
2. WHEN a lead accepts the voice call offer THEN the Sales Voice Agent SHALL create a LiveKit room and initiate a voice session
3. WHEN a LiveKit room is created THEN the Sales Voice Agent SHALL generate a secure access token for the lead participant
4. WHEN the voice session starts THEN the Sales Voice Agent SHALL record the channel as "web" in the opportunity data
5. WHEN a lead declines the voice call offer THEN the Sales Voice Agent SHALL provide alternative contact options

### Requirement 2: Lead Intake via WhatsApp Channel

**User Story:** Como lead que contacta a Fail Fast por WhatsApp, quiero recibir una respuesta rápida y la opción de hablar por voz, para que pueda explicar mi necesidad de forma más natural.

#### Acceptance Criteria

1. WHEN a WhatsApp message is received THEN the Sales Voice Agent SHALL respond with a text message offering a voice call within 30 seconds
2. WHEN a lead accepts the voice call offer via WhatsApp THEN the Sales Voice Agent SHALL initiate a voice connection using available telephony infrastructure
3. WHEN WhatsApp native voice calling is unavailable THEN the Sales Voice Agent SHALL offer PSTN telephony as fallback
4. WHEN the voice session starts THEN the Sales Voice Agent SHALL record the channel as "whatsapp" in the opportunity data
5. WHEN a lead provides a phone number THEN the Sales Voice Agent SHALL validate the format before initiating PSTN call

### Requirement 3: Voice Session Management with LiveKit

**User Story:** Como arquitecto del sistema, quiero que todas las conversaciones de voz utilicen LiveKit como capa de comunicación, para que tengamos una infraestructura escalable y confiable.

#### Acceptance Criteria

1. WHEN a voice session is initiated THEN the Sales Voice Agent SHALL create a unique LiveKit room per opportunity
2. WHEN a LiveKit room is created THEN the Sales Voice Agent SHALL configure STT for multi-language transcription supporting Spanish, English, and Portuguese
3. WHEN a LiveKit room is created THEN the Sales Voice Agent SHALL configure TTS with warm, professional voices for Spanish, English, and Portuguese
4. WHEN audio is received in the room THEN the Sales Voice Agent SHALL stream it to the STT service for real-time transcription
5. WHEN the LLM generates a response THEN the Sales Voice Agent SHALL stream it to the TTS service and play audio in the room
6. WHEN a voice session ends THEN the Sales Voice Agent SHALL close the LiveKit room and release resources

### Requirement 4: Conversational Opening Phase

**User Story:** Como lead en una llamada de voz, quiero que el agente se presente claramente en mi idioma y confirme que puede ayudarme, para que me sienta cómodo compartiendo información.

#### Acceptance Criteria

1. WHEN the voice session starts THEN the Sales Voice Agent SHALL detect the lead's language from their first utterance
2. WHEN the language is detected as Spanish THEN the Sales Voice Agent SHALL greet with "Hola, soy el asistente de ventas de Fail Fast. Gracias por tu interés. ¿Te parece si te hago unas preguntas rápidas para entender mejor lo que necesitas?"
3. WHEN the language is detected as English THEN the Sales Voice Agent SHALL greet with "Hello, I'm the Fail Fast sales assistant. Thank you for your interest. Would you mind if I ask you a few quick questions to better understand what you need?"
4. WHEN the language is detected as Portuguese THEN the Sales Voice Agent SHALL greet with "Olá, sou o assistente de vendas da Fail Fast. Obrigado pelo seu interesse. Você se importaria se eu fizesse algumas perguntas rápidas para entender melhor o que você precisa?"
5. WHEN the lead confirms readiness THEN the Sales Voice Agent SHALL proceed to collect mandatory data in the detected language

### Requirement 5: Mandatory Data Collection

**User Story:** Como representante de ventas de Fail Fast, quiero que el agente recopile información básica de contacto y necesidad, para que pueda dar seguimiento efectivo a la oportunidad.

#### Acceptance Criteria

1. WHEN the opening phase completes THEN the Sales Voice Agent SHALL request the company name
2. WHEN the company name is provided THEN the Sales Voice Agent SHALL request the country or city
3. WHEN the location is provided THEN the Sales Voice Agent SHALL request the contact's name and role
4. WHEN contact information is provided THEN the Sales Voice Agent SHALL request a description of the primary need and pain point
5. WHEN any mandatory field is not provided after two attempts THEN the Sales Voice Agent SHALL note it as missing and continue with available information

### Requirement 6: Need Domain Classification

**User Story:** Como agente de ventas, quiero que el sistema identifique automáticamente el tipo de solución que necesita el lead, para que pueda hacer preguntas relevantes y específicas.

#### Acceptance Criteria

1. WHEN the lead describes their primary need THEN the Sales Voice Agent SHALL classify it into one of: ERP, CRM, TMS, HEALTH, HR, or OTHER
2. WHEN the classification is ambiguous THEN the Sales Voice Agent SHALL ask one clarifying question to determine the correct domain
3. WHEN the domain is classified THEN the Sales Voice Agent SHALL store it in the opportunity record
4. WHEN the domain is OTHER THEN the Sales Voice Agent SHALL capture a detailed description of the need category

### Requirement 7: Domain-Specific Discovery for CRM/Sales

**User Story:** Como lead interesado en soluciones de ventas, quiero que el agente me haga preguntas relevantes sobre mi proceso comercial en mi idioma, para que entienda mis necesidades específicas.

#### Acceptance Criteria

1. WHEN the need domain is CRM and language is Spanish THEN the Sales Voice Agent SHALL ask "¿Cómo es hoy tu proceso de ventas?"
2. WHEN the need domain is CRM and language is English THEN the Sales Voice Agent SHALL ask "How is your sales process today?"
3. WHEN the need domain is CRM and language is Portuguese THEN the Sales Voice Agent SHALL ask "Como é o seu processo de vendas hoje?"
4. WHEN the sales process is described THEN the Sales Voice Agent SHALL ask about current software in the detected language
5. WHEN current software is identified THEN the Sales Voice Agent SHALL ask about team size in the detected language
6. WHEN team size is provided THEN the Sales Voice Agent SHALL ask about main pain points in the detected language
7. WHEN all CRM discovery questions are answered THEN the Sales Voice Agent SHALL store responses in structured fields

### Requirement 8: Domain-Specific Discovery for ERP

**User Story:** Como lead interesado en ERP, quiero que el agente entienda qué módulos necesito y mi situación actual, para que pueda proponer una solución adecuada.

#### Acceptance Criteria

1. WHEN the need domain is ERP THEN the Sales Voice Agent SHALL ask "¿Qué módulos te interesan más: contabilidad, inventario, compras, facturación, u otros?"
2. WHEN modules are identified THEN the Sales Voice Agent SHALL ask "¿Qué software ERP usan actualmente?"
3. WHEN current ERP is identified THEN the Sales Voice Agent SHALL ask "¿Cuántos usuarios aproximadamente requerirías?"
4. WHEN user count is provided THEN the Sales Voice Agent SHALL ask "¿Cuál es el cuello de botella principal en sus procesos?"
5. WHEN all ERP discovery questions are answered THEN the Sales Voice Agent SHALL store responses in structured fields

### Requirement 9: Domain-Specific Discovery for TMS/Logistics

**User Story:** Como lead del sector logístico, quiero que el agente comprenda mi operación de transporte, para que pueda evaluar si Fail Fast tiene una solución apropiada.

#### Acceptance Criteria

1. WHEN the need domain is TMS THEN the Sales Voice Agent SHALL ask "¿Cómo gestionan el transporte hoy?"
2. WHEN transport management is described THEN the Sales Voice Agent SHALL ask "¿Tienen flota propia, trabajan con terceros, o ambos?"
3. WHEN fleet type is identified THEN the Sales Voice Agent SHALL ask "¿Qué software usan actualmente para logística?"
4. WHEN current software is identified THEN the Sales Voice Agent SHALL ask "¿Cuál es el volumen aproximado de operaciones mensuales y cuántos usuarios necesitarían?"
5. WHEN all TMS discovery questions are answered THEN the Sales Voice Agent SHALL store responses in structured fields

### Requirement 10: Domain-Specific Discovery for Health

**User Story:** Como lead del sector salud, quiero que el agente entienda el tipo de entidad y procesos que necesito digitalizar, para que pueda proponer soluciones específicas del sector.

#### Acceptance Criteria

1. WHEN the need domain is HEALTH THEN the Sales Voice Agent SHALL ask "¿Qué tipo de entidad de salud son: clínica, IPS, consultorio, hospital, u otro?"
2. WHEN entity type is identified THEN the Sales Voice Agent SHALL ask "¿Qué procesos críticos quieren digitalizar?"
3. WHEN critical processes are identified THEN the Sales Voice Agent SHALL ask "¿Qué software usan actualmente?"
4. WHEN current software is identified THEN the Sales Voice Agent SHALL ask "¿Cuántos usuarios aproximadamente necesitarían?"
5. WHEN all HEALTH discovery questions are answered THEN the Sales Voice Agent SHALL store responses in structured fields

### Requirement 11: Domain-Specific Discovery for HR/Payroll

**User Story:** Como lead interesado en soluciones de nómina y recursos humanos, quiero que el agente comprenda mi proceso actual y volumen, para que pueda evaluar la complejidad de mi caso.

#### Acceptance Criteria

1. WHEN the need domain is HR THEN the Sales Voice Agent SHALL ask "¿Cómo gestionan la nómina actualmente?"
2. WHEN payroll process is described THEN the Sales Voice Agent SHALL ask "¿Cuántos empleados tienen?"
3. WHEN employee count is provided THEN the Sales Voice Agent SHALL ask "¿Qué software usan hoy para nómina y recursos humanos?"
4. WHEN current software is identified THEN the Sales Voice Agent SHALL ask "¿Cuál es el dolor principal: errores en nómina, tiempos de procesamiento, integraciones, u otro?"
5. WHEN all HR discovery questions are answered THEN the Sales Voice Agent SHALL store responses in structured fields

### Requirement 12: Conversation Closing and Next Steps

**User Story:** Como lead que completó la conversación, quiero que el agente resuma lo que entendió y me indique los siguientes pasos, para que tenga claridad sobre qué esperar.

#### Acceptance Criteria

1. WHEN all discovery questions are answered THEN the Sales Voice Agent SHALL summarize the understood needs in 20-30 seconds
2. WHEN the summary is complete THEN the Sales Voice Agent SHALL propose next steps: demo, meeting with human sales rep, or material delivery
3. WHEN next steps are proposed THEN the Sales Voice Agent SHALL confirm the preferred contact method
4. WHEN contact method is confirmed THEN the Sales Voice Agent SHALL ask about availability for follow-up
5. WHEN the conversation ends THEN the Sales Voice Agent SHALL thank the lead and end the voice session gracefully

### Requirement 13: Opportunity Data Persistence in Supabase

**User Story:** Como gerente de ventas, quiero que toda la información recopilada se almacene estructuradamente en Supabase, para que pueda revisar y dar seguimiento a las oportunidades.

#### Acceptance Criteria

1. WHEN mandatory data collection completes THEN the Sales Voice Agent SHALL create an opportunity record in Supabase with a unique UUID
2. WHEN domain-specific discovery completes THEN the Sales Voice Agent SHALL update the opportunity record with all collected structured data
3. WHEN the conversation ends THEN the Sales Voice Agent SHALL calculate and store a qualification score from 0-100
4. WHEN the opportunity is saved THEN the Sales Voice Agent SHALL include: company_name, contact_name, contact_role, country, primary_need, current_software, pain_points, and next_step
5. WHEN user count information is collected THEN the Sales Voice Agent SHALL store it in the appropriate fields: estimated_users_total, estimated_users_sales, estimated_users_hr, estimated_users_ops

### Requirement 14: Conversation Transcript Storage

**User Story:** Como gerente de ventas, quiero tener acceso a la transcripción completa de cada conversación, para que pueda revisar detalles y entrenar al equipo.

#### Acceptance Criteria

1. WHEN a voice session starts THEN the Sales Voice Agent SHALL create a conversation record linked to the opportunity
2. WHEN STT transcribes audio THEN the Sales Voice Agent SHALL append the text to the conversation transcript in real-time
3. WHEN the conversation ends THEN the Sales Voice Agent SHALL store the complete transcript in the conversations table
4. WHEN the conversation ends THEN the Sales Voice Agent SHALL generate and store a summary of key points
5. WHEN structured entities are extracted THEN the Sales Voice Agent SHALL store them in JSONB format in the extracted_entities field

### Requirement 15: Voice Agent Personality and Tone

**User Story:** Como lead interactuando con el agente, quiero que suene humano, profesional y cercano, para que me sienta cómodo compartiendo información de mi negocio.

#### Acceptance Criteria

1. WHEN the LLM generates responses THEN the Sales Voice Agent SHALL use a warm, consultative tone
2. WHEN the lead shares a pain point THEN the Sales Voice Agent SHALL acknowledge it empathetically before proceeding
3. WHEN technical features are mentioned THEN the Sales Voice Agent SHALL focus on business benefits rather than technical specifications
4. WHEN the lead asks about implementation THEN the Sales Voice Agent SHALL emphasize Fail Fast's approach of reducing heavy consulting dependency
5. WHEN the lead expresses concerns THEN the Sales Voice Agent SHALL avoid making absolute technical promises

### Requirement 16: Error Handling and Graceful Degradation

**User Story:** Como usuario del sistema, quiero que el agente maneje errores técnicos sin interrumpir la experiencia del lead, para que mantengamos profesionalismo incluso cuando hay problemas.

#### Acceptance Criteria

1. WHEN STT service fails THEN the Sales Voice Agent SHALL log the error and attempt to reconnect once before notifying the lead
2. WHEN TTS service fails THEN the Sales Voice Agent SHALL log the error and attempt to use a fallback TTS provider
3. WHEN LLM service fails THEN the Sales Voice Agent SHALL apologize to the lead and offer to continue via text or reschedule
4. WHEN Supabase connection fails THEN the Sales Voice Agent SHALL cache data locally and retry persistence every 30 seconds
5. WHEN LiveKit room creation fails THEN the Sales Voice Agent SHALL log the error and notify the lead that voice is temporarily unavailable

### Requirement 17: Qualification Scoring Logic

**User Story:** Como gerente de ventas, quiero que el sistema asigne automáticamente una puntuación de calificación a cada oportunidad, para que pueda priorizar mi seguimiento.

#### Acceptance Criteria

1. WHEN an opportunity is created THEN the Sales Voice Agent SHALL initialize the qualification score to 0
2. WHEN company name is provided THEN the Sales Voice Agent SHALL add 10 points to the qualification score
3. WHEN pain points are clearly articulated THEN the Sales Voice Agent SHALL add 20 points to the qualification score
4. WHEN current software is identified THEN the Sales Voice Agent SHALL add 15 points to the qualification score
5. WHEN user count exceeds 10 THEN the Sales Voice Agent SHALL add 20 points to the qualification score
6. WHEN urgency is expressed as high THEN the Sales Voice Agent SHALL add 15 points to the qualification score
7. WHEN next step is agreed upon THEN the Sales Voice Agent SHALL add 20 points to the qualification score
8. WHEN the conversation ends THEN the Sales Voice Agent SHALL store the final calculated score in the opportunity record

### Requirement 18: Multi-language Support (Spanish, English, Portuguese)

**User Story:** Como lead que habla español, inglés o portugués, quiero que el agente me atienda en mi idioma nativo, para que pueda comunicarme con naturalidad y claridad.

#### Acceptance Criteria

1. WHEN the voice session starts THEN the Sales Voice Agent SHALL configure STT to detect language among Spanish, English, and Portuguese
2. WHEN the lead speaks their first words THEN the Sales Voice Agent SHALL identify the language within 3 seconds
3. WHEN the language is identified THEN the Sales Voice Agent SHALL configure TTS to use a native voice for that language
4. WHEN the language is identified THEN the Sales Voice Agent SHALL load LLM instructions in the corresponding language
5. WHEN the conversation continues THEN the Sales Voice Agent SHALL maintain consistency in the detected language throughout the session
6. WHEN a conversation record is created THEN the Sales Voice Agent SHALL store the language code (es, en, pt) in the metadata
7. WHEN the lead explicitly requests a language change THEN the Sales Voice Agent SHALL switch to the requested language and update all services accordingly

### Requirement 19: Webhook Integration for WhatsApp

**User Story:** Como desarrollador del sistema, quiero recibir mensajes de WhatsApp a través de webhooks, para que pueda procesarlos y responder automáticamente.

#### Acceptance Criteria

1. WHEN a WhatsApp webhook is received THEN the Sales Voice Agent SHALL validate the webhook signature
2. WHEN the webhook signature is valid THEN the Sales Voice Agent SHALL extract the sender phone number and message text
3. WHEN the message is extracted THEN the Sales Voice Agent SHALL create a lead record if the sender is new
4. WHEN the lead record exists THEN the Sales Voice Agent SHALL send the voice call offer message via WhatsApp API
5. WHEN the WhatsApp API call fails THEN the Sales Voice Agent SHALL retry up to 3 times with exponential backoff

### Requirement 20: Logging and Observability

**User Story:** Como ingeniero de operaciones, quiero que el sistema genere logs estructurados de todas las interacciones, para que pueda monitorear, debuggear y optimizar el sistema.

#### Acceptance Criteria

1. WHEN any component processes a request THEN the Sales Voice Agent SHALL log the event with timestamp, component name, and correlation ID
2. WHEN an error occurs THEN the Sales Voice Agent SHALL log the error with stack trace, context, and severity level
3. WHEN a voice session starts THEN the Sales Voice Agent SHALL log the session ID, channel, and participant information
4. WHEN a voice session ends THEN the Sales Voice Agent SHALL log the duration, transcript length, and qualification score
5. WHEN an opportunity is created or updated THEN the Sales Voice Agent SHALL log the operation with opportunity ID and changed fields

### Requirement 21: Admin Panel for Context Management

**User Story:** Como administrador de Fail Fast, quiero poder cargar y gestionar documentos de contexto para el agente, para que el agente tenga información actualizada sobre productos, precios, y casos de uso.

#### Acceptance Criteria

1. WHEN an administrator accesses the admin panel THEN the Sales Voice Agent SHALL display a web interface with Fail Fast branding colors
2. WHEN an administrator uploads a context document THEN the Sales Voice Agent SHALL parse and store the document content in a searchable format
3. WHEN an administrator views the context library THEN the Sales Voice Agent SHALL display all uploaded documents with metadata (name, upload date, size, type)
4. WHEN an administrator deletes a context document THEN the Sales Voice Agent SHALL remove it from the agent's knowledge base
5. WHEN an administrator edits a context document THEN the Sales Voice Agent SHALL update the agent's knowledge base immediately
6. WHEN the agent needs information during a conversation THEN the Sales Voice Agent SHALL retrieve relevant context from uploaded documents using semantic search
7. WHEN an administrator uploads a document THEN the Sales Voice Agent SHALL support PDF, DOCX, TXT, and MD formats
8. WHEN context is retrieved THEN the Sales Voice Agent SHALL cite the source document in its response metadata
