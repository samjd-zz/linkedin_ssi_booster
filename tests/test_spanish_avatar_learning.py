"""Spanish model routing and RSS-to-avatar learning regressions."""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest

from services.content_curator import _rss_fetcher
from services.content_curator._config import _DEFAULT_KEYWORDS
from services.content_curator._articles import CuratorArticleMixin
from services.spacy_nlp import SpacyNLP, detect_language


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("La inteligencia artificial mejora el diagnóstico médico mediante el análisis de imágenes.", "es"),
        ("Una nueva tecnologia mejora la vida de las personas en todo el mundo.", "es"),
        ("OpenAI reported faster inference for medical researchers in 2026.", "en"),
        ("AIパイプラインと信号処理の構築", "ja"),
        ("AI", "en"),
        ("1234567890 1234567890", "en"),
    ],
)
def test_language_detection(text: str, expected: str) -> None:
    assert detect_language(text) == expected


def test_spanish_model_routing_and_person_entity(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = SpacyNLP("en_core_web_md", ["en_core_web_md", "es_core_news_md"])
    doc = MagicMock()
    doc.ents = [SimpleNamespace(text="María García", label_="PER")]
    doc.noun_chunks = [SimpleNamespace(text="inteligencia artificial")]
    spanish_model = Mock(return_value=doc)
    english_model = Mock()
    monkeypatch.setattr(
        engine, "_ensure_model_by_name",
        lambda name: spanish_model if name.startswith("es_") else english_model,
    )
    text = "María García anunció avances en inteligencia artificial para investigadores."

    assert engine.get_model_for_text(text) is spanish_model
    assert engine.get_model_for_text(lang="spanish") is spanish_model
    assert engine.extract_theme_groups(text) == {
        "entities": ["maría garcía"], "concepts": ["inteligencia artificial"],
    }


def test_missing_spanish_model_warns_and_uses_primary(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    engine = SpacyNLP("en_core_web_md")
    english_model = Mock()
    monkeypatch.setattr(engine, "_ensure_model", lambda: english_model)

    text = "La inteligencia artificial mejora el diagnóstico médico mediante el análisis de imágenes."
    assert engine.get_model_for_text(text) is english_model
    assert "no Spanish model is configured" in caplog.text


def test_spanish_rss_article_learns_and_persists(
    tmp_path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from services.avatar_intelligence import _extraction

    statement = (
        "La inteligencia artificial mejora el diagnóstico médico mediante el análisis de "
        "imágenes clínicas en los hospitales de toda la región."
    )
    article_url = "https://example.test/article"
    entry = {"title": "Avances sanitarios", "summary": statement, "link": article_url}
    monkeypatch.setattr(_rss_fetcher, "RSS_FEEDS", [{"name": "Noticias", "url": "https://example.test/feed"}])
    monkeypatch.setattr(_rss_fetcher, "KEYWORDS", _DEFAULT_KEYWORDS)
    monkeypatch.setattr(_rss_fetcher, "IDEAS_CACHE_PATH", tmp_path / "published.json")
    monkeypatch.setenv("CURATE_CLASSIFY", "false")
    monkeypatch.setattr(_rss_fetcher.feedparser, "parse", lambda url: SimpleNamespace(entries=[entry]))
    path = tmp_path / "extracted_knowledge.json"
    monkeypatch.setattr(_extraction, "EXTRACTED_KNOWLEDGE_PATH", path)
    classifier = Mock()
    classifier.is_available.return_value = False
    monkeypatch.setattr("services.model2vec_service.get_model2vec_service", lambda: classifier)

    doc = MagicMock()
    doc.ents = []
    doc.noun_chunks = [SimpleNamespace(text="inteligencia artificial")]
    doc.sents = [statement]
    doc.__len__.return_value = 10
    doc.__iter__.return_value = [
        SimpleNamespace(pos_="NOUN", dep_="nsubj"),
        SimpleNamespace(pos_="VERB", dep_="ROOT"),
    ]
    doc.__getitem__.return_value = SimpleNamespace(pos_="NOUN")
    model = Mock(return_value=doc)
    model.lang = "es"
    engine = SpacyNLP("en_core_web_md", ["en_core_web_md", "es_core_news_md"])
    loader = Mock(return_value=model)
    monkeypatch.setattr(engine, "_ensure_model_by_name", loader)
    monkeypatch.setattr("services.spacy_nlp.get_spacy_nlp", lambda: engine)
    monkeypatch.setattr("services.avatar_intelligence.load_avatar_state", lambda: None)
    monkeypatch.setattr("services.avatar_intelligence.normalize_extracted_facts", lambda state: [])

    articles = _rss_fetcher.fetch_relevant_articles()
    assert len(articles) == 1
    curator = CuratorArticleMixin.__new__(CuratorArticleMixin)
    curator._spacy_nlp = engine
    curator._extracted_facts = []
    curator._topic_signal = {}
    curator._learn_from_article(articles[0], {}, learn_only=True)

    facts = json.loads(path.read_text(encoding="utf-8"))["facts"]
    assert facts[0]["statement"] == statement
    assert facts[0]["source_url"] == article_url
    assert "inteligencia artificial" in facts[0]["tags"]
    assert all(call.args[0] == "es_core_news_md" for call in loader.call_args_list)


@pytest.mark.parametrize("model_language", ["es", "en"])
def test_spanish_text_without_structural_signal_is_not_saved(
    tmp_path, monkeypatch: pytest.MonkeyPatch, model_language: str,
) -> None:
    from services.avatar_intelligence._extraction import extract_and_append_knowledge

    doc = MagicMock()
    doc.ents = []
    doc.sents = [None]
    doc.__len__.return_value = 10
    doc.__iter__.return_value = [SimpleNamespace(pos_="NOUN", dep_="nsubj")]
    if model_language == "en":
        doc.__iter__.return_value.append(SimpleNamespace(pos_="VERB", dep_="ROOT"))
    doc.__getitem__.return_value = SimpleNamespace(pos_="NOUN")
    model = Mock(return_value=doc)
    model.lang = model_language
    engine = Mock()
    engine.get_model_for_text.return_value = model
    classifier = Mock()
    classifier.is_available.return_value = False
    monkeypatch.setattr("services.spacy_nlp.get_spacy_nlp", lambda: engine)
    monkeypatch.setattr("services.model2vec_service.get_model2vec_service", lambda: classifier)
    path = tmp_path / "knowledge.json"

    facts = extract_and_append_knowledge(
        "La inteligencia artificial mejora el diagnóstico médico mediante el análisis de imágenes.",
        "https://example.test/article", "Noticias", path=path,
    )

    assert facts == []
    assert not path.exists()
