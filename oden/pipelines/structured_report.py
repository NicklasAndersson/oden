"""Shared helpers for structured report pipelines."""

from __future__ import annotations

import asyncio
import datetime
import json
import logging
import os
import re
import unicodedata
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from oden import config as cfg
from oden.app_state import get_app_state
from oden.attachment_handler import save_attachments
from oden.dependency_diagnostics import _get_mgrs_converter
from oden.formatting import format_sender_display, resolve_output_dir
from oden.routing import step_settings

logger = logging.getLogger(__name__)

_SHORT_REPORT_TIME_RE = re.compile(r"^\d{6}$")
_LONG_REPORT_TIME_RE = re.compile(r"^(\d{2})(\d{2})(\d{2})([A-Z])([A-Z]{3})(\d{4})$")
_SWEDISH_MONTHS = {
    "JAN": 1,
    "FEB": 2,
    "MAR": 3,
    "APR": 4,
    "MAJ": 5,
    "JUN": 6,
    "JUL": 7,
    "AUG": 8,
    "SEP": 9,
    "OKT": 10,
    "NOV": 11,
    "DEC": 12,
}


def normalize_label(label: str, aliases: Mapping[str, str] | None = None) -> str:
    text = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode("ascii")
    text = text.strip().lower()
    text = re.sub(r"[^a-z0-9]+", "", text)
    if aliases:
        return aliases.get(text, text)
    return text


def yaml_quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


# A trailing "%% ... %%" block is hidden raw data, never report input — a
# "TNR: ..." line inside it must not override the real field.
def _trailing_comment_span(message_text: str) -> tuple[int, int] | None:
    r"""``(start, end)`` of a trailing ``\n%%\n … \n%%`` block, or None.

    The block ends the text (trailing spaces/tabs and one final newline
    allowed) and opens at the first ``\n%%\n`` before its closing line. Plain
    string search on purpose: message text comes from outside, and the regex
    this replaces (``\n%%\n.*?\n%%[ \t]*$``) could backtrack quadratically.
    """
    end = len(message_text)
    if message_text.endswith("\n"):
        end -= 1
    while end > 0 and message_text[end - 1] in " \t":
        end -= 1
    closing = end - 3
    if closing < 0 or message_text[closing:end] != "\n%%":
        return None
    opening = message_text.find("\n%%\n", 0, closing)
    return (opening, end) if opening >= 0 else None


def strip_trailing_comment(message_text: str) -> str:
    """``message_text`` without its trailing ``%% … %%`` block (unchanged if it has none)."""
    span = _trailing_comment_span(message_text)
    return message_text[: span[0]].rstrip() + "\n" if span else message_text


def iter_nonempty_lines(message_text: str) -> list[str]:
    span = _trailing_comment_span(message_text)
    if span:
        message_text = message_text[: span[0]] + message_text[span[1] :]
    return [line.strip() for line in message_text.splitlines() if line.strip()]


def find_first_matching_line(lines: Sequence[str], matcher: Callable[[str], str]) -> int | None:
    for index, line in enumerate(lines):
        if matcher(line):
            return index
    return None


def is_structured_report_message(message_text: str | None, prefixes: Sequence[str]) -> bool:
    if not message_text:
        return False
    for line in message_text.splitlines():
        stripped = line.strip()
        if stripped:
            return any(stripped.upper().startswith(prefix.upper()) for prefix in prefixes)
    return False


def parse_labeled_fields(
    lines: Sequence[str],
    *,
    required_fields: set[str],
    optional_fields: set[str],
    normalize: Callable[[str], str],
    error_prefix: str,
) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in lines:
        if ":" not in line:
            continue
        label, value = line.split(":", 1)
        key = normalize(label)
        if key in required_fields or key in optional_fields:
            fields[key] = value.strip()

    missing = sorted(required_fields - set(fields.keys()))
    if missing:
        raise ValueError(f"{error_prefix} missing required fields: {', '.join(missing)}")

    return fields


