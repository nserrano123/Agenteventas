"""
Tests for agent tools.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from livekit.agents import RunContext

from tools import (
    classify_need_domain_tool,
    calculate_qualification_score_tool,
    save_to_supabase_tool,
)


@pytest.fixture
def mock_run_context():
    """Create a mock RunContext for testing."""
    ctx = MagicMock(spec=RunContext)
    return ctx


class TestClassifyNeedDomainTool:
    """Tests for classify_need_domain_tool."""

    @pytest.mark.asyncio
    async def test_classify_crm_need(self, mock_run_context):
        """Test classification of CRM-related need."""
        need = "Necesitamos gestionar mejor nuestras ventas y clientes"
        result = await classify_need_domain_tool(mock_run_context, need)
        assert result == "CRM"

    @pytest.mark.asyncio
    async def test_classify_erp_need(self, mock_run_context):
        """Test classification of ERP-related need."""
        need = "We need help with accounting and inventory management"
        result = await classify_need_domain_tool(mock_run_context, need)
        assert result == "ERP"

    @pytest.mark.asyncio
    async def test_classify_tms_need(self, mock_run_context):
        """Test classification of TMS-related need."""
        need = "Queremos optimizar nuestra logística y gestión de flota"
        result = await classify_need_domain_tool(mock_run_context, need)
        assert result == "TMS"

    @pytest.mark.asyncio
    async def test_classify_health_need(self, mock_run_context):
        """Test classification of Health-related need."""
        need = "Somos una clínica y necesitamos digitalizar historias clínicas"
        result = await classify_need_domain_tool(mock_run_context, need)
        assert result == "HEALTH"

    @pytest.mark.asyncio
    async def test_classify_hr_need(self, mock_run_context):
        """Test classification of HR-related need."""
        need = "We need better payroll and human resources management"
        result = await classify_need_domain_tool(mock_run_context, need)
        assert result == "HR"

    @pytest.mark.asyncio
    async def test_classify_other_need(self, mock_run_context):
        """Test classification of unrecognized need."""
        need = "We need something completely different"
        result = await classify_need_domain_tool(mock_run_context, need)
        assert result == "OTHER"

    @pytest.mark.asyncio
    async def test_classify_empty_need(self, mock_run_context):
        """Test classification with empty description."""
        result = await classify_need_domain_tool(mock_run_context, "")
        assert result == "OTHER"


class TestCalculateQualificationScoreTool:
    """Tests for calculate_qualification_score_tool."""

    @pytest.mark.asyncio
    async def test_score_with_all_fields(self, mock_run_context):
        """Test scoring with all fields provided."""
        score = await calculate_qualification_score_tool(
            mock_run_context,
            company_name="Acme Corp",
            pain_points="Slow manual processes",
            current_software="Excel",
            estimated_users_total=50,
            urgency="high",
            next_step="demo",
        )
        # 10 + 20 + 15 + 20 + 15 + 20 = 100
        assert score == 100

    @pytest.mark.asyncio
    async def test_score_with_minimal_fields(self, mock_run_context):
        """Test scoring with minimal fields."""
        score = await calculate_qualification_score_tool(
            mock_run_context,
            company_name="Test Co",
        )
        # Only company name: 10 points
        assert score == 10

    @pytest.mark.asyncio
    async def test_score_with_no_fields(self, mock_run_context):
        """Test scoring with no fields provided."""
        score = await calculate_qualification_score_tool(mock_run_context)
        assert score == 0

    @pytest.mark.asyncio
    async def test_score_with_low_user_count(self, mock_run_context):
        """Test that low user count doesn't add points."""
        score = await calculate_qualification_score_tool(
            mock_run_context,
            company_name="Small Co",
            estimated_users_total=5,
        )
        # Only company name: 10 points (user count <= 10 doesn't add points)
        assert score == 10

    @pytest.mark.asyncio
    async def test_score_with_pending_next_step(self, mock_run_context):
        """Test that pending next step doesn't add points."""
        score = await calculate_qualification_score_tool(
            mock_run_context,
            company_name="Test Co",
            next_step="pending",
        )
        # Only company name: 10 points (pending doesn't count)
        assert score == 10

    @pytest.mark.asyncio
    async def test_score_with_not_fit_next_step(self, mock_run_context):
        """Test that not_fit next step doesn't add points."""
        score = await calculate_qualification_score_tool(
            mock_run_context,
            company_name="Test Co",
            next_step="not_fit",
        )
        # Only company name: 10 points (not_fit doesn't count)
        assert score == 10


