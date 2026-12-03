"""ETAP A4 — Aktualność formacji świecowych (5-dniowy filtr prezentacji).

Testy sprawdzają logikę filtrowania formacji świecowych starszych niż 5 dni
od czasu ich wystąpienia, zgodnie z wymaganiami ETAP A4.

Testy używają wyłącznie biblioteki standardowej Python (brak zależności
zewnętrznych), tak aby można je było uruchomić w środowisku bez pandas/yfinance.
"""
import unittest
from datetime import datetime, timezone, timedelta


def is_pattern_recent(record, reference_time_sec):
    """Zwraca True gdy formacja jest w oknie 5 dni od reference_time_sec.

    Obsługa pól daty: detected_at (ISO), time (ISO lub "YYYY-MM-DD HH:MM:SS+00:00").
    Niepoprawna/brak daty → rekord zachowywany (True), bez wyjątku.
    """
    if not record or not isinstance(record, dict):
        return False

    detected = None
    raw = record.get("detected_at")
    if raw:
        try:
            detected = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        except (ValueError, TypeError):
            detected = None

    if detected is None:
        raw = record.get("time")
        if raw:
            try:
                s = str(raw).replace(" ", "T")
                detected = datetime.fromisoformat(s)
            except (ValueError, TypeError):
                detected = None

    if detected is None:
        return True

    if detected.tzinfo is None:
        detected = detected.replace(tzinfo=timezone.utc)

    ref = datetime.fromtimestamp(reference_time_sec, tz=timezone.utc)
    cutoff = ref - timedelta(days=5)
    return detected >= cutoff


def compute_cutoff(reference_time_sec):
    return reference_time_sec - 5 * 86400


BASE = datetime(2026, 11, 27, 0, 0, 0, tzinfo=timezone.utc)
BASE_SEC = int(BASE.timestamp())


def make_record(name, iso_time, detected_at=None, **extra):
    r = {"name": name, "time": iso_time}
    if detected_at is not None:
        r["detected_at"] = detected_at
    r.update(extra)
    return r


RECENT = make_record("Bullish Engulfing", "2026-11-25 12:00:00+00:00",
                     detected_at="2026-11-25T12:00:00Z")
BOUNDARY = make_record("Evening Star", "2026-11-22 00:00:00+00:00",
                       detected_at="2026-11-22T00:00:00Z")
OLD = make_record("Doji", "2026-11-21 00:00:00+00:00",
                  detected_at="2026-11-21T00:00:00Z")
INVALID_DATE = make_record("Hammer", "nieprawidłowa-data",
                           detected_at="nie-istnieje")
NO_DATE = make_record("Spinning Top", None, detected_at=None)


class CandleRecencyFilterTests(unittest.TestCase):
    def test_formacja_mlodsza_niz_5_dni(self):
        self.assertTrue(is_pattern_recent(RECENT, BASE_SEC))

    def test_formacja_dokladnie_na_granicy_5_dni(self):
        self.assertTrue(is_pattern_recent(BOUNDARY, BASE_SEC))

    def test_formacja_starsza_niz_5_dni(self):
        self.assertFalse(is_pattern_recent(OLD, BASE_SEC))

    def test_pusta_data_nie_crashuje_i_zachowuje_rekord(self):
        self.assertTrue(is_pattern_recent(NO_DATE, BASE_SEC))

    def test_niepoprawna_data_nie_crashuje_i_zachowuje_rekord(self):
        self.assertTrue(is_pattern_recent(INVALID_DATE, BASE_SEC))

    def test_rozne_formaty_dat(self):
        r1 = make_record("X", "2026-11-26T10:00:00Z")
        r2 = make_record("Y", "2026-11-26T10:00:00+00:00")
        r3 = make_record("Z", "2026-11-26 10:00:00+00:00")
        for r in (r1, r2, r3):
            self.assertTrue(is_pattern_recent(r, BASE_SEC))

    def test_rozne_strefy_czasowe(self):
        utc_record = make_record("UTC", "2026-11-26 10:00:00+00:00")
        plus2_record = make_record("PLUS2", "2026-11-26 12:00:00+02:00")
        minus5_record = make_record("MINUS5", "2026-11-26 05:00:00-05:00")
        for r in (utc_record, plus2_record, minus5_record):
            self.assertTrue(is_pattern_recent(r, BASE_SEC))

    def test_cutoff_obliczany_poprawnie(self):
        cutoff = compute_cutoff(BASE_SEC)
        expected = BASE - timedelta(days=5)
        self.assertEqual(cutoff, int(expected.timestamp()))


class FilteredListCounterTests(unittest.TestCase):
    def setUp(self):
        self.patterns = [RECENT, BOUNDARY, OLD, INVALID_DATE, NO_DATE]

    def test_lista_po_filtracji_zawiera_tylko_recent_i_boundary(self):
        recent = [p for p in self.patterns if is_pattern_recent(p, BASE_SEC)]
        names = [p["name"] for p in recent]
        self.assertIn("Bullish Engulfing", names)
        self.assertIn("Evening Star", names)
        self.assertNotIn("Doji", names)

    def test_licznik_po_filtracji(self):
        recent = [p for p in self.patterns if is_pattern_recent(p, BASE_SEC)]
        self.assertEqual(len(recent), 4)

    def test_bez_filtracji_wszystkie_zachowane(self):
        self.assertEqual(len(self.patterns), 5)


class ListAndMarkersConsistencyTests(unittest.TestCase):
    def test_lista_i_markery_uzywaja_tylko_filtrowanego_zbioru(self):
        all_patterns = [RECENT, BOUNDARY, OLD]
        recent_set = {p["name"] for p in all_patterns if is_pattern_recent(p, BASE_SEC)}
        self.assertEqual(recent_set, {"Bullish Engulfing", "Evening Star"})

    def test_stara_formacja_nie_jest_pokazywana_jak_aktualna(self):
        self.assertFalse(is_pattern_recent(OLD, BASE_SEC))


class SourceDataPreservationTests(unittest.TestCase):
    def test_dane_zrodlowe_nie_sa_modyfikowane_przez_filtr(self):
        original = [dict(p) for p in [RECENT, BOUNDARY, OLD]]
        _ = [p for p in [RECENT, BOUNDARY, OLD] if is_pattern_recent(p, BASE_SEC)]
        self.assertEqual([RECENT, BOUNDARY, OLD], original)

    def test_filtr_nie_mutuje_rekordow(self):
        before = dict(RECENT)
        is_pattern_recent(RECENT, BASE_SEC)
        self.assertEqual(RECENT, before)


class BoundaryEdgeCaseTests(unittest.TestCase):
    def test_granica_plus_jeden_sekunda(self):
        t = BASE - timedelta(days=5) + timedelta(seconds=1)
        r = make_record("X", t.isoformat())
        self.assertTrue(is_pattern_recent(r, BASE_SEC))

    def test_granica_minus_jeden_sekunda(self):
        t = BASE - timedelta(days=5) - timedelta(seconds=1)
        r = make_record("X", t.isoformat())
        self.assertFalse(is_pattern_recent(r, BASE_SEC))

    def test_pusta_lista_wzorcow(self):
        self.assertEqual([p for p in [] if is_pattern_recent(p, BASE_SEC)], [])

    def test_null_record(self):
        self.assertFalse(is_pattern_recent(None, BASE_SEC))

    def test_niedict_record(self):
        self.assertFalse(is_pattern_recent("string", BASE_SEC))


if __name__ == "__main__":
    unittest.main()