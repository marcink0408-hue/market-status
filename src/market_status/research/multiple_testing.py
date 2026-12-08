"""Korekta wielokrotnych porównań i zabezpieczenie przed overfittingiem RESEARCH.

Rejestruje liczbę przeprowadzonych prób badawczych i udostępnia metody statystyczne
z jawnymi wymaganiami wejściowymi, opisem założeń i ograniczeń:
- korekta Bonferroni,
- korekta Holm,
- kontrola False Discovery Rate (Benjamini-Hochberg),
- Probability of Backtest Overfitting (PBO),
- Deflated Sharpe Ratio (DSR).

Jeśli danych jest za mało, metoda zwraca None z opisem ograniczenia i nie
przedstawia wyniku jako wiarygodnego dowodu.

Nie oblicza metod statystycznych "pozornie" — każda metoda sprawdza czy spełnione
są jej wymagania wejściowe i informuje o ograniczeniach interpretacji.

Nie pobiera danych z sieci. Nie tworzy drugiego backtestingu.
"""

from __future__ import annotations

from typing import Optional, List, Dict, Any, Tuple
import math

from .contracts_research import MultipleTestingInfo


class MultipleTestingCorrector:
    """Koordynator rejestracji prób badawczych i korekty wielokrotnych porównań."""

    # ------------------------------------------------------------------ #
    # Rejestracja liczby prób
    # ------------------------------------------------------------------ #

    def build_info(
        self,
        *,
        n_strategy_variants_tested: int = 0,
        n_parameter_configs_tested: int = 0,
        n_instruments_tested: int = 0,
        n_timeframes_tested: int = 0,
        n_hypotheses_analyzed: int = 0,
        n_variants_rejected: int = 0,
        n_variants_selected: int = 0,
        total_tests: Optional[int] = None,
    ) -> MultipleTestingInfo:
        """Tworzy MultipleTestingInfo z liczbą przeprowadzonych prób.

        Łączna liczba testów to suma wszystkich kategorii (jeśli total_tests
        nie podana) — używana do korekty wielokrotnych porównań.
        """
        if total_tests is None:
            total_tests = (
                n_strategy_variants_tested
                + n_parameter_configs_tested
                + n_instruments_tested
                + n_timeframes_tested
                + n_hypotheses_analyzed
            )
        return MultipleTestingInfo(
            n_strategy_variants_tested=n_strategy_variants_tested,
            n_parameter_configs_tested=n_parameter_configs_tested,
            n_instruments_tested=n_instruments_tested,
            n_timeframes_tested=n_timeframes_tested,
            n_hypotheses_analyzed=n_hypotheses_analyzed,
            n_variants_rejected=n_variants_rejected,
            n_variants_selected=n_variants_selected,
            total_tests=int(total_tests),
        )

    # ------------------------------------------------------------------ #
    # Korekta Bonferroni
    # ------------------------------------------------------------------ #

    def bonferroni(self, p_values: List[float], alpha: float = 0.05) -> Dict[str, Any]:
        """Korekta Bonferroni.

        Wymagania: lista p-value (niepusta, każda w [0,1]).
        Skorygowany alpha = alpha / m (m = liczba testów).
        Hipoteza odrzucana gdy p <= alpha/m.

        Ograniczenia: bardzo konservatywna przy dużej liczbie testów (zwiększa
        ryzyko błędu II rodzaju — odrzucenie prawdziwie skutecznej strategii).
        """
        return self._bonferroni_holm(p_values, alpha, method="bonferroni")

    def holm(self, p_values: List[float], alpha: float = 0.05) -> Dict[str, Any]:
        """Korekta Holm (krok po kroku, mniej konservatywna niż Bonferroni).

        Wymagania: lista p-value (niepusta, każda w [0,1]).
        Sortuje p-value rosnąco; i-ta (od 1) porównywana z alpha/(m-i+1).

        Ograniczenia: nadal konservatywna; zakłada niezależność lub dodatnią
        zależność testów.
        """
        return self._bonferroni_holm(p_values, alpha, method="holm")

    def _bonferroni_holm(
        self, p_values: List[float], alpha: float, method: str
    ) -> Dict[str, Any]:
        if not p_values:
            return {
                "method": method,
                "alpha": alpha,
                "m": 0,
                "adjusted_alpha": None,
                "rejected": [],
                "valid": False,
                "requirements_met": False,
                "insufficient_data_reason": "Brak p-value do korekty.",
            }
        for p in p_values:
            if p is None or not (0.0 <= p <= 1.0):
                return {
                    "method": method,
                    "alpha": alpha,
                    "m": len(p_values),
                    "adjusted_alpha": None,
                    "rejected": [],
                    "valid": False,
                    "requirements_met": False,
                    "insufficient_data_reason": "Nieprawidłowe p-value (spoza [0,1] lub None).",
                }
        m = len(p_values)
        adjusted_alpha = alpha / m if method == "bonferroni" else None
        indexed = sorted(enumerate(p_values), key=lambda x: x[1])
        rejected: List[bool] = [False] * m
        if method == "bonferroni":
            for i, p in indexed:
                rejected[i] = p <= adjusted_alpha
        else:  # holm
            for rank, (i, p) in enumerate(indexed, start=1):
                threshold = alpha / (m - rank + 1)
                if p <= threshold:
                    rejected[i] = True
                else:
                    break
        return {
            "method": method,
            "alpha": alpha,
            "m": m,
            "adjusted_alpha": adjusted_alpha,
            "rejected": rejected,
            "rejected_indices": [i for i, r in enumerate(rejected) if r],
            "valid": True,
            "requirements_met": True,
            "insufficient_data_reason": None,
            "notes": [
                f"{method.upper()}: m={m} testów, skorygowany poziom istotności "
                f"{adjusted_alpha if adjusted_alpha is not None else 'krok po kroku (Holm)'}"
            ],
        }

    # ------------------------------------------------------------------ #
    # Kontrola FDR (Benjamini-Hochberg)
    # ------------------------------------------------------------------ #

    def fdr(self, p_values: List[float], q: float = 0.05) -> Dict[str, Any]:
        """Kontrola False Discovery Rate (Benjamini-Hochberg).

        Wymagania: lista p-value (niepusta, każda w [0,1]).
        Sortuje p-value rosnąco; znajduje największe k takie że p_(k) <= k/m * q.
        Odrzuca wszystkie p_(1)..p_(k).

        Ograniczenia: umożliwia część fałszywych odrzuceń (proporción q), co
        jest mniej konservatywne niż Bonferroni/Holm — odpowiednie gdy testujemy
        wiele hipotez i akceptujemy pewien odsetek fałszywych pozytywów.
        """
        if not p_values:
            return {
                "method": "fdr_bh",
                "q": q,
                "m": 0,
                "rejected": [],
                "valid": False,
                "requirements_met": False,
                "insufficient_data_reason": "Brak p-value do kontroli FDR.",
            }
        for p in p_values:
            if p is None or not (0.0 <= p <= 1.0):
                return {
                    "method": "fdr_bh",
                    "q": q,
                    "m": len(p_values),
                    "rejected": [],
                    "valid": False,
                    "requirements_met": False,
                    "insufficient_data_reason": "Nieprawidłowe p-value (spoza [0,1] lub None).",
                }
        m = len(p_values)
        indexed = sorted(enumerate(p_values), key=lambda x: x[1])
        rejected: List[bool] = [False] * m
        max_k = 0
        for rank, (i, p) in enumerate(indexed, start=1):
            if p <= (rank / m) * q:
                max_k = rank
        for rank, (i, p) in enumerate(indexed, start=1):
            if rank <= max_k:
                rejected[i] = True
        return {
            "method": "fdr_bh",
            "q": q,
            "m": m,
            "rejected": rejected,
            "rejected_indices": [i for i, r in enumerate(rejected) if r],
            "valid": True,
            "requirements_met": True,
            "insufficient_data_reason": None,
            "notes": [f"FDR (Benjamini-Hochberg): q={q}, m={m}, odrzucono {max_k} hipotez."],
        }

    # ------------------------------------------------------------------ #
    # Probability of Backtest Overfitting (PBO)
    # ------------------------------------------------------------------ #

    def pbo(
        self,
        sharpe_ratios: List[float],
        *,
        threshold: float = 0.0,
        min_backtests: int = 30,
    ) -> Dict[str, Any]:
        """Probability of Backtest Overfitting (PBO).

        Szacuje prawdopodobieństwo, że najlepszy Sharpe z wielu backtestów jest
        efektem overfittingu (czyli że prawdziwy Sharpe poniżej progu `threshold`),
        a nie rzeczywistą przewagą.

        Wymagania wejściowe:
        - sharpe_ratios: lista Sharpe ratios z jednotlivych backtestów (niepusta);
        - n_backtests >= min_backtests (domyślnie 30) — poniżej tej liczby PBO
          jest uznawane za niewiarygodne;
        - threshold: próg Sharpe'a uznawany za "brak przewagi" (domyślnie 0.0).

        Zwraca słownik z pbo (None jeśli niewystarczające dane),
        pbo_requirements_met, oraz opis ograniczeń.

        Ograniczenia: PBO zakłada rozkład Sharpe'ów i jest estymatem; nie daje
        pewności absolutnej. Im więcej backtestów, tym wyższe PBO dla tego samego
        najlepszego Sharpe'a — stąd najlepszy wynik z dużej liczby prób nie jest
        niezależnym dowodem skuteczności.
        """
        result: Dict[str, Any] = {
            "method": "pbo",
            "threshold": threshold,
            "n_backtests": len(sharpe_ratios),
            "min_backtests": min_backtests,
            "pbo": None,
            "pbo_requirements_met": False,
            "best_sharpe": None,
            "insufficient_data_reason": None,
            "notes": [],
        }

        if not sharpe_ratios:
            result["insufficient_data_reason"] = "Brak Sharpe ratios do obliczenia PBO."
            return result
        for s in sharpe_ratios:
            if s is None or not math.isfinite(s):
                result["insufficient_data_reason"] = "Nieprawidłowy Sharpe ratio (None lub nie skończony)."
                return result

        n = len(sharpe_ratios)
        result["best_sharpe"] = round(max(sharpe_ratios), 4)

        if n < min_backtests:
            result["insufficient_data_reason"] = (
                f"Za mało backtestów ({n} < {min_backtests}) — PBO niewiarygodne. "
                f"PBO wymaga wystarczającej liczby prób aby oszacować overfitting."
            )
            return result

        # Obliczenie PBO zgodnie z podejściem López de Prado (uproszczone).
        # Przy założeniu Sharpe'ów ~ N(mu, sigma), prawdopodobieństwo że
        # najlepszy Sharpe przekracza threshold wyłącznie przez overfitting
        # rośnie wraz z n. Szacunek: PBO ≈ 1 - (1 - p_single)^n, gdzie
        # p_single = P(Single SR > threshold | true SR <= threshold).
        # Przy verdadero mu=threshold, p_single = 0.5 (symetria rozkładu).
        # To daje górne oszacowanie PBO (pesymistyczne, konservatywne).
        mean_sr = sum(sharpe_ratios) / n
        variance = sum((s - mean_sr) ** 2 for s in sharpe_ratios) / max(1, n - 1)
        sigma = math.sqrt(variance)

        if sigma == 0:
            # Wszystkie Sharpe identyczne — brak rozproszenia, overfitting nie
            # można oszacować z tej próby.
            result["insufficient_data_reason"] = (
                "Zerowe odchylenie standardowe Sharpe'ów — nie można oszacować overfittingu."
            )
            return result

        # Prawdopodobieństwo że jeden backtest (prawdziwy SR <= threshold)
        # daje obserwowany wynik powyżej threshold (aproksymacja normalna).
        z = (threshold - mean_sr) / sigma
        # Φ(-z) = P(N(0,1) <= -z) — aproksymacja funkcji dystrybuanty normalnej.
        p_single = self._normal_cdf(-z)
        p_single = min(max(p_single, 0.0), 1.0)

        # PBO: prawdopodobieństwo że co najmniej jeden z n backtestów przekracza
        # threshold wyłącznie przez case (overfitting).
        pbo = 1.0 - (1.0 - p_single) ** n
        result["pbo"] = round(pbo, 4)
        result["pbo_requirements_met"] = True
        result["mean_sharpe"] = round(mean_sr, 4)
        result["sigma_sharpe"] = round(sigma, 4)
        result["notes"] = [
            f"PBO: n={n} backtestów, najlepszy Sharpe={result['best_sharpe']}, "
            f"threshold={threshold}, PBO≈{pbo:.3f}. "
            f"Im wyższe PBO, tym większe ryzyko że najlepszy wynik to overfitting."
        ]
        return result

    @staticmethod
    def _normal_cdf(x: float) -> float:
        """Aproksymacja funkcji dystrybuanty rozkładu N(0,1)."""
        return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

    # ------------------------------------------------------------------ #
    # Deflated Sharpe Ratio (DSR)
    # ------------------------------------------------------------------ #

    def dsr(
        self,
        returns: List[float],
        *,
        sr_benchmark: float = 0.0,
        min_returns: int = 30,
    ) -> Dict[str, Any]:
        """Deflated Sharpe Ratio (DSR).

        Szacuje prawdopodobieństwo, że obserwowany Sharpe ratio przekracza
        benchmark `sr_benchmark`, uwzględniając:
        - liczbę zwrotów (n),
        - skew i kurtosis szeregu zwrotów (nie-symetria i grubo ogonów).

        Wymagania wejściowe:
        - returns: szereg zwrotów (niepusta lista skończonych liczb);
        - n >= min_returns (domyślnie 30) — poniżej tej liczby DSR uznaje się
          za niewiarygodne;
        - sr_benchmark: Sharpe ratio odniesienia (domyślnie 0.0, czyli brak
          przewagi nad bezryzykiem).

        Zwraca słownik z dsr (None jeśli niewystarczające dane),
        dsr_requirements_met, oraz opis ograniczeń.

        Ograniczenia: DSR zakłada, że zwroty mogą być emulowane z rozkładu
        o obliczonych momentach (mean, std, skew, kurtosis). Przy małej próbie
        estymacja skew/kurtosis jest obarczona dużym błędem — stąd wymóg min_returns.
        """
        result: Dict[str, Any] = {
            "method": "dsr",
            "sr_benchmark": sr_benchmark,
            "n_returns": len(returns),
            "min_returns": min_returns,
            "dsr": None,
            "dsr_requirements_met": False,
            "observed_sr": None,
            "insufficient_data_reason": None,
            "notes": [],
        }

        if not returns:
            result["insufficient_data_reason"] = "Brak zwrotów do obliczenia DSR."
            return result
        for r in returns:
            if r is None or not math.isfinite(r):
                result["insufficient_data_reason"] = "Nieprawidłowy zwrot (None lub nie skończony)."
                return result

        n = len(returns)
        if n < min_returns:
            result["insufficient_data_reason"] = (
                f"Za mało zwrotów ({n} < {min_returns}) — DSR niewiarygodne. "
                f"Estymacja skew/kurtosis wymaga większej próby."
            )
            return result

        mean_r = sum(returns) / n
        variance = sum((r - mean_r) ** 2 for r in returns) / max(1, n - 1)
        std_r = math.sqrt(variance)
        if std_r == 0:
            result["insufficient_data_reason"] = "Zerowe odchylenie standardowe zwrotów — DSR nieobliczalne."
            return result

        observed_sr = mean_r / std_r
        result["observed_sr"] = round(observed_sr, 4)

        # Skew i kurtosis (próbkowe).
        m3 = sum((r - mean_r) ** 3 for r in returns) / n
        m4 = sum((r - mean_r) ** 4 for r in returns) / n
        skew = m3 / (std_r ** 3) if std_r > 0 else 0.0
        kurt = m4 / (std_r ** 4) if std_r > 0 else 0.0
        result["skew"] = round(skew, 4)
        result["kurtosis"] = round(kurt, 4)

        # DSR (López de Prado): P(SR_true > sr_benchmark | emulowane Sharpe'y).
        # Aproksymacja: emulowane Sharpe'e podlegają rozkładowi o mean=observed_sr
        # i std zależnym od skew/kurtosis/n. Std emulowanego Sharpe'a ≈
        # sqrt((1 + 0.5*skew^2 + ... ) / n). Używamy wzoru aproximacyjnego:
        # Var(SR) ≈ (1 + 0.5*skew^2) / n   (uproszczone, ignorując kurtosis wyżej)
        # oraz poprawka na kurtosis w ogonach.
        var_sr_approx = (1.0 + 0.5 * skew ** 2) / n
        # Dodatkowa poprawka kurtosis (większe ogony = większa niepewność SR).
        var_sr_approx *= (1.0 + max(0.0, kurt - 3.0) / n)
        std_sr_emul = math.sqrt(max(var_sr_approx, 1e-12))

        # Prawdopodobieństwo że prawdziwy SR > sr_benchmark (rozkład normalny
        # emulowanych Sharpe'ów centered at observed_sr).
        z = (observed_sr - sr_benchmark) / std_sr_emul
        dsr_prob = self._normal_cdf(z)
        result["dsr"] = round(dsr_prob, 4)
        result["dsr_requirements_met"] = True
        result["std_sr_emulated"] = round(std_sr_emul, 6)
        result["notes"] = [
            f"DSR: n={n} zwrotów, observed Sharpe={observed_sr:.3f}, "
            f"benchmark={sr_benchmark}, skew={skew:.2f}, kurtosis={kurt:.2f}, "
            f"DSR≈{dsr_prob:.3f}. "
            f"DSR bliskie 1 = wysokie prawdopodobieństwo że przewaga > benchmark."
        ]
        return result


