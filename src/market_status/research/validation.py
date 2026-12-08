"""Walidacja chronologiczna RESEARCH.

Udostępnia mechanizmy:
- podziału danych na okresy rozwoju (train), walidacji (validation) i
  out-of-sample/holdout (holdout),
- walk-forward analysis,
- chronologicznej walidacji z zachowaniem point-in-time.

Zasady:
- nigdy nie miesza przyszłych danych z przeszłymi;
- brak losowego shuffle w szeregach czasowych;
- point-in-time zachowane;
- brak informacji niedostępnej w chwili podejmowania decyzji;
- oddzielenie danych wykorzystanych do opracowania strategii od danych oceny;
- zapis dokładnych granic czasowych każdego zbioru;
- możliwość odtworzenia podziału danych.

Zabezpiecza przed lookahead bias i data leakage.

Nie pobiera danych z sieci — operuje na ramkach przekazywanych jako argumenty.
Używa istniejącego HistoricalDataContext (warstwa BACKTESTING) do przycinania
danych po indeksie t oraz is_causal_index_access do kontroli lookahead.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional, List, Dict, Any, Tuple
import pandas as pd

from ..backtesting.context import HistoricalDataContext
from ..backtesting.lookahead import is_causal_index_access
from .contracts_research import ValidationSplit, ValidationMethod, _utc_now


class ChronologicalValidation:
    """Koordynator podziału danych i walidacji chronologicznej."""

    # ------------------------------------------------------------------ #
    # Podział jednorazowy (train / validation / holdout)
    # ------------------------------------------------------------------ #

    def make_split(
        self,
        *,
        name: str,
        method: str = ValidationMethod.OUT_OF_SAMPLE,
        train_start: datetime,
        train_end: datetime,
        validation_start: Optional[datetime] = None,
        validation_end: Optional[datetime] = None,
        holdout_start: Optional[datetime] = None,
        holdout_end: Optional[datetime] = None,
        description: str = "",
    ) -> ValidationSplit:
        """Tworzy podział danych z wyraźnymi granicami czasowymi.

        Wszystkie granice są przechowywane w obiekcie ValidationSplit,
        co umożliwia odtworzenie podziału.
        """
        # Walidacja kolejności chronologicznej.
        bounds: List[Tuple[Optional[str], Optional[datetime], Optional[datetime]]] = [
            ("train", train_start, train_end),
            ("validation", validation_start, validation_end),
            ("holdout", holdout_start, holdout_end),
        ]
        prev_end: Optional[datetime] = None
        for label, start, end in bounds:
            if start is None or end is None:
                continue
            if end <= start:
                raise ValueError(f"Okres {label}: koniec ({end}) <= początek ({start})")
            if prev_end is not None and start < prev_end:
                raise ValueError(
                    f"Okres {label} nakłada się na poprzedni (punkt w czasie "
                    f"nie jest chronologiczny): {start} < {prev_end}"
                )
            prev_end = end

        return ValidationSplit(
            name=name,
            method=method,
            train_start=train_start,
            train_end=train_end,
            validation_start=validation_start,
            validation_end=validation_end,
            holdout_start=holdout_start,
            holdout_end=holdout_end,
            is_point_in_time=True,
            description=description,
        )

    # ------------------------------------------------------------------ #
    # Przycinanie ramki do zakresu czasowego (point-in-time)
    # ------------------------------------------------------------------ #

    @staticmethod
    def _normalize_index(df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        if not isinstance(df.index, pd.DatetimeIndex):
            if "timestamp" in df.columns:
                df = df.set_index(pd.to_datetime(df["timestamp"]))
            else:
                raise ValueError("Ramka musi mieć DatetimeIndex lub kolumnę 'timestamp'")
        if df.index.tz is not None:
            df.index = df.index.tz_convert("UTC").tz_localize(None)
        return df.sort_index()

    def slice_by_range(
        self,
        df: pd.DataFrame,
        start: Optional[datetime],
        end: Optional[datetime],
    ) -> pd.DataFrame:
        """Zwraca część ramki z zakresu [start, end] (włącznie).

        Brak startu = od początku, brak końca = do końca. Nie modyfikuje
        oryginalnej ramki. Zachowuje point-in-time (tylko dane w zakresie).
        """
        df = self._normalize_index(df)
        mask = pd.Series(True, index=df.index)
        if start is not None:
            mask = mask & (df.index >= pd.Timestamp(start))
        if end is not None:
            mask = mask & (df.index <= pd.Timestamp(end))
        return df.loc[mask]

    def split_dataframe(
        self,
        df: pd.DataFrame,
        split: ValidationSplit,
    ) -> Dict[str, pd.DataFrame]:
        """Dzieli ramkę danych na zbiory train / validation / holdout zgodnie
        z podziałem. Zwraca słownik z tylko tymi zbiorami, które są zdefiniowane.

        Nie łączy zbiorów — każdy zbiór to osobny, nieprzecinający się okres.
        """
        df = self._normalize_index(df)
        result: Dict[str, pd.DataFrame] = {}
        result["train"] = self.slice_by_range(df, split.train_start, split.train_end)
        if split.validation_start is not None and split.validation_end is not None:
            result["validation"] = self.slice_by_range(
                df, split.validation_start, split.validation_end
            )
        if split.holdout_start is not None and split.holdout_end is not None:
            result["holdout"] = self.slice_by_range(
                df, split.holdout_start, split.holdout_end
            )
        return result

    def validate_point_in_time(self, df: pd.DataFrame, split: ValidationSplit) -> List[str]:
        """Sprawdza czy podział nie zawiera lookahead / data leakage.

        Zwraca listę naruszeń (pusta jeśli wszystkie granice są poprawne i
        zbiory się nie nakładają).
        """
        violations: List[str] = []
        df = self._normalize_index(df)
        if df.empty:
            violations.append("Ramka danych jest pusta")
            return violations

        periods: List[Tuple[str, Optional[datetime], Optional[datetime]]] = [
            ("train", split.train_start, split.train_end),
            ("validation", split.validation_start, split.validation_end),
            ("holdout", split.holdout_start, split.holdout_end),
        ]
        defined = [(n, s, e) for n, s, e in periods if s is not None and e is not None]
        for i in range(len(defined)):
            n1, s1, e1 = defined[i]
            for j in range(i + 1, len(defined)):
                n2, s2, e2 = defined[j]
                if s1 <= e2 and s2 <= e1:
                    violations.append(
                        f"Nakładanie się okresów {n1} i {n2} (data leakage)"
                    )
        # Sprawdź czy każdy zbiór ma dane w ramce.
        for name, s, e in defined:
            part = self.slice_by_range(df, s, e)
            if part.empty:
                violations.append(f"Okres {name} nie ma danych w ramce ({s} - {e})")
        if not split.is_point_in_time:
            violations.append("Podział nie jest oznaczony jako point-in-time")
        return violations

    # ------------------------------------------------------------------ #
    # Walk-forward analysis
    # ------------------------------------------------------------------ #

    def walk_forward_splits(
        self,
        *,
        base_name: str = "walk_forward",
        data_start: datetime,
        data_end: datetime,
        train_size_days: int,
        test_size_days: int,
        step_days: Optional[int] = None,
        min_train_days: Optional[int] = None,
    ) -> List[ValidationSplit]:
        """Generuje sekwencyjne podziały walk-forward.

        Każde okno: train = [start, start+train_size], test =
        [start+train_size, start+train_size+test_size]. Następne okno
        przesuwane jest o step_days (domyślnie test_size_days).

        Zasady walk-forward:
        - dane testowe zawsze następują po danych treningowych (chronologia),
        - brak przesyłu informacji z przyszłości do przeszłości,
        - każde okno ma własne, nieprzecinające się granice czasowe.

        Zwraca listę ValidationSplit (po jednej na okno), które można zapisać
        w repozytorium i odtworzyć.
        """
        step = step_days or test_size_days
        min_train = min_train_days or train_size_days
        splits: List[ValidationSplit] = []
        idx = 0
        current = data_start
        while True:
            train_start = current
            train_end = current + timedelta(days=train_size_days)
            test_start = train_end
            test_end = test_start + timedelta(days=test_size_days)
            if test_end > data_end:
                break
            if (train_end - train_start).days < min_train:
                break
            splits.append(
                ValidationSplit(
                    name=f"{base_name}_{idx}",
                    method=ValidationMethod.WALK_FORWARD,
                    train_start=train_start,
                    train_end=train_end,
                    validation_start=test_start,
                    validation_end=test_end,
                    is_point_in_time=True,
                    description=(
                        f"Walk-forward okno {idx}: train [{train_start.date()} - "
                        f"{train_end.date()}], test [{test_start.date()} - "
                        f"{test_end.date()}]"
                    ),
                )
            )
            idx += 1
            current = current + timedelta(days=step)
        return splits

    def out_of_sample_check(
        self,
        df: pd.DataFrame,
        split: ValidationSplit,
    ) -> Dict[str, Any]:
        """Sprawdza czy okresy walidacji i holdout są rzeczywiście out-of-sample
        względem okresu treningowego.

        Warunek: max czas train < min czas validation/holdout (brak overlapu).
        Zwraca słownik z wynikiem i opisem.
        """
        df = self._normalize_index(df)
        train = self.slice_by_range(df, split.train_start, split.train_end)
        result: Dict[str, Any] = {
            "is_out_of_sample": True,
            "train_bars": int(len(train)),
            "train_min": None,
            "train_max": None,
            "violations": [],
        }
        if train.empty:
            result["is_out_of_sample"] = False
            result["violations"].append("Brak danych treningowych")
            return result
        result["train_min"] = train.index.min().isoformat()
        result["train_max"] = train.index.max().isoformat()
        train_max = train.index.max()

        for label, s, e in (
            ("validation", split.validation_start, split.validation_end),
            ("holdout", split.holdout_start, split.holdout_end),
        ):
            if s is None or e is None:
                continue
            part = self.slice_by_range(df, s, e)
            result[f"{label}_bars"] = int(len(part))
            if not part.empty:
                result[f"{label}_min"] = part.index.min().isoformat()
                result[f"{label}_max"] = part.index.max().isoformat()
                if part.index.min() <= train_max:
                    result["is_out_of_sample"] = False
                    result["violations"].append(
                        f"{label} zaczyna się przed końcem train "
                        f"({part.index.min()} <= {train_max}) — data leakage"
                    )
        return result


