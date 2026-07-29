from pregate.checks.grounding import GroundingCheck, grounding_score


def test_fully_grounded_output():
    score, unsupported = grounding_score(
        "server error 502 Tuesday", "The server returned a 502 error on Tuesday."
    )
    assert score == 1.0
    assert unsupported == []


def test_invented_entity_lowers_score():
    score, unsupported = grounding_score(
        "server error 502 Wednesday", "The server returned a 502 error on Tuesday."
    )
    assert score < 1.0
    assert "wednesday" in unsupported


def test_stopwords_do_not_count():
    score, _ = grounding_score("the a and of", "context words only")
    assert score == 1.0


def test_check_requires_context():
    result = GroundingCheck().run("output", {})
    assert result.score == 0.0


def test_detail_lists_unsupported_tokens():
    result = GroundingCheck().run(
        "invented dragon", {"context": "a plain support ticket about billing"}
    )
    assert "dragon" in result.detail