class TestSaveToSupabaseTool:
    """Tests for save_to_supabase_tool."""

    @pytest.mark.asyncio
    async def test_save_opportunity_success(self, mock_run_context):
        """Test successful save of opportunity."""
        opportunity_id = str(uuid4())

        with patch("tools.OpportunityData") as mock_opp_class, \
             patch("tools.ConversationData") as mock_conv_class, \
             patch("tools.calculate_qualification_score") as mock_calc_score:

            # Setup mocks
            mock_opp = AsyncMock()
            mock_opp.id = opportunity_id
            mock_opp.company_name = "Test Corp"
            mock_opp.qualification_score = 75
            mock_opp.save = AsyncMock()
            mock_opp_class.return_value = mock_opp

            mock_conv = AsyncMock()
            mock_conv.id = str(uuid4())
            mock_conv.save = AsyncMock()
            mock_conv_class.return_value = mock_conv

            mock_calc_score.return_value = 75

            result = await save_to_supabase_tool(
                mock_run_context,
                opportunity_id=opportunity_id,
                company_name="Test Corp",
                channel="web",
                language_code="es",
                transcript_text="Test transcript",
                livekit_room_name="test-room",
            )

            assert "Successfully saved" in result
            assert opportunity_id in result
            assert "75" in result
            mock_opp.save.assert_called_once()
            mock_conv.save.assert_called_once()

    @pytest.mark.asyncio
    async def test_save_opportunity_without_conversation(self, mock_run_context):
        """Test save of opportunity without conversation data."""
        opportunity_id = str(uuid4())

        with patch("tools.OpportunityData") as mock_opp_class, \
             patch("tools.calculate_qualification_score") as mock_calc_score:

            # Setup mocks
            mock_opp = AsyncMock()
            mock_opp.id = opportunity_id
            mock_opp.company_name = "Test Corp"
            mock_opp.qualification_score = 50
            mock_opp.save = AsyncMock()
            mock_opp_class.return_value = mock_opp

            mock_calc_score.return_value = 50

            result = await save_to_supabase_tool(
                mock_run_context,
                opportunity_id=opportunity_id,
                company_name="Test Corp",
                channel="web",
                language_code="en",
            )

            assert "Successfully saved" in result
            assert opportunity_id in result
            mock_opp.save.assert_called_once()

    @pytest.mark.asyncio
    async def test_save_with_invalid_uuid(self, mock_run_context):
        """Test save with invalid UUID format."""
        result = await save_to_supabase_tool(
            mock_run_context,
            opportunity_id="invalid-uuid",
            company_name="Test Corp",
        )

        assert "Error" in result
        assert "Invalid opportunity ID" in result

    @pytest.mark.asyncio
    async def test_save_with_database_error(self, mock_run_context):
        """Test save when database operation fails."""
        opportunity_id = str(uuid4())

        with patch("tools.OpportunityData") as mock_opp_class, \
             patch("tools.calculate_qualification_score") as mock_calc_score:

            # Setup mocks to raise exception
            mock_opp = AsyncMock()
            mock_opp.save = AsyncMock(side_effect=Exception("Database error"))
            mock_opp_class.return_value = mock_opp

            mock_calc_score.return_value = 50

            result = await save_to_supabase_tool(
                mock_run_context,
                opportunity_id=opportunity_id,
                company_name="Test Corp",
            )

            assert "Error" in result
            assert "Failed to save" in result
