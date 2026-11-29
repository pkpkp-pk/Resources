"""Curated guidance corpus and retrieval (FR-033, SRS 8.5).

P0 retrieval is keyword/tag-based over a small reviewed passage set — no
embeddings needed at this corpus size. Every passage has a stable ID and a
citation; only these passages reach Gemini as retrieved context. pgvector
semantic search can replace retrieve() later without changing the contract.
"""

import re

PASSAGES: list[dict] = [
    {
        "passage_id": "NCDC2025-EXERCISE",
        "tags": ["exercise"],
        "text": "During very poor or severe air quality, avoid outdoor physical exertion; shift exercise indoors. During poor air quality, reduce prolonged or heavy outdoor exertion.",
        "citation": "MoHFW/NCDC advisory on air pollution and health (2025)",
    },
    {
        "passage_id": "NCDC2025-MASK",
        "tags": ["exercise", "outdoors", "mask"],
        "text": "If going outside is unavoidable during very poor or severe air quality, wear a well-fitting N95/N99 respirator and limit time outdoors.",
        "citation": "MoHFW/NCDC advisory on air pollution and health (2025)",
    },
    {
        "passage_id": "NCDC2025-VENTILATION",
        "tags": ["ventilation", "windows"],
        "text": "Keep windows closed while outdoor air is poor or worse; ventilate when outdoor air quality improves. Account for indoor sources such as cooking smoke before sealing rooms.",
        "citation": "MoHFW/NCDC advisory on air pollution and health (2025)",
    },
    {
        "passage_id": "EPA2018-PURIFIER",
        "tags": ["purifier", "indoor"],
        "text": "Run portable HEPA air cleaners in occupied rooms during high outdoor pollution. HEPA filtration reduces airborne particles, not gases. Size the unit to the room using its Clean Air Delivery Rate (CADR).",
        "citation": "US EPA, Guide to Air Cleaners in the Home (2018)",
    },
    {
        "passage_id": "NCDC2025-SENSITIVE",
        "tags": ["sensitive", "children"],
        "text": "Children, older adults and people with respiratory conditions face higher risk: shorten their outdoor time during poor or worse air and watch for symptoms such as cough or breathlessness.",
        "citation": "MoHFW/NCDC advisory on air pollution and health (2025)",
    },
    {
        "passage_id": "CPCB2014-BANDS",
        "tags": ["aqi", "bands"],
        "text": "Indian AQI categories: Good (0-50), Satisfactory (51-100), Moderate (101-200), Poor (201-300), Very Poor (301-400), Severe (401-500). Health precautions tighten with each band.",
        "citation": "CPCB National Air Quality Index, category guidance (2014)",
    },
]

_TAGS = [
    (
        "exercise",
        re.compile(
            r"\b(jog|jogging|run|running|exercise|workout|gym|cycle|cycling|walk|"
            r"park|play|outdoor)\b|दौड़|जॉगिंग|व्यायाम|कसरत|सैर",
            re.IGNORECASE,
        ),
    ),
    (
        "ventilation",
        re.compile(r"\b(window|windows|ventilat|airing)\b|खिड़की|हवादारी", re.IGNORECASE),
    ),
    ("purifier", re.compile(r"\b(purifier|hepa|cadr|indoor|inside)\b|प्यूरिफायर", re.IGNORECASE)),
    ("mask", re.compile(r"\b(mask|n95|n99|respirator)\b|मास्क", re.IGNORECASE)),
    (
        "sensitive",
        re.compile(
            r"\b(child|children|kids|elderly|older|senior|baby|pregnan)\b|"
            r"बच्च|बुज़ुर्ग",
            re.IGNORECASE,
        ),
    ),
    ("aqi", re.compile(r"\b(aqi|air quality|pollution|category|band)\b|वायु|प्रदूषण", re.IGNORECASE)),
]


def retrieve(question: str, limit: int = 3) -> list[dict]:
    """Return curated passages whose tags match the question, best first."""
    matched_tags = {tag for tag, pattern in _TAGS if pattern.search(question)}
    if not matched_tags:
        return []
    scored = sorted(
        ((sum(tag in matched_tags for tag in p["tags"]), p) for p in PASSAGES),
        key=lambda pair: -pair[0],
    )
    return [
        {"passage_id": p["passage_id"], "text": p["text"], "citation": p["citation"]}
        for score, p in scored
        if score > 0
    ][:limit]
