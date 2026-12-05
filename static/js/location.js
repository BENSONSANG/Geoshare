
const button = document.getElementById("shareButton");
const consent = document.getElementById("consent");
const statusMessage = document.getElementById("status");

button.addEventListener("click", () => {

    if (!consent.checked) {
        statusMessage.textContent =
            "Please agree before sharing your location.";
        return;
    }

    if (!navigator.geolocation) {
        statusMessage.textContent =
            "Your browser does not support GPS location.";
        return;
    }

    button.disabled = true;
    statusMessage.textContent =
        "Requesting your location permission...";

    navigator.geolocation.getCurrentPosition(
        async (position) => {

            const locationData = {
                consent: true,
                latitude: position.coords.latitude,
                longitude: position.coords.longitude,
                accuracy: position.coords.accuracy
            };

            try {
                const response = await fetch(
                    `/api/location/${encodeURIComponent(LOCATION_TOKEN)}`,
                    {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json"
                        },
                        body: JSON.stringify(locationData)
                    }
                );

                const result = await response.json();

                if (!response.ok) {
                    throw new Error(
                        result.error || "Unable to save location"
                    );
                }

                statusMessage.textContent =
                    "Thank you! Your location has been shared.";

            } catch (error) {
                statusMessage.textContent =
                    "Error: " + error.message;
                button.disabled = false;
            }
        },

        (error) => {
            const messages = {
                1: "Location permission was denied.",
                2: "Your location is currently unavailable.",
                3: "Location request timed out."
            };

            statusMessage.textContent =
                messages[error.code] || "Location error.";

            button.disabled = false;
        },

        {
            enableHighAccuracy: true,
            timeout: 20000,
            maximumAge: 0
        }
    );
});

