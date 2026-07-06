#!/usr/bin/env python3
"""
Tibber Pulse Watchdog
---------------------
Prueft ueber die Tibber Cloud-API (GraphQL), ob der Pulse noch aktuelle
Verbrauchsdaten liefert. Wenn der letzte Messwert aelter als SCHWELLE ist,
kommt eine Telegram-Nachricht. Sobald wieder Daten fliessen, gibt es eine
Entwarnung. Eine Flag-Datei verhindert Spam bei anhaltendem Ausfall.

Aufruf per Cron, z.B. alle 10 Minuten:
    */10 * * * * /usr/bin/python3 /pfad/tibber_pulse_watchdog.py >> /var/log/tibber_watchdog.log 2>&1

Benoetigt nur die Standard-Bibliothek + requests:
    pip install requests
"""

import json
import os
import sys
from datetime import datetime, timezone

import requests

# ---------------------------------------------------------------------------
# Konfiguration
# ---------------------------------------------------------------------------
TIBBER_TOKEN = os.environ.get("TIBBER_TOKEN", "DEIN_TIBBER_API_TOKEN")
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "123456:ABC-DEF...")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "DEINE_CHAT_ID")

# Ab welchem Datenalter (in Minuten) gilt der Pulse als "still"?
SCHWELLE_MINUTEN = 60

# Flag-Datei, um Alarm-Zustand zwischen den Laeufen zu merken (Anti-Spam)
FLAG_DATEI = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          ".tibber_watchdog_alarm")

TIBBER_API = "https://api.tibber.com/v1-beta/gql"


# ---------------------------------------------------------------------------
# Tibber abfragen: letzten stuendlichen Verbrauchswert holen
# ---------------------------------------------------------------------------
def letzter_messwert():
    """
    Gibt (datetime_utc, kwh) des letzten Verbrauchseintrags zurueck,
    oder wirft eine Exception bei Problemen.
    """
    query = """
    {
      viewer {
        homes {
          consumption(resolution: HOURLY, last: 1) {
            nodes { from to consumption }
          }
        }
      }
    }
    """
    r = requests.post(
        TIBBER_API,
        json={"query": query},
        headers={"Authorization": f"Bearer {TIBBER_TOKEN}"},
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()

    nodes = []
    for home in data["data"]["viewer"]["homes"]:
        c = home.get("consumption")
        if c and c.get("nodes"):
            nodes.extend(c["nodes"])

    if not nodes:
        raise ValueError("Keine Verbrauchsdaten in der API-Antwort.")

    # juengsten Eintrag mit gueltigem Verbrauch nehmen
    nodes = [n for n in nodes if n.get("to")]
    letzter = max(nodes, key=lambda n: n["to"])
    ts = datetime.fromisoformat(letzter["to"])
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc), letzter.get("consumption")


# ---------------------------------------------------------------------------
# Telegram-Nachricht senden
# ---------------------------------------------------------------------------
def telegram(text):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    r = requests.post(
        url,
        json={"chat_id": TELEGRAM_CHAT_ID, "text": text,
              "parse_mode": "HTML", "disable_notification": False},
        timeout=30,
    )
    r.raise_for_status()


# ---------------------------------------------------------------------------
# Flag-Handling (Anti-Spam)
# ---------------------------------------------------------------------------
def alarm_aktiv():
    return os.path.exists(FLAG_DATEI)


def setze_alarm():
    with open(FLAG_DATEI, "w") as f:
        f.write(datetime.now(timezone.utc).isoformat())


def loesche_alarm():
    if os.path.exists(FLAG_DATEI):
        os.remove(FLAG_DATEI)


# ---------------------------------------------------------------------------
# Hauptlogik
# ---------------------------------------------------------------------------
def main():
    jetzt = datetime.now(timezone.utc)

    try:
        ts, kwh = letzter_messwert()
    except Exception as e:
        # API-Fehler nicht sofort als Pulse-Ausfall werten, aber melden,
        # falls noch kein Alarm gesetzt ist.
        print(f"[{jetzt.isoformat()}] API-Fehler: {e}")
        if not alarm_aktiv():
            try:
                telegram(f"⚠️ <b>Tibber-Watchdog</b>\n"
                         f"Konnte die Tibber-API nicht abfragen:\n<code>{e}</code>")
                setze_alarm()
            except Exception as te:
                print(f"Telegram-Fehler: {te}")
        sys.exit(1)

    alter_min = (jetzt - ts).total_seconds() / 60.0
    print(f"[{jetzt.isoformat()}] Letzter Wert: {ts.isoformat()} "
          f"({alter_min:.0f} min alt, {kwh} kWh)")

    if alter_min > SCHWELLE_MINUTEN:
        # Pulse liefert nicht -> Alarm (nur einmal)
        if not alarm_aktiv():
            telegram(
                "🔴 <b>Tibber Pulse liefert keine Daten</b>\n"
                f"Letzter Messwert vor <b>{alter_min:.0f} Minuten</b>\n"
                f"Zeitpunkt: {ts.astimezone().strftime('%d.%m.%Y %H:%M')}"
            )
            setze_alarm()
    else:
        # Alles ok -> ggf. Entwarnung
        if alarm_aktiv():
            telegram(
                "🟢 <b>Tibber Pulse liefert wieder Daten</b>\n"
                f"Aktueller Messwert ist {alter_min:.0f} Minuten alt."
            )
            loesche_alarm()


if __name__ == "__main__":
    main()
