"""
Tests for agent instructions and Fail Fast context.

This module tests the get_agent_instructions function to ensure
it returns proper instructions in all supported languages.

Validates: Requirements 4.2, 4.3, 4.4, 15.1, 15.2, 15.3, 15.4, 15.5
"""

import pytest

from workflow import FAIL_FAST_CONTEXT, get_agent_instructions


def test_fail_fast_context_exists():
    """Test that FAIL_FAST_CONTEXT constant is defined and not empty."""
    assert FAIL_FAST_CONTEXT is not None
    assert len(FAIL_FAST_CONTEXT) > 0
    assert "Fail Fast" in FAIL_FAST_CONTEXT


def test_fail_fast_context_contains_key_elements():
    """Test that FAIL_FAST_CONTEXT contains all required elements."""
    # Check for value proposition
    assert "Propuesta de Valor" in FAIL_FAST_CONTEXT
    assert "consultoría" in FAIL_FAST_CONTEXT

    # Check for solutions offered
    assert "Soluciones que Ofrecemos" in FAIL_FAST_CONTEXT
    assert "ERP" in FAIL_FAST_CONTEXT
    assert "CRM" in FAIL_FAST_CONTEXT
    assert "TMS" in FAIL_FAST_CONTEXT

    # Check for key differentiators
    assert "Diferenciadores Clave" in FAIL_FAST_CONTEXT
    assert "IA" in FAIL_FAST_CONTEXT

    # Check for sales philosophy
    assert "Filosofía de Ventas" in FAIL_FAST_CONTEXT
    assert "Consultivo" in FAIL_FAST_CONTEXT


def test_get_agent_instructions_spanish():
    """Test that get_agent_instructions returns Spanish instructions."""
    instructions = get_agent_instructions("es")

    assert instructions is not None
    assert len(instructions) > 0

    # Check that it includes the context
    assert "Fail Fast" in instructions

    # Check for Spanish-specific content
    assert "Tu Rol" in instructions
    assert "Estilo de Comunicación" in instructions
    assert "Proceso" in instructions
    assert "Importante" in instructions

    # Check for key requirements
    assert "consultivo" in instructions.lower()
    assert "empático" in instructions.lower()
    assert "promesas absolutas" in instructions.lower()


def test_get_agent_instructions_english():
    """Test that get_agent_instructions returns English instructions."""
    instructions = get_agent_instructions("en")

    assert instructions is not None
    assert len(instructions) > 0

    # Check that it includes the context
    assert "Fail Fast" in instructions

    # Check for English-specific content
    assert "Your Role" in instructions
    assert "Communication Style" in instructions
    assert "Process" in instructions
    assert "Important" in instructions

    # Check for key requirements
    assert "consultative" in instructions.lower()
    assert "empathetic" in instructions.lower()
    assert "absolute promises" in instructions.lower()


def test_get_agent_instructions_portuguese():
    """Test that get_agent_instructions returns Portuguese instructions."""
    instructions = get_agent_instructions("pt")

    assert instructions is not None
    assert len(instructions) > 0

    # Check that it includes the context
    assert "Fail Fast" in instructions

    # Check for Portuguese-specific content
    assert "Seu Papel" in instructions
    assert "Estilo de Comunicação" in instructions
    assert "Processo" in instructions
    assert "Importante" in instructions

    # Check for key requirements
    assert "consultivo" in instructions.lower()
    assert "empático" in instructions.lower()
    assert "promessas absolutas" in instructions.lower()


def test_get_agent_instructions_default_to_spanish():
    """Test that invalid language codes default to Spanish."""
    instructions = get_agent_instructions("fr")  # type: ignore

    # Should default to Spanish
    assert "Tu Rol" in instructions
    assert "Estilo de Comunicación" in instructions


def test_all_languages_include_context():
    """Test that all language instructions include the Fail Fast context."""
    for language in ["es", "en", "pt"]:
        instructions = get_agent_instructions(language)  # type: ignore
        assert FAIL_FAST_CONTEXT in instructions


def test_instructions_mention_workflow():
    """Test that instructions reference the LangGraph workflow."""
    for language in ["es", "en", "pt"]:
        instructions = get_agent_instructions(language)  # type: ignore
        # All versions should mention the workflow
        assert "workflow" in instructions.lower() or "flujo" in instructions.lower()


def test_instructions_emphasize_no_absolute_promises():
    """
    Test that instructions emphasize avoiding absolute promises.

    Validates: Requirement 15.5
    """
    for language in ["es", "en", "pt"]:
        instructions = get_agent_instructions(language)  # type: ignore

        # Check that all versions warn against absolute promises
        if language == "es":
            assert "promesas absolutas" in instructions.lower()
        elif language == "en":
            assert "absolute promises" in instructions.lower()
        elif language == "pt":
            assert "promessas absolutas" in instructions.lower()


def test_instructions_include_process_steps():
    """Test that instructions include the conversation process steps."""
    for language in ["es", "en", "pt"]:
        instructions = get_agent_instructions(language)  # type: ignore

        # All versions should mention key process steps
        # (checking for numbers 1-6 to verify the numbered list is present)
        assert "1." in instructions
        assert "2." in instructions
        assert "3." in instructions
        assert "4." in instructions
        assert "5." in instructions
        assert "6." in instructions
