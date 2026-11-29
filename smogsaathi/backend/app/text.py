"""Rule text catalogue, English and Hindi (NFR-013, NFR-017).

Health precaution wording is adapted from the cited advisories (CPCB AQI
category guidance; Ministry of Health & Family Welfare / NCDC advisory on air
pollution and health, 2025). The model never writes new precautions; new
wording requires a reviewed rule version.
"""

TextEntry = dict[str, dict[str, str] | str]

TEXT: dict[str, TextEntry] = {
    "rec.enjoy_outdoors": {
        "en": {
            "title": "Good day for outdoor plans",
            "detail": "Air quality is acceptable. Outdoor exercise, walks and open-window ventilation are fine today.",
        },
        "hi": {
            "title": "बाहर की गतिविधियों के लिए अच्छा दिन",
            "detail": "वायु गुणवत्ता स्वीकार्य है। आज बाहर व्यायाम, सैर और खिड़कियाँ खोलना ठीक है।",
        },
    },
    "rec.moderate_sensitive": {
        "en": {
            "title": "Sensitive people: pace outdoor effort",
            "detail": "Air quality is moderate. Children, older adults and people with breathing problems should reduce prolonged or heavy outdoor exertion.",
        },
        "hi": {
            "title": "संवेदनशील लोग: बाहरी मेहनत घटाएँ",
            "detail": "वायु गुणवत्ता मध्यम है। बच्चों, बुज़ुर्गों और साँस की समस्या वालों को लंबे या भारी बाहरी परिश्रम से बचना चाहिए।",
        },
    },
    "rec.reduce_exertion_poor": {
        "en": {
            "title": "Cut prolonged outdoor exertion",
            "detail": "Air quality is poor. Reduce long or intense outdoor activity; choose lighter or shorter sessions.",
        },
        "hi": {
            "title": "लंबा बाहरी परिश्रम घटाएँ",
            "detail": "वायु गुणवत्ता खराब है। लंबी या तीव्र बाहरी गतिविधि घटाएँ; हल्की या छोटी गतिविधि चुनें।",
        },
    },
    "rec.move_indoor": {
        "en": {
            "title": "Move exercise indoors",
            "detail": "Air quality is very poor or severe. Avoid outdoor exercise; shift your run or workout indoors today.",
        },
        "hi": {
            "title": "व्यायाम घर के अंदर करें",
            "detail": "वायु गुणवत्ता बहुत खराब या गंभीर है। बाहर व्यायाम से बचें; आज दौड़ या कसरत अंदर करें।",
        },
    },
    "rec.mask_outdoors": {
        "en": {
            "title": "Wear a well-fitting N95 outdoors",
            "detail": "If you must go outside in very poor or severe air, wear a well-fitting N95/N99 mask and keep trips short.",
        },
        "hi": {
            "title": "बाहर निकलें तो N95 मास्क पहनें",
            "detail": "बहुत खराब या गंभीर वायु में बाहर जाना ज़रूरी हो तो अच्छी तरह फिट N95/N99 मास्क पहनें और समय छोटा रखें।",
        },
    },
    "rec.windows_timing": {
        "en": {
            "title": "Time your ventilation",
            "detail": "Keep windows closed while outdoor air is poor or worse; ventilate when outdoor AQI improves. Consider indoor sources like cooking smoke before sealing rooms.",
        },
        "hi": {
            "title": "हवादारी का समय चुनें",
            "detail": "जब तक बाहरी हवा खराब है, खिड़कियाँ बंद रखें; AQI सुधरने पर हवादारी करें। कमरे बंद करने से पहले खाना पकाने के धुएँ जैसे अंदरूनी स्रोत देखें।",
        },
    },
    "rec.purifier_on": {
        "en": {
            "title": "Run your air purifier",
            "detail": "Run the purifier in occupied rooms while outdoor air is poor or worse. HEPA filtration reduces particles, not gases.",
        },
        "hi": {
            "title": "एयर प्यूरिफायर चलाएँ",
            "detail": "बाहरी हवा खराब होने पर उपयोग वाले कमरों में प्यूरिफायर चलाएँ। HEPA फ़िल्टर कण घटाता है, गैसें नहीं।",
        },
    },
    "rec.commute_enclosed": {
        "en": {
            "title": "Prefer enclosed transport",
            "detail": "In very poor or severe air, prefer metro, bus or car with windows closed over walking, cycling or two-wheelers for your commute.",
        },
        "hi": {
            "title": "बंद वाहन चुनें",
            "detail": "बहुत खराब या गंभीर हवा में पैदल, साइकिल या दोपहिया के बजाय मेट्रो, बस या बंद खिड़कियों वाली कार चुनें।",
        },
    },
    "rec.children_elderly": {
        "en": {
            "title": "Extra care for children and older adults",
            "detail": "With children or older adults at home, keep their outdoor time short, avoid outdoor play in poor or worse air, and watch for symptoms like cough or breathlessness.",
        },
        "hi": {
            "title": "बच्चों और बुज़ुर्गों की अतिरिक्त देखभाल",
            "detail": "घर में बच्चे या बुज़ुर्ग हों तो उनका बाहरी समय छोटा रखें, खराब हवा में बाहर खेल से बचें और खाँसी या साँस फूलने पर ध्यान दें।",
        },
    },
    "rec.data_delayed": {
        "en": {
            "title": "Data is old — treat advice as approximate",
            "detail": "The latest reading is older than the freshness limit. Advice is based on old data; check again before outdoor plans.",
        },
        "hi": {
            "title": "डेटा पुराना है — सलाह अनुमानित मानें",
            "detail": "नवीनतम रीडिंग ताज़गी सीमा से पुरानी है। सलाह पुराने डेटा पर है; बाहरी योजना से पहले फिर जाँचें।",
        },
    },
    "rec.data_incomplete": {
        "en": {
            "title": "Partial data — limited advice",
            "detail": "The station reported too few pollutants for a full AQI picture. Specific advice is limited until data is complete.",
        },
        "hi": {
            "title": "अधूरा डेटा — सीमित सलाह",
            "detail": "स्टेशन से पर्याप्त प्रदूषक मान नहीं मिले। डेटा पूरा होने तक सलाह सीमित है।",
        },
    },
    "rec.data_unavailable": {
        "en": {
            "title": "No usable air-quality data",
            "detail": "No reliable reading is available right now. We do not estimate missing values, so no numeric advice is shown.",
        },
        "hi": {
            "title": "वायु गुणवत्ता डेटा उपलब्ध नहीं",
            "detail": "अभी कोई विश्वसनीय रीडिंग नहीं है। हम missing मानों का अनुमान नहीं लगाते, इसलिए संख्यात्मक सलाह नहीं दिखाई जा रही।",
        },
    },
    "detected.summary": {
        "en": "Station {station} reports AQI {aqi} ({category}), dominant pollutant {pollutant}, observed {time}.",
        "hi": "स्टेशन {station} पर AQI {aqi} ({category}), मुख्य प्रदूषक {pollutant}, समय {time}।",
    },
    "detected.unavailable": {
        "en": "No usable reading from nearby stations right now.",
        "hi": "अभी आसपास के स्टेशनों से कोई उपयोगी रीडिंग नहीं।",
    },
    "detected.incomplete": {
        "en": "Station {station} reports partial data (too few pollutants for a full AQI), observed {time}.",
        "hi": "स्टेशन {station} से अधूरा डेटा मिला (पूरे AQI के लिए पर्याप्त प्रदूषक नहीं), समय {time}।",
    },
    "status.reliable": {"en": "Reliable", "hi": "विश्वसनीय"},
    "status.delayed": {"en": "Delayed", "hi": "विलंबित"},
    "status.incomplete": {"en": "Incomplete", "hi": "अधूरा"},
    "status.unavailable": {"en": "Unavailable", "hi": "अनुपलब्ध"},
    "mode.car": {"en": "car", "hi": "कार"},
    "mode.bus": {"en": "bus", "hi": "बस"},
    "mode.metro": {"en": "metro", "hi": "मेट्रो"},
    "mode.two_wheeler": {"en": "two-wheeler", "hi": "दोपहिया"},
    "mode.walk": {"en": "walk", "hi": "पैदल"},
    "mode.cycle": {"en": "cycle", "hi": "साइकिल"},
    "activity.run": {"en": "run", "hi": "दौड़"},
    "activity.walk": {"en": "walk", "hi": "सैर"},
    "activity.cycle": {"en": "cycle", "hi": "साइकिलिंग"},
    "activity.other": {"en": "activity", "hi": "गतिविधि"},
    "plan.alt_indoor": {
        "en": "Move this activity indoors or shift it to a day with better AQI.",
        "hi": "यह गतिविधि अंदर करें या बेहतर AQI वाले दिन करें।",
    },
    "plan.alt_enclosed": {
        "en": "Use enclosed transport (metro/bus/car, windows closed) for this trip.",
        "hi": "इस यात्रा के लिए बंद वाहन (मेट्रो/बस/कार, खिड़कियाँ बंद) चुनें।",
    },
    "plan.sleep": {
        "en": "Sleep",
        "hi": "नींद",
    },
    "plan.morning": {
        "en": "Morning routine",
        "hi": "सुबह की दिनचर्या",
    },
    "plan.work": {
        "en": "Work / study",
        "hi": "काम / पढ़ाई",
    },
    "plan.commute": {
        "en": "Commute ({mode})",
        "hi": "आवागमन ({mode})",
    },
    "plan.return_commute": {
        "en": "Return commute ({mode})",
        "hi": "वापसी आवागमन ({mode})",
    },
    "plan.outdoor": {
        "en": "Outdoor {type}",
        "hi": "बाहरी गतिविधि {type}",
    },
    "plan.free": {
        "en": "Free / flexible",
        "hi": "खाली / लचीला समय",
    },
    "plan.assumption": {
        "en": "Plan uses the current reading for all hours; no forecast is applied.",
        "hi": "योजना सभी घंटों के लिए वर्तमान रीडिंग उपयोग करती है; कोई पूर्वानुमान नहीं।",
    },
    "assistant.medical_redirect": {
        "en": "I cannot help with diagnosis, medication or medical emergencies. Please consult a qualified doctor, or contact emergency services (112 in India) if someone is in distress. I can explain current air-quality precautions instead.",
        "hi": "मैं निदान, दवा या चिकित्सा आपात स्थिति में मदद नहीं कर सकता। कृपया योग्य डॉक्टर से सलाह लें; तकलीफ़ गंभीर हो तो आपातकालीन सेवा (भारत में 112) से संपर्क करें। मैं वर्तमान वायु गुणवत्ता सावधानियाँ समझा सकता हूँ।",
    },
    "assistant.status_prefix": {
        "en": "Note: the air-quality data is {status}, so this advice is limited. ",
        "hi": "ध्यान दें: वायु गुणवत्ता डेटा {status} है, इसलिए यह सलाह सीमित है। ",
    },
    "not_medical_advice": {
        "en": "General precautions only — not medical advice.",
        "hi": "केवल सामान्य सावधानियाँ — चिकित्सा सलाह नहीं।",
    },
}


