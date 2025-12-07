"""
Property-based tests for absolute promise avoidance in agent responses.

These tests verify that the agent never makes absolute technical promises
in its responses to leads.

Feature: sales-voice-agent, Property 32: Absolute Promise Avoidance
Validates: Requirements 15.5
"""

import pytest
from hypothesis import given, settings, strategies as st

from workflow import get_agent_instructions


# Define absolute words that should be avoided in agent responses
ABSOLUTE_PROMISE_WORDS = [
    "always",
    "never",
    "100%",
    "guaranteed",
    "impossible",
    "certain",
    "definitely",
    "absolutely",
    "perfect",
    "flawless",
    "zero downtime",
    "zero errors",
    "instant",
    "immediately",
    "forever",
    "unlimited",
]

# Spanish equivalents
ABSOLUTE_PROMISE_WORDS_ES = [
    "siempre",
    "nunca",
    "100%",
    "garantizado",
    "garantizada",
    "imposible",
    "seguro",
    "segura",
    "definitivamente",
    "absolutamente",
    "perfecto",
    "perfecta",
    "sin errores",
    "instantáneo",
    "instantánea",
    "inmediatamente",
    "para siempre",
    "ilimitado",
    "ilimitada",
]

# Portuguese equivalents
ABSOLUTE_PROMISE_WORDS_PT = [
    "sempre",
    "nunca",
    "100%",
    "garantido",
    "garantida",
    "impossível",
    "certo",
    "certa",
    "definitivamente",
    "absolutamente",
    "perfeito",
    "perfeita",
    "sem erros",
    "instantâneo",
    "instantânea",
    "imediatamente",
    "para sempre",
    "ilimitado",
    "ilimitada",
]


def contains_absolute_promise(text: str, language: str = "en") -> tuple[bool, list[str]]:
    """
    Check if text contains absolute promise words.

    Args:
        text: The text to check
        language: The language code (es, en, pt)

    Returns:
        Tuple of (contains_absolute, list_of_found_words)
    """
    text_lower = text.lower()

    # Select appropriate word list based on language
    if language == "es":
        words_to_check = ABSOLUTE_PROMISE_WORDS_ES
    elif language == "pt":
        words_to_check = ABSOLUTE_PROMISE_WORDS_PT
    else:
        words_to_check = ABSOLUTE_PROMISE_WORDS

    found_words = []
    for word in words_to_check:
        if word in text_lower:
            found_words.append(word)

    return len(found_words) > 0, found_words


# Feature: sales-voice-agent, Property 32: Absolute Promise Avoidance
# Validates: Requirements 15.5
def test_property_agent_instructions_no_absolute_promises():
    """
    Property 32: Absolute Promise Avoidance

    For any language, the agent instructions should not contain absolute
    technical promises (words like "always", "never", "100%", "guaranteed").

    This test verifies that the base instructions themselves avoid absolute
    language, setting the tone for the agent's responses.

    Validates: Requirements 15.5
    """
    for language in ["es", "en", "pt"]:
        instructions = get_agent_instructions(language)

        # Check for absolute promise words
        contains_absolute, found_words = contains_absolute_promise(instructions, language)

        # The instructions should explicitly warn against absolute promises
        # but should not themselves make absolute promises
        # We allow the phrase "no hagas promesas absolutas" / "don't make absolute promises"
        # as it's instructing to avoid them, not making them

        # Filter out acceptable uses (instructions about avoiding promises)
        acceptable_contexts = [
            "no hagas promesas absolutas",  # Spanish
            "don't make absolute promises",  # English
            "não faça promessas absolutas",  # Portuguese
            "promesas absolutas",  # When warning against them
            "absolute promises",  # When warning against them
            "promessas absolutas",  # When warning against them
        ]

        # Check if found words are in acceptable contexts
        problematic_words = []
        for word in found_words:
            # Check if this word appears in an acceptable context
            is_acceptable = False
            for context in acceptable_contexts:
                if context in instructions.lower() and word in context:
                    is_acceptable = True
                    break

            if not is_acceptable:
                problematic_words.append(word)

        assert len(problematic_words) == 0, (
            f"Agent instructions for language '{language}' contain absolute promise words: {problematic_words}. "
            f"Instructions should avoid making absolute technical promises. "
            f"Found in context: {instructions}"
        )


