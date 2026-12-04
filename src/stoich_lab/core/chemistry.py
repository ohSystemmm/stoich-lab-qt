from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from stoich_lab.core.simulation import SimulationParams

ATOMIC_MASSES: dict[str, float] = {
    "H": 1.008, "He": 4.0026,
    "Li": 6.94, "Be": 9.0122, "B": 10.81, "C": 12.011, "N": 14.007, "O": 15.999, "F": 18.998, "Ne": 20.180,
    "Na": 22.990, "Mg": 24.305, "Al": 26.982, "Si": 28.085, "P": 30.974, "S": 32.06, "Cl": 35.45, "Ar": 39.948,
    "K": 39.098, "Ca": 40.078, "Sc": 44.956, "Ti": 47.867, "V": 50.942, "Cr": 51.996, "Mn": 54.938, "Fe": 55.845,
    "Co": 58.933, "Ni": 58.693, "Cu": 63.546, "Zn": 65.38, "Ga": 69.723, "Ge": 72.630, "As": 74.922, "Se": 78.971,
    "Br": 79.904, "Kr": 83.798,
    "Rb": 85.468, "Sr": 87.62, "Y": 88.906, "Zr": 91.224, "Nb": 92.906, "Mo": 95.95, "Tc": 98.0, "Ru": 101.07,
    "Rh": 102.91, "Pd": 106.42, "Ag": 107.87, "Cd": 112.41, "In": 114.82, "Sn": 118.71, "Sb": 121.76, "Te": 127.60,
    "I": 126.90, "Xe": 131.29,
    "Cs": 132.91, "Ba": 137.33, "La": 138.91, "Ce": 140.12, "Pr": 140.91, "Nd": 144.24, "Pm": 145.0, "Sm": 150.36,
    "Eu": 151.96, "Gd": 157.25, "Tb": 158.93, "Dy": 162.50, "Ho": 164.93, "Er": 167.26, "Tm": 168.93, "Yb": 173.05,
    "Lu": 174.97, "Hf": 178.49, "Ta": 180.95, "W": 183.84, "Re": 186.21, "Os": 190.23, "Ir": 192.22, "Pt": 195.08,
    "Au": 196.97, "Hg": 200.59, "Tl": 204.38, "Pb": 207.2, "Bi": 208.98, "Po": 209.0, "At": 210.0, "Rn": 222.0,
    "Fr": 223.0, "Ra": 226.0, "Ac": 227.0, "Th": 232.04, "Pa": 231.04, "U": 238.03, "Np": 237.0, "Pu": 244.0,
    "Am": 243.0, "Cm": 247.0, "Bk": 247.0, "Cf": 251.0, "Es": 252.0, "Fm": 257.0, "Md": 258.0, "No": 259.0,
    "Lr": 266.0, "Rf": 267.0, "Db": 268.0, "Sg": 269.0, "Bh": 270.0, "Hs": 277.0, "Mt": 278.0, "Ds": 281.0,
    "Rg": 282.0, "Cn": 285.0, "Nh": 286.0, "Fl": 289.0, "Mc": 290.0, "Lv": 293.0, "Ts": 294.0, "Og": 294.0,
}

COMMON_NAMES: dict[str, str] = {
    "H2": "Hydrogen",
    "O2": "Oxygen",
    "N2": "Nitrogen",
    "Cl2": "Chlorine",
    "H2O": "Water",
    "CO2": "Carbon Dioxide",
    "CO": "Carbon Monoxide",
    "CH4": "Methane",
    "C2H6": "Ethane",
    "C3H8": "Propane",
    "NH3": "Ammonia",
    "HCl": "Hydrochloric Acid",
    "NaOH": "Sodium Hydroxide",
    "NaCl": "Sodium Chloride",
    "H2SO4": "Sulfuric Acid",
    "CaCO3": "Calcium Carbonate",
    "CaO": "Calcium Oxide",
    "Ca(OH)2": "Calcium Hydroxide",
    "C6H12O6": "Glucose",
    "Fe2O3": "Iron(III) Oxide",
}

_SUBSCRIPT_TO_ASCII = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_ASCII_TO_SUBSCRIPT = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")

_TOKEN_RE = re.compile(r"([A-Z][a-z]?|\d+(?:\.\d+)?|[()\[\]])")
_LEADING_COEFF_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(.+?)\s*$")
_CHARGE_SUFFIX_RE = re.compile(r"(?:\^\d*[+-]|\d*[+-])$")


