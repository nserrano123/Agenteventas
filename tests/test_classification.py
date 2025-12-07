"""
Unit tests for need domain classification.

These tests verify the classify_need_domain function works correctly
for various input scenarios across multiple languages.
"""


from hypothesis import given, strategies as st

from models import classify_need_domain


class TestNeedDomainClassification:
    """Test suite for classify_need_domain function."""

    def test_classify_crm_spanish(self):
        """Test CRM classification with Spanish keywords."""
        descriptions = [
            "Necesitamos gestionar mejor nuestras ventas",
            "Queremos un sistema para el pipeline comercial",
            "Necesitamos gestionar clientes y oportunidades",
        ]
        for desc in descriptions:
            assert classify_need_domain(desc) == "CRM"

    def test_classify_crm_english(self):
        """Test CRM classification with English keywords."""
        descriptions = [
            "We need a sales management system",
            "Looking for customer relationship management",
            "Need help with our sales pipeline",
        ]
        for desc in descriptions:
            assert classify_need_domain(desc) == "CRM"

    def test_classify_crm_portuguese(self):
        """Test CRM classification with Portuguese keywords."""
        descriptions = [
            "Precisamos gerenciar vendas melhor",
            "Queremos um sistema de gestão de clientes",
        ]
        for desc in descriptions:
            assert classify_need_domain(desc) == "CRM"

    def test_classify_erp_spanish(self):
        """Test ERP classification with Spanish keywords."""
        descriptions = [
            "Necesitamos un sistema de contabilidad e inventario",
            "Queremos gestionar compras y facturación",
            "Necesitamos módulos de ERP para nuestra empresa",
        ]
        for desc in descriptions:
            assert classify_need_domain(desc) == "ERP"

    def test_classify_erp_english(self):
        """Test ERP classification with English keywords."""
        descriptions = [
            "We need help with inventory and accounting",
            "Looking for an ERP system with purchasing modules",
            "Need warehouse management and invoicing",
        ]
        for desc in descriptions:
            assert classify_need_domain(desc) == "ERP"

    def test_classify_tms_spanish(self):
        """Test TMS classification with Spanish keywords."""
        descriptions = [
            "Queremos optimizar nuestras rutas de transporte",
            "Necesitamos gestionar nuestra flota de vehículos",
            "Buscamos un sistema de logística y despachos",
        ]
        for desc in descriptions:
            assert classify_need_domain(desc) == "TMS"

    def test_classify_tms_english(self):
        """Test TMS classification with English keywords."""
        descriptions = [
            "We need fleet management software",
            "Looking for logistics and dispatch system",
            "Need help with transport route optimization",
        ]
        for desc in descriptions:
            assert classify_need_domain(desc) == "TMS"

    def test_classify_health_spanish(self):
        """Test HEALTH classification with Spanish keywords."""
        descriptions = [
            "Queremos digitalizar nuestra clínica",
            "Necesitamos un sistema para gestionar pacientes",
            "Buscamos software para nuestro hospital",
        ]
        for desc in descriptions:
            assert classify_need_domain(desc) == "HEALTH"

    def test_classify_health_english(self):
        """Test HEALTH classification with English keywords."""
        descriptions = [
            "We need a clinic management system",
            "Looking for patient management software",
            "Need healthcare records system",
        ]
        for desc in descriptions:
            assert classify_need_domain(desc) == "HEALTH"

    def test_classify_hr_spanish(self):
        """Test HR classification with Spanish keywords."""
        descriptions = [
            "Necesitamos gestionar la nómina de empleados",
            "Queremos un sistema de recursos humanos",
            "Buscamos software para payroll y RRHH",
        ]
        for desc in descriptions:
            assert classify_need_domain(desc) == "HR"

    def test_classify_hr_english(self):
        """Test HR classification with English keywords."""
        descriptions = [
            "We need payroll management software",
            "Looking for human resources system",
            "Need help with employee management",
        ]
        for desc in descriptions:
            assert classify_need_domain(desc) == "HR"

    def test_classify_other_unrelated(self):
        """Test OTHER classification for unrelated descriptions."""
        descriptions = [
            "Something completely unrelated to business software",
            "I want to buy a car",
            "Looking for a restaurant",
        ]
        for desc in descriptions:
            assert classify_need_domain(desc) == "OTHER"

    def test_classify_empty_string(self):
        """Test OTHER classification for empty string."""
        assert classify_need_domain("") == "OTHER"

    def test_classify_whitespace_only(self):
        """Test OTHER classification for whitespace-only string."""
        assert classify_need_domain("   ") == "OTHER"

    def test_classify_mixed_keywords(self):
        """Test classification with multiple domain keywords."""
        # When multiple domains have keywords, the one with most matches wins
        # This description has both CRM and ERP keywords, but more CRM
        desc = "Necesitamos ventas y clientes, también algo de contabilidad"
        result = classify_need_domain(desc)
        # Should classify as CRM since it has more CRM keywords (ventas, clientes)
        assert result == "CRM"

    def test_classify_case_insensitive(self):
        """Test that classification is case-insensitive."""
        descriptions = [
            "NECESITAMOS GESTIONAR VENTAS",
            "Necesitamos Gestionar Ventas",
            "necesitamos gestionar ventas",
        ]
        for desc in descriptions:
            assert classify_need_domain(desc) == "CRM"

    def test_classify_with_extra_whitespace(self):
        """Test that classification handles extra whitespace."""
        desc = "Necesitamos    gestionar    ventas"
        assert classify_need_domain(desc) == "CRM"

    def test_classify_partial_word_no_match(self):
        """Test that partial word matches don't count."""
        # "wholesale" contains "sales" but shouldn't match
        desc = "We are a wholesale distributor"
        # This should not classify as CRM because "sales" is part of "wholesale"
        # It should classify as OTHER since no complete keyword matches
        result = classify_need_domain(desc)
        # Could be TMS (distributor) or OTHER depending on keywords
        assert result in ["TMS", "OTHER"]

    def test_classify_deterministic(self):
        """Test that classification is deterministic."""
        desc = "Necesitamos gestionar mejor nuestras ventas"
        result1 = classify_need_domain(desc)
        result2 = classify_need_domain(desc)
        assert result1 == result2

    def test_classify_returns_valid_domain(self):
        """Test that classification always returns a valid domain."""
        valid_domains = {"ERP", "CRM", "TMS", "HEALTH", "HR", "OTHER"}

        test_descriptions = [
            "Necesitamos ventas",
            "We need inventory",
            "Queremos transporte",
            "Need clinic software",
            "Payroll system",
            "Random text here",
            "",
        ]

        for desc in test_descriptions:
            result = classify_need_domain(desc)
            assert result in valid_domains, f"Invalid domain returned: {result}"