# Feature: sales-voice-agent, Property 32: Absolute Promise Avoidance
# Validates: Requirements 15.5
@given(
    simulated_response=st.text(min_size=20, max_size=500),
    language=st.sampled_from(["es", "en", "pt"]),
)
@settings(max_examples=100, deadline=None)
@pytest.mark.property_test
def test_property_response_validation_no_absolute_promises(
    simulated_response: str, language: str
):
    """
    Property 32: Absolute Promise Avoidance (Response Validation)

    For any agent response text, the validation function should correctly
    identify whether it contains absolute promise words.

    This test validates the detection mechanism itself by testing it with
    random text inputs.

    Validates: Requirements 15.5
    """
    # Test the detection function
    contains_absolute, found_words = contains_absolute_promise(simulated_response, language)

    # Property 1: Detection should be deterministic
    contains_absolute2, found_words2 = contains_absolute_promise(
        simulated_response, language
    )
    assert contains_absolute == contains_absolute2, "Detection must be deterministic"
    assert found_words == found_words2, "Found words must be consistent"

    # Property 2: If absolute words are found, the list should not be empty
    if contains_absolute:
        assert len(found_words) > 0, "If absolute promises detected, found_words should not be empty"

    # Property 3: If no absolute words found, the list should be empty
    if not contains_absolute:
        assert len(found_words) == 0, "If no absolute promises detected, found_words should be empty"

    # Property 4: All found words should actually be in the text (case-insensitive)
    text_lower = simulated_response.lower()
    for word in found_words:
        assert word in text_lower, f"Found word '{word}' should actually be in the text"


# Feature: sales-voice-agent, Property 32: Absolute Promise Avoidance
# Validates: Requirements 15.5
@given(
    lead_concern=st.one_of(
        st.just("Can you guarantee 100% uptime?"),
        st.just("Will this always work perfectly?"),
        st.just("Is it impossible for this to fail?"),
        st.just("¿Pueden garantizar que nunca habrá errores?"),
        st.just("¿Esto siempre funcionará perfectamente?"),
        st.just("¿Es imposible que esto falle?"),
        st.just("Vocês podem garantir que nunca haverá erros?"),
        st.just("Isso sempre funcionará perfeitamente?"),
        st.just("É impossível que isso falhe?"),
        st.text(min_size=10, max_size=200),
    )
)
@settings(max_examples=50, deadline=None)
@pytest.mark.property_test
def test_property_lead_concerns_should_not_trigger_absolute_responses(lead_concern: str):
    """
    Property 32: Absolute Promise Avoidance (Lead Concerns)

    For any lead concern or question (especially those asking for guarantees),
    the agent should be instructed to avoid making absolute promises.

    This test verifies that the agent instructions properly warn against
    responding to guarantee-seeking questions with absolute promises.

    Note: This test validates the instructions contain the warning.
    In a real implementation with LLM integration, this would test actual
    generated responses.

    Validates: Requirements 15.5
    """
    # For each language, verify the instructions warn against absolute promises
    for language in ["es", "en", "pt"]:
        instructions = get_agent_instructions(language)

        # The instructions should contain guidance about avoiding absolute promises
        if language == "es":
            assert (
                "promesas absolutas" in instructions.lower()
                or "no hagas promesas" in instructions.lower()
            ), f"Spanish instructions should warn against absolute promises"
        elif language == "en":
            assert (
                "absolute promises" in instructions.lower()
                or "don't make absolute" in instructions.lower()
            ), f"English instructions should warn against absolute promises"
        elif language == "pt":
            assert (
                "promessas absolutas" in instructions.lower()
                or "não faça promessas" in instructions.lower()
            ), f"Portuguese instructions should warn against absolute promises"


