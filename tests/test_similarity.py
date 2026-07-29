from pregate.checks.similarity import SimilarityCheck, token_f1


def test_identical_strings_score_one():
    assert token_f1("the cat sat", "the cat sat") == 1.0


def test_disjoint_strings_score_zero():
    assert token_f1("alpha beta", "gamma delta") == 0.0


def test_partial_overlap_is_between():
    score = token_f1("the cat sat", "the cat ran")
    assert 0.0 < score < 1.0


def test_case_and_punctuation_insensitive():
    assert token_f1("The CAT, sat!", "the cat sat") == 1.0


def test_both_empty_scores_one():
    assert token_f1("", "") == 1.0


def test_one_empty_scores_zero():
    assert token_f1("something", "") == 0.0


def test_check_requires_reference():
    result = SimilarityCheck().run("output", {})
    assert result.score == 0.0
    assert "no reference" in result.detail
