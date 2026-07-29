import json

from pregate.checks.schema import SchemaCheck

SCHEMA = {
    "type": "object",
    "required": ["ticket_id", "plan"],
    "properties": {"ticket_id": {"type": "integer"}, "plan": {"type": "string"}},
}


def test_valid_json_scores_one():
    out = json.dumps({"ticket_id": 1, "plan": "Business"})
    assert SchemaCheck().run(out, {"schema": SCHEMA}).score == 1.0


def test_missing_required_field_scores_half():
    out = json.dumps({"ticket_id": 1})
    result = SchemaCheck().run(out, {"schema": SCHEMA})
    assert result.score == 0.5
    assert "schema violation" in result.detail


def test_wrong_type_scores_half():
    out = json.dumps({"ticket_id": "one", "plan": "Business"})
    assert SchemaCheck().run(out, {"schema": SCHEMA}).score == 0.5


def test_prose_scores_zero():
    result = SchemaCheck().run("the ticket id is 1", {"schema": SCHEMA})
    assert result.score == 0.0
    assert "not valid JSON" in result.detail


def test_case_without_schema_scores_zero():
    assert SchemaCheck().run("{}", {}).score == 0.0
