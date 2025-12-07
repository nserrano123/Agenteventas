"""
LangGraph workflow for Sales Voice Agent conversation flow.

This module defines the conversation state machine and workflow nodes
for the multi-language sales qualification process.
"""

import logging
from typing import Literal, Optional, TypedDict

from langgraph.graph import END, StateGraph

from models import OpportunityData, calculate_qualification_score, classify_need_domain

logger = logging.getLogger(__name__)


# Fail Fast company context for agent instructions
# Validates: Requirements 15.3, 15.4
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


class ConversationState(TypedDict, total=False):
    """
    State for the sales conversation workflow.

    This TypedDict defines all state fields tracked throughout the conversation,
    including metadata, collected data, and flow control.

    Validates: Requirements 4.1, 5.1, 5.2, 5.3, 5.4, 6.1
    """

    # Session metadata
    opportunity_id: str
    language: Literal["es", "en", "pt"]
    channel: Literal["web", "whatsapp", "pstn"]

    # Collected data - Company information
    company_name: Optional[str]
    country: Optional[str]

    # Collected data - Contact information
    contact_name: Optional[str]
    contact_role: Optional[str]

    # Collected data - Need information
    primary_need: Optional[Literal["ERP", "CRM", "TMS", "HEALTH", "HR", "OTHER"]]
    need_description: Optional[str]

    # Domain-specific data
    current_software: Optional[str]
    pain_points: Optional[str]
    estimated_users: Optional[dict[str, int]]  # Can contain total, sales, hr, ops
    urgency: Optional[Literal["low", "medium", "high"]]

    # Next steps
    next_step: Optional[Literal["demo", "meeting", "follow_up", "not_fit", "pending"]]
    next_step_notes: Optional[str]

    # Flow control
    current_phase: (
        str  # greeting, data_collection, classification, discovery, closing, complete
    )
    attempts: dict[str, int]  # Track retry attempts per field
    classification_confidence: float

    # Conversation history
    messages: list[dict[str, str]]  # List of {role: str, content: str}

    # Additional context
    notes: Optional[str]


# Greeting messages for each language
GREETINGS = {
    "es": "Hola, soy el asistente de ventas de Fail Fast. Gracias por tu interés. ¿Te parece si te hago unas preguntas rápidas para entender mejor lo que necesitas?",
    "en": "Hello, I'm the Fail Fast sales assistant. Thank you for your interest. Would you mind if I ask you a few quick questions to better understand what you need?",
    "pt": "Olá, sou o assistente de vendas da Fail Fast. Obrigado pelo seu interesse. Você se importaria se eu fizesse algumas perguntas rápidas para entender melhor o que você precisa?",
}


def greeting_node(state: ConversationState) -> ConversationState:
    """
    Initial greeting node that welcomes the lead in their detected language.

    This node:
    - Detects the language from state
    - Returns appropriate greeting in es/en/pt
    - Updates state with current_phase

    Validates: Requirements 4.1, 4.2, 4.3, 4.4

    Args:
        state: Current conversation state

    Returns:
        Updated conversation state with greeting message
    """
    language = state.get("language", "es")  # Default to Spanish if not set

    # Get appropriate greeting for the language
    greeting = GREETINGS.get(language, GREETINGS["es"])

    # Update state
    state["current_phase"] = "greeting"

    # Add greeting to messages
    if "messages" not in state:
        state["messages"] = []

    state["messages"].append({"role": "assistant", "content": greeting})

    logger.info(
        "Greeting node executed",
        extra={
            "opportunity_id": state.get("opportunity_id"),
            "language": language,
            "phase": "greeting",
        },
    )

    return state


# Data collection prompts for each language
DATA_COLLECTION_PROMPTS = {
    "es": {
        "company_name": "¿Cuál es el nombre de tu empresa?",
        "country": "¿En qué país o ciudad se encuentra tu empresa?",
        "contact_name": "¿Cuál es tu nombre y tu rol en la empresa?",
        "primary_need": "¿Cuál es la necesidad principal o el dolor que quieres resolver?",
    },
    "en": {
        "company_name": "What is your company name?",
        "country": "In which country or city is your company located?",
        "contact_name": "What is your name and role in the company?",
        "primary_need": "What is the main need or pain point you want to solve?",
    },
    "pt": {
        "company_name": "Qual é o nome da sua empresa?",
        "country": "Em que país ou cidade está localizada sua empresa?",
        "contact_name": "Qual é o seu nome e função na empresa?",
        "primary_need": "Qual é a principal necessidade ou dor que você quer resolver?",
    },
}


