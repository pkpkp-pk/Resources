from app.gemini import _extract_json, explain, is_medical_question, numbers_grounded

PAYLOAD = {
    "context": {"aqi": 345, "station_name": "Anand Vihar"},
    "rule_ids": ["MASK_OUTDOORS_VERY_POOR"],
    "template_text": "AQI 345. Wear a mask.",
}


def test_numbers_grounded_accepts_context_numbers():
    assert numbers_grounded("AQI is 345 at Anand Vihar.", PAYLOAD)


def test_numbers_grounded_rejects_invented_number():
    assert not numbers_grounded("AQI is 200, so a 30 minute run is fine.", PAYLOAD)


def test_explain_without_key_falls_back_to_template(monkeypatch):
    monkeypatch.setattr("app.gemini.settings.gemini_api_key", None)
    text, source, cited = explain(PAYLOAD, question=None, language="en")
    assert (text, source, cited) == (PAYLOAD["template_text"], "template", [])


def test_extract_json_handles_fences():
    assert _extract_json('```json\n{"explanation": "hello"}\n```') == {"explanation": "hello"}
    assert _extract_json("not json") is None
    assert _extract_json('{"other": 1}') is None


def test_explain_handles_thought_parts(monkeypatch):
    """Gemini 3.x can return a thought part before the JSON text part."""

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"thought": True, "thoughtSignature": "abc"},
                                {
                                    "text": '{"explanation": "AQI is 345. Stay indoors.", "cited_rule_ids": ["MASK_OUTDOORS_VERY_POOR"]}'
                                },
                            ]
                        }
                    }
                ]
            }

    monkeypatch.setattr("app.gemini.settings.gemini_api_key", "k")
    monkeypatch.setattr("app.gemini.httpx.post", lambda *a, **kw: FakeResponse())
    text, source, cited = explain(PAYLOAD, question="jogging?", language="en")
    assert source == "gemini"
    assert "345" in text
    assert cited == ["MASK_OUTDOORS_VERY_POOR"]


def test_explain_ungrounded_number_falls_back(monkeypatch):

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": '{"explanation": "AQI is 999, run for 30 minutes.", "cited_rule_ids": []}'
                                }
                            ]
                        }
                    }
                ]
            }

    monkeypatch.setattr("app.gemini.settings.gemini_api_key", "k")
    monkeypatch.setattr("app.gemini.httpx.post", lambda *a, **kw: FakeResponse())
    text, source, _ = explain(PAYLOAD, question="jogging?", language="en")
    assert source == "template"
    assert text == PAYLOAD["template_text"]


def test_medical_detection_english_hindi():
    assert is_medical_question("What dosage of inhaler should I use?")
    assert is_medical_question("क्या मुझे दवा लेनी चाहिए?")
    assert not is_medical_question("Is it safe to go jogging now?")
