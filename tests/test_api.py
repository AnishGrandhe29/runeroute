import pytest
from fastapi.testclient import TestClient

from runeroute.api import create_app
from runeroute.domain import Theme
from runeroute.generators.content import THEME_CONTENT
from runeroute.store import QuestStore


def generate(client, theme="forest", difficulty=3):
    return client.post("/generate-quest", json={"theme": theme, "difficulty": difficulty})


def assert_error_shape(response, status, *fields):
    assert response.status_code == status
    error = response.json()["error"]
    assert set(error) == {"code", "message", "fields"}
    assert error["message"]
    for field in fields:
        assert field in error["fields"]
    return error


class TestCreateQuest:
    def test_haunted_difficulty_2_returns_relevant_quest(self, client):
        # Acceptance check: POST /generate-quest {'theme': 'haunted', 'difficulty': 2}.
        body = client.post("/generate-quest", json={"theme": "haunted", "difficulty": 2}).json()
        assert body["theme"] == "haunted" and body["difficulty"] == 2
        assert "level 2 challenges" in body["description"]
        assert any(loc in body["description"] for loc in THEME_CONTENT[Theme.HAUNTED].locations)

    def test_returns_200_with_generated_quest(self, client):
        response = generate(client, "haunted", 4)
        assert response.status_code == 200
        body = response.json()
        assert body["theme"] == "haunted"
        assert body["difficulty"] == 4
        assert body["difficulty_label"] == "Heroic"
        for key in ("id", "title", "description", "objectives", "reward", "created_at", "source"):
            assert body[key]

    def test_normalises_theme_and_accepts_numeric_string(self, client):
        response = generate(client, "  DESERT ", "2")
        assert response.status_code == 200
        assert response.json()["theme"] == "desert"
        assert response.json()["difficulty"] == 2

    def test_consecutive_quests_are_unique(self, client):
        descriptions = {generate(client).json()["description"] for _ in range(20)}
        assert len(descriptions) == 20

    def test_ignores_unknown_extra_fields(self, client):
        response = client.post("/generate-quest", json={"theme": "forest", "difficulty": 1, "admin": True})
        assert response.status_code == 200


class TestCreateQuestValidation:
    @pytest.mark.parametrize(
        "payload, field, fragment",
        [
            ({"theme": "", "difficulty": 3}, "theme", "required"),
            ({"theme": "   ", "difficulty": 3}, "theme", "required"),
            ({"theme": "space", "difficulty": 3}, "theme", "Unknown theme"),
            ({"theme": None, "difficulty": 3}, "theme", "required"),
            ({"difficulty": 3}, "theme", "required"),
            ({"theme": 7, "difficulty": 3}, "theme", "must be text"),
            ({"theme": "forest", "difficulty": 0}, "difficulty", "out of range"),
            ({"theme": "forest", "difficulty": 6}, "difficulty", "out of range"),
            ({"theme": "forest", "difficulty": -2}, "difficulty", "out of range"),
            ({"theme": "forest", "difficulty": 2.5}, "difficulty", "whole number"),
            ({"theme": "forest", "difficulty": "hard"}, "difficulty", "whole number"),
            ({"theme": "forest", "difficulty": True}, "difficulty", "whole number"),
            ({"theme": "forest", "difficulty": ""}, "difficulty", "required"),
            ({"theme": "forest"}, "difficulty", "required"),
        ],
    )
    def test_invalid_field_returns_400_with_friendly_message(self, client, payload, field, fragment):
        error = assert_error_shape(client.post("/generate-quest", json=payload), 400, field)
        assert error["code"] == "validation_error"
        assert fragment in error["fields"][field]

    def test_unknown_theme_and_out_of_range_difficulty(self, client):
        # Acceptance check: {'theme': 'unknown', 'difficulty': 6} -> 400 "invalid inputs".
        error = assert_error_shape(client.post("/generate-quest", json={"theme": "unknown", "difficulty": 6}), 400, "theme", "difficulty")
        assert error["message"].startswith("Invalid input.")

    @pytest.mark.parametrize("payload", [{"theme": "", "difficulty": ""}, {}, {"theme": None, "difficulty": None}, {"theme": "  ", "difficulty": " "}])
    def test_empty_theme_and_difficulty_says_both_required(self, client, payload):
        # Acceptance check: {'theme': '', 'difficulty': ''} -> 400 "both fields are required".
        error = assert_error_shape(client.post("/generate-quest", json=payload), 400, "theme", "difficulty")
        assert error["message"] == "Invalid input. Both theme and difficulty are required."

    def test_reports_all_invalid_fields_at_once(self, client):
        error = assert_error_shape(client.post("/generate-quest", json={"theme": "", "difficulty": 9}), 400, "theme", "difficulty")
        assert "Theme" in error["message"] and "Difficulty" in error["message"]

    def test_missing_body(self, client):
        error = assert_error_shape(client.post("/generate-quest"), 400, "body")
        assert "required" in error["message"]

    def test_malformed_json(self, client):
        response = client.post("/generate-quest", content="{theme: forest", headers={"Content-Type": "application/json"})
        error = assert_error_shape(response, 400, "body")
        assert "valid JSON" in error["message"]

    @pytest.mark.parametrize("body", [[1, 2], "forest", 3])
    def test_non_object_json_body(self, client, body):
        error = assert_error_shape(client.post("/generate-quest", json=body), 400, "body")
        assert "JSON object" in error["message"]

    def test_invalid_requests_are_not_stored(self, client, store):
        generate(client, "", 3)
        generate(client, "forest", 99)
        assert len(store) == 0


class TestRecentQuests:
    def test_empty_history(self, client):
        response = client.get("/last-quests")
        assert response.status_code == 200
        assert response.json() == []

    def test_returns_last_five_newest_first(self, client):
        ids = [generate(client).json()["id"] for _ in range(7)]
        body = client.get("/last-quests").json()
        assert isinstance(body, list) and len(body) == 5
        assert [q["id"] for q in body] == list(reversed(ids))[:5]
        assert all(q["description"] for q in body)

    def test_limit_parameter(self, client):
        for _ in range(4):
            generate(client)
        assert len(client.get("/last-quests?limit=2").json()) == 2

    @pytest.mark.parametrize("limit", ["0", "6", "abc", "-1"])
    def test_invalid_limit_returns_400(self, client, limit):
        assert_error_shape(client.get(f"/last-quests?limit={limit}"), 400, "limit")


class TestMetaEndpoints:
    def test_health(self, client):
        assert client.get("/health").json() == {"status": "ok", "generator": "template"}

    def test_options_lists_themes_and_tiers(self, client):
        body = client.get("/options").json()
        assert body["themes"] == ["forest", "haunted", "desert", "coastal", "frozen"]
        assert [d["level"] for d in body["difficulties"]] == [1, 2, 3, 4, 5]

    def test_index_serves_ui(self, client):
        response = client.get("/")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

    def test_unknown_route_uses_error_shape(self, client):
        assert assert_error_shape(client.get("/nope"), 404)["code"] == "not_found"

    def test_wrong_method_uses_error_shape(self, client):
        assert assert_error_shape(client.delete("/generate-quest"), 405)["code"] == "method_not_allowed"


def test_generator_crash_returns_friendly_500_without_internals():
    class BrokenGenerator:
        source = "broken"

        def generate(self, theme, difficulty):
            raise RuntimeError("secret internal detail")

    app = create_app(generator=BrokenGenerator(), store=QuestStore())
    with TestClient(app, raise_server_exceptions=False) as client:
        response = generate(client)
    error = assert_error_shape(response, 500)
    assert error["code"] == "internal_error"
    assert "secret" not in response.text