def data_collection_node(state: ConversationState) -> ConversationState:
    """
    Data collection node that requests mandatory information from the lead.

    This node:
    - Requests company_name, country, contact info, primary need in sequence
    - Tracks attempts for each field
    - Handles missing data gracefully after 2 attempts

    Validates: Requirements 5.1, 5.2, 5.3, 5.4, 5.5

    Args:
        state: Current conversation state

    Returns:
        Updated conversation state with data collection prompts
    """
    language = state.get("language", "es")
    prompts = DATA_COLLECTION_PROMPTS.get(language, DATA_COLLECTION_PROMPTS["es"])

    # Initialize attempts dict if not present
    if "attempts" not in state:
        state["attempts"] = {}

    # Define the sequence of fields to collect
    fields_to_collect = [
        ("company_name", "company_name"),
        ("country", "country"),
        ("contact_name", "contact_name"),
        ("primary_need", "need_description"),
    ]

    # Find the first missing field
    for field_key, state_key in fields_to_collect:
        current_value = state.get(state_key)
        current_attempts = state["attempts"].get(field_key, 0)

        # If field is missing and we haven't exceeded max attempts
        if not current_value and current_attempts < 2:
            # Increment attempt counter
            state["attempts"][field_key] = current_attempts + 1

            # Add prompt to messages
            prompt = prompts[field_key]
            state["messages"].append({"role": "assistant", "content": prompt})

            logger.info(
                f"Requesting {field_key}",
                extra={
                    "opportunity_id": state.get("opportunity_id"),
                    "field": field_key,
                    "attempt": state["attempts"][field_key],
                },
            )

            # Update phase
            state["current_phase"] = "data_collection"
            return state

        # If we've exceeded max attempts, note it and continue
        elif not current_value and current_attempts >= 2:
            logger.warning(
                f"Field {field_key} not provided after 2 attempts, continuing",
                extra={
                    "opportunity_id": state.get("opportunity_id"),
                    "field": field_key,
                },
            )
            # Mark as attempted so we don't ask again
            state["attempts"][field_key] = 3

    # All fields collected (or max attempts reached)
    state["current_phase"] = "data_collection_complete"

    logger.info(
        "Data collection complete",
        extra={
            "opportunity_id": state.get("opportunity_id"),
            "collected_fields": {
                "company_name": bool(state.get("company_name")),
                "country": bool(state.get("country")),
                "contact_name": bool(state.get("contact_name")),
                "need_description": bool(state.get("need_description")),
            },
        },
    )

    return state


def classification_node(state: ConversationState) -> ConversationState:
    """
    Classification node that determines the need domain.

    This node:
    - Calls classify_need_domain function
    - Stores result in state
    - Handles ambiguous classifications

    Validates: Requirements 6.1, 6.2, 6.3

    Args:
        state: Current conversation state

    Returns:
        Updated conversation state with classified domain
    """
    need_description = state.get("need_description", "")

    if not need_description:
        logger.warning(
            "No need description available for classification",
            extra={"opportunity_id": state.get("opportunity_id")},
        )
        state["primary_need"] = "OTHER"
        state["classification_confidence"] = 0.0
    else:
        # Classify the need domain
        classified_domain = classify_need_domain(need_description)
        state["primary_need"] = classified_domain

        # For now, set confidence to 1.0 for keyword-based classification
        # In a real LLM-based implementation, this would come from the model
        state["classification_confidence"] = 1.0

        logger.info(
            f"Need classified as {classified_domain}",
            extra={
                "opportunity_id": state.get("opportunity_id"),
                "domain": classified_domain,
                "confidence": state["classification_confidence"],
            },
        )

    # Update phase
    state["current_phase"] = "classification"

    return state


