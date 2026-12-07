import importlib
import os

from app.core.config import Settings, settings


def test_nlp_settings_defaults():
    """Verify Settings defaults for the local NLP & OCR pipeline."""
    default_settings = Settings(_env_file=None)
    # In pytest, conftest.py sets NLP_BACKEND="mock" via environment
    assert default_settings.NLP_BACKEND in {"local", "mock"}
    assert default_settings.OCR_ENGINE == "rapidocr"
    assert default_settings.ENABLE_LOCAL_OCR is True
    assert default_settings.NLP_MIN_OCR_CHARS == 40

    # Explicit override back to default 'local'
    local_settings = Settings(_env_file=None, NLP_BACKEND="local")
    assert local_settings.NLP_BACKEND == "local"


def test_conftest_sets_mock_nlp_backend():
    """Verify unit test harness forces NLP_BACKEND=mock for hermetic tests."""
    assert os.environ.get("NLP_BACKEND") == "mock"
    assert settings.NLP_BACKEND == "mock"


def test_phase1_nlp_dependencies_importable():
    """Verify Phase 1 CPU-friendly NLP dependencies are installed and importable."""
    for module_name in (
        "pymupdf",
        "rapidocr_onnxruntime",
        "rapidfuzz",
        "rank_bm25",
        "sklearn",
    ):
        mod = importlib.import_module(module_name)
        assert mod is not None
