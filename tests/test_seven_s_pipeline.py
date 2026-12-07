import asyncio
import datetime
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

from oden import config as cfg
from oden.pipelines.builtin import SevenSPipeline
from oden.pipelines.structured_report import _extract_location

is_7s_message = SevenSPipeline().matches_message
parse_7s_report = SevenSPipeline().parse_report

_TIMESTAMP = int(datetime.datetime(2026, 6, 22, 19, 31, 5, tzinfo=cfg.TIMEZONE).timestamp() * 1000)
_SERVER_RECEIVED_TIMESTAMP = int(datetime.datetime(2026, 6, 22, 19, 31, 9, tzinfo=cfg.TIMEZONE).timestamp() * 1000)


def _make_msg_data(
    *,
    sagesman="AQ",
    stalle="Långkärrsvägen",
    symbol="Svart",
    group="7s-test",
    tnr="221520",
    stund="221520",
    source_id="dd1bac1d-b955-4ac0-9d53-14053c4fe69f",
    sedan="Återgår till bas",
    attachments=None,
    quote=None,
    message_override=None,
):
    sedan_line = f"Sedan: {sedan}\n" if sedan is not None else ""
    message = message_override or (
        f"7S RAPPORT\nTill: TST\nFrån: TS\nTNR: {tnr}\nStund: {stund}\n"
        f"Ställe: {stalle}\nStyrka: 1\nSlag: Vi\nSysselsättning: Patrull\n"
        f"Symbol: {symbol}\nSagesman: {sagesman}\n"
        f"{sedan_line}"
    )
    return {
        "envelope": {
            "sourceName": "Nicklas",
            "sourceNumber": "+46701234567",
            "sourceUuid": source_id,
            "timestamp": _TIMESTAMP,
            "serverReceivedTimestamp": _SERVER_RECEIVED_TIMESTAMP,
            "dataMessage": {
                "message": message,
                "groupV2": {"name": group, "id": "group123"},
                "attachments": attachments or [],
                "quote": quote,
            },
        }
    }


def _make_event_msg_data(
    *,
    handelse="Kajak paddlade till Åland",
    stalle="34VDM 37561 82883",
    symbol=None,
    group="7s-test",
    tnr="260916",
    stund="260915",
    source_id="dd1bac1d-b955-4ac0-9d53-14053c4fe69f",
    sedan="-",
):
    symbol_line = f"Symbol: {symbol}\n" if symbol is not None else ""
    sedan_line = f"Sedan: {sedan}\n" if sedan is not None else ""
    return {
        "envelope": {
            "sourceName": "Nicklas",
            "sourceNumber": "+46701234567",
            "sourceUuid": source_id,
            "timestamp": _TIMESTAMP,
            "serverReceivedTimestamp": _SERVER_RECEIVED_TIMESTAMP,
            "dataMessage": {
                "message": (
                    f"7S RAPPORT\nTill: ASD\nFrån: DRT\nTNR: {tnr}\nStund: {stund}\n"
                    f"Ställe: {stalle}\nHändelse: {handelse}\n"
                    f"{symbol_line}Sagesman: IUW 678\n"
                    f"{sedan_line}"
                ),
                "groupV2": {"name": group, "id": "group123"},
            },
        }
    }