_PLATE_ALPHABET = "ABCDEFGHJKLMNPRSTUWXYZ"
_FULL_PLATE_RE = re.compile(rf"\b([{_PLATE_ALPHABET}]{{3}}[0-9]{{2}}[0-9{_PLATE_ALPHABET}])\b", re.IGNORECASE)
_PARTIAL_PLATE_RE = re.compile(r"\b(?=[A-Z0-9.]*\.)([A-Z.]{3}[0-9.]{2}[0-9A-Z.])\b", re.IGNORECASE)


def _mgrs_to_latlon(mgrs_str: str) -> tuple[float, float] | None:
    converter = _get_mgrs_converter()
    if converter is None:
        return None

    try:
        # "34V CL 3939 8179" (ATAK), "34VCL 39390 81789", tabs/nbsp — any spacing goes
        lat, lon = converter("".join(mgrs_str.split()).upper())
        return float(lat), float(lon)
    except Exception as exc:
        logger.debug("Failed to convert MGRS %r to coordinates: %s", mgrs_str, exc)
        return None


def _extract_location(stalle: str) -> tuple[str, float | None, float | None]:
    """Extract place text and optional decimal coordinates from Ställe.

    ``"<MGRS>, <place>"`` gives place + coordinates; a bare ``"<MGRS>"`` gives
    coordinates with the grid itself as place text.
    """
    if "," not in stalle:
        coords = _mgrs_to_latlon(stalle)
        return (stalle.strip(), *coords) if coords else (stalle.strip(), None, None)

    parts = stalle.split(",", 1)
    mgrs_str = parts[0].strip()
    address = parts[1].strip() if len(parts) > 1 else ""

    coords = _mgrs_to_latlon(mgrs_str)
    if coords is None:
        return stalle.strip(), None, None

    lat, lon = coords
    return address or stalle.strip(), lat, lon


def _link_remaining_plates(text: str) -> str:
    def wrap(match: re.Match[str]) -> str:
        return f"[[{match.group(1).upper()}]]"

    linked_segments: list[str] = []
    for segment in re.split(r"(\[\[[^\]]+\]\])", text):
        if not segment or segment.startswith("[["):
            linked_segments.append(segment)
            continue

        segment = _FULL_PLATE_RE.sub(wrap, segment)
        segment = _PARTIAL_PLATE_RE.sub(wrap, segment)
        linked_segments.append(segment)

    return "".join(linked_segments)


def resolve_report_datetime(
    compact_time: str,
    reference_dt: datetime.datetime,
    *,
    field_label: str,
) -> datetime.datetime:
    if _SHORT_REPORT_TIME_RE.fullmatch(compact_time):
        day = int(compact_time[0:2])
        hour = int(compact_time[2:4])
        minute = int(compact_time[4:6])

        try:
            candidate = reference_dt.replace(day=day, hour=hour, minute=minute, second=0, microsecond=0)
        except ValueError as exc:
            raise ValueError(f"{field_label} is not a valid local date/time") from exc

        if candidate > reference_dt:
            year = reference_dt.year
            month = reference_dt.month - 1
            if month == 0:
                month = 12
                year -= 1
            try:
                candidate = candidate.replace(year=year, month=month)
            except ValueError as exc:
                raise ValueError(f"{field_label} is not a valid local date/time") from exc

        return candidate

    long_match = _LONG_REPORT_TIME_RE.fullmatch(compact_time.upper())
    if not long_match:
        raise ValueError(f"{field_label} must be DDHHMM or DDHHMMZMÅNÅÅÅÅ")

    day = int(long_match.group(1))
    hour = int(long_match.group(2))
    minute = int(long_match.group(3))
    month = _SWEDISH_MONTHS.get(long_match.group(5))
    year = int(long_match.group(6))
    if month is None:
        raise ValueError(f"{field_label} has invalid month abbreviation")

    try:
        return datetime.datetime(year, month, day, hour, minute, tzinfo=reference_dt.tzinfo)
    except ValueError as exc:
        raise ValueError(f"{field_label} is not a valid local date/time") from exc


