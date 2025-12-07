"""
Agent tools for the Sales Voice Agent.

This module provides function tools that can be used by the LLM agent
to perform specific operations during the conversation.
"""

import logging
from typing import Literal

from livekit.agents import RunContext, function_tool

from models import (
    ConversationData,
    OpportunityData,
    calculate_qualification_score,
    classify_need_domain,
)

logger = logging.getLogger(__name__)


@function_tool
async def classify_need_domain_tool(
    ctx: RunContext,
    need_description: str,
) -> str:
    """
    Classify a lead's need description into a domain category.

    Use this tool to determine which domain (ERP, CRM, TMS, HEALTH, HR, or OTHER)
    best matches the lead's described need. This helps route the conversation to
    the appropriate domain-specific discovery questions.

    The classification is based on keyword matching against predefined categories:
    - ERP: Accounting, inventory, purchasing, invoicing, modules
    - CRM: Sales, customers, pipeline, quotes, opportunities
    - TMS: Transport, logistics, fleet, routes, distribution
    - HEALTH: Clinic, hospital, patients, medical records
    - HR: Payroll, human resources, employees, personnel

    Args:
        need_description: The lead's description of their primary need or pain point

    Returns:
        One of: "ERP", "CRM", "TMS", "HEALTH", "HR", or "OTHER"

    Validates:
        Requirements 6.1
    """
    logger.info(
        "Classifying need domain",
        extra={
            "need_description": need_description[:100],  # Log first 100 chars
        },
    )

    try:
        domain = classify_need_domain(need_description)

        logger.info(
            f"Need classified as {domain}",
            extra={
                "domain": domain,
                "need_description": need_description[:100],
            },
        )

        return domain

    except Exception as e:
        logger.error(
            f"Error classifying need domain: {e}",
            extra={
                "error_type": type(e).__name__,
                "need_description": need_description[:100],
            },
        )
        # Return OTHER as fallback
        return "OTHER"



@function_tool
async def calculate_qualification_score_tool(
    ctx: RunContext,
    company_name: str = "",
    pain_points: str = "",
    current_software: str = "",
    estimated_users_total: int = 0,
    urgency: Literal["low", "medium", "high"] = "low",
    next_step: Literal["demo", "meeting", "follow_up", "not_fit", "pending"] = "pending",
) -> int:
    """
    Calculate a qualification score for an opportunity based on collected data.

    Use this tool to score how qualified a lead is based on the information
    collected during the conversation. The score ranges from 0-100 and helps
    prioritize follow-up actions.

    Scoring criteria:
    - Company name provided: +10 points
    - Pain points clearly articulated: +20 points
    - Current software identified: +15 points
    - User count > 10: +20 points
    - High urgency: +15 points
    - Next step agreed upon (demo/meeting/follow_up): +20 points

    Args:
        company_name: Name of the lead's company
        pain_points: Description of their main pain points or challenges
        current_software: Current software they are using
        estimated_users_total: Total number of users they need
        urgency: Level of urgency (low, medium, or high)
        next_step: Agreed next step (demo, meeting, follow_up, not_fit, or pending)

    Returns:
        Qualification score from 0-100

    Validates:
        Requirements 13.3, 17.1-17.8
    """
    logger.info(
        "Calculating qualification score",
        extra={
            "has_company_name": bool(company_name),
            "has_pain_points": bool(pain_points),
            "has_current_software": bool(current_software),
            "estimated_users_total": estimated_users_total,
            "urgency": urgency,
            "next_step": next_step,
        },
    )

    try:
        # Create a temporary OpportunityData instance for scoring
        opportunity = OpportunityData(
            company_name=company_name if company_name else None,
            pain_points=pain_points if pain_points else None,
            current_software=current_software if current_software else None,
            estimated_users_total=estimated_users_total if estimated_users_total > 0 else None,
            urgency=urgency if urgency != "low" else None,
            next_step=next_step,
        )

        score = calculate_qualification_score(opportunity)

        logger.info(
            f"Qualification score calculated: {score}",
            extra={
                "score": score,
                "company_name": company_name,
            },
        )

        return score

    except Exception as e:
        logger.error(
            f"Error calculating qualification score: {e}",
            extra={
                "error_type": type(e).__name__,
            },
        )
        # Return 0 as fallback
        return 0



