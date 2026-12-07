"""TAK publish pipeline — pushes positioned reports to a TAK Server as CoT markers.

Non-consuming: it always returns ``False`` so the normal report pipelines still
run. Opt-in: the orchestrator only adds it when the TAK bridge is up *and*
``publish_reports`` is on — Oden collects by default and writes nothing to TAK.

Phase 2 handles 7S reports (the only report type that carries a position).
"""

from __future__ import annotations

import datetime as dt
import logging
from typing import Any

from oden.pipelines.builtin import SevenSPipeline
from oden.pipelines.structured_report import _extract_location, extract_message_details
from oden.tak.bridge import get_tak_bridge
from oden.tak.cot import Report, report_to_cot

logger = logging.getLogger(__name__)


def _coords_from_stalle(stalle: str) -> tuple[float, float] | None:
    _plats, lat, lon = _extract_location(stalle)
    return (lat, lon) if lat is not None and lon is not None else None


class TakPublishPipeline:
    name = "tak_publish"
    display_name = "TAK-publicering"
    description = "Skickar positionsförsedda rapporter till TAK Server som CoT-markörer. Konsumerar inte meddelandet."
    selection_criteria = (
        "Sidoeffekt, avstängd som standard: körs först bara när ”Publicera 7S-rapporter” är påslaget i "
        "TAK-fliken. Publicerar då 7S-rapporter med koordinater."
    )

    def __init__(self) -> None:
        self._seven_s = SevenSPipeline()

    async def run(self, *, msg_data: dict[str, Any], reader: Any, writer: Any) -> bool:
        del reader, writer
        self.last_warnings: list[dict[str, str]] = []

        bridge = get_tak_bridge()
        if bridge is None or not bridge.is_running:
            self.last_reason = "TAK-bryggan är inte igång"
            return False

        envelope = msg_data.get("envelope", {}) or {}
        if envelope.get("_source") == "tak":
            self.last_reason = "Kom från TAK – skickas inte tillbaka (ekoskydd)"
            return False  # eko-skydd: skicka inte tillbaka det vi tog emot från TAK

        message_text, _group, _gid, ts_ms, _att, _quote = extract_message_details(envelope)
        if not self._seven_s.matches_message(message_text):
            self.last_reason = "Inte en 7S – bara 7S publiceras till TAK"
            return False

        try:
            await self._publish_7s(bridge, message_text or "", ts_ms)
        except Exception as exc:
            logger.warning("tak_publish: kunde inte publicera 7S till TAK: %r", exc)
            self.last_warnings.append(
                {"field": "tak", "value": "", "message": f"TAK-publicering misslyckades: {exc!r}"}
            )
        return False

    async def _publish_7s(self, bridge: Any, message_text: str, ts_ms: int) -> None:
        fields = self._seven_s.parse_report(message_text)
        coords = _coords_from_stalle(fields["stalle"])
        if coords is None:
            self.last_warnings.append(
                {
                    "field": "stalle",
                    "value": fields["stalle"],
                    "message": "Ingen koordinat i Ställe — hoppar TAK-markör",
                }
            )
            return

        lat, lon = coords
        now = dt.datetime.now(dt.timezone.utc)
        # start = the report's own time, but never in the future (sender clock skew)
        start = min(dt.datetime.fromtimestamp(ts_ms / 1000, tz=dt.timezone.utc), now) if ts_ms else now

        cot = report_to_cot(
            Report(
                report_type="7S",
                tnr=fields["tnr"].strip(),
                lat=lat,
                lon=lon,
                event_time=now,
                start_time=start,
                remarks=message_text.strip(),
            ),
            stale_seconds=bridge.stale_seconds,
            archive=bridge.archive,
            callsign=str(bridge.settings.get("callsign") or ""),
        )
        published = await bridge.publish(cot)
        if published:
            logger.info("tak_publish: skickade 7S TNR %s till TAK", fields["tnr"].strip())
            self.last_side_effect = f"7S TNR {fields['tnr'].strip()} publicerad till TAK som CoT-markör"
        else:
            self.last_reason = "TAK-bryggan tog inte emot markören"
