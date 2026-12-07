"""The built-in 7S, FORS and SCRIM steps.

Layout (labels, sections, note template) is the same data as the "Utgå från …"
starters in :mod:`oden.report_formats`; only the rules a format definition
cannot express live here. A field counts as present when its label is, even
with an empty value.
"""

from __future__ import annotations

import datetime
import logging
import re
from typing import Any

from oden.pipelines.structured_report import (
    StructuredReportContext,
    StructuredReportPipeline,
    resolve_report_datetime,
)
from oden.report_formats import STARTERS, FormatReportPipeline, normalize_format, parse
from oden.tak.scrim import canonical_plate

logger = logging.getLogger(__name__)


class _BuiltinPipeline(FormatReportPipeline):
    required: set[str] = set()
    section_fields: dict[str, set[str]] = {}
    file_prefix = "TNR"
    tnr_field_name = "tnr"

    # The built-ins reject a bad TNR instead of falling back to the arrival time.
    report_tnr = StructuredReportPipeline.report_tnr
    build_report_datetime = StructuredReportPipeline.build_report_datetime

    def __init__(self) -> None:
        # Not super().__init__: name, prefixes and texts are class attributes here.
        self.format = normalize_format(STARTERS[self.name])
        self.header_prefixes = tuple(self.format["headers"])

    def parse_report(self, message_text: str) -> dict[str, Any]:
        if not self.matches_message(message_text):
            raise ValueError(f"Not a {self.report_id_prefix} report")
        parsed = parse(self.format, message_text, self.section_fields)
        values = {**parsed["fields"], **parsed["sections"]}
        self.require(values, self.required)
        return {**values, "_parsed": parsed}

    def require(self, values: dict[str, str], keys: set[str]) -> None:
        missing = sorted(keys - set(values))
        if missing:
            raise ValueError(f"{self.report_id_prefix} report missing required fields: {', '.join(missing)}")

    def warn(self, field: str, value: str, message: str) -> None:
        self.last_warnings.append({"field": field, "value": value, "message": message})
        logger.warning("%s (%r)", message, value)


class SevenSPipeline(_BuiltinPipeline):
    name = "seven_s"
    display_name = "7S RAPPORT-pipeline"
    description = "Parserar strukturerade 7S RAPPORT-meddelanden och sparar dem som separat rapportfil."
    selection_criteria = "Körs när första icke-tomma raden i meddelandet börjar med '7S RAPPORT'."
    report_id_prefix = "7S"
    report_type = "7S-rapport"
    required = {"till", "fran", "tnr", "stund", "stalle", "sagesman"}

    def parse_report(self, message_text: str) -> dict[str, Any]:
        fields = super().parse_report(message_text)
        # Händelse selects the event format; without it the four S fields are needed.
        if not fields.get("handelse"):
            self.require(fields, {"styrka", "slag", "sysselsattning", "symbol"})
        return fields

    def build_report_datetime(self, *, fields: dict[str, Any], reference_dt: datetime.datetime) -> datetime.datetime:
        if not re.fullmatch(r"\d{6}", fields["tnr"]):
            raise ValueError("7S TNR must be DDHHMM")
        return resolve_report_datetime(fields["stund"], reference_dt, field_label="7S Stund")

    def render_report(self, context: StructuredReportContext) -> str:
        sagesman = context.fields["sagesman"].upper()
        if not re.fullmatch(r"[A-E]Q", sagesman):
            self.warn("sagesman", sagesman, "7S Sagesman is non-canonical; writing report anyway")
        return super().render_report(context)


class ForsPipeline(_BuiltinPipeline):
    name = "fors"
    display_name = "FORS-RAPPORT-pipeline"
    description = "Parserar strukturerade FORS-RAPPORT-meddelanden och sparar dem som separat rapportfil."
    selection_criteria = "Körs när första icke-tomma raden i meddelandet börjar med 'FORS-RAPPORT'."
    report_id_prefix = "FORS"
    report_type = "FORS-rapport"
    required = {"till", "fran", "tnr", "forbandets_position", "orientering", "genomford", "pagaende", "planerad"}
    section_fields = {"redogorelse": {"genomford", "pagaende", "planerad"}}


class ScrimPipeline(_BuiltinPipeline):
    """The registration is written as a ``[[PLÅT]]`` link, the same form 7S uses (FORMAT_SPEC §6.6)."""

    name = "scrim"
    display_name = "SCRIM-pipeline"
    description = "Skriver SCRIM-fordonsbeskrivningar som egna noter och länkar registreringsnumret"
    selection_criteria = "Meddelanden som börjar med 'SCRIM RAPPORT'"
    report_id_prefix = "SCRIM"
    report_type = "SCRIM-rapport"
    required = {"tnr", "stund"}

    def parse_report(self, message_text: str) -> dict[str, Any]:
        fields = super().parse_report(message_text)
        # A bare header must not produce an empty note.
        if not any(fields.get(key) for key in ("storlek", "farg", "registrering", "kannetecken", "marke")):
            raise ValueError("SCRIM report has no vehicle description fields")
        return fields

    def build_report_datetime(self, *, fields: dict[str, Any], reference_dt: datetime.datetime) -> datetime.datetime:
        # The observation time, not the TNR: reports are relayed by hand, sometimes much later.
        return resolve_report_datetime(fields["stund"], reference_dt, field_label="Stund")

    def render_report(self, context: StructuredReportContext) -> str:
        plate = context.fields.get("registrering", "")
        if plate and canonical_plate(plate) is None:
            self.warn("registrering", plate, "SCRIM registration is not a usable plate; not linked")
        return super().render_report(context)
