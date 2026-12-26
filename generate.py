import asyncio, os, json, re, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo
from PIL import Image
from playwright.async_api import async_playwright

now = datetime.now(ZoneInfo("Europe/Rome"))
GIORNI_IT = ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"]

WMO = {
    0: "Sereno", 1: "Prev. sereno", 2: "Parz. nuvoloso", 3: "Coperto",
    45: "Nebbia", 48: "Nebbia", 51: "Pioviggine", 53: "Pioviggine", 55: "Pioviggine",
    61: "Pioggia debole", 63: "Pioggia", 65: "Pioggia forte",
    71: "Neve debole", 73: "Neve", 75: "Neve forte",
    80: "Rovesci deboli", 81: "Rovesci", 82: "Rovesci forti",
    95: "Temporale", 96: "Temporale", 99: "Temporale forte"
}

async def get_meteoam(browser):
    page = await browser.new_page()
    target = "https://" + "www.meteoam.it/it/meteo-citta/salerno"
    await page.goto(target, timeout=30000)
    await page.wait_for_timeout(4000)
    text = await page.inner_text("body")
    await page.close()

    temps = re.findall(r'(-?\d+)\s*°', text)
    if not temps:
        raise ValueError("Dati MeteoAM non trovati")
    curr_temp = temps[0]

    hum_m = re.search(r'Umidit[àa]\s*:?\s*(\d+)\s*%', text, re.I)
    wind_m = re.search(r'(\d+)\s*(?:km/h|kt)', text, re.I)
    hum = hum_m.group(1) if hum_m else "--"
    wind = wind_m.group(1) if wind_m else "--"
    return curr_temp, hum, wind

def get_openmeteo():
    host = "api." + "open-meteo.com"
    path = "/v1/forecast?latitude=40.6824&longitude=14.7681"
    params = (
        "&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m"
        "&hourly=temperature_2m,weather_code"
        "&daily=weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset"
        "&timezone=Europe%2FRome&forecast_days=4"
    )
    url = "https://" + host + path + params
    return json.loads(urllib.request.urlopen(url).read().decode("utf-8"))

async def main():
    om = get_openmeteo()

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        try:
            temp, hum, wind = await get_meteoam(browser)
            fonte = "Fonte: MeteoAM + ECMWF"
        except Exception:
            temp = str(round(om["current"]["temperature_2m"]))
            hum = str(om["current"]["relative_humidity_2m"])
            wind = str(round(om["current"]["wind_speed_10m"]))
            fonte = "Fonte: ECMWF / Open-Meteo"

        desc_attuale = WMO.get(om["current"]["weather_code"], "Variabile")

        # Orari alba e tramonto di oggi (indice 0)
        alba = om["daily"]["sunrise"][0].split("T")[1]
        tramonto = om["daily"]["sunset"][0].split("T")[1]

        # Previsioni ogni 5 ore (+5h, +10h, +15h, +20h)
        curr_hour_str = now.strftime("%Y-%m-%dT%H:00")
        hourly_times = om["hourly"]["time"]
        try:
            start_idx = hourly_times.index(curr_hour_str)
        except ValueError:
            start_idx = 0

        hourly_html = ""
        for step in (5, 10, 15, 20):
            idx = start_idx + step
            if idx < len(hourly_times):
                h_time = hourly_times[idx].split("T")[1]
                h_temp = round(om["hourly"]["temperature_2m"][idx])
                h_desc = WMO.get(om["hourly"]["weather_code"][idx], "Variabile")
                hourly_html += f"""
                <div class='h-box'>
                    <div class='h-time'>{h_time}</div>
                    <div class='h-temp'>{h_temp}°</div>
                    <div class='h-desc'>{h_desc}</div>
                </div>"""

        # Previsioni per i successivi 3 giorni
        days_html = ""
        for i in range(1, 4):
            dt = datetime.strptime(om["daily"]["time"][i], "%Y-%m-%d")
            g_nome = GIORNI_IT[dt.weekday()]
            d_label = f"{g_nome} {dt.strftime('%d/%m')}"
            desc = WMO.get(om["daily"]["weather_code"][i], "Variabile")
            tmin = round(om["daily"]["temperature_2m_min"][i])
            tmax = round(om["daily"]["temperature_2m_max"][i])
            days_html += f"<div class='day'><b>{d_label}</b><span>{desc}</span><b>{tmin}° / {tmax}°</b></div>"

        html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
body {{ width: 1072px; height: 1448px; margin: 0; padding: 50px 55px; box-sizing: border-box;
       font-family: sans-serif; background: #fff; color: #000; display: flex; flex-direction: column; justify-content: space-between; }}
.top {{ border-bottom: 6px solid #000; padding-bottom: 18px; display: flex; justify-content: space-between; align-items: baseline; }}
.city {{ font-size: 62px; font-weight: bold; }}
.date {{ font-size: 36px; }}
.main {{ text-align: center; margin: 10px 0; }}
.temp {{ font-size: 200px; font-weight: bold; line-height: 1; }}
.desc {{ font-size: 48px; margin-top: 10px; }}
.meta {{ font-size: 32px; margin-top: 16px; }}
.sun {{ font-size: 32px; margin-top: 10px; font-weight: bold; }}
.section-title {{ font-size: 26px; font-weight: bold; text-transform: uppercase; letter-spacing: 2px; margin-bottom: 14px; color: #222; }}
.hourly-wrap {{ border-top: 4px solid #000; padding-top: 20px; }}
.hourly-grid {{ display: flex; justify-content: space-between; gap: 16px; }}
.h-box {{ flex: 1; border: 3px solid #000; border-radius: 12px; padding: 16px 10px; text-align: center; }}
.h-time {{ font-size: 34px; font-weight: bold; border-bottom: 2px solid #888; padding-bottom: 8px; }}
.h-temp {{ font-size: 54px; font-weight: bold; margin: 12px 0 8px 0; }}
.h-desc {{ font-size: 25px; line-height: 1.2; }}
.forecast {{ border-top: 4px solid #000; padding-top: 20px; }}
.day {{ display: flex; justify-content: space-between; font-size: 36px; padding: 18px 0; border-bottom: 2px solid #888; }}
.day:last-child {{ border-bottom: none; }}
.upd {{ font-size: 24px; text-align: right; color: #333; }}
</style></head><body>
  <div class="top">
    <div class="city">SALERNO</div>
    <div class="date">{GIORNI_IT[now.weekday()]} {now.strftime("%d/%m/%Y")}</div>
  </div>
  <div class="main">
    <div class="temp">{temp}°</div>
    <div class="desc">{desc_attuale}</div>
    <div class="meta">Umidità: {hum}% &nbsp;|&nbsp; Vento: {wind} km/h</div>
    <div class="sun">Alba: {alba} &nbsp;|&nbsp; Tramonto: {tramonto}</div>
  </div>
  <div class="hourly-wrap">
    <div class="section-title">Prossime ore (ogni 5h)</div>
    <div class="hourly-grid">{hourly_html}</div>
  </div>
  <div class="forecast">
    <div class="section-title">Prossimi 3 giorni</div>
    {days_html}
  </div>
  <div class="upd">{fonte} • Aggiornato alle {now.strftime("%H:%M")}</div>
</body></html>"""

        with open("page.html", "w", encoding="utf-8") as f:
            f.write(html)

        page = await browser.new_page(viewport={"width": 1072, "height": 1448})
        await page.goto("file://" + os.path.abspath("page.html"))
        await page.screenshot(path="raw.png")
        await browser.close()

    Image.open("raw.png").convert("L").save("weather.png", optimize=True)

asyncio.run(main())
