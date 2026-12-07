import pytest

from app.services.evaluators.base import EvaluationResult, canonical_skills
from app.services.nlp.skill_extractor import (
    ExtractedEntities,
    extract_credential_ids,
    extract_entities,
    extract_organizations,
    extract_skills_from_text,
    normalize_skill,
    normalize_skill_list,
    resolve_known_skill,
)


class TestSkillNormalization:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("nextjs", "Next.js"),
            ("Next.js", "Next.js"),
            ("next js", "Next.js"),
            ("postgres", "PostgreSQL"),
            ("PostgreSQL", "PostgreSQL"),
            ("psql", "PostgreSQL"),
            ("pyTorch", "PyTorch"),
            ("Py Torch", "PyTorch"),
            ("sklearn", "scikit-learn"),
            ("scikit learn", "scikit-learn"),
            ("fast api", "FastAPI"),
            ("FastAPI", "FastAPI"),
            ("reactjs", "React"),
            ("nodejs", "Node.js"),
            ("tailwindcss", "Tailwind CSS"),
            ("k8s", "Kubernetes"),
            ("huggingface", "Hugging Face"),
            ("cpp", "C++"),
            ("csharp", "C#"),
            ("pg_vector", "pgvector"),
        ],
    )
    def test_canonical_alias_mapping(self, raw, expected):
        assert normalize_skill(raw) == expected
        assert resolve_known_skill(raw) == expected

    def test_fuzzy_typo_resolution(self):
        # Minor typos should still map to canonical names via RapidFuzz
        assert normalize_skill("postgressql") == "PostgreSQL"
        assert normalize_skill("tensorflw") == "TensorFlow"
        assert normalize_skill("kubernets") == "Kubernetes"

    def test_unknown_skills_preserved_without_false_fuzzy_match(self):
        # Short unknown words should not be coerced into short canonical names like Go/AWS
        assert resolve_known_skill("foo") is None
        assert resolve_known_skill("bar") is None
        assert normalize_skill("DuckDB") == "DuckDB"
        assert normalize_skill("") == ""
        assert normalize_skill(None) == ""

    def test_normalize_skill_list_dedup_and_limit(self):
        raw = ["nextjs", "Next.js", "postgres", "PostgreSQL", "fast api", "FastAPI", "pyTorch"]
        assert normalize_skill_list(raw) == [
            "Next.js",
            "PostgreSQL",
            "FastAPI",
            "PyTorch",
        ]
        assert normalize_skill_list(raw, limit=2) == ["Next.js", "PostgreSQL"]


class TestFreeTextEntityExtraction:
    def test_extract_skills_from_text(self):
        text = (
            "Built a full-stack RAG platform using fast api, postgres, pgvector, "
            "next.js, Tailwind CSS, and sklearn for ranking, deployed with Docker and k8s."
        )
        skills = extract_skills_from_text(text)
        assert "FastAPI" in skills
        assert "PostgreSQL" in skills
        assert "pgvector" in skills
        assert "Next.js" in skills
        assert "Tailwind CSS" in skills
        assert "scikit-learn" in skills
        assert "Docker" in skills
        assert "Kubernetes" in skills

    def test_extract_skills_avoids_ambiguous_prose_false_positives(self):
        text = "We decided to go to the library or read a book in class."
        assert extract_skills_from_text(text) == []

        go_text = "Built backend microservices in Go programming language with Redis and C++."
        skills = extract_skills_from_text(go_text)
        assert "Go" in skills
        assert "Redis" in skills
        assert "C++" in skills

    def test_extract_organizations(self):
        text = (
            "Certificate issued by Amazon Web Services in collaboration with Coursera "
            "and Indian Institute of Technology Delhi."
        )
        orgs = extract_organizations(text)
        assert "Amazon Web Services" in orgs
        assert "Coursera" in orgs
        assert any("Indian Institute of Technology" in o for o in orgs)

    def test_extract_credential_ids(self):
        text = (
            "Credential ID: AWS-SAA-998812. "
            "Verify at https://coursera.org/verify/XY92KL77MN12. "
            "Certificate No: CERT-2026-4410."
        )
        creds = extract_credential_ids(text)
        assert "AWS-SAA-998812" in creds
        assert "XY92KL77MN12" in creds
        assert "CERT-2026-4410" in creds

    def test_extract_entities_bundle(self):
        text = (
            "Issued by DeepLearning.AI. Credential ID: DLAI-77412. "
            "Topics covered: PyTorch, Hugging Face, and LangChain."
        )
        entities = extract_entities(text)
        assert isinstance(entities, ExtractedEntities)
        assert "PyTorch" in entities.skills
        assert "Hugging Face" in entities.skills
        assert "LangChain" in entities.skills
        assert "DeepLearning.AI" in entities.organizations
        assert "DLAI-77412" in entities.credential_ids
        assert set(entities.to_dict().keys()) == {
            "skills",
            "organizations",
            "credential_ids",
        }


class TestBaseEvaluatorIntegration:
    def test_canonical_skills_helper(self):
        assert canonical_skills("nextjs, postgres, fast api, next.js") == [
            "Next.js",
            "PostgreSQL",
            "FastAPI",
        ]
        assert canonical_skills(["sklearn", "pyTorch", "Python"], limit=2) == [
            "scikit-learn",
            "PyTorch",
        ]
        assert canonical_skills(None) == []

    def test_evaluation_result_normalizes_detected_tech_stack_and_has_metadata(self):
        result = EvaluationResult(
            tier=2,
            tier_label="Tier 2: Solid Project",
            score_awarded=32.0,
            confidence_score=0.9,
            justification="Good project.",
            detected_tech_stack=["nextjs", "postgres", "fast api", "pyTorch", "Next.js"],
        )
        assert result.detected_tech_stack == [
            "Next.js",
            "PostgreSQL",
            "FastAPI",
            "PyTorch",
        ]
        assert result.extracted_metadata == {}