class TestSevenSPipelineHelpers(unittest.TestCase):
    def test_is_7s_message_true(self):
        self.assertTrue(is_7s_message("7S RAPPORT\nTill: A"))

    def test_is_7s_message_false(self):
        self.assertFalse(is_7s_message("Lagesrapport\nTill: A"))

    def test_parse_7s_report_extracts_fields(self):
        text = (
            "7S RAPPORT\n"
            "Till: TILL_NAMN\n"
            "Från: FRAN_NAMN\n"
            "TNR: 220932\n"
            "Stund: 220930\n"
            "Ställe: 33VXF 56007 96107\n"
            "Styrka: 2\n"
            "Slag: Personbil\n"
            "Sysselsättning: Spanar\n"
            "Symbol: Svart\n"
            "Sagesman: AQ\n"
            "Sedan: Fortsätter spaning\n"
        )

        fields = parse_7s_report(text)

        self.assertEqual(fields["till"], "TILL_NAMN")
        self.assertEqual(fields["fran"], "FRAN_NAMN")
        self.assertEqual(fields["tnr"], "220932")
        self.assertEqual(fields["stund"], "220930")
        self.assertEqual(fields["stalle"], "33VXF 56007 96107")
        self.assertEqual(fields["sedan"], "Fortsätter spaning")

    def test_parse_7s_report_allows_missing_optional_sedan(self):
        text = (
            "7S RAPPORT\n"
            "Till: TILL_NAMN\n"
            "Från: FRAN_NAMN\n"
            "TNR: 220932\n"
            "Stund: 220930\n"
            "Ställe: 33VXF 56007 96107\n"
            "Styrka: 2\n"
            "Slag: Personbil\n"
            "Sysselsättning: Spanar\n"
            "Symbol: Svart\n"
            "Sagesman: AQ\n"
        )

        fields = parse_7s_report(text)

        self.assertNotIn("sedan", fields)

    def test_parse_7s_report_supports_event_format(self):
        text = (
            "7S RAPPORT\n"
            "Till: ASD\n"
            "Från: DRT\n"
            "TNR: 260916\n"
            "Stund: 260915\n"
            "Ställe: 34VDM 37561 82883\n"
            "Händelse: Kajak paddlade till Åland\n"
            "Sagesman: IUW 678\n"
            "Sedan: -\n"
        )

        fields = parse_7s_report(text)

        self.assertEqual(fields["tnr"], "260916")
        self.assertEqual(fields["stund"], "260915")
        self.assertEqual(fields["handelse"], "Kajak paddlade till Åland")
        self.assertEqual(fields["sagesman"], "IUW 678")

    def test_empty_handelse_without_the_four_s_fields_is_refused(self):
        text = "7S RAPPORT\nTill: A\nFrån: B\nTNR: 220932\nStund: 220930\nStälle: x\nHändelse:\nSagesman: AQ\n"
        with self.assertRaisesRegex(ValueError, "slag, styrka"):
            parse_7s_report(text)

    def test_parse_7s_report_missing_required_raises(self):
        text = "7S RAPPORT\nTill: A\n"
        with self.assertRaises(ValueError):
            parse_7s_report(text)

    def test_extract_location_accepts_bare_mgrs_with_any_spacing(self):
        expected = _extract_location("34VCM7934926095, x")[1:]
        self.assertIsNotNone(expected[0])
        for stalle in ("34VCM7934926095", "34V CM 79349 26095", "34vcm 79349\t26095", "34VCM 79349 26095, "):
            plats, lat, lon = _extract_location(stalle)
            self.assertEqual((lat, lon), expected, stalle)
            self.assertEqual(plats, stalle.strip())
        self.assertEqual(_extract_location("Långkärrsvägen 3"), ("Långkärrsvägen 3", None, None))

    @patch("oden.pipelines.structured_report._mgrs_to_latlon", return_value=None)
    def test_extract_location_keeps_full_stalle_when_mgrs_unavailable(self, _mock_mgrs_to_latlon):
        stalle = "34VCM 79349 26095, Långkärrsvägen"
        plats, lat, lon = _extract_location(stalle)

        self.assertEqual(plats, stalle)
        self.assertIsNone(lat)
        self.assertIsNone(lon)


