"""Tests for the helper scripts. Standard library only; synthetic data only.

Run from the repo root:  python3 -m unittest discover -s tests -v
"""
import contextlib
import copy
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "spain-hqp-bluecard-renewal"
sys.path.insert(0, str(SKILL / "scripts"))

import check_case  # noqa: E402
import pdf_probe  # noqa: E402
import renewal_window  # noqa: E402

EXAMPLE = SKILL / "assets" / "example-intake-synthetic.json"
TEMPLATE = SKILL / "assets" / "intake-template.json"
FLAWED = SKILL / "evals" / "catches-planted-errors" / "files" / "intake-flawed.json"
TODAY = "2027-01-05"


def call(main, argv):
    """Run a script's main(); return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = main(argv)
    return rc, out.getvalue(), err.getvalue()


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


class CheckCaseBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def run_data(self, data, *extra):
        """Write data to a temp file and run check_case --json. Returns (rc, payload or None, stderr)."""
        path = Path(self.tmp.name) / "intake.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        rc, out, err = call(check_case.main, [str(path), "--json", "--today", TODAY, *extra])
        return rc, (json.loads(out) if out.strip() else None), err

    def messages(self, payload, severity=None, label=None):
        found = []
        for app in payload["applications"]:
            if label and app["label"] != label:
                continue
            found += [f["message"] for f in app["findings"] if severity in (None, f["severity"])]
        return found

    def example(self):
        return copy.deepcopy(load(EXAMPLE))

    def titular(self, data=None):
        return (data or self.example())["applications"][0]

    def assertAny(self, items, fragment):
        self.assertTrue(any(fragment in m for m in items), f"{fragment!r} not found in {items}")


class CheckCaseFiles(CheckCaseBase):
    def test_example_is_clean(self):
        rc, out, _ = call(check_case.main, [str(EXAMPLE), "--today", TODAY])
        self.assertEqual(rc, 0)
        self.assertNotIn("[BLOCKER]", out)
        self.assertNotIn("[WARN]", out)

    def test_flawed_intake_reports_planted_errors(self):
        rc, payload, _ = self.run_data(load(FLAWED))
        self.assertEqual(rc, 1)
        self.assertEqual(payload["blockers"], 14)
        titular = self.messages(payload, "BLOCKER", "titular")
        spouse = self.messages(payload, "BLOCKER", "spouse")
        self.assertAny(titular, "name in contract")
        self.assertAny(titular, "found 21 chars")
        self.assertAny(titular, "NRC on the form")
        self.assertAny(titular, "form signature date")
        self.assertAny(titular, "contract gross annual salary")
        self.assertAny(titular, "annualised payslip pay")
        self.assertAny(titular, "breaks the upload rules")
        self.assertAny(titular, "used by more than one application")
        self.assertAny(spouse, "used by more than one application")
        self.assertAny(spouse, "fee paid under NIE")
        self.assertAny(spouse, "registration number")
        self.assertAny(spouse, "without a sworn translation")
        self.assertAny(spouse, "not signed by both persons")

    def test_template_runs(self):
        rc, _, err = call(check_case.main, [str(TEMPLATE), "--today", TODAY])
        self.assertIn(rc, (0, 1))
        self.assertEqual(err, "")

    def test_json_has_blocker_count(self):
        rc, payload, _ = self.run_data(self.example())
        self.assertEqual((rc, payload["blockers"]), (0, 0))


class CheckCaseMalformed(CheckCaseBase):
    def test_null_and_non_object_sections(self):
        data = self.example()
        for app in data["applications"]:
            for sec in check_case.SECTIONS:
                app[sec] = None
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 1)
        data = self.example()
        for app in data["applications"]:
            for sec in check_case.SECTIONS:
                app[sec] = [1, 2]
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 1)
        self.assertIsNotNone(payload)

    def test_identifiers_are_coerced_to_str(self):
        data = self.example()
        data["applications"][0]["fee"]["nrc"] = 123
        data["applications"][0]["ids"]["nie"] = 5
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 1)
        self.assertAny(self.messages(payload, "BLOCKER"), "found 3 chars")

    def test_amount_not_a_number(self):
        data = self.example()
        data["applications"][0]["fee"]["amount_eur"] = "abc"
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 1)
        self.assertAny(self.messages(payload, "BLOCKER"), "fee.amount_eur: not a number ('abc')")

    def test_bool_is_not_a_number(self):
        data = self.example()
        data["applications"][0]["fee"]["amount_eur"] = True
        rc, payload, _ = self.run_data(data)
        self.assertAny(self.messages(payload, "BLOCKER"), "not a number")

    def test_decimal_comma_amount_accepted(self):
        data = self.example()
        data["applications"][0]["fee"]["amount_eur"] = "78,67"
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 0)
        self.assertEqual(self.messages(payload, "WARN"), [])

    def test_numeric_string_salary_accepted(self):
        data = self.example()
        data["applications"][0]["employment"]["gross_annual_contract_eur"] = "68000"
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 0)

    def test_bad_salary_skips_dependent_check(self):
        data = self.example()
        data["applications"][0]["employment"]["gross_annual_contract_eur"] = "lots"
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 1)
        blockers = self.messages(payload, "BLOCKER")
        self.assertEqual(len(blockers), 1)
        self.assertIn("not a number", blockers[0])

    def test_top_level_errors_exit_2(self):
        for data in ([], "text", 5, None, {}, {"applications": []}, {"applications": "x"},
                     {"applications": [1]}, {"applications": [{}, "x"]},
                     {"applications": [{}], "threshold_eur": "abc"},
                     {"applications": [{}], "threshold_eur": True},
                     {"applications": [{}], "expected_fee_eur": [1]}):
            with self.subTest(data=data):
                rc, payload, err = self.run_data(data)
                self.assertEqual(rc, 2)
                self.assertTrue(err.startswith("error: "), err)

    def test_unreadable_input_exits_2(self):
        path = Path(self.tmp.name) / "broken.json"
        path.write_text("{not json", encoding="utf-8")
        rc, _, err = call(check_case.main, [str(path)])
        self.assertEqual(rc, 2)
        self.assertTrue(err.startswith("error: "))
        rc, _, err = call(check_case.main, [str(Path(self.tmp.name) / "missing.json")])
        self.assertEqual(rc, 2)

    def test_bad_today_exits_2(self):
        rc, _, err = call(check_case.main, [str(EXAMPLE), "--today", "tomorrow"])
        self.assertEqual(rc, 2)

    def test_lists_and_entries_of_wrong_type(self):
        data = self.example()
        emp = self.titular(data)["employment"]
        emp["payslips"] = "none"
        self.titular(data)["files"] = {"name": "x.pdf"}
        rc, payload, _ = self.run_data(data)
        self.assertIsNotNone(payload)
        data = self.example()
        self.titular(data)["employment"]["payslips"] = [1, None, {"month": "2026-12", "gross_eur": "5.666,67"}]
        self.titular(data)["files"] = [1, "x", {"name": 5, "size_mb": "1,5"}]
        rc, payload, _ = self.run_data(data)
        self.assertIsNotNone(payload)
        self.assertAny(self.messages(payload, "WARN"), "not objects")

    def test_extreme_dates_do_not_traceback(self):
        data = self.example()
        data["filing_date"] = "9999-12-31"
        rc, _, err = self.run_data(data)
        self.assertIn(rc, (1, 2))


class CheckCaseFilingDate(CheckCaseBase):
    def test_unparseable_filing_date_warns(self):
        data = self.example()
        data["filing_date"] = "next week"
        rc, payload, _ = self.run_data(data)
        warn = [g["message"] for g in payload["global"] if g["severity"] == "WARN"]
        self.assertEqual(warn, [f"filing_date 'next week' not understood; using today ({TODAY})"])

    def test_missing_filing_date_notes(self):
        for value in (None, ""):
            data = self.example()
            data["filing_date"] = value
            rc, payload, _ = self.run_data(data)
            notes = [g["message"] for g in payload["global"] if g["severity"] == "NOTE"]
            self.assertIn(f"filing_date not set; using today ({TODAY})", notes)
            self.assertFalse([g for g in payload["global"] if g["severity"] == "WARN"])

    def test_date_formats(self):
        for text in ("05/01/2027", "05.01.2027", "05-01-2027", "2027-01-05"):
            self.assertEqual(check_case.parse_date(text), date(2027, 1, 5))
        data = self.example()
        data["filing_date"] = "05.01.2027"
        data["applications"][0]["ids"]["tie_expiry"] = "10.02.2027"
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 0)
        self.assertEqual(payload["global"], [])


class NamesRelation(unittest.TestCase):
    def rel(self, a, b):
        return check_case.names_relation(a, b)

    def test_same(self):
        self.assertEqual(self.rel("JANE DOE", "DOE JANE"), "same")
        self.assertEqual(self.rel("MÜLLER JOSÉ", "MULLER JOSE"), "same")
        self.assertEqual(self.rel("doe jane", "DOE  JANE"), "same")

    def test_variant(self):
        self.assertEqual(self.rel("DOE JAINE", "DOE JANE"), "variant")
        self.assertEqual(self.rel("IVANOVA YULIA", "IVANOVA IULIA"), "variant")
        self.assertEqual(self.rel("IULIA IVANOVA", "IVANOVA YULIA"), "variant")

    def test_different(self):
        self.assertEqual(self.rel("SMITH JANE", "DOE JANE"), "different")
        self.assertEqual(self.rel("DOE JANE", "ROE JOHN"), "different")

    def test_partial(self):
        self.assertEqual(self.rel("DOE JANE MARIE", "DOE JANE"), "partial")
        self.assertEqual(self.rel("DOE JANE", "DOE JANE MARIE"), "partial")
        self.assertEqual(self.rel("DOE JAINE MARIE", "DOE JANE"), "partial")
        self.assertEqual(self.rel("DOE JANE MARIE", "SMITH JANE"), "different")

    def test_unverifiable(self):
        self.assertEqual(self.rel("ИВАНОВ ИВАН", "ПЕТРОВ ПЁТР"), "unverifiable")
        self.assertEqual(self.rel("ИВАНОВ ИВАН", "IVANOV IVAN"), "unverifiable")
        self.assertEqual(self.rel("", "DOE JANE"), "unverifiable")

    def test_transliteration_map(self):
        self.assertEqual(self.rel("STRASSE", "STRAßE"), "same")
        self.assertEqual(self.rel("BJØRN", "BJORN"), "same")
        self.assertEqual(self.rel("ŁUKASZ", "LUKASZ"), "same")
        self.assertEqual(self.rel("ÆSIR", "AESIR"), "same")

    def test_many_unmatched_tokens_are_matched_exactly(self):
        # seven tokens that all differ from their partner by one letter: more than six candidates
        a = "ALPHABET BRAVOS CHARLIE DELTAS ECHOES FOXTROT GOLFING"
        b = "ALPHABEX BRAVOZ CHARLIX DELTAZ ECHOEX FOXTROX GOLFINX"
        self.assertEqual(self.rel(a, b), "variant")
        self.assertEqual(self.rel(a, b + " HOTELS"), "partial")
        self.assertEqual(self.rel(a, "ZZZZZZZZ " + b.split(" ", 1)[1]), "different")

    def test_company_key_non_latin_does_not_collapse(self):
        self.assertNotEqual(check_case.company_key("ООО Ромашка"), check_case.company_key("ООО Василёк"))
        self.assertEqual(check_case.company_key("ACME IBERIA S.A.U."), check_case.company_key("ACME IBERIA SAU"))


class CheckCaseNames(CheckCaseBase):
    def test_non_latin_name_warns_and_is_not_a_match(self):
        data = self.example()
        self.titular(data)["names_in_documents"]["contract"] = "ДОУ ДЖЕЙН"
        rc, payload, _ = self.run_data(data)
        warns = self.messages(payload, "WARN", "titular")
        self.assertAny(warns, "name in contract ('ДОУ ДЖЕЙН') is not written in Latin letters; record the Latin spelling printed in the document (passport machine-readable line); not compared")
        self.assertEqual(self.notAny(payload), [])

    def notAny(self, payload):
        return [m for m in self.messages(payload, label="titular") if "name matches" in m]

    def test_all_non_latin_never_matches(self):
        data = self.example()
        self.titular(data)["names_in_documents"] = {"passport": "ИВАНОВ ИВАН", "tie": "ПЕТРОВ ПЁТР"}
        rc, payload, _ = self.run_data(data)
        self.assertEqual(self.notAny(payload), [])
        self.assertGreaterEqual(len(self.messages(payload, "WARN", "titular")), 2)

    def test_partial_name_warns(self):
        data = self.example()
        self.titular(data)["names_in_documents"]["contract"] = "DOE JANE MARIE"
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 0)
        self.assertAny(self.messages(payload, "WARN"), "has more name parts than passport")
        self.assertAny(self.messages(payload, "WARN"), "forms must carry the full name exactly as in the passport/TIE")

    def test_transliteration_variant_is_warn_not_blocker(self):
        data = self.example()
        self.titular(data)["names_in_documents"]["contract"] = "DOE JAINE"
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 0)
        self.assertAny(self.messages(payload, "WARN"), "differs in spelling")

    def test_different_name_is_blocker(self):
        data = self.example()
        self.titular(data)["names_in_documents"]["contract"] = "SMITH JANE"
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 1)
        self.assertAny(self.messages(payload, "BLOCKER"), "does not match passport")


class CheckCaseMisc(CheckCaseBase):
    def test_nie_comparison_is_normalised(self):
        data = self.example()
        app = data["applications"][1]
        app["fee"]["paid_in_representation"] = False
        app["fee"]["payer_nie"] = "x 0000-000.t"
        data["applications"][0]["ids"]["nie"] = "X0000000T"
        app["ids"]["nie"] = "X0000000T"
        rc, payload, _ = self.run_data(data)
        self.assertEqual(self.messages(payload, "BLOCKER"), [])

    def test_different_nie_still_blocks(self):
        data = self.example()
        app = data["applications"][1]
        app["fee"]["paid_in_representation"] = False
        rc, payload, _ = self.run_data(data)
        self.assertAny(self.messages(payload, "BLOCKER", "spouse"), "fee paid under NIE")

    def test_string_false_flag_is_not_truthy(self):
        data = self.example()
        data["applications"][1]["fee"]["paid_in_representation"] = "false"
        rc, payload, _ = self.run_data(data)
        self.assertAny(self.messages(payload, "BLOCKER", "spouse"), "fee paid under NIE")

    def test_duplicate_labels_and_nrc(self):
        data = self.example()
        for app in data["applications"]:
            app["label"] = "case"
        data["applications"].append(copy.deepcopy(data["applications"][1]))
        data["applications"][1]["fee"]["nrc"] = data["applications"][0]["fee"]["nrc"]
        data["applications"][2]["fee"]["nrc"] = data["applications"][0]["fee"]["nrc"]
        rc, payload, _ = self.run_data(data)
        self.assertEqual([a["label"] for a in payload["applications"]], ["case", "case-2", "case-3"])
        for app in payload["applications"]:
            dup = [f for f in app["findings"] if "used by more than one" in f["message"]]
            self.assertEqual(len(dup), 1, app["label"])
            self.assertIn("(case, case-2, case-3)", dup[0]["message"])

    def test_unknown_evidence_type(self):
        data = self.example()
        data["applications"][1]["family_link_evidence"]["type"] = "photo"
        rc, payload, _ = self.run_data(data)
        self.assertAny(self.messages(payload, "WARN", "spouse"),
                       "unknown family_link_evidence.type 'photo'; expected marriage_certificate, birth_certificate, sworn_declaration or none")

    def test_known_evidence_types_are_silent(self):
        for kind in ("marriage_certificate", "birth_certificate", "sworn_declaration"):
            data = self.example()
            data["applications"][1]["family_link_evidence"]["type"] = kind
            rc, payload, _ = self.run_data(data)
            self.assertFalse([m for m in self.messages(payload) if "unknown family_link" in m], kind)

    def test_uppercase_pdf_extension_accepted(self):
        data = self.example()
        self.titular(data)["files"][0]["name"] = "passport.PDF"
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 0)
        self.assertEqual(self.messages(payload, "BLOCKER"), [])

    def test_uppercase_name_part_is_still_fine_but_bad_chars_are_not(self):
        self.assertTrue(check_case.FILE_RE.match("Passport.Pdf"))
        self.assertFalse(check_case.FILE_RE.match("pass port.pdf"))
        self.assertFalse(check_case.FILE_RE.match("passport.pdf\n"))
        self.assertFalse(check_case.FILE_RE.match("passport.txt"))

    def test_duplicate_file_names(self):
        data = self.example()
        self.titular(data)["files"][1]["name"] = "PASSPORT.pdf"
        rc, payload, _ = self.run_data(data)
        self.assertAny(self.messages(payload, "WARN", "titular"), "two files are named")

    def test_payslip_month_format(self):
        for bad in ("2026-13", "26-10", "2026/10", 202610):
            data = self.example()
            self.titular(data)["employment"]["payslips"][0]["month"] = bad
            rc, payload, _ = self.run_data(data)
            self.assertAny(self.messages(payload, "WARN"), "payslip 'month' values should look like YYYY-MM")

    def test_payslip_below_threshold_message_mentions_14_payments(self):
        data = self.example()
        emp = self.titular(data)["employment"]
        emp["gross_annual_contract_eur"] = 60000
        for p in emp["payslips"]:
            p["gross_eur"] = 3000
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 1)
        self.assertAny(self.messages(payload, "BLOCKER"), "paid in 14 payments")
        self.assertAny(self.messages(payload, "BLOCKER"), "annual_extras_not_in_payslips_eur")

    def test_contract_end_unparseable_no_indefinite_note(self):
        data = self.example()
        self.titular(data)["employment"]["contract_end"] = "someday"
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 1)
        self.assertAny(self.messages(payload, "BLOCKER"), "contract_end: cannot parse date")
        self.assertFalse([m for m in self.messages(payload) if "no end date" in m])

    def test_contract_end_absent_notes_indefinite(self):
        rc, payload, _ = self.run_data(self.example())
        self.assertAny(self.messages(payload, "NOTE", "titular"), "no end date")

    def test_contract_start_after_filing(self):
        data = self.example()
        self.titular(data)["employment"]["contract_start"] = "2027-03-01"
        rc, payload, _ = self.run_data(data)
        self.assertAny(self.messages(payload, "WARN"), "contract starts on 2027-03-01, after the filing date")

    def test_non_ascii_output_survives_ascii_console(self):
        data = self.example()
        self.titular(data)["names_in_documents"]["contract"] = "ДОУ"
        path = Path(self.tmp.name) / "intake.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        raw = io.BytesIO()
        stream = io.TextIOWrapper(raw, encoding="ascii", errors="strict")
        saved = sys.stdout
        sys.stdout = stream
        try:
            rc = check_case.main([str(path), "--today", TODAY])
            stream.flush()
        finally:
            sys.stdout = saved
        self.assertEqual(rc, 0)
        self.assertIn(b"\\u0414", raw.getvalue())


class CheckCaseNumbers(CheckCaseBase):
    def num(self, value):
        findings = []
        return check_case.num(value, "x", findings), findings

    def test_ambiguous_strings_are_rejected(self):
        for text in ("41,356", "41.356", "1.234", "68.000", " 41,356 "):
            with self.subTest(text=text):
                value, findings = self.num(text)
                self.assertIsNone(value)
                self.assertEqual([sev for sev, _ in findings], ["BLOCKER"])
                self.assertIn("x: ambiguous number", findings[0][1])
                self.assertIn("write it without thousands separators, e.g. 41356.36", findings[0][1])

    def test_unambiguous_forms_are_accepted(self):
        for text, expected in (("78,67", 78.67), ("78.67", 78.67), ("41356.36", 41356.36), ("41.356,36", 41356.36),
                               ("41,356.36", 41356.36), ("5 666,67", 5666.67), ("68000", 68000.0)):
            with self.subTest(text=text):
                self.assertEqual(self.num(text), (expected, []))

    def test_json_numbers_are_never_ambiguous(self):
        self.assertEqual(self.num(41.356), (41.356, []))
        self.assertEqual(self.num(68000), (68000.0, []))

    def test_ambiguous_threshold_exits_2(self):
        for text in ("41,356", "41.356"):
            data = self.example()
            data["threshold_eur"] = text
            self.titular(data)["employment"]["gross_annual_contract_eur"] = 30000
            rc, payload, err = self.run_data(data)
            self.assertEqual(rc, 2, text)
            self.assertIsNone(payload)
            self.assertTrue(err.startswith("error: "), err)
            self.assertIn("ambiguous number", err)

    def test_ambiguous_fee_setting_exits_2(self):
        data = self.example()
        data["expected_fee_eur"] = "78.670"
        rc, _, err = self.run_data(data)
        self.assertEqual(rc, 2)
        self.assertIn("ambiguous number", err)

    def test_implausible_threshold_exits_2(self):
        data = self.example()
        data["threshold_eur"] = 41.356
        rc, payload, err = self.run_data(data)
        self.assertEqual(rc, 2)
        self.assertIn("threshold_eur 41.356 is not a plausible annual salary threshold", err)

    def test_threshold_from_intake_is_noted(self):
        data = self.example()
        data["threshold_eur"] = 50000
        rc, payload, _ = self.run_data(data)
        notes = [g["message"] for g in payload["global"]]
        self.assertIn("salary threshold in use: 50,000.00 (from the intake; confirm it is the current figure)", notes)
        rc, payload, _ = self.run_data(self.example())  # the default figure given explicitly: nothing to note
        self.assertEqual(payload["global"], [])

    def test_ambiguous_salary_is_a_blocker(self):
        data = self.example()
        self.titular(data)["employment"]["gross_annual_contract_eur"] = "68.000"
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 1)
        self.assertAny(self.messages(payload, "BLOCKER"), "employment.gross_annual_contract_eur: ambiguous number '68.000'")

    def test_implausibly_small_salary(self):
        data = self.example()
        self.titular(data)["employment"]["gross_annual_contract_eur"] = 68
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 1)
        blockers = self.messages(payload, "BLOCKER")
        self.assertAny(blockers, "employment.gross_annual_contract_eur 68 is not a plausible annual figure (monthly amount or misplaced decimal?)")
        self.assertFalse([m for m in blockers if "below the threshold" in m and "contract gross" in m])


class CheckCaseYesNo(CheckCaseBase):
    def test_flag_values(self):
        for value in (True, 1, 1.0, "true", "YES", " y ", "1"):
            self.assertIs(check_case.flag(value), True, value)
        for value in (False, 0, 0.0, "false", "No", " n ", "0"):
            self.assertIs(check_case.flag(value), False, value)
        for value in (None, "", "  ", "maybe", 2, [], {}):
            self.assertIsNone(check_case.flag(value), value)

    def test_not_understood_value_warns(self):
        findings = []
        self.assertIsNone(check_case.flag("maybe", "a.b", findings))
        self.assertEqual(findings, [("WARN", "a.b: expected true or false, got 'maybe'")])
        findings = []
        check_case.flag(None, "a.b", findings)
        check_case.flag("", "a.b", findings)
        self.assertEqual(findings, [])

    def test_complete_no_is_incomplete(self):
        for value in ("no", 0, False):
            data = self.example()
            self.titular(data)["documents"]["passport"]["complete"] = value
            rc, payload, _ = self.run_data(data)
            self.assertEqual(rc, 1, value)
            self.assertAny(self.messages(payload, "BLOCKER"), "required document incomplete: passport")

    def test_complete_absent_is_not_flagged(self):
        data = self.example()
        del self.titular(data)["documents"]["passport"]["complete"]
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 0)
        self.assertEqual(self.messages(payload, "WARN"), [])

    def test_complete_not_understood_is_cautious(self):
        data = self.example()
        self.titular(data)["documents"]["passport"]["complete"] = "maybe"
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 1)
        self.assertAny(self.messages(payload, "WARN"), "documents.passport.complete: expected true or false, got 'maybe'")
        self.assertAny(self.messages(payload, "BLOCKER"), "required document incomplete: passport")

    def test_apostille_no_warns(self):
        for value in ("no", "maybe"):
            data = self.example()
            data["applications"][1]["family_link_evidence"]["apostille_or_legalised"] = value
            rc, payload, _ = self.run_data(data)
            self.assertAny(self.messages(payload, "WARN", "spouse"), "foreign certificate has no apostille/legalisation recorded")

    def test_contract_signed_by_both_yes(self):
        data = self.example()
        self.titular(data)["employment"]["contract_signed_by_both"] = "yes"
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 0)
        self.assertEqual(self.messages(payload, "BLOCKER"), [])

    def test_contract_signed_by_both_not_understood(self):
        data = self.example()
        self.titular(data)["employment"]["contract_signed_by_both"] = "perhaps"
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 1)
        self.assertAny(self.messages(payload, "WARN"), "employment.contract_signed_by_both: expected true or false, got 'perhaps'")
        self.assertAny(self.messages(payload, "BLOCKER"), "contract is not confirmed as signed by both parties")

    def test_other_flags_are_cautious_when_not_understood(self):
        data = self.example()
        spouse = data["applications"][1]
        spouse["representation"]["designation_present"] = "dunno"
        spouse["family_link_evidence"]["translated"] = "dunno"
        spouse["is_minor"] = "dunno"
        rc, payload, _ = self.run_data(data)
        blockers = self.messages(payload, "BLOCKER", "spouse")
        self.assertAny(blockers, "no designation of representative is recorded")
        self.assertAny(blockers, "without a sworn translation")
        self.assertAny(self.messages(payload, "WARN", "spouse"), "minor applicant")
        self.assertAny(self.messages(payload, "WARN", "spouse"), "is_minor: expected true or false, got 'dunno'")


class CheckCaseNamesAndEmployers(CheckCaseBase):
    def test_swapped_surnames_are_reordered(self):
        self.assertEqual(check_case.names_relation("GARCIA LOPEZ MARIA", "LOPEZ GARCIA MARIA"), "reordered")
        self.assertEqual(check_case.names_relation("MARIA GARCIA LOPEZ", "GARCIA LOPEZ MARIA"), "same")
        self.assertEqual(check_case.names_relation("JANE DOE", "DOE JANE"), "same")
        data = self.example()
        names = self.titular(data)["names_in_documents"]
        names["passport"], names["contract"] = "GARCIA LOPEZ MARIA", "LOPEZ GARCIA MARIA"
        rc, payload, _ = self.run_data(data)
        self.assertAny(self.messages(payload, "WARN", "titular"),
                       "name in contract ('LOPEZ GARCIA MARIA') has the same parts as passport ('GARCIA LOPEZ MARIA') in a different order; confirm the order of surnames")
        self.assertEqual([m for m in self.messages(payload, label="titular") if "name matches" in m], [])

    def test_company_key_legal_forms(self):
        key = check_case.company_key
        self.assertEqual(key("ACME IBERIA SAU"), key("ACME IBERIA S.A.U."))
        self.assertEqual(key("ACME IBERIA SAU"), key("Acme Iberia, S. A. U."))
        self.assertEqual(key("Acme Iberia Sociedad Anonima Unipersonal"), key("ACME IBERIA SAU"))
        self.assertEqual(key("Acme Iberia Sociedad Limitada"), key("ACME IBERIA S.L."))
        self.assertEqual(key("Acme Iberia SRL"), key("ACME IBERIA SL"))
        self.assertEqual(key("Acme Iberia Sociedad Limitada Laboral")[1], "SLL")
        self.assertEqual(key("Acme Iberia Sociedad Limitada Unipersonal")[1], "SLU")
        self.assertEqual(key("Acme Iberia Sociedad Anonima")[1], "SA")
        self.assertEqual(key("ACME IBERIA")[1], "")
        self.assertNotEqual(key("ACME IBERIA SL"), key("ACME IBERIA SA"))

    def employer_data(self, **names):
        data = self.example()
        emp = self.titular(data)["employment"]
        emp["employer_name_contract"] = names.get("contract", "ACME IBERIA SL")
        emp["employer_name_payslips"] = names.get("payslips", "ACME IBERIA SL")
        emp["employer_name_form"] = names.get("form", "ACME IBERIA SL")
        return data

    def test_different_legal_form_warns(self):
        rc, payload, _ = self.run_data(self.employer_data(payslips="ACME IBERIA SA"))
        warns = self.messages(payload, "WARN", "titular")
        self.assertAny(warns, "employer legal form differs between documents:")
        self.assertAny(warns, "; check which entity is the employer")
        self.assertFalse([m for m in warns if "employer name differs" in m])

    def test_missing_or_equal_legal_form_is_consistent(self):
        for names in ({"payslips": "ACME IBERIA"}, {"payslips": "Acme Iberia, S.L."}):
            rc, payload, _ = self.run_data(self.employer_data(**names))
            self.assertFalse([m for m in self.messages(payload, "WARN") if "employer" in m], names)
            self.assertAny(self.messages(payload, "NOTE", "titular"), "employer name consistent")

    def test_different_name_still_warns(self):
        rc, payload, _ = self.run_data(self.employer_data(form="OTHER COMPANY SL"))
        self.assertAny(self.messages(payload, "WARN", "titular"), "employer name differs between documents")

    def test_exact_matching_finds_a_valid_pairing(self):
        # x1 is closest to y1 but also fits y2; x2 fits only y1. A greedy pairing fails, an exact one succeeds.
        x1, x2, y1, y2 = "HSRELTPUSA", "HSRRLTPRSC", "HSRELTPUSC", "HSREHTPRSA"
        sim = check_case.token_sim
        self.assertTrue(sim(x1, y1) > sim(x1, y2) >= check_case.NAME_SIM)
        self.assertTrue(sim(x2, y1) >= check_case.NAME_SIM > sim(x2, y2))
        fillers = ["ZZZZZ", "YYYYY", "XXXXX", "WWWWW", "VVVVV"]
        self.assertGreater(len([y1, y2] + fillers), 6)
        self.assertTrue(check_case.all_matched([x1, x2], [y1, y2] + fillers))
        self.assertTrue(check_case.all_matched([x2, x1], [y1, y2] + fillers))
        self.assertFalse(check_case.all_matched([x1, x2, "QQQQQ"], [y1, y2] + fillers[:1]))
        self.assertEqual(check_case.names_relation(f"{x1} {x2}", " ".join([y1, y2] + fillers)), "partial")


class CheckCaseItems(CheckCaseBase):
    def payslips(self, data):
        return self.titular(data)["employment"]["payslips"]

    def test_blank_payslip_month(self):
        for blank in (None, "", "  "):
            data = self.example()
            self.payslips(data)[1]["month"] = blank
            rc, payload, _ = self.run_data(data)
            warns = self.messages(payload, "WARN", "titular")
            self.assertAny(warns, "payslip 2: month not recorded")
            self.assertFalse([m for m in warns if "should look like YYYY-MM" in m], warns)

    def test_checks_run_on_the_months_that_are_present(self):
        data = self.example()
        self.payslips(data)[1]["month"] = ""
        self.payslips(data)[2]["month"] = "2026-08"
        rc, payload, _ = self.run_data(data)
        warns = self.messages(payload, "WARN", "titular")
        self.assertAny(warns, "payslip months are not consecutive: ['2026-08', '2026-10']")
        self.assertAny(warns, "latest payslip month 2026-10 is more than two months before the filing date")

    def test_payslip_month_after_filing(self):
        data = self.example()
        self.payslips(data)[2]["month"] = "2027-03"
        rc, payload, _ = self.run_data(data)
        self.assertAny(self.messages(payload, "WARN", "titular"), "payslip month 2027-03 is after the filing date")

    def test_negative_file_size(self):
        data = self.example()
        self.titular(data)["files"][0]["size_mb"] = -30
        rc, payload, _ = self.run_data(data)
        self.assertEqual(rc, 1)
        self.assertAny(self.messages(payload, "BLOCKER", "titular"), "file passport.pdf: size_mb cannot be negative")
        self.assertAny(self.messages(payload, "NOTE", "titular"), "total upload size 2.9 MB")  # 5.0 - 2.1: the negative value is not added

    def test_evidence_type_typos_are_normalised(self):
        for typo in ("marriage certificate", "Marriage-Certificate", " MARRIAGE  CERTIFICATE "):
            data = self.example()
            ev = data["applications"][1]["family_link_evidence"]
            ev.update({"type": typo, "foreign": True, "translated": False})
            rc, payload, _ = self.run_data(data)
            self.assertAny(self.messages(payload, "BLOCKER", "spouse"), "without a sworn translation")
            self.assertFalse([m for m in self.messages(payload) if "unknown family_link" in m], typo)

    def test_unknown_evidence_type_does_not_skip_translation_check(self):
        data = self.example()
        data["applications"][1]["family_link_evidence"].update({"type": "marige_certificate", "foreign": True, "translated": False})
        rc, payload, _ = self.run_data(data)
        self.assertAny(self.messages(payload, "BLOCKER", "spouse"), "without a sworn translation")
        self.assertAny(self.messages(payload, "WARN", "spouse"), "unknown family_link_evidence.type 'marige_certificate'")

    def test_sworn_declaration_skips_translation_check(self):
        data = self.example()
        data["applications"][1]["family_link_evidence"].update({"type": "sworn_declaration", "foreign": True, "translated": False})
        rc, payload, _ = self.run_data(data)
        self.assertFalse([m for m in self.messages(payload) if "sworn translation" in m])


class CheckCaseBranches(CheckCaseBase):
    """Findings that the example intake does not reach, one mutation each."""

    def titular_with(self, section, **values):
        data = self.example()
        self.titular(data)[section].update(values)
        return data

    def spouse_with(self, section, **values):
        data = self.example()
        data["applications"][1][section].update(values)
        return data

    def check(self, data, severity, fragment, label="titular"):
        rc, payload, _ = self.run_data(data)
        self.assertAny(self.messages(payload, severity, label), fragment)
        return rc

    def test_filing_before_the_window_opens(self):
        rc = self.check(self.titular_with("ids", tie_expiry="2027-06-01"), "BLOCKER", "before the window opens (2027-04-02)")
        self.assertEqual(rc, 1)

    def test_filing_in_the_grace_period(self):
        rc = self.check(self.titular_with("ids", tie_expiry="2026-12-01"), "WARN", "permit expired 35 day(s) before the filing date")
        self.assertEqual(rc, 0)

    def test_filing_after_the_grace_period(self):
        rc = self.check(self.titular_with("ids", tie_expiry="2026-08-01"), "BLOCKER", "more than 90 days after expiry (2026-08-01)")
        self.assertEqual(rc, 1)

    def test_nrc_on_form_missing(self):
        self.check(self.titular_with("form", nrc_on_form=""), "WARN", "NRC on the form not recorded")

    def test_fee_amount_mismatch(self):
        self.check(self.titular_with("fee", amount_eur=80), "WARN", "fee amount 80.00 differs from the expected renewal amount 78.67")

    def test_fee_date_after_filing(self):
        self.check(self.titular_with("fee", date="2027-01-06"), "BLOCKER", "fee date 2027-01-06 is after the filing date 2027-01-05")

    def test_unknown_signature_method(self):
        self.check(self.titular_with("form", signature_method="stamp"), "WARN", "unknown signature_method 'stamp'")

    def test_contract_not_signed_by_both(self):
        self.check(self.titular_with("employment", contract_signed_by_both=False), "BLOCKER", "contract is not confirmed as signed by both parties")

    def test_contract_already_ended(self):
        self.check(self.titular_with("employment", contract_end="2026-12-31"), "BLOCKER", "contract ended on 2026-12-31, before the filing date")

    def test_fixed_term_ending_within_a_year(self):
        self.check(self.titular_with("employment", contract_end="2027-09-01"), "WARN", "fixed-term contract ends on 2027-09-01")

    def test_apostille_false(self):
        self.check(self.spouse_with("family_link_evidence", apostille_or_legalised=False), "WARN",
                   "foreign certificate has no apostille/legalisation recorded", "spouse")

    def test_representation_without_designation(self):
        self.check(self.spouse_with("representation", designation_present=False), "BLOCKER",
                   "no designation of representative is recorded", "spouse")

    def test_minor_without_legal_representative(self):
        data = self.example()
        data["applications"][1]["is_minor"] = True
        self.check(data, "WARN", "minor applicant: legal representative's data not recorded", "spouse")
        data["applications"][1]["legal_representative"] = {"name": "DOE JANE"}
        rc, payload, _ = self.run_data(data)
        self.assertFalse([m for m in self.messages(payload) if "minor applicant" in m])

    def test_required_document_incomplete(self):
        data = self.example()
        self.titular(data)["documents"]["contract"].update({"complete": False, "note": "page 3 missing"})
        self.check(data, "BLOCKER", "required document incomplete: contract (page 3 missing)")

    def test_total_size_over_limit(self):
        data = self.example()
        self.titular(data)["files"][0]["size_mb"] = 25
        self.check(data, "BLOCKER", "total upload size 27.9 MB exceeds 24.0 MB")


class RenewalWindow(unittest.TestCase):
    EXPIRY = date(2027, 2, 20)

    def status(self, today):
        return renewal_window.analyse("p", self.EXPIRY, today)

    def test_not_yet_open(self):
        r = self.status(date(2026, 12, 20))
        self.assertEqual(r["status"], "NOT_YET_OPEN")
        self.assertEqual(r["window_opens"], "2026-12-22")

    def test_boundaries(self):
        opens = self.EXPIRY - timedelta(days=60)
        self.assertEqual(opens, date(2026, 12, 22))
        self.assertEqual(self.status(opens - timedelta(days=1))["status"], "NOT_YET_OPEN")
        self.assertEqual(self.status(opens)["status"], "OPEN")
        self.assertEqual(self.status(self.EXPIRY)["status"], "OPEN")
        self.assertEqual(self.status(self.EXPIRY + timedelta(days=1))["status"], "GRACE")
        self.assertEqual(self.status(self.EXPIRY + timedelta(days=90))["status"], "GRACE")
        self.assertEqual(self.status(self.EXPIRY + timedelta(days=91))["status"], "CLOSED")

    def test_main_exit_codes(self):
        self.assertEqual(call(renewal_window.main, ["2027-02-20", "--today", "2026-12-20"])[0], 0)
        self.assertEqual(call(renewal_window.main, ["2027-02-20", "--today", "2027-03-01"])[0], 0)
        self.assertEqual(call(renewal_window.main, ["2027-02-20", "--today", "2027-05-22"])[0], 1)
        self.assertEqual(call(renewal_window.main, ["a=20/02/2027", "b=2027-02-20", "--today", "20.12.2026"])[0], 0)
        rc, _, err = call(renewal_window.main, ["not-a-date"])
        self.assertEqual(rc, 2)
        self.assertTrue(err.startswith("error: "))
        self.assertEqual(call(renewal_window.main, ["2027-02-20", "--today", "soon"])[0], 2)

    def test_date_out_of_range_exits_2(self):
        for argv in (["9999-12-31"], ["0001-01-01"], ["x=9999-12-31", "--json"]):
            rc, out, err = call(renewal_window.main, argv)
            self.assertEqual(rc, 2, argv)
            self.assertEqual(err, "error: date out of range\n")

    def test_json_output(self):
        rc, out, _ = call(renewal_window.main, ["2027-02-20", "--today", "2026-12-20", "--json"])
        self.assertEqual(json.loads(out)["permits"][0]["status"], "NOT_YET_OPEN")


def make_pdf(padding=0, tag=b""):
    """Smallest valid one-page PDF, built in memory; tag/padding make the content unique/larger."""
    header = b"%PDF-1.4\n" + (b"%" + tag + b"\n" if tag else b"")
    if padding:
        header += b"%" + b"x" * padding + b"\n"
    bodies = [b"<< /Type /Catalog /Pages 2 0 R >>",
              b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
              b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>"]
    out, offsets = header, []
    for i, body in enumerate(bodies, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 4\n0000000000 65535 f \n"
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % xref
    return out


class PdfProbe(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.parser = bool(pdf_probe.PdfReader or shutil.which("pdfinfo"))

    def write(self, name, data):
        path = self.dir / name
        path.write_bytes(data)
        return path

    def test_good_file(self):
        self.write("good.pdf", make_pdf())
        rc, out, _ = call(pdf_probe.main, [str(self.dir)])
        self.assertEqual(rc, 0, out)
        if self.parser:
            self.assertIn("pages 1", out)

    def test_bad_file_name(self):
        self.write("bad name.pdf", make_pdf())
        rc, out, _ = call(pdf_probe.main, [str(self.dir)])
        self.assertEqual(rc, 1)
        self.assertIn("file name must use only letters", out)

    def test_uppercase_extension_accepted(self):
        self.write("GOOD.PDF", make_pdf())
        rc, out, _ = call(pdf_probe.main, [str(self.dir)])
        self.assertEqual(rc, 0, out)

    def test_junk_file_with_pdf_name(self):
        self.write("junk.pdf", b"not a pdf")
        rc, out, _ = call(pdf_probe.main, [str(self.dir)])
        self.assertEqual(rc, 1)
        self.assertIn("not a PDF file (missing %PDF header)", out)

    def test_empty_file(self):
        self.write("empty.pdf", b"")
        rc, out, _ = call(pdf_probe.main, [str(self.dir)])
        self.assertEqual(rc, 1)
        self.assertIn("PROBLEM: empty file", out)

    def test_damaged_pdf_with_header(self):
        self.write("damaged.pdf", b"%PDF-1.4\nthis is not a real document\n")
        class Broken:
            def __init__(self, path):
                raise ValueError("EOF marker not found")

        which = lambda name: "/usr/bin/pdfinfo" if name == "pdfinfo" else None  # noqa: E731
        failing = mock.Mock(return_value=mock.Mock(returncode=1, stdout=b"", stderr=b"Syntax Error: damaged\n"))
        with self.subTest("pypdf cannot parse"), mock.patch.object(pdf_probe, "PdfReader", Broken):
            rc, out, _ = call(pdf_probe.main, [str(self.dir)])
            self.assertEqual(rc, 1)
            self.assertIn("cannot parse PDF with pypdf", out)
        with self.subTest("pdfinfo fails"), mock.patch.object(pdf_probe, "PdfReader", None), \
                mock.patch.object(pdf_probe.shutil, "which", which), mock.patch.object(pdf_probe.subprocess, "run", failing):
            rc, out, _ = call(pdf_probe.main, [str(self.dir)])
            self.assertEqual(rc, 1)
            self.assertIn("cannot read PDF structure (damaged file?)", out)
        with self.subTest("no parser"), mock.patch.object(pdf_probe, "PdfReader", None), \
                mock.patch.object(pdf_probe.shutil, "which", lambda name: None):
            rc, out, _ = call(pdf_probe.main, [str(self.dir)])
            self.assertEqual(rc, 0)  # undetectable without a parser, so the tool must say it did not look
            self.assertIn("PDF structure were NOT checked", out)

    def _probe_with_failing_pdfinfo(self, stderr):
        self.write("locked.pdf", make_pdf())
        run = mock.Mock(return_value=mock.Mock(returncode=1, stdout=b"", stderr=stderr))
        which = lambda name: "/usr/bin/pdfinfo" if name == "pdfinfo" else None  # noqa: E731
        with mock.patch.object(pdf_probe, "PdfReader", None), \
                mock.patch.object(pdf_probe.shutil, "which", which), \
                mock.patch.object(pdf_probe.subprocess, "run", run):
            return pdf_probe.probe(self.dir / "locked.pdf")

    def test_pdfinfo_password_error_is_reported_as_encrypted(self):
        info = self._probe_with_failing_pdfinfo(b"Command Line Error: Incorrect password\n")
        self.assertIs(info["encrypted"], True)
        self.assertIsNone(info["pages"])
        self.assertIn("PDF is encrypted/password-protected; the sede may reject it", info["problems"])
        self.assertFalse(any("damaged file" in p for p in info["problems"]), info["problems"])

    def test_pdfinfo_other_error_is_reported_as_unreadable(self):
        info = self._probe_with_failing_pdfinfo(b"Syntax Error: Couldn't find trailer dictionary\n")
        self.assertIsNot(info["encrypted"], True)
        self.assertTrue(any("cannot read PDF structure" in p for p in info["problems"]), info["problems"])

    def test_duplicate_content(self):
        data = make_pdf(tag=b"same")
        self.write("a.pdf", data)
        self.write("b.pdf", data)
        rc, out, _ = call(pdf_probe.main, [str(self.dir)])
        self.assertEqual(rc, 1)
        self.assertIn("identical content in a.pdf, b.pdf", out)

    def test_same_first_8_hex_is_not_a_duplicate(self):
        self.write("a.pdf", make_pdf(tag=b"one"))
        self.write("b.pdf", make_pdf(tag=b"two"))
        digests = {"a.pdf": "ab12cd34" + "0" * 56, "b.pdf": "ab12cd34" + "1" * 56}
        with mock.patch.object(pdf_probe, "sha256", lambda path: digests[Path(path).name]):
            rc, out, _ = call(pdf_probe.main, [str(self.dir)])
        self.assertEqual(out.count("sha256[:8] ab12cd34"), 2, out)
        self.assertNotIn("identical content", out)
        self.assertNotIn("PROBLEM", out)

    def test_total_over_limit(self):
        self.write("big.pdf", make_pdf(padding=1_300_000))
        rc, out, _ = call(pdf_probe.main, ["--max-mb", "1", str(self.dir)])
        self.assertEqual(rc, 1)
        self.assertIn("total size exceeds 1.0 MB", out)

    def test_dash_named_file_is_not_parsed_as_option(self):
        self.write("-x.pdf", make_pdf())
        self.write("-opw.pdf", make_pdf(tag=b"two"))
        old = os.getcwd()
        os.chdir(self.dir)
        try:
            rc, out, err = call(pdf_probe.main, ["."])
        finally:
            os.chdir(old)
        self.assertEqual(rc, 1)  # the name rule forbids a leading dash
        self.assertEqual(out.count("file name must use only letters"), 2)
        self.assertNotIn("cannot", out)
        if self.parser:
            self.assertEqual(out.count("pages 1"), 2, out)

    def test_hash_mode_prints_full_digest_once(self):
        data = make_pdf(tag=b"h")
        self.write("a.pdf", data)
        self.write("b.pdf", make_pdf(tag=b"i"))
        digest = hashlib.sha256(data).hexdigest()
        rc, out, _ = call(pdf_probe.main, ["--hash", str(self.dir)])
        self.assertEqual(rc, 0)
        self.assertEqual(out.count(digest), 1)
        self.assertIn(f"{digest[:8]}  {digest}  a.pdf", out)
        self.assertEqual(len(out.strip().splitlines()), 2)

    def test_hash_mode_computes_each_file_once(self):
        self.write("a.pdf", make_pdf())
        calls = []
        original = pdf_probe.sha256
        pdf_probe.sha256 = lambda p: calls.append(p) or original(p)
        try:
            call(pdf_probe.main, ["--hash", str(self.dir)])
        finally:
            pdf_probe.sha256 = original
        self.assertEqual(len(calls), 1)

    def test_fields_without_pypdf_explains(self):
        self.write("a.pdf", make_pdf())
        saved = pdf_probe.PdfReader
        pdf_probe.PdfReader = None
        try:
            rc, out, err = call(pdf_probe.main, ["--fields", str(self.dir)])
        finally:
            pdf_probe.PdfReader = saved
        self.assertIn("note: --fields needs pypdf (pip install pypdf)", err)

    def test_encrypt_marker_scan_without_any_parser(self):
        locked = make_pdf().replace(b"/Root 1 0 R", b"/Root 1 0 R /Encrypt 9 0 R")
        self.write("locked.pdf", locked)
        with mock.patch.object(pdf_probe, "PdfReader", None), mock.patch.object(pdf_probe.shutil, "which", lambda name: None):
            rc, out, _ = call(pdf_probe.main, [str(self.dir)])
        self.assertEqual(rc, 1, out)
        self.assertIn("encrypted True", out)
        self.assertIn("PDF is encrypted/password-protected; the sede may reject it", out)
        self.assertIn("neither pypdf nor poppler found; page count, text layer and PDF structure were NOT checked "
                      "(install pypdf or poppler-utils)", out)

    def test_encrypt_marker_absent_stays_unknown_without_parser(self):
        self.write("plain.pdf", make_pdf())
        with mock.patch.object(pdf_probe, "PdfReader", None), mock.patch.object(pdf_probe.shutil, "which", lambda name: None):
            info = pdf_probe.probe(self.dir / "plain.pdf")
        self.assertIsNone(info["encrypted"])
        self.assertEqual(info["problems"], [])

    def test_encrypt_marker_across_chunk_boundary(self):
        marker = pdf_probe.ENCRYPT_MARKER
        for chunk in (1, 3, 8, 64):
            for offset in range(0, 20):
                path = self.write("m.pdf", b"%PDF-1.4\n" + b"x" * offset + marker + b"y" * 5)
                self.assertTrue(pdf_probe.has_encrypt_marker(path, chunk), (chunk, offset))
        self.write("n.pdf", b"%PDF-1.4\n" + marker[:4] + b"xx" + marker[4:])
        self.assertFalse(pdf_probe.has_encrypt_marker(self.dir / "n.pdf", 4))

    @unittest.skipUnless(os.name == "posix", "address-space limit is POSIX only")
    def test_poppler_runs_with_address_space_limit(self):
        run = mock.Mock(return_value=mock.Mock(returncode=0, stdout=b"Pages: 1\n", stderr=b""))
        with mock.patch.object(pdf_probe.subprocess, "run", run):
            pdf_probe.poppler_run(["pdfinfo", "x.pdf"], timeout=5)
        preexec = run.call_args.kwargs["preexec_fn"]
        with mock.patch.object(pdf_probe.resource, "setrlimit") as setrlimit:
            preexec()
        setrlimit.assert_called_once_with(pdf_probe.resource.RLIMIT_AS, (4 << 30, 4 << 30))
        with mock.patch.object(pdf_probe.resource, "setrlimit", side_effect=ValueError("hard limit")):
            preexec()  # failing to set the limit is ignored

    def test_poppler_killed_by_limit_is_an_ordinary_failure(self):
        self.write("a.pdf", make_pdf())
        which = lambda name: "/usr/bin/" + name  # noqa: E731
        killed = pdf_probe.subprocess.CalledProcessError(-9, "pdftotext")
        run = mock.Mock(side_effect=[killed, mock.Mock(returncode=-9, stdout=b"", stderr=b"")])
        with mock.patch.object(pdf_probe, "PdfReader", None), mock.patch.object(pdf_probe.shutil, "which", which), \
                mock.patch.object(pdf_probe.subprocess, "run", run):
            rc, out, _ = call(pdf_probe.main, [str(self.dir)])
        self.assertEqual(rc, 1)
        self.assertIn("cannot read PDF structure", out)
        self.assertNotIn("Traceback", out)

    def test_subfolders_are_reported(self):
        self.write("good.pdf", make_pdf())
        (self.dir / "extra").mkdir()
        (self.dir / "more").mkdir()
        rc, out, err = call(pdf_probe.main, [str(self.dir)])
        self.assertEqual(rc, 0, out)
        self.assertIn(f"note: sub-folders of {self.dir} are not scanned: extra, more", err)

    def test_no_subfolder_note_without_subfolders(self):
        self.write("good.pdf", make_pdf())
        rc, out, err = call(pdf_probe.main, [str(self.dir)])
        self.assertNotIn("sub-folders", err)

    def test_docstring_does_not_claim_no_personal_data(self):
        self.assertNotIn("no personal data", pdf_probe.__doc__)
        self.assertIn("prints file names and file-level facts only", pdf_probe.__doc__.replace("\n", " ").lower())

    def test_bad_input_exits_2(self):
        self.assertEqual(call(pdf_probe.main, [str(self.dir / "missing.pdf")])[0], 2)
        self.assertEqual(call(pdf_probe.main, [str(self.dir)])[0], 2)  # no PDFs in the folder


if __name__ == "__main__":
    unittest.main()