def t(key: str, lang: str = "en") -> dict[str, str] | str:
    """Return the requested translation, falling back to English or the key."""
    entry = TEXT.get(key, {})
    value = entry.get(lang) or entry.get("en") or key
    return value


def rule_text(text_key: str, lang: str) -> dict[str, str]:
    """Return a title/detail rule entry, wrapping an unexpected plain string."""
    value = t(text_key, lang)
    return value if isinstance(value, dict) else {"title": text_key, "detail": str(value)}


def line(text_key: str, lang: str, **kwargs: object) -> str:
    """Return a plain translation and interpolate supplied template variables."""
    value = t(text_key, lang)
    template = value if isinstance(value, str) else value.get("detail", "")
    return template.format(**kwargs) if kwargs else template


def status_label(status: str, lang: str) -> str:
    """Return the localized reliability status name (NFR-017)."""
    value = line(f"status.{status.lower()}", lang)
    return status if value.startswith("status.") else value


def mode_label(mode: str, lang: str) -> str:
    """Return the localized travel-mode name."""
    value = line(f"mode.{mode}", lang)
    return mode if value.startswith("mode.") else value


def activity_label(activity: str, lang: str) -> str:
    """Return the localized outdoor-activity name."""
    value = line(f"activity.{activity}", lang)
    return activity if value.startswith("activity.") else value
