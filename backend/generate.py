"""Punkt wejścia backendu: generuje dane JSON dla frontendu."""

import json
import os

from .scanner import generate_all_data


def main():
    output = generate_all_data()

    # Zapis do frontend/data/<timeframe>.json
    data_dir = os.path.join(os.path.dirname(__file__), "..", "frontend", "data")
    os.makedirs(data_dir, exist_ok=True)

    for tf, tf_data in output["timeframes"].items():
        filepath = os.path.join(data_dir, f"{tf.lower()}.json")
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(tf_data, f, ensure_ascii=False, indent=2)

    # Zapis też na głównym poziomie dla GitHub Pages
    root_data_dir = os.path.join(os.path.dirname(__file__), "..", "data")
    os.makedirs(root_data_dir, exist_ok=True)
    for tf, tf_data in output["timeframes"].items():
        filepath = os.path.join(root_data_dir, f"{tf.lower()}.json")
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(tf_data, f, ensure_ascii=False, indent=2)

    print(f"Dane wygenerowane pomyślnie o {output['generated_at']}")


if __name__ == "__main__":
    main()