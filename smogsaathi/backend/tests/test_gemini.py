from app.gemini import _extract_json, explain, is_medical_question, numbers_grounded

PAYLOAD = {"context": {"aqi": 345, "station_name": "Anand Vihar"},
           "rule_ids": ["MASK_OUTDOORS_VERY_POOR"], "template_text": "AQI 345. Wear a mask."}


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


def test_medical_detection_english_hindi():
    assert is_medical_question("What dosage of inhaler should I use?")
    assert is_medical_question("क्या मुझे दवा लेनी चाहिए?")
    assert not is_medical_question("Is it safe to go jogging now?")
