"""Local SQLite storage for timestamped JBD BMS history packets."""
from __future__ import annotations

import json
import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from homeassistant.core import HomeAssistant, Event, callback
from homeassistant.const import EVENT_STATE_CHANGED

_LOGGER = logging.getLogger(__name__)
DOMAIN = "jbd_bms_history"
DB_FILE = "jbd_bms_history.db"
SCALES = [1, 100, 100, 10, 10, 10, 10, 1, 1000, 1000,
          1000, 1000, 1, 1, 10, 10, 1000, 1000, 1000, 1000]
NAMES = ["cell_count", "voltage", "current", "power", "soc",
         "nominal_capacity", "remaining_capacity", "cycles",
         "average_cell_voltage", "min_cell_voltage", "max_cell_voltage",
         "cell_voltage_delta", "min_cell_number", "max_cell_number",
         "temperature_1", "temperature_2", "cell_1_voltage",
         "cell_2_voltage", "cell_3_voltage", "cell_4_voltage"]


def _init_db(path: str) -> None:
    with sqlite3.connect(path) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS measurements (
            epoch INTEGER PRIMARY KEY,
            received_at TEXT NOT NULL,
            payload TEXT NOT NULL
        )""")
        db.commit()


def _save_record(path: str, epoch: int, payload: str) -> bool:
    with sqlite3.connect(path) as db:
        cur = db.execute(
            "INSERT OR IGNORE INTO measurements(epoch, received_at, payload) VALUES (?, ?, ?)",
            (epoch, datetime.now(timezone.utc).isoformat(), payload),
        )
        db.commit()
        return cur.rowcount == 1


def _read_records(path: str) -> tuple[int, list[dict]]:
    with sqlite3.connect(path) as db:
        count = db.execute("SELECT COUNT(*) FROM measurements").fetchone()[0]
        rows = db.execute(
            "SELECT epoch, payload FROM measurements ORDER BY epoch DESC LIMIT 12"
        ).fetchall()
    result = []
    for epoch, payload in reversed(rows):
        try:
            raw = json.loads(payload)["raw"]
            values = {
                name: None if int(value) == -32768 else int(value) / scale
                for name, value, scale in zip(NAMES, raw, SCALES)
            }
            result.append({
                "epoch": epoch,
                "measured_at": datetime.fromtimestamp(epoch, timezone.utc).isoformat(),
                **values,
            })
        except (ValueError, TypeError, KeyError, json.JSONDecodeError):
            _LOGGER.exception("Ungültiger gespeicherter JBD-Datensatz: %s", epoch)
    return count, result


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up timestamp-preserving JBD history storage."""
    path = str(Path(hass.config.config_dir) / DB_FILE)
    await hass.async_add_executor_job(_init_db, path)

    async def refresh_sensor() -> None:
        count, records = await hass.async_add_executor_job(_read_records, path)
        latest = records[-1] if records else {}
        hass.states.async_set(
            "sensor.jbd_bms_historische_messungen",
            str(count),
            {
                "friendly_name": "JBD BMS historische Messungen",
                "icon": "mdi:database-clock",
                "latest_measurement": latest,
                "records": records,
                "database": DB_FILE,
            },
        )

    await refresh_sensor()

    @callback
    def state_changed(event: Event) -> None:
        new_state = event.data.get("new_state")
        if new_state is None:
            return
        try:
            data = json.loads(new_state.state)
            epoch = int(data["epoch"])
            raw = data["raw"]
            if epoch < 1700000000 or len(raw) != 20:
                return
            normalized = json.dumps({"epoch": epoch, "raw": raw}, separators=(",", ":"))
        except (ValueError, TypeError, KeyError, json.JSONDecodeError):
            return

        async def persist() -> None:
            inserted = await hass.async_add_executor_job(
                _save_record, path, epoch, normalized
            )
            if inserted:
                _LOGGER.info("JBD-Messsatz mit Originalzeit %s gespeichert", epoch)
                await refresh_sensor()

        hass.async_create_task(persist())

    hass.bus.async_listen(EVENT_STATE_CHANGED, state_changed)
    _LOGGER.info("JBD-Messwertdatenbank bereit: %s", path)
    return True
