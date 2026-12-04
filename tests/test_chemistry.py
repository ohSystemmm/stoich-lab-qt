from __future__ import annotations

import pytest

from stoich_lab.core.chemistry import (
    ReactionParseError,
    calculate_molar_mass,
    format_formula_unicode,
    parse_formula,
    parse_reaction_equation,
)
from stoich_lab.core.simulation import SpeciesRole, run_simulation


def test_parse_formula_with_parentheses_and_hydrates() -> None:
    assert parse_formula("H2O") == {"H": 2.0, "O": 1.0}
    assert parse_formula("Ca(OH)2") == {"Ca": 1.0, "O": 2.0, "H": 2.0}
    assert parse_formula("Al2(SO4)3") == {"Al": 2.0, "S": 3.0, "O": 12.0}
    assert parse_formula("CuSO4·5H2O") == {"Cu": 1.0, "S": 1.0, "O": 9.0, "H": 10.0}

    assert calculate_molar_mass("H2O") == pytest.approx(18.015, abs=1e-2)
    assert calculate_molar_mass("Ca(OH)2") == pytest.approx(74.092, abs=1e-2)
    assert format_formula_unicode("Ca(OH)2") == "Ca(OH)₂"
    assert format_formula_unicode("CuSO4.5H2O") == "CuSO₄·5H₂O"


def test_parse_reaction_equation_irreversible_and_reversible() -> None:
    params = parse_reaction_equation("CaCO3 -> CaO + CO2")
    assert params.reverse_rate_pct == 0.0
    assert len(params.species) == 3
    assert params.species[0].symbol == "CaCO₃"
    assert params.species[0].role == SpeciesRole.REACTANT
    assert params.species[0].molar_mass == pytest.approx(100.086, abs=1e-2)
    assert params.species[1].role == SpeciesRole.PRODUCT
    assert params.species[2].role == SpeciesRole.PRODUCT

    result = run_simulation(params)
    assert result.is_valid
    assert result.step_summaries[-1].is_equation_balanced
    assert result.step_summaries[-1].is_mass_conserved

    rev_params = parse_reaction_equation("N2 + 3 H2 <=> 2 NH3")
    assert rev_params.reverse_rate_pct > 0.0
    assert rev_params.species[1].stoich_coeff == pytest.approx(3.0)
    assert rev_params.species[2].stoich_coeff == pytest.approx(2.0)


def test_parse_reaction_equation_rejects_invalid_inputs() -> None:
    with pytest.raises(ReactionParseError) as exc_empty:
        parse_reaction_equation("   ")
    assert exc_empty.value.key == "parse_empty_equation"

    with pytest.raises(ReactionParseError) as exc_arrow:
        parse_reaction_equation("2 H2 + O2")
    assert exc_arrow.value.key == "parse_missing_arrow"

    with pytest.raises(ReactionParseError) as exc_elem:
        parse_reaction_equation("2 Xx + O2 -> 2 XxO")
    assert exc_elem.value.key == "parse_unknown_element"