class ReactionParseError(ValueError):
    def __init__(self, key: str, **kwargs: object) -> None:
        self.key = key
        self.kwargs = kwargs
        super().__init__(f"{key}: {kwargs}" if kwargs else key)


def normalize_formula(formula: str) -> str:
    cleaned = formula.strip().translate(_SUBSCRIPT_TO_ASCII)
    cleaned = cleaned.replace("·", ".").replace("•", ".").replace("*", ".")
    return cleaned


def format_formula_unicode(formula: str) -> str:
    ascii_formula = normalize_formula(formula)
    parts = ascii_formula.split(".")
    formatted_parts: list[str] = []
    for part in parts:
        match = re.match(r"^(\d+)(.+)$", part)
        if match:
            prefix, body = match.groups()
        else:
            prefix, body = "", part
        body_sub = re.sub(r"(?<=[A-Za-z\)\]])(\d+)", lambda m: m.group(1).translate(_ASCII_TO_SUBSCRIPT), body)
        formatted_parts.append(f"{prefix}{body_sub}")
    return "·".join(formatted_parts)


def _parse_formula_segment(segment: str) -> dict[str, float]:
    stripped = _CHARGE_SUFFIX_RE.sub("", segment.strip())
    if not stripped:
        raise ReactionParseError("parse_empty_formula")

    pos = 0
    stack: list[dict[str, float]] = [{}]
    open_brackets: list[str] = []
    matching = {")": "(", "]": "["}

    for match in _TOKEN_RE.finditer(stripped):
        if match.start() != pos:
            bad = stripped[pos : match.start()]
            raise ReactionParseError("parse_unexpected_token", token=bad, formula=segment)
        pos = match.end()
        token = match.group(1)

        if token in ("(", "["):
            open_brackets.append(token)
            stack.append({})
        elif token in (")", "]"):
            if not open_brackets or open_brackets[-1] != matching[token]:
                raise ReactionParseError("parse_unmatched_bracket", formula=segment)
            open_brackets.pop()
            raw_group = stack.pop()
            group = {k: v for k, v in raw_group.items() if not k.startswith("__")}
            for elem, count in group.items():
                stack[-1][elem] = stack[-1].get(elem, 0.0) + count
            stack[-1]["__last_group__"] = 0.0
            stack[-1]["__group_ref__"] = group
        elif token[0].isdigit():
            mult = float(token)
            if mult <= 0:
                raise ReactionParseError("parse_invalid_count", formula=segment)
            if "__group_ref__" in stack[-1]:
                group_ref: dict[str, float] = stack[-1].pop("__group_ref__")
                stack[-1].pop("__last_group__", None)
                for elem, count in group_ref.items():
                    stack[-1][elem] = stack[-1].get(elem, 0.0) + count * (mult - 1.0)
            elif "__last_elem__" in stack[-1]:
                last_elem: str = stack[-1].pop("__last_elem__")
                stack[-1][last_elem] = stack[-1].get(last_elem, 0.0) + (mult - 1.0)
            else:
                raise ReactionParseError("parse_unexpected_number", token=token, formula=segment)
        else:
            if token not in ATOMIC_MASSES:
                raise ReactionParseError("parse_unknown_element", element=token, formula=segment)
            stack[-1].pop("__group_ref__", None)
            stack[-1].pop("__last_group__", None)
            stack[-1][token] = stack[-1].get(token, 0.0) + 1.0
            stack[-1]["__last_elem__"] = token

    if pos != len(stripped):
        bad = stripped[pos:]
        raise ReactionParseError("parse_unexpected_token", token=bad, formula=segment)

    if open_brackets:
        raise ReactionParseError("parse_unmatched_bracket", formula=segment)

    result = {k: v for k, v in stack[0].items() if not k.startswith("__")}
    if not result:
        raise ReactionParseError("parse_empty_formula")
    return result


def parse_formula(formula: str) -> dict[str, float]:
    normalized = normalize_formula(formula)
    if not normalized:
        raise ReactionParseError("parse_empty_formula")

    totals: dict[str, float] = {}
    for raw_part in normalized.split("."):
        part = raw_part.strip()
        if not part:
            raise ReactionParseError("parse_unexpected_token", token=".", formula=formula)
        hydrate_match = _LEADING_COEFF_RE.match(part)
        if hydrate_match and not part[0].isalpha() and not part[0] in "([":
            mult = float(hydrate_match.group(1))
            sub_formula = hydrate_match.group(2)
        else:
            mult = 1.0
            sub_formula = part

        counts = _parse_formula_segment(sub_formula)
        for elem, count in counts.items():
            totals[elem] = totals.get(elem, 0.0) + count * mult
    return totals


