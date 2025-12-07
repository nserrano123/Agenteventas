"""
Data models for opportunities and conversations.
"""

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from uuid import UUID, uuid4

from database import get_supabase_client

logger = logging.getLogger(__name__)


# Domain classification keywords for each category
# These keywords are used for initial classification based on the lead's need description
DOMAIN_KEYWORDS = {
    "ERP": [
        # Spanish
        "erp",
        "contabilidad",
        "inventario",
        "compras",
        "facturación",
        "facturacion",
        "módulos",
        "modulos",
        "contable",
        "almacén",
        "almacen",
        "stock",
        # English
        "accounting",
        "inventory",
        "purchasing",
        "invoicing",
        "modules",
        "warehouse",
        "procurement",
        # Portuguese
        "contabilidade",
        "estoque",
        "faturamento",
        "módulos",
        "armazém",
    ],
    "CRM": [
        # Spanish
        "crm",
        "ventas",
        "clientes",
        "pipeline",
        "comercial",
        "cotizaciones",
        "oportunidades",
        "leads",
        "prospección",
        "prospeccion",
        # English
        "sales",
        "customers",
        "customer relationship",
        "quotes",
        "opportunities",
        "prospecting",
        "lead management",
        # Portuguese
        "vendas",
        "clientes",
        "cotações",
        "oportunidades",
        "prospecção",
    ],
    "TMS": [
        # Spanish
        "tms",
        "transporte",
        "logística",
        "logistica",
        "flota",
        "rutas",
        "despachos",
        "distribución",
        "distribucion",
        "envíos",
        "envios",
        # English
        "transport",
        "logistics",
        "fleet",
        "routes",
        "dispatch",
        "distribution",
        "shipping",
        "delivery",
        # Portuguese
        "transporte",
        "logística",
        "frota",
        "rotas",
        "despachos",
        "distribuição",
        "entregas",
    ],
    "HEALTH": [
        # Spanish
        "salud",
        "clínica",
        "clinica",
        "hospital",
        "ips",
        "consultorio",
        "pacientes",
        "médico",
        "medico",
        "atención médica",
        "atencion medica",
        "historia clínica",
        "historia clinica",
        # English
        "health",
        "clinic",
        "hospital",
        "patients",
        "patient",
        "medical",
        "healthcare",
        "medical records",
        "doctor",
        # Portuguese
        "saúde",
        "clínica",
        "hospital",
        "pacientes",
        "médico",
        "atendimento médico",
        "prontuário",
    ],
    "HR": [
        # Spanish
        "nómina",
        "nomina",
        "recursos humanos",
        "rrhh",
        "empleados",
        "payroll",
        "gestión de personal",
        "gestion de personal",
        "contratación",
        "contratacion",
        # English
        "payroll",
        "human resources",
        "hr",
        "employees",
        "employee",
        "personnel management",
        "hiring",
        "recruitment",
        # Portuguese
        "folha de pagamento",
        "recursos humanos",
        "rh",
        "funcionários",
        "gestão de pessoal",
        "contratação",
    ],
}