@function_tool
async def save_to_supabase_tool(
    ctx: RunContext,
    opportunity_id: str,
    channel: Literal["web", "whatsapp", "pstn"] = "web",
    language_code: Literal["es", "en", "pt"] = "es",
    company_name: str = "",
    country: str = "",
    contact_name: str = "",
    contact_role: str = "",
    primary_need: Literal["ERP", "CRM", "TMS", "HEALTH", "HR", "OTHER"] = "OTHER",
    need_description: str = "",
    current_software: str = "",
    pain_points: str = "",
    estimated_users_total: int = 0,
    urgency: Literal["low", "medium", "high"] = "low",
    next_step: Literal["demo", "meeting", "follow_up", "not_fit", "pending"] = "pending",
    next_step_notes: str = "",
    notes: str = "",
    transcript_text: str = "",
    livekit_room_name: str = "",
) -> str:
    """
    Save opportunity and conversation data to Supabase.

    Use this tool to persist all collected information about the lead and
    the conversation to the database. This should be called near the end
    of the conversation after all data has been collected.

    The tool will:
    1. Create or update the opportunity record with all collected data
    2. Calculate and store the qualification score
    3. Create a conversation record with the transcript
    4. Handle any database errors gracefully

    Args:
        opportunity_id: UUID of the opportunity
        channel: Channel where the conversation originated (web, whatsapp, pstn)
        language_code: Language of the conversation (es, en, pt)
        company_name: Name of the lead's company
        country: Country or city where the company is located
        contact_name: Name of the contact person
        contact_role: Role of the contact person in the company
        primary_need: Classified domain of need (ERP, CRM, TMS, HEALTH, HR, OTHER)
        need_description: Description of the primary need
        current_software: Current software they are using
        pain_points: Description of their main pain points
        estimated_users_total: Total number of users needed
        urgency: Level of urgency (low, medium, high)
        next_step: Agreed next step (demo, meeting, follow_up, not_fit, pending)
        next_step_notes: Additional notes about next steps
        notes: Any additional notes about the opportunity
        transcript_text: Full conversation transcript
        livekit_room_name: Name of the LiveKit room used for the conversation

    Returns:
        Success message with opportunity ID, or error message if save failed

    Validates:
        Requirements 13.1, 13.2, 14.3
    """
    from uuid import UUID

    logger.info(
        "Saving opportunity and conversation to Supabase",
        extra={
            "opportunity_id": opportunity_id,
            "company_name": company_name,
            "channel": channel,
        },
    )

    try:
        # Parse opportunity ID
        opp_uuid = UUID(opportunity_id)

        # Create OpportunityData instance
        opportunity = OpportunityData(
            id=opp_uuid,
            source=channel,
            company_name=company_name if company_name else None,
            country=country if country else None,
            contact_name=contact_name if contact_name else None,
            contact_role=contact_role if contact_role else None,
            primary_need=primary_need if primary_need != "OTHER" else None,
            need_description=need_description if need_description else None,
            current_software=current_software if current_software else None,
            pain_points=pain_points if pain_points else None,
            estimated_users_total=estimated_users_total if estimated_users_total > 0 else None,
            urgency=urgency if urgency != "low" else None,
            next_step=next_step,
            next_step_notes=next_step_notes if next_step_notes else None,
            notes=notes if notes else None,
            language_code=language_code,
        )

        # Calculate qualification score
        qualification_score = calculate_qualification_score(opportunity)
        opportunity.qualification_score = qualification_score

        logger.info(
            f"Calculated qualification score: {qualification_score}",
            extra={
                "opportunity_id": opportunity_id,
                "score": qualification_score,
            },
        )

        # Save opportunity to Supabase
        await opportunity.save()

        logger.info(
            "Opportunity saved successfully",
            extra={
                "opportunity_id": str(opportunity.id),
                "company_name": opportunity.company_name,
                "score": qualification_score,
            },
        )

        # Create and save conversation record if transcript is provided
        if transcript_text or livekit_room_name:
            conversation = ConversationData(
                opportunity_id=opp_uuid,
                livekit_room_name=livekit_room_name if livekit_room_name else f"{channel}-{opportunity_id}",
                channel=channel,
                language_code=language_code,
                transcript_text=transcript_text if transcript_text else "",
            )

            await conversation.save()

            logger.info(
                "Conversation saved successfully",
                extra={
                    "conversation_id": str(conversation.id),
                    "opportunity_id": str(opportunity.id),
                    "transcript_length": len(transcript_text),
                },
            )

        return f"Successfully saved opportunity {opportunity_id} with qualification score {qualification_score}"

    except ValueError as e:
        error_msg = f"Invalid opportunity ID format: {e}"
        logger.error(
            error_msg,
            extra={
                "opportunity_id": opportunity_id,
                "error_type": type(e).__name__,
            },
        )
        return f"Error: {error_msg}"

    except Exception as e:
        error_msg = f"Failed to save to Supabase: {e}"
        logger.error(
            error_msg,
            extra={
                "opportunity_id": opportunity_id,
                "error_type": type(e).__name__,
            },
        )
        return f"Error: {error_msg}"