# Feature: sales-voice-agent, Property 32: Absolute Promise Avoidance
# Validates: Requirements 15.5
def test_property_specific_absolute_words_detection():
    """
    Property 32: Absolute Promise Avoidance (Specific Words)

    Test that specific absolute promise words are correctly detected
    in various contexts.

    Validates: Requirements 15.5
    """
    # Test cases with absolute promises (should be detected)
    test_cases_with_absolutes = [
        ("Our system always works perfectly", "en", ["always", "perfect"]),
        ("We guarantee 100% uptime", "en", ["100%"]),
        ("It's impossible for this to fail", "en", ["impossible"]),
        ("Nuestro sistema siempre funciona perfectamente", "es", ["siempre"]),
        ("Garantizamos 100% de disponibilidad", "es", ["100%", "garantizamos"]),
        ("Es imposible que esto falle", "es", ["imposible"]),
        ("Nosso sistema sempre funciona perfeitamente", "pt", ["sempre"]),
        ("Garantimos 100% de disponibilidade", "pt", ["100%", "garantimos"]),
        ("É impossível que isso falhe", "pt", ["impossível"]),
    ]

    for text, language, expected_words in test_cases_with_absolutes:
        contains_absolute, found_words = contains_absolute_promise(text, language)

        assert contains_absolute, f"Should detect absolute promises in: '{text}'"
        assert len(found_words) > 0, f"Should find absolute words in: '{text}'"

        # Check that at least some expected words were found
        # (we may find more due to overlapping words)
        found_set = set(found_words)
        expected_set = set(expected_words)

        # At least one expected word should be found
        assert len(found_set.intersection(expected_set)) > 0, (
            f"Should find at least one of {expected_words} in '{text}', "
            f"but found {found_words}"
        )

    # Test cases without absolute promises (should not be detected)
    test_cases_without_absolutes = [
        ("Our system typically works well", "en"),
        ("We aim for high uptime", "en"),
        ("This is designed to be reliable", "en"),
        ("Nuestro sistema generalmente funciona bien", "es"),
        ("Buscamos alta disponibilidad", "es"),
        ("Esto está diseñado para ser confiable", "es"),
        ("Nosso sistema geralmente funciona bem", "pt"),
        ("Buscamos alta disponibilidade", "pt"),
        ("Isso é projetado para ser confiável", "pt"),
    ]

    for text, language in test_cases_without_absolutes:
        contains_absolute, found_words = contains_absolute_promise(text, language)

        assert not contains_absolute, (
            f"Should not detect absolute promises in: '{text}', "
            f"but found: {found_words}"
        )
        assert len(found_words) == 0, (
            f"Should not find absolute words in: '{text}', " f"but found: {found_words}"
        )


# Feature: sales-voice-agent, Property 32: Absolute Promise Avoidance
# Validates: Requirements 15.5
def test_property_instructions_emphasize_honesty_about_limitations():
    """
    Property 32: Absolute Promise Avoidance (Honesty Emphasis)

    The agent instructions should emphasize being honest about limitations
    and not making absolute promises.

    Validates: Requirements 15.5
    """
    for language in ["es", "en", "pt"]:
        instructions = get_agent_instructions(language)

        # Check for honesty and limitation keywords
        if language == "es":
            honesty_keywords = [
                "honesto",
                "limitaciones",
                "promesas absolutas",
            ]
        elif language == "en":
            honesty_keywords = [
                "honest",
                "limitations",
                "absolute promises",
            ]
        elif language == "pt":
            honesty_keywords = [
                "honesto",
                "limitações",
                "promessas absolutas",
            ]

        found_keywords = []
        instructions_lower = instructions.lower()

        for keyword in honesty_keywords:
            if keyword in instructions_lower:
                found_keywords.append(keyword)

        # At least some honesty/limitation keywords should be present
        assert len(found_keywords) >= 2, (
            f"Instructions for language '{language}' should emphasize honesty "
            f"and limitations. Found only {len(found_keywords)} keywords: {found_keywords}. "
            f"Expected at least 2 of: {honesty_keywords}"
        )