def build_report_filepath(
    group_title: str | None,
    vault_subdir: str | None,
    tnr_base: str,
    *,
    prefix: str = "TNR",
    create: bool = True,
) -> tuple[str, str]:
    """Resolve a collision-free filepath inside the vault.

    If group split is enabled, files are written under ``VAULT_PATH/<group>/``.
    If *vault_subdir* is set, it is appended beneath that base directory.
    With ``create=False`` (Testruta) the directory is not created.
    """
    # Group, subdir, prefix and TNR all come from message text or settings:
    # whatever they contain, the note must land inside the vault.
    vault_root = os.path.abspath(cfg.VAULT_PATH)
    target_dir = os.path.abspath(resolve_output_dir(group_title, vault_subdir))
    if target_dir != vault_root and not target_dir.startswith(vault_root + os.sep):
        raise ValueError("Rapportens mapp hamnar utanför valvet")
    if create:
        os.makedirs(target_dir, exist_ok=True)

    tnr = tnr_base
    counter = 2
    while True:
        filepath = os.path.abspath(os.path.join(target_dir, f"{prefix}{tnr}.md"))
        if os.path.dirname(filepath) != target_dir or not filepath.startswith(vault_root + os.sep):
            raise ValueError(f"Ogiltigt filnamn för rapporten: {prefix}{tnr}.md")
        if not os.path.exists(filepath):
            return filepath, tnr
        tnr = f"{tnr_base}_{counter}"
        counter += 1


def extract_message_details(envelope: dict[str, Any]) -> tuple[str | None, str | None, str | None, int]:
    dm = envelope.get("dataMessage") or {}
    group_meta = dm.get("groupV2") or dm.get("group") or dm.get("groupInfo") or {}
    timestamp = envelope.get("timestamp") or 0
    return (
        dm.get("message") or dm.get("body"),
        group_meta.get("name") or group_meta.get("title") or group_meta.get("groupName"),
        group_meta.get("id") or group_meta.get("groupId"),
        int(timestamp) if isinstance(timestamp, int | float) else 0,
        dm.get("attachments") or [],
        dm.get("quote") if isinstance(dm.get("quote"), dict) else None,
    )


def _read_frontmatter(filepath: str) -> dict[str, str]:
    try:
        with open(filepath, encoding="utf-8") as handle:
            content = handle.read(4096)
    except OSError:
        return {}

    if not content.startswith("---\n"):
        return {}

    end = content.find("\n---", 4)
    if end == -1:
        return {}

    values: dict[str, str] = {}
    for raw in content[4:end].splitlines():
        if ":" not in raw:
            continue
        key, value = raw.split(":", 1)
        values[key.strip()] = value.strip().strip('"')
    return values


def _append_section(content: str, lines: Sequence[str]) -> str:
    return f"{content.rstrip()}\n\n" + "\n".join(lines) + "\n"


def trailing_obsidian_comment(message_text: str | None) -> str:
    """A trailing ``%% ... %%`` Obsidian comment block in the source message, or ``''``.

    Lets an upstream adapter (e.g. the TAK 8S->7S reshaper) stash raw data that
    Oden must round-trip verbatim into the report file while Obsidian keeps it
    hidden in reading view. The parsers never see it (``iter_nonempty_lines``).
    """
    if not message_text:
        return ""
    span = _trailing_comment_span(message_text)
    return message_text[span[0] : span[1]].strip() if span else ""


@dataclass(frozen=True)
class _PreparedReport:
    filepath: str
    content: str
    attachments: list[dict[str, Any]]
    signal_dt: datetime.datetime
    source_name: str | None
    source_number: str | None