def classify_need_domain(
    need_description: str,
) -> Literal["ERP", "CRM", "TMS", "HEALTH", "HR", "OTHER"]:
    """
    Classify a lead's need description into a domain category.

    This function uses keyword-based classification to determine which domain
    (ERP, CRM, TMS, HEALTH, HR, or OTHER) best matches the lead's described need.

    The classification is based on matching keywords in the need description
    against predefined keyword lists for each domain. The domain with the most
    keyword matches is selected.

    Args:
        need_description: The lead's description of their primary need

    Returns:
        One of: "ERP", "CRM", "TMS", "HEALTH", "HR", or "OTHER"

    Validates:
        Requirements 6.1, 6.2

    Examples:
        >>> classify_need_domain("Necesitamos gestionar mejor nuestras ventas")
        'CRM'
        >>> classify_need_domain("We need help with inventory and accounting")
        'ERP'
        >>> classify_need_domain("Queremos digitalizar nuestra clínica")
        'HEALTH'
    """
    if not need_description or not need_description.strip():
        logger.warning("Empty need description provided for classification")
        return "OTHER"

    # Normalize the description: lowercase and remove extra whitespace
    normalized_description = re.sub(r"\s+", " ", need_description.lower().strip())

    # Count keyword matches for each domain
    domain_scores: Dict[str, int] = {
        "ERP": 0,
        "CRM": 0,
        "TMS": 0,
        "HEALTH": 0,
        "HR": 0,
    }

    for domain, keywords in DOMAIN_KEYWORDS.items():
        for keyword in keywords:
            # Use word boundaries to avoid partial matches
            # e.g., "sales" should not match "wholesale"
            pattern = r"\b" + re.escape(keyword.lower()) + r"\b"
            matches = len(re.findall(pattern, normalized_description))
            domain_scores[domain] += matches

            if matches > 0:
                logger.debug(
                    f"Found {matches} match(es) for keyword '{keyword}' in domain {domain}",
                    extra={
                        "domain": domain,
                        "keyword": keyword,
                        "matches": matches,
                    },
                )

    # Find the domain with the highest score
    max_score = max(domain_scores.values())

    # If no keywords matched, classify as OTHER
    if max_score == 0:
        logger.info(
            "No domain keywords matched, classifying as OTHER",
            extra={
                "need_description": need_description[:100],  # Log first 100 chars
            },
        )
        return "OTHER"

    # Get all domains with the maximum score
    top_domains = [
        domain for domain, score in domain_scores.items() if score == max_score
    ]

    # If there's a clear winner, return it
    if len(top_domains) == 1:
        classified_domain = top_domains[0]
        logger.info(
            f"Need classified as {classified_domain}",
            extra={
                "domain": classified_domain,
                "score": max_score,
                "need_description": need_description[:100],
                "all_scores": domain_scores,
            },
        )
        return classified_domain

    # If there's a tie, we have ambiguity
    # For now, return the first one alphabetically for deterministic behavior
    # In a real implementation with LLM, this is where we would ask a clarifying question
    classified_domain = sorted(top_domains)[0]
    logger.warning(
        f"Ambiguous classification detected, multiple domains tied with score {max_score}",
        extra={
            "tied_domains": top_domains,
            "selected_domain": classified_domain,
            "score": max_score,
            "need_description": need_description[:100],
            "all_scores": domain_scores,
        },
    )

    return classified_domain


def calculate_qualification_score(opportunity: "OpportunityData") -> int:
    """
    Calculate qualification score for an opportunity based on collected data.

    Scoring algorithm (Requirements 17.1-17.8):
    - Company name provided: +10 points
    - Pain points clearly articulated: +20 points
    - Current software identified: +15 points
    - User count > 10: +20 points
    - High urgency: +15 points
    - Next step agreed upon: +20 points

    Args:
        opportunity: OpportunityData instance to score

    Returns:
        Qualification score from 0-100

    Validates:
        Requirements 17.1, 17.2, 17.3, 17.4, 17.5, 17.6, 17.7, 17.8
    """
    score = 0

    # Requirement 17.2: Company name provided (+10 points)
    if opportunity.company_name and opportunity.company_name.strip():
        score += 10
        logger.debug(
            "Added 10 points for company_name",
            extra={
                "opportunity_id": str(opportunity.id),
                "company_name": opportunity.company_name,
            },
        )

    # Requirement 17.3: Pain points clearly articulated (+20 points)
    if opportunity.pain_points and opportunity.pain_points.strip():
        score += 20
        logger.debug(
            "Added 20 points for pain_points",
            extra={"opportunity_id": str(opportunity.id)},
        )

    # Requirement 17.4: Current software identified (+15 points)
    if opportunity.current_software and opportunity.current_software.strip():
        score += 15
        logger.debug(
            "Added 15 points for current_software",
            extra={
                "opportunity_id": str(opportunity.id),
                "current_software": opportunity.current_software,
            },
        )

    # Requirement 17.5: User count > 10 (+20 points)
    # Check estimated_users_total first, then fall back to sum of specific user counts
    total_users = opportunity.estimated_users_total
    if total_users is None:
        # Calculate from specific user counts if available
        user_counts = [
            opportunity.estimated_users_sales or 0,
            opportunity.estimated_users_hr or 0,
            opportunity.estimated_users_ops or 0,
        ]
        if any(count > 0 for count in user_counts):
            total_users = sum(user_counts)

    if total_users is not None and total_users > 10:
        score += 20
        logger.debug(
            "Added 20 points for user count > 10",
            extra={"opportunity_id": str(opportunity.id), "total_users": total_users},
        )

    # Requirement 17.6: High urgency (+15 points)
    if opportunity.urgency == "high":
        score += 15
        logger.debug(
            "Added 15 points for high urgency",
            extra={"opportunity_id": str(opportunity.id)},
        )

    # Requirement 17.7: Next step agreed upon (+20 points)
    # "pending" and "not_fit" don't count as agreed next steps
    if opportunity.next_step in ["demo", "meeting", "follow_up"]:
        score += 20
        logger.debug(
            "Added 20 points for agreed next_step",
            extra={
                "opportunity_id": str(opportunity.id),
                "next_step": opportunity.next_step,
            },
        )

    logger.info(
        "Qualification score calculated",
        extra={
            "opportunity_id": str(opportunity.id),
            "score": score,
            "company_name": opportunity.company_name,
            "has_pain_points": bool(opportunity.pain_points),
            "has_current_software": bool(opportunity.current_software),
            "total_users": total_users,
            "urgency": opportunity.urgency,
            "next_step": opportunity.next_step,
        },
    )

    return score