class TestSevenSPipelineRun(unittest.IsolatedAsyncioTestCase):
    @patch("oden.pipelines.structured_report.get_app_state")
    async def test_run_handles_7s_and_writes_spec_file(self, mock_get_app_state):
        app_state = Mock()
        app_state.resolve_contact_name.return_value = "Nicklas"
        mock_get_app_state.return_value = app_state

        with (
            tempfile.TemporaryDirectory() as tmpdir,
            patch("oden.config.VAULT_PATH", tmpdir),
            patch("oden.config.GROUP_SPLIT_ENABLED", False),
        ):
            pipeline = SevenSPipeline()
            msg_data = _make_msg_data(
                stalle="34VCM 79349 26095, Långkärrsvägen",
                symbol="ABC123 och logotyp-fragment DGE",
            )

            handled = await pipeline.run(
                msg_data=msg_data,
                reader=AsyncMock(),
                writer=AsyncMock(),
            )

            self.assertTrue(handled)
            output_path = Path(tmpdir) / "TNR221520.md"
            self.assertTrue(output_path.exists())
            content = output_path.read_text(encoding="utf-8")

        self.assertIn("typ: 7S-rapport", content)
        self.assertIn('tnr: "221520"', content)
        self.assertIn('tidpunkt: "2026-06-22T15:20:00"', content)
        self.assertIn('signal_tidpunkt: "2026-06-22T19:31:09"', content)
        self.assertIn('signal_avsandare_nummer: "+46701234567"', content)
        self.assertIn('signal_avsandare_id: "dd1bac1d-b955-4ac0-9d53-14053c4fe69f"', content)
        self.assertIn('plats: "Långkärrsvägen"', content)
        # Sista decimalen varierar mellan mgrs-/proj-versioner
        self.assertRegex(content, r"lat: 59\.7551[34]\n")
        self.assertRegex(content, r"lon: 18\.8525[34]\n")
        self.assertRegex(content, r'location: "59\.7551[34],18\.8525[34]"')
        self.assertIn("sagesman: AQ", content)
        self.assertIn("**TNR:** 221520", content)
        self.assertIn("**Stund:** 221520", content)
        self.assertIn("**Ställe:** 34VCM 79349 26095, Långkärrsvägen", content)
        self.assertIn("**Symbol:** [[ABC123]] och logotyp-fragment DGE", content)
        self.assertIn("**Sedan:** Återgår till bas", content)
        self.assertNotIn("# 7S RAPPORT", content)
        self.assertNotIn("## Metadata", content)

    @patch("oden.pipelines.structured_report.get_app_state")
    async def test_run_logs_where_it_wrote_the_report(self, mock_get_app_state):
        """A report that lands silently is a report nobody can find."""
        app_state = Mock()
        app_state.resolve_contact_name.return_value = "Nicklas"
        mock_get_app_state.return_value = app_state

        with (
            tempfile.TemporaryDirectory() as tmpdir,
            patch("oden.config.VAULT_PATH", tmpdir),
            patch("oden.config.GROUP_SPLIT_ENABLED", False),
            self.assertLogs("oden.pipelines.structured_report", level="INFO") as logs,
        ):
            handled = await SevenSPipeline().run(
                msg_data=_make_msg_data(stalle="34VCM 79349 26095, Långkärrsvägen"),
                reader=AsyncMock(),
                writer=AsyncMock(),
            )
            self.assertTrue(handled)
            written = str(Path(tmpdir) / "TNR221520.md")

        # Same wording as the unstructured path, so one grep finds both.
        self.assertTrue(
            any(f"WROTE: {written}" in line for line in logs.output),
            f"sökvägen loggades inte: {logs.output}",
        )

    @patch("oden.pipelines.structured_report.get_app_state")
    async def test_run_sends_reaction_and_read_receipt(self, mock_get_app_state):
        app_state = Mock()
        app_state.resolve_contact_name.return_value = "Nicklas"
        mock_get_app_state.return_value = app_state

        with (
            tempfile.TemporaryDirectory() as tmpdir,
            patch("oden.config.VAULT_PATH", tmpdir),
            patch("oden.config.GROUP_SPLIT_ENABLED", False),
            patch("oden.processing._send_reaction", new_callable=AsyncMock) as react,
            patch("oden.processing._send_read_receipt", new_callable=AsyncMock) as receipt,
        ):
            handled = await SevenSPipeline().run(msg_data=_make_msg_data(), reader=AsyncMock(), writer=AsyncMock())
            await asyncio.sleep(0)  # let the fire-and-forget tasks run

        self.assertTrue(handled)
        react.assert_awaited_once_with("+46701234567", _TIMESTAMP, "group123")
        receipt.assert_awaited_once_with("+46701234567", _TIMESTAMP)

    @patch("oden.pipelines.structured_report.get_app_state")
    async def test_run_supports_event_format_with_optional_symbol(self, mock_get_app_state):
        app_state = Mock()
        app_state.resolve_contact_name.return_value = "Nicklas"
        mock_get_app_state.return_value = app_state

        with (
            tempfile.TemporaryDirectory() as tmpdir,
            patch("oden.config.VAULT_PATH", tmpdir),
            patch("oden.config.GROUP_SPLIT_ENABLED", False),
        ):
            pipeline = SevenSPipeline()
            handled = await pipeline.run(
                msg_data=_make_event_msg_data(symbol="Regnbågsfärgad"),
                reader=AsyncMock(),
                writer=AsyncMock(),
            )

            self.assertTrue(handled)
            output_path = Path(tmpdir) / "TNR260916.md"
            self.assertTrue(output_path.exists())
            content = output_path.read_text(encoding="utf-8")

        self.assertIn("**Händelse:** Kajak paddlade till Åland", content)
        self.assertIn("**Symbol:** Regnbågsfärgad", content)
        self.assertNotIn("**Styrka:**", content)
        self.assertNotIn("**Slag:**", content)
        self.assertNotIn("**Sysselsättning:**", content)

    @patch("oden.pipelines.structured_report.get_app_state")
    async def test_run_supports_event_format_without_symbol(self, mock_get_app_state):
        app_state = Mock()
        app_state.resolve_contact_name.return_value = "Nicklas"
        mock_get_app_state.return_value = app_state

        with (
            tempfile.TemporaryDirectory() as tmpdir,
            patch("oden.config.VAULT_PATH", tmpdir),
            patch("oden.config.GROUP_SPLIT_ENABLED", False),
        ):
            pipeline = SevenSPipeline()
            handled = await pipeline.run(
                msg_data=_make_event_msg_data(
                    symbol=None,
                    handelse=(
                        "Såg en fyrmanna ribbåt kör in i en liten vik två personer på båten "
                        "mörkt klädda inga lampor tända på båten tyst motor"
                    ),
                    stalle="33VXF 66651 79308, Strandbacken, Höglandet, Stockholm",
                    tnr="260838",
                    stund="260836",
                ),
                reader=AsyncMock(),
                writer=AsyncMock(),
            )

            self.assertTrue(handled)
            output_path = Path(tmpdir) / "TNR260838.md"
            self.assertTrue(output_path.exists())
            content = output_path.read_text(encoding="utf-8")

        self.assertIn("**Händelse:** Såg en fyrmanna ribbåt kör in i en liten vik två personer på båten", content)
        self.assertIn("**Ställe:** 33VXF 66651 79308, Strandbacken, Höglandet, Stockholm", content)
        self.assertNotIn("**Symbol:**", content)

    @patch("oden.pipelines.structured_report.get_app_state")
    @patch("oden.pipelines.structured_report._mgrs_to_latlon", return_value=None)
    async def test_run_keeps_full_stalle_and_omits_coordinates_when_mgrs_unavailable(
        self,
        _mock_mgrs_to_latlon,
        mock_get_app_state,
    ):
        app_state = Mock()
        app_state.resolve_contact_name.return_value = "Nicklas"
        mock_get_app_state.return_value = app_state

        with (
            tempfile.TemporaryDirectory() as tmpdir,
            patch("oden.config.VAULT_PATH", tmpdir),
            patch("oden.config.GROUP_SPLIT_ENABLED", False),
        ):
            pipeline = SevenSPipeline()
            msg_data = _make_msg_data(stalle="34VCM 79349 26095, Långkärrsvägen")

            handled = await pipeline.run(
                msg_data=msg_data,
                reader=AsyncMock(),
                writer=AsyncMock(),
            )

            self.assertTrue(handled)
            output_path = Path(tmpdir) / "TNR221520.md"
            self.assertTrue(output_path.exists())
            content = output_path.read_text(encoding="utf-8")

        self.assertIn('plats: "34VCM 79349 26095, Långkärrsvägen"', content)
        self.assertNotIn("lat:", content)
        self.assertNotIn("lon:", content)
        self.assertNotIn("location:", content)

    @patch("oden.pipelines.structured_report.get_app_state")
    async def test_run_adds_collision_suffix_to_filename_and_tnr(self, mock_get_app_state):
        app_state = Mock()
        app_state.resolve_contact_name.return_value = "Nicklas"
        mock_get_app_state.return_value = app_state

        with (
            tempfile.TemporaryDirectory() as tmpdir,
            patch("oden.config.VAULT_PATH", tmpdir),
            patch("oden.config.GROUP_SPLIT_ENABLED", False),
        ):
            group_dir = Path(tmpdir)
            (group_dir / "TNR221520.md").write_text("existing\n", encoding="utf-8")

            pipeline = SevenSPipeline()
            handled = await pipeline.run(
                msg_data=_make_msg_data(),
                reader=AsyncMock(),
                writer=AsyncMock(),
            )

            self.assertTrue(handled)
            output_path = group_dir / "TNR221520_2.md"
            self.assertTrue(output_path.exists())
            content = output_path.read_text(encoding="utf-8")

        self.assertIn('tnr: "221520_2"', content)
        self.assertIn("**TNR:** 221520_2", content)

    @patch("oden.pipelines.structured_report.get_app_state")
    async def test_run_respects_vault_subdir_setting(self, mock_get_app_state):
        app_state = Mock()
        app_state.resolve_contact_name.return_value = "Nicklas"
        mock_get_app_state.return_value = app_state

        with (
            tempfile.TemporaryDirectory() as tmpdir,
            patch("oden.config.VAULT_PATH", tmpdir),
            patch("oden.config.GROUP_SPLIT_ENABLED", True),
            patch("oden.config.PIPELINE_SETTINGS", {"seven_s": {"vault_subdir": "spaningsrapporter"}}),
        ):
            pipeline = SevenSPipeline()
            handled = await pipeline.run(
                msg_data=_make_msg_data(),
                reader=AsyncMock(),
                writer=AsyncMock(),
            )

            self.assertTrue(handled)
            output_path = Path(tmpdir) / "7s-test" / "spaningsrapporter" / "TNR221520.md"
            self.assertTrue(output_path.exists())

    async def test_run_skips_non_7s(self):
        pipeline = SevenSPipeline()
        msg_data = {
            "envelope": {
                "sourceName": "Nicklas",
                "sourceNumber": "+46701234567",
                "timestamp": 1765890600000,
                "dataMessage": {
                    "message": "Vanligt meddelande",
                    "groupV2": {"name": "test", "id": "group123"},
                },
            }
        }

        handled = await pipeline.run(
            msg_data=msg_data,
            reader=AsyncMock(),
            writer=AsyncMock(),
        )

        self.assertFalse(handled)

    @patch("oden.pipelines.structured_report.get_app_state")
    async def test_run_allows_distinct_tnr_and_stund(self, mock_get_app_state):
        app_state = Mock()
        app_state.resolve_contact_name.return_value = "Nicklas"
        mock_get_app_state.return_value = app_state

        with (
            tempfile.TemporaryDirectory() as tmpdir,
            patch("oden.config.VAULT_PATH", tmpdir),
            patch("oden.config.GROUP_SPLIT_ENABLED", False),
        ):
            pipeline = SevenSPipeline()
            handled = await pipeline.run(
                msg_data=_make_msg_data(tnr="221035", stund="221034"),
                reader=AsyncMock(),
                writer=AsyncMock(),
            )

            self.assertTrue(handled)
            output_path = Path(tmpdir) / "TNR221035.md"
            self.assertTrue(output_path.exists())
            content = output_path.read_text(encoding="utf-8")

        self.assertIn('tnr: "221035"', content)
        self.assertIn("**TNR:** 221035", content)
        self.assertIn('tidpunkt: "2026-06-22T10:34:00"', content)
        self.assertIn('signal_tidpunkt: "2026-06-22T19:31:09"', content)
        self.assertIn("**Stund:** 221034", content)

    @patch("oden.pipelines.structured_report.get_app_state")
    async def test_run_warns_but_writes_invalid_sagesman(self, mock_get_app_state):
        app_state = Mock()
        app_state.resolve_contact_name.return_value = "Nicklas"
        mock_get_app_state.return_value = app_state

        with (
            tempfile.TemporaryDirectory() as tmpdir,
            patch("oden.config.VAULT_PATH", tmpdir),
            patch("oden.config.GROUP_SPLIT_ENABLED", False),
        ):
            pipeline = SevenSPipeline()
            with self.assertLogs("oden.pipelines.builtin", level="WARNING") as captured_logs:
                handled = await pipeline.run(
                    msg_data=_make_msg_data(sagesman="2A GRUPP"),
                    reader=AsyncMock(),
                    writer=AsyncMock(),
                )

            self.assertTrue(handled)
            output_path = Path(tmpdir) / "TNR221520.md"
            self.assertTrue(output_path.exists())
            content = output_path.read_text(encoding="utf-8")

        self.assertIn("non-canonical", "\n".join(captured_logs.output))
        self.assertIn("sagesman: 2A GRUPP", content)
        self.assertIn("**Sagesman:** 2A GRUPP", content)

    @patch("oden.pipelines.structured_report.save_attachments", new_callable=AsyncMock)
    @patch("oden.pipelines.structured_report.get_app_state")
    async def test_run_includes_attachment_links_for_7s_message(self, mock_get_app_state, mock_save_attachments):
        app_state = Mock()
        app_state.resolve_contact_name.return_value = "Nicklas"
        mock_get_app_state.return_value = app_state
        mock_save_attachments.return_value = ["![[attachments/bild-1.jpg]]"]

        with (
            tempfile.TemporaryDirectory() as tmpdir,
            patch("oden.config.VAULT_PATH", tmpdir),
            patch("oden.config.GROUP_SPLIT_ENABLED", False),
        ):
            pipeline = SevenSPipeline()
            handled = await pipeline.run(
                msg_data=_make_msg_data(attachments=[{"id": "att-1", "filename": "bild-1.jpg"}]),
                reader=AsyncMock(),
                writer=AsyncMock(),
            )

            self.assertTrue(handled)
            output_path = Path(tmpdir) / "TNR221520.md"
            self.assertTrue(output_path.exists())
            content = output_path.read_text(encoding="utf-8")

        self.assertIn("## Bilagor", content)
        self.assertIn("![[attachments/bild-1.jpg]]", content)

    @patch("oden.pipelines.structured_report.save_attachments", new_callable=AsyncMock)
    @patch("oden.pipelines.structured_report.get_app_state")
    async def test_run_appends_reply_attachments_to_quoted_report(self, mock_get_app_state, mock_save_attachments):
        app_state = Mock()
        app_state.resolve_contact_name.return_value = "Nicklas"
        mock_get_app_state.return_value = app_state
        mock_save_attachments.return_value = ["![[attachments/svar-bild.jpg]]"]

        with (
            tempfile.TemporaryDirectory() as tmpdir,
            patch("oden.config.VAULT_PATH", tmpdir),
            patch("oden.config.GROUP_SPLIT_ENABLED", False),
        ):
            target_path = Path(tmpdir) / "TNR221520.md"
            target_path.write_text(
                '---\ntyp: 7S-rapport\nsignal_tidpunkt: "2026-06-22T19:31:05"\n---\n\nBefintlig rapport\n',
                encoding="utf-8",
            )

            pipeline = SevenSPipeline()
            handled = await pipeline.run(
                msg_data=_make_msg_data(
                    attachments=[{"id": "att-2", "filename": "svar-bild.jpg"}],
                    quote={"id": _TIMESTAMP},
                    message_override="Bildbevis från platsen",
                ),
                reader=AsyncMock(),
                writer=AsyncMock(),
            )

            self.assertTrue(handled)
            content = target_path.read_text(encoding="utf-8")

        self.assertIn("## Svarsbilagor", content)
        self.assertIn("**Meddelande:** Bildbevis från platsen", content)
        self.assertIn("![[attachments/svar-bild.jpg]]", content)

    @patch("oden.pipelines.structured_report.get_app_state")
    async def test_run_omits_optional_sedan_when_missing(self, mock_get_app_state):
        app_state = Mock()
        app_state.resolve_contact_name.return_value = "Nicklas"
        mock_get_app_state.return_value = app_state

        with (
            tempfile.TemporaryDirectory() as tmpdir,
            patch("oden.config.VAULT_PATH", tmpdir),
            patch("oden.config.GROUP_SPLIT_ENABLED", False),
        ):
            pipeline = SevenSPipeline()
            handled = await pipeline.run(
                msg_data=_make_msg_data(sedan=None),
                reader=AsyncMock(),
                writer=AsyncMock(),
            )

            self.assertTrue(handled)
            output_path = Path(tmpdir) / "TNR221520.md"
            self.assertTrue(output_path.exists())
            content = output_path.read_text(encoding="utf-8")

        self.assertNotIn("**Sedan:**", content)