@dataclass(frozen=True)
class StructuredReportContext:
    fields: dict[str, Any]
    raw_tnr: str
    resolved_tnr: str
    report_dt: datetime.datetime
    signal_dt: datetime.datetime
    source_number: str
    source_id: str
    source_name: str | None
    group_title: str
    group_id: str | None
    envelope: dict[str, Any]


def build_base_frontmatter(
    *,
    report_id_prefix: str,
    report_type: str,
    context: StructuredReportContext,
    extra_fields: Sequence[str] | None = None,
) -> list[str]:
    lines = [
        "---",
        f"id: {report_id_prefix}-{uuid.uuid4()}",
        f"typ: {report_type}",
        f"tnr: {yaml_quote(context.resolved_tnr)}",
        f"tidpunkt: {yaml_quote(context.report_dt.strftime('%Y-%m-%dT%H:%M:%S'))}",
        f"signal_tidpunkt: {yaml_quote(context.signal_dt.strftime('%Y-%m-%dT%H:%M:%S'))}",
        f"signal_avsandare_nummer: {yaml_quote(context.source_number)}",
        f"signal_avsandare_id: {yaml_quote(context.source_id)}",
    ]
    if extra_fields:
        lines.extend(extra_fields)
    lines.extend(["---", ""])
    return lines


