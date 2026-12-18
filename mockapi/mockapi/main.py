"""SkyCode mock weather API.

A predictable weather service for lessons, reached from student code at http://mockapi:8001. The JSON
shapes mirror Open-Meteo and api.weather.gov.
"""

from datetime import datetime, timedelta, timezone

from app.location import home, neighbors
from app.location import stations as station_table
from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse

from .ensemble import ensemble as make_ensemble

app = FastAPI(title="SkyCode Mock Weather API")

HOME = home()
NEAR, FAR = neighbors(HOME)
HOME_ID, NEAR_ID, FAR_ID = HOME.id, NEAR["station"], FAR["station"]

STATIONS = {
    s.id: {"name": s.airport, "latitude": s.lat, "longitude": s.lon, "elevation_m": s.elevation_m,
           "nws_office": s.office}
    for s in (HOME, station_table()[NEAR_ID], station_table()[FAR_ID])
}

CURRENT = {
    HOME_ID: {"temperature_f": 41, "dewpoint_f": 30, "relative_humidity": 65, "wind_direction_deg": 310,
             "wind_speed_kt": 15, "wind_gust_kt": 25, "altimeter_inhg": 29.92, "visibility_mi": 10,
             "sky": [{"cover": "FEW", "base_ft": 5000}], "weather": "Fair"},
    NEAR_ID: {"temperature_f": 36, "dewpoint_f": 27, "relative_humidity": 70, "wind_direction_deg": 300,
             "wind_speed_kt": 18, "wind_gust_kt": 28, "altimeter_inhg": 29.88, "visibility_mi": 10,
             "sky": [{"cover": "BKN", "base_ft": 3500}], "weather": "Mostly Cloudy"},
    FAR_ID: {"temperature_f": 84, "dewpoint_f": 68, "relative_humidity": 59, "wind_direction_deg": 170,
             "wind_speed_kt": 22, "wind_gust_kt": 34, "altimeter_inhg": 29.71, "visibility_mi": 10,
             "sky": [{"cover": "SCT", "base_ft": 2800}, {"cover": "BKN", "base_ft": 25000}],
             "weather": "Partly Cloudy, Windy"},
}

FORECAST = {
    HOME_ID: [(48, 33, 10, "Partly Sunny"), (52, 38, 20, "Mostly Cloudy"), (57, 44, 70, "Showers Likely"),
             (61, 49, 90, "Thunderstorms"), (50, 35, 30, "Breezy, Colder"), (44, 29, 0, "Sunny"),
             (47, 31, 10, "Mostly Sunny")],
    NEAR_ID: [(44, 30, 10, "Partly Sunny"), (48, 35, 30, "Cloudy"), (53, 41, 80, "Rain"),
             (57, 45, 90, "Thunderstorms"), (45, 31, 40, "Snow Showers"), (40, 26, 0, "Sunny"),
             (43, 28, 10, "Mostly Sunny")],
    FAR_ID: [(86, 66, 20, "Windy"), (88, 68, 60, "Severe Storms Possible"), (79, 60, 80, "Severe Storms"),
             (72, 55, 30, "Breezy"), (75, 54, 0, "Sunny"), (80, 58, 0, "Sunny"), (83, 62, 20, "Windy")],
}

METARS = {
    HOME_ID: f"{HOME_ID} 181754Z 31015G25KT 10SM FEW050 05/M01 A2992 RMK AO2 SLP135",
    NEAR_ID: f"{NEAR_ID} 181753Z 30018G28KT 10SM BKN035 02/M03 A2988 RMK AO2 SLP127",
    FAR_ID: f"{FAR_ID} 181752Z 17022G34KT 10SM SCT028 BKN250 29/20 A2971 RMK AO2 SLP058",
}