def calculate_molar_mass(formula: str) -> float:
    counts = parse_formula(formula)
    return sum(ATOMIC_MASSES[elem] * count for elem, count in counts.items())


def _split_reaction_sides(equation: str) -> tuple[str, str, bool]:
    text = equation.strip()
    if not text:
        raise ReactionParseError("parse_empty_equation")

    arrows = [
        ("<=>", True),
        ("<->", True),
        ("⇌", True),
        ("-->", False),
        ("->", False),
        ("→", False),
        ("=", False),
    ]
    found: list[tuple[int, str, bool]] = []
    for arrow, rev in arrows:
        idx = text.find(arrow)
        if idx != -1:
            if text.find(arrow, idx + len(arrow)) != -1:
                raise ReactionParseError("parse_multiple_arrows")
            found.append((idx, arrow, rev))

    if not found:
        raise ReactionParseError("parse_missing_arrow")

    found.sort(key=lambda item: (item[0], -len(item[1])))
    idx, arrow, reversible = found[0]
    left = text[:idx].strip()
    right = text[idx + len(arrow) :].strip()
    if not left or not right:
        raise ReactionParseError("parse_missing_side")
    return left, right, reversible


def _split_terms(side: str) -> list[str]:
    terms: list[str] = []
    buf: list[str] = []
    depth = 0
    for i, ch in enumerate(side):
        if ch in "([":
            depth += 1
        elif ch in ")]" and depth > 0:
            depth -= 1

        if ch == "+" and depth == 0:
            prev_non_space = side[:i].rstrip()
            next_part = side[i + 1 :].lstrip()
            is_ion_charge = (
                bool(prev_non_space)
                and prev_non_space[-1] == "^"
            ) or (not next_part)
            if not is_ion_charge:
                term = "".join(buf).strip()
                if term:
                    terms.append(term)
                buf.clear()
                continue
        buf.append(ch)

    last_term = "".join(buf).strip()
    if last_term:
        terms.append(last_term)
    if not terms:
        raise ReactionParseError("parse_missing_side")
    return terms


def _parse_term(term: str) -> tuple[float, str, float]:
    cleaned = term.strip()
    if not cleaned:
        raise ReactionParseError("parse_empty_formula")

    coeff = 1.0
    formula_str = cleaned
    match = _LEADING_COEFF_RE.match(cleaned)
    if match:
        coeff = float(match.group(1))
        formula_str = match.group(2).strip()
        if coeff <= 0.0:
            raise ReactionParseError("parse_invalid_coeff", term=term)

    molar_mass = calculate_molar_mass(formula_str)
    ascii_norm = normalize_formula(formula_str)
    display_sym = format_formula_unicode(formula_str)
    return coeff, display_sym, molar_mass


def parse_reaction_equation(equation: str) -> SimulationParams:
    from stoich_lab.core.simulation import SimulationParams, SpeciesRole, SpeciesSpec

    left_raw, right_raw, reversible = _split_reaction_sides(equation)
    left_terms = _split_terms(left_raw)
    right_terms = _split_terms(right_raw)

    species: list[SpeciesSpec] = []
    seen_symbols: set[str] = set()

    for role, terms in ((SpeciesRole.REACTANT, left_terms), (SpeciesRole.PRODUCT, right_terms)):
        for term in terms:
            coeff, display_sym, molar_mass = _parse_term(term)
            key_lower = display_sym.lower()
            if key_lower in seen_symbols:
                raise ReactionParseError("parse_duplicate_species", symbol=display_sym)
            seen_symbols.add(key_lower)

            ascii_key = normalize_formula(display_sym)
            friendly_name = COMMON_NAMES.get(ascii_key, display_sym)
            default_mass = round(coeff * molar_mass, 3) if role == SpeciesRole.REACTANT else 0.0

            species.append(
                SpeciesSpec(
                    symbol=display_sym,
                    name=friendly_name,
                    role=role,
                    stoich_coeff=coeff,
                    molar_mass=round(molar_mass, 4),
                    input_mass=default_mass,
                )
            )

    return SimulationParams(
        reaction_name=equation.strip(),
        species=species,
        forward_rate_pct=20.0 if reversible else 25.0,
        reverse_rate_pct=10.0 if reversible else 0.0,
        steps=30 if reversible else 20,
    )