# Domain-specific discovery questions
DISCOVERY_QUESTIONS = {
    "CRM": {
        "es": [
            "¿Cómo es hoy tu proceso de ventas?",
            "¿Qué software usan actualmente para gestionar ventas?",
            "¿Cuántas personas tiene tu equipo de ventas?",
            "¿Cuáles son los principales dolores o cuellos de botella en tu proceso comercial?",
        ],
        "en": [
            "How is your sales process today?",
            "What software do you currently use for sales management?",
            "How many people are on your sales team?",
            "What are the main pain points or bottlenecks in your sales process?",
        ],
        "pt": [
            "Como é o seu processo de vendas hoje?",
            "Que software você usa atualmente para gerenciar vendas?",
            "Quantas pessoas tem sua equipe de vendas?",
            "Quais são as principais dores ou gargalos no seu processo comercial?",
        ],
    },
    "ERP": {
        "es": [
            "¿Qué módulos te interesan más: contabilidad, inventario, compras, facturación, u otros?",
            "¿Qué software ERP usan actualmente?",
            "¿Cuántos usuarios aproximadamente requerirías?",
            "¿Cuál es el cuello de botella principal en sus procesos?",
        ],
        "en": [
            "Which modules interest you most: accounting, inventory, purchasing, invoicing, or others?",
            "What ERP software do you currently use?",
            "Approximately how many users would you need?",
            "What is the main bottleneck in your processes?",
        ],
        "pt": [
            "Quais módulos te interessam mais: contabilidade, estoque, compras, faturamento, ou outros?",
            "Que software ERP vocês usam atualmente?",
            "Aproximadamente quantos usuários você precisaria?",
            "Qual é o principal gargalo nos seus processos?",
        ],
    },
    "TMS": {
        "es": [
            "¿Cómo gestionan el transporte hoy?",
            "¿Tienen flota propia, trabajan con terceros, o ambos?",
            "¿Qué software usan actualmente para logística?",
            "¿Cuál es el volumen aproximado de operaciones mensuales y cuántos usuarios necesitarían?",
        ],
        "en": [
            "How do you manage transport today?",
            "Do you have your own fleet, work with third parties, or both?",
            "What software do you currently use for logistics?",
            "What is the approximate monthly volume of operations and how many users would you need?",
        ],
        "pt": [
            "Como vocês gerenciam o transporte hoje?",
            "Vocês têm frota própria, trabalham com terceiros, ou ambos?",
            "Que software vocês usam atualmente para logística?",
            "Qual é o volume aproximado de operações mensais e quantos usuários vocês precisariam?",
        ],
    },
    "HEALTH": {
        "es": [
            "¿Qué tipo de entidad de salud son: clínica, IPS, consultorio, hospital, u otro?",
            "¿Qué procesos críticos quieren digitalizar?",
            "¿Qué software usan actualmente?",
            "¿Cuántos usuarios aproximadamente necesitarían?",
        ],
        "en": [
            "What type of health entity are you: clinic, IPS, practice, hospital, or other?",
            "What critical processes do you want to digitize?",
            "What software do you currently use?",
            "Approximately how many users would you need?",
        ],
        "pt": [
            "Que tipo de entidade de saúde vocês são: clínica, IPS, consultório, hospital, ou outro?",
            "Que processos críticos vocês querem digitalizar?",
            "Que software vocês usam atualmente?",
            "Aproximadamente quantos usuários vocês precisariam?",
        ],
    },
    "HR": {
        "es": [
            "¿Cómo gestionan la nómina actualmente?",
            "¿Cuántos empleados tienen?",
            "¿Qué software usan hoy para nómina y recursos humanos?",
            "¿Cuál es el dolor principal: errores en nómina, tiempos de procesamiento, integraciones, u otro?",
        ],
        "en": [
            "How do you currently manage payroll?",
            "How many employees do you have?",
            "What software do you use today for payroll and human resources?",
            "What is the main pain point: payroll errors, processing times, integrations, or other?",
        ],
        "pt": [
            "Como vocês gerenciam a folha de pagamento atualmente?",
            "Quantos funcionários vocês têm?",
            "Que software vocês usam hoje para folha de pagamento e recursos humanos?",
            "Qual é a principal dor: erros na folha, tempos de processamento, integrações, ou outro?",
        ],
    },
}


