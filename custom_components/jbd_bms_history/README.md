# JBD BMS Messwertspeicher

Die Integration speichert vom ESPHome-Empfänger übergebene historische JBD-Datensätze lokal in `jbd_bms_history.db`. Der Unix-Zeitstempel aus der DS3231-RTC ist der Primärschlüssel und bleibt der Messzeitpunkt. Wiederholte Übertragungen desselben Datensatzes erzeugen keine Duplikate.

## Installation

1. Den Ordner `custom_components/jbd_bms_history` nach `/config/custom_components/jbd_bms_history/` kopieren.
2. In `configuration.yaml` ergänzen:

```yaml
jbd_bms_history:
```

3. Home Assistant neu starten.
4. Den aktualisierten ESPHome-Empfänger kompilieren und flashen.

Die Integration stellt `sensor.jbd_bms_historische_messungen` bereit. Das Attribut `records` enthält die letzten 12 Messsätze mit originalem Messzeitpunkt. Alle empfangenen Datensätze bleiben in der lokalen SQLite-Datei erhalten.

## Funkereignis

Der Empfänger veröffentlicht vollständige historische Datensätze als JSON-Zustand einer internen ESPHome-Textsensor-Entität. Die Integration erkennt dieses JSON automatisch; eine feste Entity-ID ist nicht erforderlich.