# Shaped like an api.weather.gov alerts response (heavily trimmed).
ALERTS = {
    "type": "FeatureCollection",
    "title": "Mock alerts for SkyCode",
    "features": [
        {
            "id": "mock-alert-1",
            "properties": {
                "event": "Tornado Warning",
                "severity": "Extreme",
                "certainty": "Observed",
                "urgency": "Immediate",
                "areaDesc": FAR["area"],
                "senderName": FAR["office"],
                "headline": f"Tornado Warning issued for {FAR['counties']} counties until 6:15 PM CDT",
                "description": "At 5:32 PM CDT, a confirmed tornado was located 5 miles west of the city, moving east at 25 mph.",
                "instruction": "TAKE COVER NOW! Move to a basement or an interior room on the lowest floor.",
                "parameters": {"maxWindGust": ["70 MPH"], "maxHailSize": ["1.75"], "tornadoDetection": ["OBSERVED"]},
            },
        },
        {
            "id": "mock-alert-2",
            "properties": {
                "event": "Severe Thunderstorm Watch",
                "severity": "Severe",
                "certainty": "Possible",
                "urgency": "Expected",
                "areaDesc": f"{HOME.city}, {HOME.state}",
                "senderName": f"NWS {HOME.office}",
                "headline": "Severe Thunderstorm Watch until 9 PM",
                "description": "Conditions are favorable for severe thunderstorms capable of damaging winds and large hail.",
                "instruction": "Stay alert for possible warnings.",
                "parameters": {"maxWindGust": ["60 MPH"], "maxHailSize": ["1.00"]},
            },
        },
        {
            "id": "mock-alert-3",
            "properties": {
                "event": "Wind Advisory",
                "severity": "Moderate",
                "certainty": "Likely",
                "urgency": "Expected",
                "areaDesc": NEAR["area"],
                "senderName": NEAR["office"],
                "headline": "Wind Advisory until 7 PM",
                "description": "Northwest winds 20 to 30 mph with gusts up to 50 mph expected.",
                "instruction": "Secure outdoor objects.",
                "parameters": {"maxWindGust": ["50 MPH"]},
            },
        },
    ],
}

FIXED_NOW = datetime(2026, 11, 18, 17, 54, tzinfo=timezone.utc)


def _station(code: str) -> str:
    code = code.upper()
    if code not in STATIONS:
        raise HTTPException(status_code=404, detail=f"Unknown station '{code}'. Try one of: {', '.join(STATIONS)}")
    return code


@app.get("/")
def index():
    return {
        "service": "SkyCode Mock Weather API",
        "stations": list(STATIONS),
        "endpoints": {
            "/stations": "list of stations and their locations",
            "/current/{station}": "current observation, e.g. /current/" + HOME_ID,
            "/forecast/{station}": "7-day forecast",
            "/metar/{station}": "raw METAR text",
            "/alerts": "active alerts (shaped like api.weather.gov)",
            f"/ensemble/{HOME_ID}": f"31-run ensemble forecast for {HOME_ID} (shaped like Open-Meteo's ensemble API)",
        },
    }


@app.get("/stations")
def stations():
    return {"stations": [{"id": k, **v} for k, v in STATIONS.items()]}


@app.get("/current/{station}")
def current(station: str):
    code = _station(station)
    return {
        "station": code,
        "name": STATIONS[code]["name"],
        "observed_at": FIXED_NOW.isoformat().replace("+00:00", "Z"),
        "units": {"temperature": "F", "wind_speed": "kt", "altimeter": "inHg", "visibility": "mi"},
        "observation": CURRENT[code],
    }


@app.get("/forecast/{station}")
def forecast(station: str):
    code = _station(station)
    days = []
    for i, (hi, lo, pop, text) in enumerate(FORECAST[code]):
        day = (FIXED_NOW + timedelta(days=i)).date()
        days.append({"date": day.isoformat(), "high_f": hi, "low_f": lo,
                     "precip_chance": pop, "summary": text})
    return {"station": code, "generated_at": FIXED_NOW.isoformat().replace("+00:00", "Z"), "days": days}


@app.get("/metar/{station}", response_class=PlainTextResponse)
def metar(station: str):
    return METARS[_station(station)]


@app.get("/alerts")
def alerts():
    return ALERTS


@app.get("/ensemble/{station}")
def ensemble(station: str):
    if _station(station) != HOME_ID:
        raise HTTPException(status_code=404, detail=f"The practice ensemble is only available for {HOME_ID}.")
    return make_ensemble()