def _create_discovery_node(domain: str):
    """
    Factory function to create domain-specific discovery nodes.

    Args:
        domain: The domain (CRM, ERP, TMS, HEALTH, HR)

    Returns:
        Discovery node function for the specified domain
    """

    def discovery_node(state: ConversationState) -> ConversationState:
        """
        Domain-specific discovery node.

        Validates: Requirements 7.1-7.7, 8.1-8.5, 9.1-9.5, 10.1-10.5, 11.1-11.5
        """
        language = state.get("language", "es")
        questions = DISCOVERY_QUESTIONS.get(domain, {}).get(language, [])

        if not questions:
            logger.warning(
                f"No discovery questions found for domain {domain} and language {language}",
                extra={"opportunity_id": state.get("opportunity_id")},
            )
            state["current_phase"] = f"discovery_{domain.lower()}_complete"
            return state

        # Initialize discovery attempts if not present
        discovery_key = f"discovery_{domain.lower()}"
        if discovery_key not in state.get("attempts", {}):
            if "attempts" not in state:
                state["attempts"] = {}
            state["attempts"][discovery_key] = 0

        # Get current question index
        question_index = state["attempts"][discovery_key]

        # If we still have questions to ask
        if question_index < len(questions):
            question = questions[question_index]

            # Add question to messages
            state["messages"].append({"role": "assistant", "content": question})

            # Increment question counter
            state["attempts"][discovery_key] = question_index + 1

            logger.info(
                f"Asking {domain} discovery question {question_index + 1}/{len(questions)}",
                extra={
                    "opportunity_id": state.get("opportunity_id"),
                    "domain": domain,
                    "question_index": question_index + 1,
                },
            )
        else:
            # All questions asked
            logger.info(
                f"{domain} discovery complete",
                extra={"opportunity_id": state.get("opportunity_id"), "domain": domain},
            )

        # Update phase
        state["current_phase"] = f"discovery_{domain.lower()}"

        return state

    return discovery_node


# Create discovery nodes for each domain
discovery_crm_node = _create_discovery_node("CRM")
discovery_erp_node = _create_discovery_node("ERP")
discovery_tms_node = _create_discovery_node("TMS")
discovery_health_node = _create_discovery_node("HEALTH")
discovery_hr_node = _create_discovery_node("HR")


# Closing prompts for each language
CLOSING_PROMPTS = {
    "es": {
        "summary_intro": "Perfecto, déjame resumir lo que entendí:",
        "next_steps_intro": "Basado en lo que me contaste, te propongo los siguientes pasos:",
        "demo": "Podemos agendar una demo personalizada para mostrarte cómo Fail Fast puede ayudarte.",
        "meeting": "Podemos agendar una reunión con un especialista de nuestro equipo.",
        "materials": "Puedo enviarte material informativo sobre nuestras soluciones.",
        "contact_method": "¿Cuál es tu método de contacto preferido: email, WhatsApp, o teléfono?",
        "availability": "¿Cuándo te vendría bien que te contactemos?",
    },
    "en": {
        "summary_intro": "Perfect, let me summarize what I understood:",
        "next_steps_intro": "Based on what you told me, I propose the following steps:",
        "demo": "We can schedule a personalized demo to show you how Fail Fast can help you.",
        "meeting": "We can schedule a meeting with a specialist from our team.",
        "materials": "I can send you informational materials about our solutions.",
        "contact_method": "What is your preferred contact method: email, WhatsApp, or phone?",
        "availability": "When would be a good time for us to contact you?",
    },
    "pt": {
        "summary_intro": "Perfeito, deixe-me resumir o que entendi:",
        "next_steps_intro": "Com base no que você me contou, proponho os seguintes passos:",
        "demo": "Podemos agendar uma demo personalizada para mostrar como a Fail Fast pode ajudá-lo.",
        "meeting": "Podemos agendar uma reunião com um especialista da nossa equipe.",
        "materials": "Posso enviar material informativo sobre nossas soluções.",
        "contact_method": "Qual é o seu método de contato preferido: email, WhatsApp, ou telefone?",
        "availability": "Quando seria um bom momento para entrarmos em contato?",
    },
}


