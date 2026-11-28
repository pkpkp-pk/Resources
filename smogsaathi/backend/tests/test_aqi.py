from app.aqi import category_for, compute_aqi, sub_index


def test_sub_index_band_edges():
    assert sub_index("pm25", 0) == 0
    assert sub_index("pm25", 30) == 50
    assert sub_index("pm25", 60) == 100
    assert sub_index("pm25", 90) == 200
    assert sub_index("pm10", 50) == 50
    assert sub_index("co", 1.0) == 50


def test_sub_index_interpolation_hand_calculated():
    # PM2.5 178 ug/m3 sits in 121-250 / 301-400: 99/129*(178-121)+301 = 344.74
    assert round(sub_index("pm25", 178), 2) == 344.74
    # PM10 312 in 251-350 / 201-300: 99/99*(312-251)+201 = 262
    assert sub_index("pm10", 312) == 262


def test_sub_index_rejects_bad_input():
    assert sub_index("pm25", -5) is None
    assert sub_index("unknown", 10) is None


def test_sub_index_clamps_above_table():
    assert sub_index("pm25", 5000) == 500


def test_categories():
    assert category_for(50) == "Good"
    assert category_for(51) == "Satisfactory"
    assert category_for(100) == "Satisfactory"
    assert category_for(200) == "Moderate"
    assert category_for(300) == "Poor"
    assert category_for(400) == "Very Poor"
    assert category_for(401) == "Severe"


def test_compute_aqi_takes_max_and_dominant():
    result = compute_aqi({"pm25": 178, "pm10": 312, "no2": 62, "so2": 18, "co": 1.8, "o3": 34})
    assert result["aqi"] == 345  # max sub-index, PM2.5 dominant
    assert result["aqi_category"] == "Very Poor"
    assert result["dominant_pollutant"] == "pm25"
    assert result["aqi_origin"] == "computed"


def test_compute_aqi_none_when_empty():
    assert compute_aqi({}) is None
    assert compute_aqi({"pm25": None}) is None
