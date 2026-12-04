from __future__ import annotations

import pytest

from stoich_lab.core.simulation import (
    SimulationParams,
    SpeciesRole,
    SpeciesSpec,
    SpeciesStatusCode,
    get_presets,
    run_simulation,
)


def test_weight_reaction_matches_starter_equilibrium_and_conserves_mass() -> None:
    params = get_presets()["weight_exchange"]
    result = run_simulation(params)

    assert result.is_valid
    assert not result.validation_warnings

    assert result.species_mass_history["A"][0] == pytest.approx(200.0)
    assert result.species_mass_history["B"][0] == pytest.approx(0.0)
    assert result.species_mass_history["A"][1] == pytest.approx(180.0)
    assert result.species_mass_history["B"][1] == pytest.approx(20.0)
    assert result.species_mass_history["A"][2] == pytest.approx(166.0)
    assert result.species_mass_history["B"][2] == pytest.approx(34.0)

    for summary in result.step_summaries:
        assert summary.total_input_mass == pytest.approx(200.0)
        assert summary.total_output_mass == pytest.approx(200.0)
        assert summary.mass_residual == pytest.approx(0.0, abs=1e-9)
        assert summary.is_mass_conserved


def test_water_synthesis_limiting_reactant_and_mass_conservation() -> None:
    params = get_presets()["water_synthesis"]
    params.forward_rate_pct = 100.0
    params.steps = 1

    result = run_simulation(params)
    assert result.is_valid
    final_summary = result.step_summaries[-1]
    assert final_summary.limiting_reactant == "O₂"
    assert final_summary.is_equation_balanced
    assert final_summary.is_mass_conserved
    assert final_summary.total_input_mass == pytest.approx(74.0)
    assert final_summary.total_output_mass == pytest.approx(74.0, rel=1e-3)

    final_states = {s.symbol: s for s in result.step_states[-1]}
    assert final_states["O₂"].output_mass == pytest.approx(0.0, abs=1e-6)
    assert final_states["O₂"].status_code == SpeciesStatusCode.DEPLETED_LIMITING
    assert final_states["H₂"].output_mass > 0.0
    assert final_states["H₂O"].output_mass > 70.0


def test_unbalanced_stoichiometry_triggers_warning_and_imbalance() -> None:
    params = SimulationParams(
        reaction_name="Broken",
        species=[
            SpeciesSpec("A", "Species A", SpeciesRole.REACTANT, 1.0, 10.0, 100.0),
            SpeciesSpec("B", "Species B", SpeciesRole.PRODUCT, 1.0, 20.0, 0.0),
        ],
        forward_rate_pct=50.0,
        reverse_rate_pct=0.0,
        steps=5,
    )
    result = run_simulation(params)
    assert result.is_valid
    assert any(w.key == "warn_unbalanced_equation" for w in result.validation_warnings)
    assert not result.step_summaries[-1].is_equation_balanced
    assert not result.step_summaries[-1].is_mass_conserved


def test_invalid_inputs_produce_validation_errors() -> None:
    params = SimulationParams(
        reaction_name="Invalid",
        species=[
            SpeciesSpec("A", "A", SpeciesRole.REACTANT, -1.0, 0.0, -5.0),
            SpeciesSpec("A", "Dup", SpeciesRole.REACTANT, 1.0, 10.0, 10.0),
        ],
        forward_rate_pct=120.0,
        reverse_rate_pct=-1.0,
        steps=0,
    )
    result = run_simulation(params)
    assert not result.is_valid
    assert len(result.validation_errors) >= 5