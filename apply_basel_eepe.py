"""Recompute eepe_1y in 02_counterparty_exposure/summary.csv with the Basel weights.

project2_exposure.main() now uses basel_eepe(); this script applies the same function to
the saved profiles so the summary can be corrected without re-running the 20,000-path
simulation. It loads basel_eepe from project2_exposure.py by source, so the vendored
engines are not needed. Effective EE is the running maximum of the saved EE profile.
"""
import ast
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "02_counterparty_exposure"
FILES = {"Netted": "netted", "CSA": "csa", "No netting": "no_netting"}


def load_function(name):
    tree = ast.parse((ROOT / "project2_exposure.py").read_text(encoding="utf-8"))
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    scope = {"np": np}
    exec(compile(ast.Module(body=[node], type_ignores=[]), "project2_exposure.py", "exec"), scope)
    return scope[name]


def main():
    basel_eepe = load_function("basel_eepe")
    summary = pd.read_csv(OUT / "summary.csv")
    for i, row in summary.iterrows():
        d = pd.read_csv(OUT / f"{FILES[row.scenario]}_profile.csv")
        eee = np.maximum.accumulate(d.ee.to_numpy())
        new = basel_eepe(d.year.to_numpy(), eee, 1.0)
        print(f"{row.scenario}: trapezoid {row.eepe_1y:,.2f} -> Basel {new:,.2f} ({100 * (new / row.eepe_1y - 1):+.1f}%)")
        summary.loc[i, "eepe_1y"] = new
    summary.to_csv(OUT / "summary.csv", index=False)


if __name__ == "__main__":
    main()