class StructuredReportPipeline:
    """Common run-loop for pipelines that write one markdown report file."""

    header_prefixes: tuple[str, ...] = ()
    report_id_prefix = "REPORT"
    report_type = "rapport"
    file_prefix = "TNR"
    tnr_field_name = "tnr"
    time_field_label = "TNR"
    #: Subdirectory under VAULT_PATH where reports are written.
    #: ``None`` (the default) means the vault root.
    #: Can be overridden per-pipeline via PIPELINE_SETTINGS[name]["vault_subdir"],
    #: and per branch via the step's config (routing.step_settings).
    vault_subdir: str | None = None
    _last_reply_target: str | None = None

    def matches_message(self, message_text: str | None) -> bool:
        return is_structured_report_message(message_text, self.header_prefixes)

    def _get_app_state(self) -> Any:
        return get_app_state()

    def parse_report(self, message_text: str) -> dict[str, str]:
        raise NotImplementedError

    def build_report_datetime(
        self,
        *,
        fields: dict[str, Any],
        reference_dt: datetime.datetime,
    ) -> datetime.datetime:
        return resolve_report_datetime(
            fields[self.tnr_field_name].strip(),
            reference_dt,
            field_label=f"{self.report_id_prefix} {self.time_field_label}",
        )

    def report_tnr(self, fields: dict[str, Any], reference_dt: datetime.datetime) -> str:
        """The TNR that names the file (``<file_prefix><tnr>.md``)."""
        del reference_dt
        return fields[self.tnr_field_name].strip()

    def render_report(self, context: StructuredReportContext) -> str:
        raise NotImplementedError

    def _resolve_effective_subdir(self) -> str | None:
        # Global settings for this pipeline, overridden by the running branch step's config.
        pipeline_settings = step_settings(self.name, cfg.PIPELINE_SETTINGS)
        configured_subdir = pipeline_settings.get("vault_subdir", self.vault_subdir)
        enabled_override = pipeline_settings.get("vault_subdir_enabled")
        use_subdir = enabled_override if isinstance(enabled_override, bool) else bool(configured_subdir)
        return configured_subdir if use_subdir else None

    def _find_quoted_report_file(
        self,
        *,
        group_title: str,
        quote_timestamp_ms: int,
        effective_vault_subdir: str | None,
    ) -> str | None:
        signal_dt = datetime.datetime.fromtimestamp(quote_timestamp_ms / 1000, tz=cfg.TIMEZONE).strftime(
            "%Y-%m-%dT%H:%M:%S"
        )
        target_dir = resolve_output_dir(group_title, effective_vault_subdir)
        if not os.path.isdir(target_dir):
            return None

        for name in os.listdir(target_dir):
            if not name.endswith(".md"):
                continue
            path = os.path.join(target_dir, name)
            frontmatter = _read_frontmatter(path)
            if frontmatter.get("typ") != self.report_type:
                continue
            if frontmatter.get("signal_tidpunkt") == signal_dt:
                return path
        return None

    async def _try_append_reply_attachments(
        self,
        *,
        attachments: list[dict[str, Any]],
        quote: dict[str, Any] | None,
        group_title: str,
        effective_vault_subdir: str | None,
        signal_dt: datetime.datetime,
        source_name: str | None,
        source_number: str | None,
        message_text: str | None,
    ) -> bool:
        if not quote or not attachments:
            return False

        quote_id = quote.get("id")
        if not isinstance(quote_id, int | float) or quote_id <= 0:
            return False

        target_file = self._find_quoted_report_file(
            group_title=group_title,
            quote_timestamp_ms=int(quote_id),
            effective_vault_subdir=effective_vault_subdir,
        )
        if not target_file:
            return False
        self._last_reply_target = target_file

        attachment_links = await save_attachments(
            attachments,
            os.path.dirname(target_file),
            signal_dt,
            source_name,
            source_number,
        )
        if not attachment_links:
            return False

        sender_display = format_sender_display(source_name, source_number)
        caption = message_text.strip() if message_text and message_text.strip() else None

        lines = [
            "## Svarsbilagor",
            "",
            f"**Tid:** {signal_dt.strftime('%Y-%m-%dT%H:%M:%S')}",
            "",
            f"**Avsändare:** {sender_display}",
            "",
        ]
        if caption:
            lines.extend([f"**Meddelande:** {caption}", ""])
        lines.extend(attachment_links)

        with open(target_file, "a", encoding="utf-8") as handle:
            handle.write("\n\n" + "\n".join(lines) + "\n")

        return True

    async def run(
        self,
        *,
        msg_data: dict[str, Any],
        reader: Any,
        writer: Any,
    ) -> bool:
        del reader, writer
        prepared = await self._prepare(msg_data, dry_run=False)
        if not isinstance(prepared, _PreparedReport):
            return prepared

        content = prepared.content
        if prepared.attachments:
            attachment_links = await save_attachments(
                prepared.attachments,
                os.path.dirname(prepared.filepath),
                prepared.signal_dt,
                prepared.source_name,
                prepared.source_number,
            )
            if attachment_links:
                content = _append_section(content, ["## Bilagor", "", *attachment_links])

        with open(prepared.filepath, "w", encoding="utf-8") as handle:
            handle.write(content)

        # Same wording as the unstructured path in oden.processing, so one grep
        # finds every written report. Without it a 7S file lands silently and the
        # only trace is a counter saying a note was created, somewhere.
        logger.info("WROTE: %s", prepared.filepath)
        self.last_output_file = prepared.filepath

        # Same ✅ / read receipt as the unstructured path, so a correctly parsed
        # report is confirmed to the sender too.
        from oden.processing import _send_reaction, _send_read_receipt

        envelope = msg_data.get("envelope", {})
        msg_ts = envelope.get("timestamp")
        if msg_ts:
            group_id = extract_message_details(envelope)[2]
            asyncio.create_task(_send_reaction(prepared.source_number, msg_ts, group_id))
            asyncio.create_task(_send_read_receipt(prepared.source_number, msg_ts))
        return True

    async def preview(self, msg_data: dict[str, Any]) -> dict[str, Any]:
        """What :meth:`run` would do, without writing, downloading or creating anything."""
        try:
            prepared = await self._prepare(msg_data, dry_run=True)
        except Exception as exc:  # the same errors fail the step in a real run
            return {"handled": False, "failed": True, "reason": str(exc), "warnings": self.last_warnings}
        if not isinstance(prepared, _PreparedReport):
            return {"handled": prepared, "reason": self.last_reason, "warnings": self.last_warnings}
        return {
            "handled": True,
            "reason": self.last_reason,
            "output_file": prepared.filepath,
            "content": prepared.content,
            "attachments": len(prepared.attachments or []),
            "warnings": self.last_warnings,
        }

    async def _prepare(self, msg_data: dict[str, Any], *, dry_run: bool) -> bool | _PreparedReport:
        """Everything up to writing: False (skipped, ``last_reason`` says why),
        True (handled by appending a reply; never in a dry run) or the report to write."""
        self.last_warnings: list[dict[str, str]] = []

        envelope = msg_data.get("envelope", {})
        if not envelope:
            self.last_reason = "Tomt kuvert"
            return False

        if "syncMessage" in envelope and "dataMessage" not in envelope:
            self.last_reason = "Eget utgående meddelande (sync)"
            return False

        message_text, group_title, group_id, timestamp_ms, attachments, quote = extract_message_details(envelope)

        source_name = envelope.get("sourceName")
        source_number = envelope.get("sourceNumber") or envelope.get("source")
        source_name = self._get_app_state().resolve_contact_name(source_number, source_name)

        dt = (
            datetime.datetime.fromtimestamp(timestamp_ms / 1000, tz=cfg.TIMEZONE)
            if timestamp_ms
            else datetime.datetime.now(cfg.TIMEZONE)
        )
        signal_timestamp_ms = envelope.get("serverReceivedTimestamp") or timestamp_ms
        signal_dt = (
            datetime.datetime.fromtimestamp(signal_timestamp_ms / 1000, tz=cfg.TIMEZONE) if signal_timestamp_ms else dt
        )

        resolved_group_title = group_title or "inbox"
        effective_vault_subdir = self._resolve_effective_subdir()

        if dry_run:
            if attachments and quote:
                self.last_reason = "Citerat svar med bilagor – läggs till i den citerade rapporten (testas inte här)"
                return False
        elif await self._try_append_reply_attachments(
            attachments=attachments,
            quote=quote,
            group_title=resolved_group_title,
            effective_vault_subdir=effective_vault_subdir,
            signal_dt=signal_dt,
            source_name=source_name,
            source_number=source_number,
            message_text=message_text,
        ):
            self.last_reason = "Citerat svar med bilagor lades till i den citerade rapporten"
            self.last_output_file = self._last_reply_target
            return True

        if not self.matches_message(message_text):
            self.last_reason = (
                f"Ingen rubrik ”{self.header_prefixes[0]}”" if self.header_prefixes else "Ingen känd rubrik"
            )
            return False

        fields = self.parse_report(message_text or "")

        source_id = envelope.get("sourceUuid")
        if not source_number:
            raise ValueError(f"{self.report_id_prefix} Signal sender number is missing")
        if not source_id:
            raise ValueError(f"{self.report_id_prefix} Signal sender id is missing")

        raw_tnr = self.report_tnr(fields, dt)
        report_dt = self.build_report_datetime(fields=fields, reference_dt=dt)

        filepath, resolved_tnr = build_report_filepath(
            resolved_group_title,
            effective_vault_subdir,
            raw_tnr,
            prefix=self.file_prefix,
            create=not dry_run,
        )

        content = self.render_report(
            StructuredReportContext(
                fields=fields,
                raw_tnr=raw_tnr,
                resolved_tnr=resolved_tnr,
                report_dt=report_dt,
                signal_dt=signal_dt,
                source_number=source_number,
                source_id=source_id,
                source_name=source_name,
                group_title=resolved_group_title,
                group_id=group_id,
                envelope=envelope,
            )
        )

        self.last_reason = f"Rubriken ”{self.header_prefixes[0]}” matchade – sparad som {self.report_id_prefix}-rapport"
        return _PreparedReport(
            filepath=filepath,
            content=content,
            attachments=attachments,
            signal_dt=signal_dt,
            source_name=source_name,
            source_number=source_number,
        )
