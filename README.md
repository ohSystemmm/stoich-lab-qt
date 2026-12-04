# StoichLab Qt

An interactive **PySide6 (Qt 6)** desktop simulator for chemical stoichiometry, mass balance conservation, and reversible weight reactions.

## Preview
![StoichLab Qt preview](assets/v2-preview.png)

## Features

- **Interactive Stoichiometry & Mass-Balance Table**
  - Powered by Qt's `QAbstractTableModel` + `QSortFilterProxyModel` (`QTableView`) with numeric sorting, live role filtering (`All Roles` / `Reactant` / `Product`), and text search.
  - Inline editable inputs (`Species`, `Role`, `Coeff (ν)`, `Molar Mass (g/mol)`, `Input Mass (g)`) with cell-level validation highlighting and live error/warning banners.
  - Displays stoichiometric ratios, `Input Mass (g)`, `Output Mass (g)`, `Δ Mass (g)`, `Output (mol)`, inline `Mass Share (%)` proportion bars, and limiting/excess reactant status, plus a pinned mass-conservation totals bar and CSV export.
- **Custom Reaction Equation Parser**
  - Enter standard chemical equations directly in the equation bar (e.g. `2 H2 + O2 -> 2 H2O`, `Ca(OH)2 + 2 HCl -> CaCl2 + 2 H2O`, `CuSO4·5H2O -> CuSO4 + 5 H2O`, or reversible reactions with `<=>` / `⇌`).
  - Automatically computes IUPAC molar masses from chemical formulas, detects reversibility, and populates species, roles, and stoichiometric coefficients.
- **Live Reaction Visualization & Step Scrubber**
  - Custom `QPainter` time-series trajectory chart (with interactive hover readouts and click-to-inspect step selection) and an Input vs. Output mass comparison bar chart including `Σ Total` conservation status.
  - Play/Pause step playback, `t = 0` / `Final` quick jumps, and a Selected Species Inspector panel.
- **English / German Language Switcher**
  - Switch dynamically between **English** and **Deutsch** from `Settings → Language` (`Einstellungen → Sprache`). Always launches in English by default without persisting across sessions.


## Dependencies

- Python `>= 3.11`
- `PySide6 >= 6.8.0`
- `pytest >= 8.0.0` (tests)
- `pyinstaller >= 6.0.0` (standalone `.exe` packaging)

Install dependencies into your virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Running & Building

Using the `Makefile` (GNU Make):

```powershell
# Generate icon/UI resources and launch the application
make run

# Run the full unit and Qt UI test suite
make test

# Build a standalone Windows executable (dist/StoichLabQt.exe) with embedded icon
make build

# Build as a folder distribution instead of a single file
make build MODE=onedir

# Remove build artifacts
make clean
```

Or run directly without `make`:

```powershell
.\.venv\Scripts\python.exe scripts\build_resources.py
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m stoich_lab
```

## Testing

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```