def closing_node(state: ConversationState) -> ConversationState:
    """
    Closing node that summarizes the conversation and proposes next steps.

    This node:
    - Generates summary of understood needs (20-30 seconds)
    - Proposes next steps (demo, meeting, materials)
    - Confirms contact method
    - Asks about availability

    Validates: Requirements 12.1, 12.2, 12.3, 12.4

    Args:
        state: Current conversation state

    Returns:
        Updated conversation state with closing messages
    """
    language = state.get("language", "es")
    prompts = CLOSING_PROMPTS.get(language, CLOSING_PROMPTS["es"])

    # Initialize closing attempts if not present
    if "attempts" not in state:
        state["attempts"] = {}

    closing_step = state["attempts"].get("closing_step", 0)

    if closing_step == 0:
        # Step 1: Provide summary
        summary_parts = [prompts["summary_intro"]]

        # Add collected information to summary
        if state.get("company_name"):
            summary_parts.append(f"Empresa: {state['company_name']}")
        if state.get("country"):
            summary_parts.append(f"Ubicación: {state['country']}")
        if state.get("primary_need"):
            summary_parts.append(f"Necesidad: {state['primary_need']}")
        if state.get("pain_points"):
            summary_parts.append(f"Dolor principal: {state['pain_points']}")
        if state.get("current_software"):
            summary_parts.append(f"Software actual: {state['current_software']}")

        summary = " ".join(summary_parts)

        state["messages"].append({"role": "assistant", "content": summary})

        state["attempts"]["closing_step"] = 1

        logger.info(
            "Closing summary provided",
            extra={"opportunity_id": state.get("opportunity_id")},
        )

    elif closing_step == 1:
        # Step 2: Propose next steps
        next_steps_message = prompts["next_steps_intro"] + " " + prompts["demo"]

        state["messages"].append({"role": "assistant", "content": next_steps_message})

        # Set default next step
        if not state.get("next_step"):
            state["next_step"] = "demo"

        state["attempts"]["closing_step"] = 2

        logger.info(
            "Next steps proposed", extra={"opportunity_id": state.get("opportunity_id")}
        )

    elif closing_step == 2:
        # Step 3: Confirm contact method
        state["messages"].append(
            {"role": "assistant", "content": prompts["contact_method"]}
        )

        state["attempts"]["closing_step"] = 3

    elif closing_step == 3:
        # Step 4: Ask about availability
        state["messages"].append(
            {"role": "assistant", "content": prompts["availability"]}
        )

        state["attempts"]["closing_step"] = 4

    else:
        # Closing complete
        logger.info(
            "Closing complete", extra={"opportunity_id": state.get("opportunity_id")}
        )

    # Update phase
    state["current_phase"] = "closing"

    return state


# Farewell messages for each language
FAREWELL_MESSAGES = {
    "es": "Muchas gracias por tu tiempo. Un miembro de nuestro equipo se pondrá en contacto contigo pronto. ¡Que tengas un excelente día!",
    "en": "Thank you very much for your time. A member of our team will contact you soon. Have a great day!",
    "pt": "Muito obrigado pelo seu tempo. Um membro da nossa equipe entrará em contato em breve. Tenha um ótimo dia!",
}


async def complete_node(state: ConversationState) -> ConversationState:
    """
    Complete node that finalizes the conversation and persists data.

    This node:
    - Calculates qualification score
    - Saves opportunity to Supabase
    - Saves conversation to Supabase
    - Thanks lead and ends gracefully

    Validates: Requirements 12.5, 13.3, 13.2

    Args:
        state: Current conversation state

    Returns:
        Updated conversation state with completion status
    """
    from uuid import UUID

    from models import ConversationData

    language = state.get("language", "es")
    opportunity_id_str = state.get("opportunity_id")

    try:
        # Create OpportunityData from state
        opportunity = OpportunityData(
            id=UUID(opportunity_id_str) if opportunity_id_str else None,
            source=state.get("channel", "web"),
            company_name=state.get("company_name"),
            country=state.get("country"),
            contact_name=state.get("contact_name"),
            contact_role=state.get("contact_role"),
            primary_need=state.get("primary_need"),
            need_description=state.get("need_description"),
            current_software=state.get("current_software"),
            pain_points=state.get("pain_points"),
            urgency=state.get("urgency"),
            next_step=state.get("next_step", "pending"),
            next_step_notes=state.get("next_step_notes"),
            notes=state.get("notes"),
            language_code=language,
        )

        # Handle estimated users
        if state.get("estimated_users"):
            users = state["estimated_users"]
            opportunity.estimated_users_total = users.get("total")
            opportunity.estimated_users_sales = users.get("sales")
            opportunity.estimated_users_hr = users.get("hr")
            opportunity.estimated_users_ops = users.get("ops")

        # Calculate qualification score
        qualification_score = calculate_qualification_score(opportunity)
        opportunity.qualification_score = qualification_score

        logger.info(
            f"Calculated qualification score: {qualification_score}",
            extra={
                "opportunity_id": opportunity_id_str,
                "score": qualification_score,
            },
        )

        # Save opportunity to Supabase
        await opportunity.save()

        logger.info(
            "Opportunity saved to Supabase",
            extra={
                "opportunity_id": str(opportunity.id),
                "company_name": opportunity.company_name,
                "score": qualification_score,
            },
        )

        # Create and save conversation record
        # Reconstruct transcript from messages
        transcript_parts = []
        for msg in state.get("messages", []):
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
            transcript_parts.append(f"{role}: {content}")

        transcript_text = "\n".join(transcript_parts)

        conversation = ConversationData(
            opportunity_id=opportunity.id,
            livekit_room_name=f"{state.get('channel', 'web')}-{opportunity_id_str}",
            channel=state.get("channel", "web"),
            language_code=language,
            transcript_text=transcript_text,
        )

        await conversation.save()

        logger.info(
            "Conversation saved to Supabase",
            extra={
                "conversation_id": str(conversation.id),
                "opportunity_id": str(opportunity.id),
                "transcript_length": len(transcript_text),
            },
        )

    except Exception as e:
        logger.error(
            f"Error saving opportunity or conversation: {e}",
            extra={
                "opportunity_id": opportunity_id_str,
                "error_type": type(e).__name__,
            },
        )
        # Continue to farewell even if save fails

    # Add farewell message
    farewell = FAREWELL_MESSAGES.get(language, FAREWELL_MESSAGES["es"])
    state["messages"].append({"role": "assistant", "content": farewell})

    # Update phase
    state["current_phase"] = "complete"

    logger.info("Conversation complete", extra={"opportunity_id": opportunity_id_str})

    return state