@dataclass
class OpportunityData:
    """
    Represents a sales opportunity with all collected information.

    This model maps to the opportunities table in Supabase and includes
    validation methods and CRUD operations.
    """

    # Primary key
    id: UUID = field(default_factory=uuid4)

    # Source information
    source: Literal["web", "whatsapp"] = "web"
    channel_metadata: Optional[Dict[str, Any]] = None

    # Company information
    company_name: Optional[str] = None
    country: Optional[str] = None

    # Contact information
    contact_name: Optional[str] = None
    contact_role: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None

    # Need classification
    primary_need: Optional[Literal["ERP", "CRM", "TMS", "HEALTH", "HR", "OTHER"]] = None
    need_description: Optional[str] = None

    # Current state
    current_software: Optional[str] = None
    pain_points: Optional[str] = None

    # Sizing
    estimated_users_total: Optional[int] = None
    estimated_users_sales: Optional[int] = None
    estimated_users_hr: Optional[int] = None
    estimated_users_ops: Optional[int] = None

    # Qualification
    urgency: Optional[Literal["low", "medium", "high"]] = None
    qualification_score: int = 0

    # Next steps
    next_step: Literal["demo", "meeting", "follow_up", "not_fit", "pending"] = "pending"
    next_step_notes: Optional[str] = None

    # Additional context
    notes: Optional[str] = None
    language_code: Optional[Literal["es", "en", "pt"]] = None

    # Timestamps (managed by database)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def validate(self) -> List[str]:
        """
        Validate the opportunity data.

        Returns:
            List of validation error messages (empty if valid)
        """
        errors = []

        # Validate source
        if self.source not in ["web", "whatsapp"]:
            errors.append(f"Invalid source: {self.source}")

        # Validate primary_need if set
        if self.primary_need and self.primary_need not in [
            "ERP",
            "CRM",
            "TMS",
            "HEALTH",
            "HR",
            "OTHER",
        ]:
            errors.append(f"Invalid primary_need: {self.primary_need}")

        # Validate urgency if set
        if self.urgency and self.urgency not in ["low", "medium", "high"]:
            errors.append(f"Invalid urgency: {self.urgency}")

        # Validate qualification_score range
        if not (0 <= self.qualification_score <= 100):
            errors.append(
                f"Qualification score must be between 0-100, got {self.qualification_score}"
            )

        # Validate next_step
        if self.next_step not in ["demo", "meeting", "follow_up", "not_fit", "pending"]:
            errors.append(f"Invalid next_step: {self.next_step}")

        # Validate language_code if set
        if self.language_code and self.language_code not in ["es", "en", "pt"]:
            errors.append(f"Invalid language_code: {self.language_code}")

        # Validate user counts are non-negative if set
        for field_name in [
            "estimated_users_total",
            "estimated_users_sales",
            "estimated_users_hr",
            "estimated_users_ops",
        ]:
            value = getattr(self, field_name)
            if value is not None and value < 0:
                errors.append(f"{field_name} must be non-negative, got {value}")

        return errors

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert opportunity to dictionary for database storage.

        Returns:
            Dictionary representation suitable for Supabase
        """
        return {
            "id": str(self.id),
            "source": self.source,
            "channel_metadata": self.channel_metadata,
            "company_name": self.company_name,
            "country": self.country,
            "contact_name": self.contact_name,
            "contact_role": self.contact_role,
            "contact_phone": self.contact_phone,
            "contact_email": self.contact_email,
            "primary_need": self.primary_need,
            "need_description": self.need_description,
            "current_software": self.current_software,
            "pain_points": self.pain_points,
            "estimated_users_total": self.estimated_users_total,
            "estimated_users_sales": self.estimated_users_sales,
            "estimated_users_hr": self.estimated_users_hr,
            "estimated_users_ops": self.estimated_users_ops,
            "urgency": self.urgency,
            "qualification_score": self.qualification_score,
            "next_step": self.next_step,
            "next_step_notes": self.next_step_notes,
            "notes": self.notes,
            "language_code": self.language_code,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "OpportunityData":
        """
        Create OpportunityData from dictionary (e.g., from database).

        Args:
            data: Dictionary with opportunity data

        Returns:
            OpportunityData instance
        """
        # Convert string UUID to UUID object if needed
        if isinstance(data.get("id"), str):
            data["id"] = UUID(data["id"])

        # Convert timestamp strings to datetime if needed
        for field in ["created_at", "updated_at"]:
            if field in data and isinstance(data[field], str):
                data[field] = datetime.fromisoformat(data[field].replace("Z", "+00:00"))

        return cls(**data)

    async def save(self) -> "OpportunityData":
        """
        Save (insert or update) the opportunity to Supabase.

        Returns:
            Updated OpportunityData with timestamps from database

        Raises:
            ValueError: If validation fails
            Exception: If database operation fails
        """
        # Validate before saving
        errors = self.validate()
        if errors:
            raise ValueError(f"Validation failed: {', '.join(errors)}")

        client = get_supabase_client()

        try:
            # Use upsert to handle both insert and update
            result = await client.execute_with_retry(
                lambda: client.client.table("opportunities")
                .upsert(self.to_dict())
                .execute()
            )

            if result.data:
                # Update instance with data from database (includes timestamps)
                updated_data = result.data[0]
                self.created_at = datetime.fromisoformat(
                    updated_data["created_at"].replace("Z", "+00:00")
                )
                self.updated_at = datetime.fromisoformat(
                    updated_data["updated_at"].replace("Z", "+00:00")
                )

                logger.info(
                    "Opportunity saved successfully",
                    extra={
                        "opportunity_id": str(self.id),
                        "source": self.source,
                        "company_name": self.company_name,
                    },
                )

            return self

        except Exception as e:
            logger.error(
                f"Failed to save opportunity: {e}",
                extra={
                    "opportunity_id": str(self.id),
                    "error_type": type(e).__name__,
                },
            )
            raise

    @classmethod
    async def get_by_id(cls, opportunity_id: UUID) -> Optional["OpportunityData"]:
        """
        Retrieve an opportunity by ID from Supabase.

        Args:
            opportunity_id: UUID of the opportunity

        Returns:
            OpportunityData instance or None if not found
        """
        client = get_supabase_client()

        try:
            result = await client.execute_with_retry(
                lambda: client.client.table("opportunities")
                .select("*")
                .eq("id", str(opportunity_id))
                .execute()
            )

            if result.data:
                return cls.from_dict(result.data[0])

            return None

        except Exception as e:
            logger.error(
                f"Failed to retrieve opportunity: {e}",
                extra={
                    "opportunity_id": str(opportunity_id),
                    "error_type": type(e).__name__,
                },
            )
            raise

    async def update(self, **kwargs) -> "OpportunityData":
        """
        Update specific fields of the opportunity.

        Args:
            **kwargs: Fields to update

        Returns:
            Updated OpportunityData instance
        """
        # Update instance fields
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)

        # Save to database
        return await self.save()

    async def delete(self) -> bool:
        """
        Delete the opportunity from Supabase.

        Returns:
            True if deleted successfully
        """
        client = get_supabase_client()

        try:
            await client.execute_with_retry(
                lambda: client.client.table("opportunities")
                .delete()
                .eq("id", str(self.id))
                .execute()
            )

            logger.info(
                "Opportunity deleted successfully",
                extra={"opportunity_id": str(self.id)},
            )

            return True

        except Exception as e:
            logger.error(
                f"Failed to delete opportunity: {e}",
                extra={
                    "opportunity_id": str(self.id),
                    "error_type": type(e).__name__,
                },
            )
            raise

    @classmethod
    async def list_all(
        cls,
        limit: int = 100,
        offset: int = 0,
        order_by: str = "created_at",
        ascending: bool = False,
    ) -> List["OpportunityData"]:
        """
        List all opportunities with pagination.

        Args:
            limit: Maximum number of records to return
            offset: Number of records to skip
            order_by: Field to order by
            ascending: Sort order (False for descending)

        Returns:
            List of OpportunityData instances
        """
        client = get_supabase_client()

        try:
            query = client.client.table("opportunities").select("*")

            # Apply ordering
            query = query.order(order_by, desc=not ascending)

            # Apply pagination
            query = query.range(offset, offset + limit - 1)

            result = await client.execute_with_retry(lambda: query.execute())

            return [cls.from_dict(item) for item in result.data]

        except Exception as e:
            logger.error(
                f"Failed to list opportunities: {e}",
                extra={"error_type": type(e).__name__},
            )
            raise


@dataclass
class ConversationData:
    """
    Represents a conversation transcript and metadata.

    This model maps to the conversations table in Supabase and includes
    methods for transcript accumulation and CRUD operations.
    """

    # Primary key
    id: UUID = field(default_factory=uuid4)

    # Foreign key to opportunity
    opportunity_id: UUID = field(default_factory=uuid4)

    # Session information
    livekit_room_name: str = ""
    channel: Literal["web", "whatsapp", "pstn"] = "web"
    language_code: Literal["es", "en", "pt"] = "es"

    # Conversation data
    transcript_text: str = ""
    audio_url: Optional[str] = None
    duration_seconds: Optional[int] = None

    # Analysis
    summary: Optional[str] = None
    extracted_entities: Optional[Dict[str, Any]] = None
    sentiment: Optional[str] = None

    # Metadata
    metadata: Optional[Dict[str, Any]] = None

    # Timestamps (managed by database)
    created_at: Optional[datetime] = None

    def validate(self) -> List[str]:
        """
        Validate the conversation data.

        Returns:
            List of validation error messages (empty if valid)
        """
        errors = []

        # Validate channel
        if self.channel not in ["web", "whatsapp", "pstn"]:
            errors.append(f"Invalid channel: {self.channel}")

        # Validate language_code
        if self.language_code not in ["es", "en", "pt"]:
            errors.append(f"Invalid language_code: {self.language_code}")

        # Validate duration is non-negative if set
        if self.duration_seconds is not None and self.duration_seconds < 0:
            errors.append(f"Duration must be non-negative, got {self.duration_seconds}")

        # Validate livekit_room_name is not empty
        if not self.livekit_room_name:
            errors.append("livekit_room_name cannot be empty")

        return errors

    def append_transcript(self, text: str) -> None:
        """
        Append text to the conversation transcript.

        This method accumulates transcript text in real-time as STT
        produces transcriptions.

        Args:
            text: Text to append to transcript
        """
        if self.transcript_text:
            # Add space if transcript already has content
            self.transcript_text += " " + text
        else:
            self.transcript_text = text

        logger.debug(
            "Transcript updated",
            extra={
                "conversation_id": str(self.id),
                "transcript_length": len(self.transcript_text),
            },
        )

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert conversation to dictionary for database storage.

        Returns:
            Dictionary representation suitable for Supabase
        """
        return {
            "id": str(self.id),
            "opportunity_id": str(self.opportunity_id),
            "livekit_room_name": self.livekit_room_name,
            "channel": self.channel,
            "language_code": self.language_code,
            "transcript_text": self.transcript_text,
            "audio_url": self.audio_url,
            "duration_seconds": self.duration_seconds,
            "summary": self.summary,
            "extracted_entities": self.extracted_entities,
            "sentiment": self.sentiment,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ConversationData":
        """
        Create ConversationData from dictionary (e.g., from database).

        Args:
            data: Dictionary with conversation data

        Returns:
            ConversationData instance
        """
        # Convert string UUIDs to UUID objects if needed
        if isinstance(data.get("id"), str):
            data["id"] = UUID(data["id"])
        if isinstance(data.get("opportunity_id"), str):
            data["opportunity_id"] = UUID(data["opportunity_id"])

        # Convert timestamp string to datetime if needed
        if "created_at" in data and isinstance(data["created_at"], str):
            data["created_at"] = datetime.fromisoformat(
                data["created_at"].replace("Z", "+00:00")
            )

        return cls(**data)

    async def save(self) -> "ConversationData":
        """
        Save (insert or update) the conversation to Supabase.

        Returns:
            Updated ConversationData with timestamp from database

        Raises:
            ValueError: If validation fails
            Exception: If database operation fails
        """
        # Validate before saving
        errors = self.validate()
        if errors:
            raise ValueError(f"Validation failed: {', '.join(errors)}")

        client = get_supabase_client()

        try:
            # Use upsert to handle both insert and update
            result = await client.execute_with_retry(
                lambda: client.client.table("conversations")
                .upsert(self.to_dict())
                .execute()
            )

            if result.data:
                # Update instance with data from database (includes timestamp)
                updated_data = result.data[0]
                self.created_at = datetime.fromisoformat(
                    updated_data["created_at"].replace("Z", "+00:00")
                )

                logger.info(
                    "Conversation saved successfully",
                    extra={
                        "conversation_id": str(self.id),
                        "opportunity_id": str(self.opportunity_id),
                        "transcript_length": len(self.transcript_text),
                    },
                )

            return self

        except Exception as e:
            logger.error(
                f"Failed to save conversation: {e}",
                extra={
                    "conversation_id": str(self.id),
                    "error_type": type(e).__name__,
                },
            )
            raise

    @classmethod
    async def get_by_id(cls, conversation_id: UUID) -> Optional["ConversationData"]:
        """
        Retrieve a conversation by ID from Supabase.

        Args:
            conversation_id: UUID of the conversation

        Returns:
            ConversationData instance or None if not found
        """
        client = get_supabase_client()

        try:
            result = await client.execute_with_retry(
                lambda: client.client.table("conversations")
                .select("*")
                .eq("id", str(conversation_id))
                .execute()
            )

            if result.data:
                return cls.from_dict(result.data[0])

            return None

        except Exception as e:
            logger.error(
                f"Failed to retrieve conversation: {e}",
                extra={
                    "conversation_id": str(conversation_id),
                    "error_type": type(e).__name__,
                },
            )
            raise

    @classmethod
    async def get_by_opportunity_id(
        cls, opportunity_id: UUID
    ) -> List["ConversationData"]:
        """
        Retrieve all conversations for a specific opportunity.

        Args:
            opportunity_id: UUID of the opportunity

        Returns:
            List of ConversationData instances
        """
        client = get_supabase_client()

        try:
            result = await client.execute_with_retry(
                lambda: client.client.table("conversations")
                .select("*")
                .eq("opportunity_id", str(opportunity_id))
                .order("created_at", desc=False)
                .execute()
            )

            return [cls.from_dict(item) for item in result.data]

        except Exception as e:
            logger.error(
                f"Failed to retrieve conversations for opportunity: {e}",
                extra={
                    "opportunity_id": str(opportunity_id),
                    "error_type": type(e).__name__,
                },
            )
            raise

    async def update(self, **kwargs) -> "ConversationData":
        """
        Update specific fields of the conversation.

        Args:
            **kwargs: Fields to update

        Returns:
            Updated ConversationData instance
        """
        # Update instance fields
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)

        # Save to database
        return await self.save()

    async def delete(self) -> bool:
        """
        Delete the conversation from Supabase.

        Returns:
            True if deleted successfully
        """
        client = get_supabase_client()

        try:
            await client.execute_with_retry(
                lambda: client.client.table("conversations")
                .delete()
                .eq("id", str(self.id))
                .execute()
            )

            logger.info(
                "Conversation deleted successfully",
                extra={"conversation_id": str(self.id)},
            )

            return True

        except Exception as e:
            logger.error(
                f"Failed to delete conversation: {e}",
                extra={
                    "conversation_id": str(self.id),
                    "error_type": type(e).__name__,
                },
            )
            raise
