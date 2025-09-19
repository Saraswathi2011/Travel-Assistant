from flask import Flask, render_template, request, jsonify
import boto3
import requests
from geopy.geocoders import Nominatim
from geopy.distance import geodesic

app = Flask(__name__)
# API Keys
OPENWEATHER_API_KEY = "bf77ad70479adb5c96802491b3c7e445"

# AWS Polly Client
polly_client = boto3.client('polly', region_name='us-east-1')


def get_weather(city):
    """Fetch weather description from OpenWeather API"""
    url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={OPENWEATHER_API_KEY}&units=metric"
    response = requests.get(url).json()

    if response.get("cod") != 200:
        return {"error": "City not found"}

    return {
        "city": city,
        "temperature": response["main"]["temp"],
        "description": response["weather"][0]["description"]
    }


def get_user_location():
    """Get the user's current city based on IP address"""
    ip_info = requests.get("https://ipinfo.io").json()
    return ip_info.get("city", "Unknown City")


def get_distance_and_travel_time(source_city, destination_city):
    """Calculate distance and estimated travel time between two cities"""
    geolocator = Nominatim(user_agent="travel_assistant")

    try:
        source_location = geolocator.geocode(source_city)
        destination_location = geolocator.geocode(destination_city)

        if not source_location or not destination_location:
            return None, None

        source_coords = (source_location.latitude, source_location.longitude)
        destination_coords = (destination_location.latitude, destination_location.longitude)

        distance_km = geodesic(source_coords, destination_coords).km
        estimated_travel_time = round(distance_km / 60, 2)  # Assuming avg speed 60 km/h

        return round(distance_km, 2), estimated_travel_time

    except Exception:
        return None, None


def estimate_traffic(weather):
    """Determine traffic condition based on weather"""
    temp = weather["temperature"]
    description = weather["description"].lower()
    traffic_condition = "Low"

    if "rain" in description or "storm" in description:
        traffic_condition = "High"
    if "thunderstorm" in description:
        traffic_condition = "Severe"
    if temp > 35 or temp < 0:
        traffic_condition = "Moderate"

    return traffic_condition


def generate_speech(text):
    """Convert text to speech using AWS Polly"""
    response = polly_client.synthesize_speech(
        Text=text,
        OutputFormat="mp3",
        VoiceId="Joanna"
    )

    audio_file = "static/speech.mp3"
    with open(audio_file, "wb") as file:
        file.write(response["AudioStream"].read())

    return audio_file


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        destination_city = request.form["city"]
        user_location = get_user_location()
        weather = get_weather(destination_city)

        if "error" in weather:
            travel_info = "City not found."
            speech_text = "City not found. Please enter a valid city."
        else:
            traffic = estimate_traffic(weather)
            distance, travel_time = get_distance_and_travel_time(user_location, destination_city)

            if distance is None or travel_time is None:
                travel_info = "Could not calculate distance and travel time."
                speech_text = "Could not calculate distance and travel time."
            else:
                travel_info = (
                    f"🔹 Destination: {destination_city}\n"
                    f"🔹 Your Location: {user_location}\n"
                    f"🔹 Distance: {distance} km\n"
                    f"🔹 Estimated Travel Time: {travel_time} hours\n"
                    f"🔹 Weather: {weather['description']} ({weather['temperature']}°C)\n"
                    f"🔹 Estimated Traffic Condition: {traffic}"
                )

                # Speech text without mentioning icons
                speech_text = (
                    f"Destination: {destination_city}. "
                    f"Your current location is {user_location}. "
                    f"The distance is {distance} kilometers. "
                    f"Estimated travel time is {travel_time} hours. "
                    f"Weather at the destination: {weather['description']} with a temperature of {weather['temperature']} degrees Celsius. "
                    f"Estimated traffic condition: {traffic}."
                )

            audio_path = generate_speech(speech_text)

        return jsonify({"travel_info": travel_info, "audio_path": "/static/speech.mp3"})

    return render_template("index.html")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)