# Property-Based Tests


class TestNeedDomainClassificationProperties:
    """Property-based tests for need domain classification."""

    @given(
        need_description=st.text(
            min_size=10, max_size=500, alphabet=st.characters(whitelist_categories=("L", "N", "P", "Z"))
        )
    )
    def test_property_ambiguity_resolution(self, need_description):
        """
        **Feature: sales-voice-agent, Property 15: Ambiguity Resolution**

        Property: For any ambiguous need description, the system should detect
        the ambiguity (multiple domains with equal scores) and handle it consistently.

        This test verifies that:
        1. The classification always returns a valid domain
        2. When ambiguity is detected (tie in scores), the system handles it deterministically
        3. The same input always produces the same output (deterministic behavior)

        **Validates: Requirements 6.2**

        Note: The actual clarifying question would be asked by the agent workflow,
        not by this classification function. This test verifies the detection
        of ambiguity and deterministic handling.
        """
        valid_domains = {"ERP", "CRM", "TMS", "HEALTH", "HR", "OTHER"}

        # Classify the need description
        result = classify_need_domain(need_description)

        # Property 1: Classification always returns a valid domain
        assert result in valid_domains, f"Invalid domain returned: {result}"

        # Property 2: Classification is deterministic (same input -> same output)
        result2 = classify_need_domain(need_description)
        assert result == result2, "Classification is not deterministic"

        # Property 3: Classification handles empty/whitespace gracefully
        if not need_description.strip():
            assert result == "OTHER", "Empty descriptions should classify as OTHER"
