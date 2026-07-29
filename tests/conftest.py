import json

import pytest
import yaml

MINI_SUITE = {
    "cases": [
        {
            "id": "s1",
            "checks": ["similarity", "grounding"],
            "context": "The server returned a 502 error on Tuesday in the EU region.",
            "prompt": "Summarize.",
            "reference": "A 502 error occurred on Tuesday in the EU region.",
        },
        {
            "id": "e1",
            "checks": ["schema"],
            "context": "Ticket 7 about billing.",
            "prompt": "Extract.",
            "schema": {
                "type": "object",
                "required": ["ticket_id"],
                "properties": {"ticket_id": {"type": "integer"}},
            },
        },
    ]
}

GOOD_RESPONSES = {
    "s1": "A 502 error occurred on Tuesday in the EU region.",
    "e1": json.dumps({"ticket_id": 7}),
}


@pytest.fixture
def suite_file(tmp_path):
    p = tmp_path / "suite.yaml"
    p.write_text(yaml.safe_dump(MINI_SUITE))
    return p


@pytest.fixture
def responses_file(tmp_path):
    p = tmp_path / "responses.json"
    p.write_text(json.dumps(GOOD_RESPONSES))
    return p
