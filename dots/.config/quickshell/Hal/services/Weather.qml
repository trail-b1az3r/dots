pragma Singleton
pragma ComponentBehavior: Bound

import Quickshell
import Quickshell.Io
import QtQuick
import QtPositioning

import qs.modules.common

Singleton {
    id: root
    // 10 minute
    readonly property int fetchInterval: Config.options.bar.weather.fetchInterval * 60 * 1000
    readonly property string city: Config.options.bar.weather.city
    readonly property bool useUSCS: Config.options.bar.weather.useUSCS
    property bool gpsActive: Config.options.bar.weather.enableGPS

    onUseUSCSChanged: {
        root.getData();
    }
    onCityChanged: {
        root.getData();
    }

    property var location: ({
        valid: false,
        lat: 0,
        long: 0
    })

    property var data: ({
        uv: 0,
        humidity: 0,
        sunrise: 0,
        sunset: 0,
        windDir: 0,
        wCode: 0,
        city: 0,
        wind: 0,
        precip: 0,
        visib: 0,
        press: 0,
        temp: 0,
        tempFeelsLike: 0,
        lastRefresh: 0,
    })

    function refineData(data) {
        let temp = {};
        temp.uv = data?.current?.uvIndex || 0;
        temp.humidity = (data?.current?.humidity || 0) + "%";
        temp.sunrise = data?.astronomy?.sunrise || "0.0";
        temp.sunset = data?.astronomy?.sunset || "0.0";
        temp.windDir = data?.current?.winddir16Point || "N";
        temp.wCode = data?.current?.weatherCode || "113";
        temp.city = data?.location?.areaName[0]?.value || "City";
        temp.temp = "";
        temp.tempFeelsLike = "";
        if (root.useUSCS) {
            temp.wind = (data?.current?.windspeedMiles || 0) + " mph";
            temp.precip = (data?.current?.precipInches || 0) + " in";
            temp.visib = (data?.current?.visibilityMiles || 0) + " m";
            temp.press = (data?.current?.pressureInches || 0) + " psi";
            temp.temp += (data?.current?.temp_F || 0);
            temp.tempFeelsLike += (data?.current?.FeelsLikeF || 0);
            temp.temp += "°F";
            temp.tempFeelsLike += "°F";
        } else {
            temp.wind = (data?.current?.windspeedKmph || 0) + " km/h";
            temp.precip = (data?.current?.precipMM || 0) + " mm";
            temp.visib = (data?.current?.visibility || 0) + " km";
            temp.press = (data?.current?.pressure || 0) + " hPa";
            temp.temp += (data?.current?.temp_C || 0);
            temp.tempFeelsLike += (data?.current?.FeelsLikeC || 0);
            temp.temp += "°C";
            temp.tempFeelsLike += "°C";
        }
        temp.lastRefresh = DateTime.time + " • " + DateTime.date;
        root.data = temp;
        // Halcyon's auto-apply reads the condition from here, so it needs no fetch of its own,
        // and the place, for themes scheduled at sunset or sunrise (worked out on this computer).
        const halcyonWeather = { code: String(temp.wCode), time: Math.floor(Date.now() / 1000) };
        const lat = parseFloat(data?.location?.latitude);
        const lon = parseFloat(data?.location?.longitude);
        if (!isNaN(lat) && !isNaN(lon)) {
            halcyonWeather.lat = lat;
            halcyonWeather.lon = lon;
        }
        Quickshell.execDetached(["sh", "-c", 'd="${XDG_STATE_HOME:-$HOME/.local/state}/halcyon"; mkdir -p "$d" && printf "%s" "$1" > "$d/weather.json"', "sh", JSON.stringify(halcyonWeather)]);
    }

    function getData() {
        let command = "curl -fsS -m 20 wttr.in";

        if (root.gpsActive && root.location.valid) {
            command += `/${root.location.lat},${root.location.long}`;
        } else {
            command += `/${formatCityName(root.city)}`;
        }

        // format as json; the parts used are picked out below, in QML, so jq isn't needed (without it the
        // widget and the bar were stuck on "--°")
        command += "?format=j1";
        fetcher.command[2] = command;
        fetcher.running = true;
    }

    // Fetches that brought no weather in a row. The first is said in the log (the next ones are the same problem), and
    // the weather is asked for again after a minute, then less often, up to the usual interval.
    property int misses: 0
    function missed(why) {
        root.misses += 1;
        if (root.misses === 1)
            console.warn(`[WeatherService] No weather from wttr.in (${why}); trying again shortly.`);
        retry.interval = Math.min(root.fetchInterval, 60000 * Math.pow(2, Math.min(root.misses - 1, 5)));
        retry.restart();
    }
    Timer {
        id: retry
        onTriggered: root.getData()
    }

    function formatCityName(cityName) {
        return cityName.trim().split(/\s+/).join('+');
    }

    // The device's place, asked for once and then every three hours, never held open: see HalcyonLocation. GeoClue
    // scans Wi-Fi every 10 seconds while it is, which slows Wi-Fi down.
    Timer {
        interval: 3 * 60 * 60 * 1000
        running: Config.ready && root.gpsActive && positionSource.valid
        repeat: true
        triggeredOnStart: true
        onTriggered: positionSource.update(20000)
    }
    // No place to be had: the weather by city (or the IP address) at once, not at the next refresh.
    onGpsActiveChanged: if (!root.gpsActive) root.getData()

    Process {
        id: fetcher
        command: ["bash", "-c", ""]
        stdout: StdioCollector {
            onStreamFinished: {
                // wttr.in answers some requests with a line of plain text instead of the weather ("Unknown location",
                // "Sorry, we are running out of queries", an HTML error page), with a success status: JSON.parse then
                // threw "Parse error" every time. Only JSON is read; anything else is said once and asked again soon.
                const body = text.trim();
                if (body.length === 0 || body[0] !== "{") {
                    root.missed(body.length === 0 ? "no answer" : body.split("\n")[0].replace(/<[^>]*>/g, "").slice(0, 120));
                    return;
                }
                try {
                    const full = JSON.parse(body);
                    // only the current weather, location and astronomy data
                    const parsedData = {
                        current: full?.current_condition?.[0],
                        location: full?.nearest_area?.[0],
                        astronomy: full?.weather?.[0]?.astronomy?.[0]
                    };
                    if (!parsedData.current)
                        throw new Error("wttr.in sent no current weather");
                    root.refineData(parsedData);
                    root.misses = 0;
                } catch (e) {
                    root.missed(e.message);
                }
            }
        }
    }

    PositionSource {
        id: positionSource

        onPositionChanged: {
            // update the location if the given location is valid
            // if it fails getting the location, use the last valid location
            if (position.latitudeValid && position.longitudeValid) {
                // A new object, so what depends on it (the 20-second fallback below) sees the change.
                root.location = { valid: true, lat: position.coordinate.latitude, long: position.coordinate.longitude };
                // console.info(`📍 Location: ${position.coordinate.latitude}, ${position.coordinate.longitude}`);
                root.getData();
                // if can't get initialized with valid location deactivate the GPS
            } else {
                root.gpsActive = root.location.valid ? true : false;
                console.error("[WeatherService] Failed to get the GPS location.");
            }
        }

        onValidityChanged: {
            if (!positionSource.valid) {
                root.location = { valid: false, lat: 0, long: 0 };
                root.gpsActive = false;
                Quickshell.execDetached(["notify-send", Translation.tr("Weather Service"), Translation.tr("Cannot find a GPS service. Using the fallback method instead."), "-a", "Shell"]);
                console.error("[WeatherService] Could not aquire a valid backend plugin.");
            }
        }
    }

    // Location services that never answer (geoclue on with no source, or a denied request) left the weather
    // empty for good: after 20 seconds without a place, fetch by city instead (wttr.in finds you by IP without one).
    Timer {
        interval: 20000
        running: root.gpsActive && !root.location.valid
        onTriggered: {
            console.info("[WeatherService] No location from GPS yet; using the city (or the IP address) instead.");
            root.gpsActive = false;
        }
    }

    Timer {
        running: true
        repeat: true
        interval: root.fetchInterval
        triggeredOnStart: !root.gpsActive
        onTriggered: root.getData()
    }
}