@function_tool
async def search_knowledge_base(
    ctx: RunContext,
    query: str,
) -> str:
    """
    Search the knowledge base for relevant information.

    Use this tool when you need to find specific information about Fail Fast's
    products, services, pricing, implementation process, or any other topic
    that might be documented in the knowledge base.

    The tool performs semantic search over uploaded documents and returns
    the most relevant information with citations to the source documents.

    Examples of when to use this tool:
    - Lead asks about specific features or capabilities
    - Lead asks about pricing or implementation timeline
    - Lead asks about integration with other systems
    - Lead asks about case studies or success stories
    - You need to verify technical details before responding

    Args:
        query: The question or topic to search for in the knowledge base

    Returns:
        Relevant information from the knowledge base with source citations,
        or a message indicating no relevant information was found

    Validates:
        Requirements 21.6, 21.8
    """
    from context_manager import get_context_processor

    logger.info(
        "Searching knowledge base",
        extra={
            "query": query[:100],  # Log first 100 chars
        },
    )

    try:
        processor = get_context_processor()
        results = await processor.search_context(query, top_k=3)

        if not results:
            logger.info(
                "No relevant information found in knowledge base",
                extra={"query": query[:100]},
            )
            return "No relevant information found in the knowledge base for this query."

        # Format results with citations
        response_parts = ["Based on our documentation:\n"]

        for i, result in enumerate(results, 1):
            content = result["content"]
            metadata = result["metadata"]
            score = result["score"]

            # Get source information from metadata
            source = metadata.get("filename", "Unknown source")
            title = metadata.get("title", "")

            response_parts.append(f"\n{i}. {content}")

            # Add citation
            if title:
                response_parts.append(f"   (Source: {title} - {source}, relevance: {score:.2f})")
            else:
                response_parts.append(f"   (Source: {source}, relevance: {score:.2f})")

        response = "\n".join(response_parts)

        logger.info(
            f"Found {len(results)} relevant chunks in knowledge base",
            extra={
                "query": query[:100],
                "num_results": len(results),
                "top_score": results[0]["score"],
            },
        )

        return response

    except Exception as e:
        error_msg = f"Error searching knowledge base: {e}"
        logger.error(
            error_msg,
            extra={
                "query": query[:100],
                "error_type": type(e).__name__,
            },
        )
        return "I encountered an error while searching the knowledge base. Please try rephrasing your question or I can connect you with a human representative."