def route_to_discovery(state: ConversationState) -> str:
    """
    Route to the appropriate discovery node based on classified domain.

    Args:
        state: Current conversation state

    Returns:
        Name of the discovery node to route to
    """
    domain = state.get("primary_need", "OTHER")

    # Map domains to discovery nodes
    domain_routes = {
        "CRM": "discovery_crm",
        "ERP": "discovery_erp",
        "TMS": "discovery_tms",
        "HEALTH": "discovery_health",
        "HR": "discovery_hr",
    }

    # For OTHER or unknown domains, skip discovery and go to closing
    return domain_routes.get(domain, "closing")


def get_agent_instructions(language: Literal["es", "en", "pt"]) -> str:
    """
    Get agent instructions in the appropriate language.

    This function returns comprehensive instructions for the sales voice agent
    including role, communication style, process, and important notes.

    Validates: Requirements 4.2, 4.3, 4.4, 15.1, 15.2, 15.3, 15.4, 15.5

    Args:
        language: The language code (es, en, or pt)

    Returns:
        Agent instructions string in the specified language
    """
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

    instructions_map = {
        "es": instructions_es,
        "en": instructions_en,
        "pt": instructions_pt,
    }

    return instructions_map.get(language, instructions_es)


def create_sales_workflow() -> StateGraph:
    """
    Create the LangGraph workflow for the sales conversation.

    This workflow defines the complete conversation flow from greeting
    through data collection, classification, domain-specific discovery,
    closing, and completion.

    Validates: All workflow requirements

    Returns:
        Compiled StateGraph workflow
    """
    # Create the workflow graph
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
    # Start with greeting
    workflow.set_entry_point("greeting")

    # Greeting -> Data Collection
    workflow.add_edge("greeting", "data_collection")

    # Data Collection -> Classification
    workflow.add_edge("data_collection", "classification")

    # Classification -> Conditional routing to discovery nodes
    workflow.add_conditional_edges(
        "classification",
        route_to_discovery,
        {
            "discovery_crm": "discovery_crm",
            "discovery_erp": "discovery_erp",
            "discovery_tms": "discovery_tms",
            "discovery_health": "discovery_health",
            "discovery_hr": "discovery_hr",
            "closing": "closing",
        },
    )

    # All discovery nodes lead to closing
    workflow.add_edge("discovery_crm", "closing")
    workflow.add_edge("discovery_erp", "closing")
    workflow.add_edge("discovery_tms", "closing")
    workflow.add_edge("discovery_health", "closing")
    workflow.add_edge("discovery_hr", "closing")

    # Closing -> Complete
    workflow.add_edge("closing", "complete")

    # Complete -> END
    workflow.add_edge("complete", END)

    # Compile the workflow
    compiled_workflow = workflow.compile()

    logger.info("Sales workflow created and compiled successfully")

    return compiled_workflow


# Create the workflow instance
sales_workflow = create_sales_workflow()
