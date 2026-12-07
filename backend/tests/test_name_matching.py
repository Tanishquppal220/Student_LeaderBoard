import pytest

from app.services.nlp.name_matching import (
    NameMatchDetails,
    compute_name_similarity,
    compute_name_similarity_details,
    consonant_skeleton_token,
    generate_ocr_variants,
    is_placeholder_name,
    normalize_name,
    phonetic_normalize_token,
)


class TestEdgeAndPlaceholderBehavior:
    @pytest.mark.parametrize(
        "bad_name",
        [
            None,
            "",
            "   ",
            "---",
            "???",
            "N/A",
            "n/a",
            "NA",
            "None",
            "null",
            "Unknown",
            "Anonymous",
            "Not Specified",
            "REDACTED",
            "Student Name",
        ],
    )
    def test_empty_and_placeholder_names_return_zero(self, bad_name):
        assert is_placeholder_name(bad_name) is True
        assert compute_name_similarity(bad_name, "Priya Nair") == 0.0
        assert compute_name_similarity("Priya Nair", bad_name) == 0.0

        details = compute_name_similarity_details("Priya Nair", bad_name)
        assert details.score == 0.0
        assert details.is_placeholder is True
        assert details.matched_method == "empty_or_placeholder"

    def test_exact_and_whitespace_case_insensitive(self):
        assert compute_name_similarity("John Doe", "John Doe") == 1.0
        assert compute_name_similarity("  John   Doe ", "john doe") == 1.0
        assert compute_name_similarity("José García", "Jose Garcia") == 1.0
        assert compute_name_similarity("Dr. Ananya Rao", "Ananya Rao") == 1.0

    def test_token_reordering(self):
        score = compute_name_similarity("John Doe", "Doe John")
        assert score >= 0.95
        details = compute_name_similarity_details("Doe, John", "John Doe")
        assert details.score >= 0.95
        assert details.matched_method == "token_reorder"

    def test_score_bounds(self):
        for a, b in [
            ("Alice Johnson", "Bob Miller"),
            ("Alexander Smith", "Alex Smith"),
            ("Aarav Patel", "Aarav Patel"),
            ("", "Alice"),
        ]:
            val = compute_name_similarity(a, b)
            assert isinstance(val, float)
            assert 0.0 <= val <= 1.0


class TestOCRTolerance:
    def test_ocr_variant_generation(self):
        variants = generate_ocr_variants("pr1ya na1r")
        assert "priya nair" in variants
        assert "prlya nalr" in variants

        s_variants = generate_ocr_variants("50han b05e")
        assert s_variants == ["sohan bose"]

    @pytest.mark.parametrize(
        ("expected", "extracted"),
        [
            ("Priya Nair", "Pr1ya Na1r"),
            ("Sohan Bose", "50han B05e"),
            ("Nikhil Verma", "N1kh1l Verma"),
            ("Alex O Connor", "A1ex 0 C0nn0r"),
            ("Rohan Sood", "R0han 500d"),
        ],
    )
    def test_ocr_corrupted_names_match_strongly(self, expected, extracted):
        details = compute_name_similarity_details(expected, extracted)
        assert details.ocr_normalized is True
        assert details.score >= 0.90

    def test_ocr_digits_in_unrelated_name_still_rejected(self):
        score = compute_name_similarity("Priya Nair", "B0b M111er")
        assert score < 0.50


class TestPhoneticAndTransliteratedNames:
    def test_phonetic_and_skeleton_helpers(self):
        assert phonetic_normalize_token("Tanishq") == phonetic_normalize_token("Tanishk")
        assert phonetic_normalize_token("Lakshmi") == phonetic_normalize_token("Laxmi")
        assert consonant_skeleton_token("Mohammed") == consonant_skeleton_token("Muhammad")
        assert normalize_name("Mr. Siddharth Verma") == "siddharth verma"

    @pytest.mark.parametrize(
        ("expected", "extracted", "min_score"),
        [
            ("Tanishq Sharma", "Tanishk Sharma", 0.90),
            ("Mohammed Rizwan", "Muhammad Rizaan", 0.85),
            ("Sriram Krishnan", "Shreeram Krishnann", 0.90),
            ("Aarav Patel", "Arav Patle", 0.85),
            ("Prashanth Karthik", "Prashant Kartik", 0.92),
            ("Lakshmi Narayanan", "Laxmi Narayanan", 0.90),
            ("Siddharth Verma", "Sidharth Varma", 0.90),
        ],
    )
    def test_transliterated_name_variants(self, expected, extracted, min_score):
        details = compute_name_similarity_details(expected, extracted)
        assert details.score >= min_score

    def test_minor_variation_and_distinct_people(self):
        sim_alex = compute_name_similarity("Alexander Smith", "Alex Smith")
        assert 0.65 <= sim_alex <= 0.85

        # Different first name sharing surname must not falsely auto-verify as >= 0.85
        sim_sibling = compute_name_similarity("John Doe", "Jane Doe")
        assert sim_sibling < 0.85

        assert compute_name_similarity("Alice Johnson", "Bob Miller") < 0.50

    def test_details_serialization(self):
        details = compute_name_similarity_details("Tanishq Sharma", "Tanishk Sharma")
        assert isinstance(details, NameMatchDetails)
        payload = details.to_dict()
        assert set(payload.keys()) >= {
            "score",
            "token_set_score",
            "token_sort_score",
            "jaro_winkler_score",
            "phonetic_score",
            "consonant_skeleton_score",
            "ocr_normalized",
            "matched_method",
        }
