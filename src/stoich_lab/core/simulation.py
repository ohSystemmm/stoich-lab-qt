from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Any, Sequence


class SpeciesRole(str, Enum):
    REACTANT = "Reactant"
    PRODUCT = "Product"


class SpeciesStatusCode(str, Enum):
    DEPLETED_LIMITING = "depleted_limiting"
    LIMITING_REACTANT = "limiting_reactant"
    STOICHIOMETRIC = "stoichiometric"
    EXCESS_REACTANT = "excess_reactant"
    PRODUCT = "product"
    EQUILIBRIUM_PRODUCT = "equilibrium_product"


@dataclass(frozen=True, init=False)
class TranslatableMessage:
    key: str
    params: dict[str, Any]

    def __init__(self, key: str, **params: Any) -> None:
        object.__setattr__(self, "key", key)
        object.__setattr__(self, "params", params)


@dataclass
class SpeciesSpec:
    symbol: str
    name: str
    role: SpeciesRole
    stoich_coeff: float
    molar_mass: float  # g/mol
    input_mass: float  # g


@dataclass
class SimulationParams:
    reaction_name: str
    species: list[SpeciesSpec]
    forward_rate_pct: float = 100.0
    reverse_rate_pct: float = 0.0
    steps: int = 30
    preset_id: str | None = None


@dataclass
class SpeciesStepState:
    symbol: str
    name: str
    role: SpeciesRole
    stoich_coeff: float
    stoich_ratio: float
    molar_mass: float
    input_mass: float
    output_mass: float
    delta_mass: float
    input_moles: float
    output_moles: float
    mass_fraction_pct: float
    status_code: SpeciesStatusCode


@dataclass
class MassBalanceSummary:
    step_index: int
    total_steps: int
    total_input_mass: float
    total_output_mass: float
    mass_residual: float
    mass_residual_pct: float
    reactant_stoich_mass: float
    product_stoich_mass: float
    equation_mass_error: float
    is_equation_balanced: bool
    is_mass_conserved: bool
    limiting_reactant: str | None
    is_limiting_stoichiometric: bool
    reaction_equation: str
    status_message: TranslatableMessage


@dataclass
class SimulationResult:
    params: SimulationParams
    validation_errors: list[TranslatableMessage] = field(default_factory=list)
    validation_warnings: list[TranslatableMessage] = field(default_factory=list)
    time_points: list[int] = field(default_factory=list)
    species_mass_history: dict[str, list[float]] = field(default_factory=dict)
    species_mole_history: dict[str, list[float]] = field(default_factory=dict)
    step_states: list[list[SpeciesStepState]] = field(default_factory=list)
    step_summaries: list[MassBalanceSummary] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return len(self.validation_errors) == 0


def format_coeff(value: float) -> str:
    if math.isclose(value, round(value), abs_tol=1e-6):
        return str(int(round(value)))
    return f"{value:.3g}"


def build_reaction_equation(species: Sequence[SpeciesSpec], reversible: bool) -> str:
    reactants = [s for s in species if s.role == SpeciesRole.REACTANT]
    products = [s for s in species if s.role == SpeciesRole.PRODUCT]

    def _side(items: Sequence[SpeciesSpec]) -> str:
        if not items:
            return "?"
        parts = []
        for item in items:
            sym = item.symbol.strip() or "?"
            if math.isclose(item.stoich_coeff, 1.0, abs_tol=1e-6):
                parts.append(sym)
            else:
                parts.append(f"{format_coeff(item.stoich_coeff)} {sym}")
        return " + ".join(parts)

    arrow = " ⇌ " if reversible else " → "
    return f"{_side(reactants)}{arrow}{_side(products)}"


def validate_params(params: SimulationParams) -> tuple[list[TranslatableMessage], list[TranslatableMessage]]:
    errors: list[TranslatableMessage] = []
    warnings: list[TranslatableMessage] = []

    if not params.species:
        errors.append(TranslatableMessage("err_min_species"))
        return errors, warnings

    seen_symbols: set[str] = set()
    reactants: list[SpeciesSpec] = []
    products: list[SpeciesSpec] = []

    for idx, sp in enumerate(params.species, start=1):
        sym = sp.symbol.strip()
        label = sym if sym else f"#{idx}"
        if not sym:
            errors.append(TranslatableMessage("err_empty_symbol", row=idx))
        elif sym.lower() in seen_symbols:
            errors.append(TranslatableMessage("err_duplicate_symbol", row=idx, symbol=sym))
        else:
            seen_symbols.add(sym.lower())

        if not math.isfinite(sp.stoich_coeff) or sp.stoich_coeff <= 0.0:
            errors.append(TranslatableMessage("err_invalid_coeff", symbol=label))

        if not math.isfinite(sp.molar_mass) or sp.molar_mass <= 0.0:
            errors.append(TranslatableMessage("err_invalid_molar_mass", symbol=label))

        if not math.isfinite(sp.input_mass) or sp.input_mass < 0.0:
            errors.append(TranslatableMessage("err_negative_mass", symbol=label))

        if sp.role == SpeciesRole.REACTANT:
            reactants.append(sp)
        else:
            products.append(sp)

    if not reactants:
        errors.append(TranslatableMessage("err_no_reactant"))
    if not products:
        errors.append(TranslatableMessage("err_no_product"))

    if not math.isfinite(params.forward_rate_pct) or not (0.0 <= params.forward_rate_pct <= 100.0):
        errors.append(TranslatableMessage("err_forward_rate"))

    if not math.isfinite(params.reverse_rate_pct) or not (0.0 <= params.reverse_rate_pct <= 100.0):
        errors.append(TranslatableMessage("err_reverse_rate"))

    if params.steps < 1 or params.steps > 1000:
        errors.append(TranslatableMessage("err_steps_range"))

    if not errors:
        total_in = sum(sp.input_mass for sp in params.species)
        if total_in <= 0.0:
            warnings.append(TranslatableMessage("warn_zero_input_mass"))

        reactant_stoich_mass = sum(sp.stoich_coeff * sp.molar_mass for sp in reactants)
        product_stoich_mass = sum(sp.stoich_coeff * sp.molar_mass for sp in products)
        eq_diff = product_stoich_mass - reactant_stoich_mass
        eq_tol = max(1e-3, 1e-4 * max(reactant_stoich_mass, product_stoich_mass, 1.0))
        if abs(eq_diff) > eq_tol:
            warnings.append(
                TranslatableMessage(
                    "warn_unbalanced_equation",
                    reactants=reactant_stoich_mass,
                    products=product_stoich_mass,
                    diff=eq_diff,
                )
            )

        if params.forward_rate_pct == 0.0 and params.reverse_rate_pct == 0.0:
            warnings.append(TranslatableMessage("warn_zero_rates"))

    return errors, warnings


def run_simulation(params: SimulationParams) -> SimulationResult:
    errors, warnings = validate_params(params)
    result = SimulationResult(
        params=params,
        validation_errors=errors,
        validation_warnings=warnings,
    )
    if errors:
        return result

    species = params.species
    reactants = [sp for sp in species if sp.role == SpeciesRole.REACTANT]
    products = [sp for sp in species if sp.role == SpeciesRole.PRODUCT]

    k_f = params.forward_rate_pct / 100.0
    k_r = params.reverse_rate_pct / 100.0
    reversible = k_r > 0.0
    equation = build_reaction_equation(species, reversible=reversible)

    min_coeff = min(sp.stoich_coeff for sp in species)
    reactant_stoich_mass = sum(sp.stoich_coeff * sp.molar_mass for sp in reactants)
    product_stoich_mass = sum(sp.stoich_coeff * sp.molar_mass for sp in products)
    eq_error = product_stoich_mass - reactant_stoich_mass
    eq_tol = max(1e-3, 1e-4 * max(reactant_stoich_mass, product_stoich_mass, 1.0))
    is_eq_balanced = abs(eq_error) <= eq_tol

    total_input_mass = sum(sp.input_mass for sp in species)
    initial_moles = {sp.symbol: sp.input_mass / sp.molar_mass for sp in species}
    current_moles = dict(initial_moles)

    result.time_points = list(range(params.steps + 1))
    result.species_mass_history = {sp.symbol: [] for sp in species}
    result.species_mole_history = {sp.symbol: [] for sp in species}

    def _find_limiting(moles_map: dict[str, float]) -> tuple[str | None, bool]:
        if not reactants:
            return None, False
        extents = [(moles_map[sp.symbol] / sp.stoich_coeff, sp.symbol) for sp in reactants]
        min_ext = min(extents, key=lambda item: item[0])[0]
        tied = [sym for ext, sym in extents if math.isclose(ext, min_ext, rel_tol=1e-6, abs_tol=1e-9)]
        if len(tied) == len(reactants) and len(reactants) > 1:
            return None, True
        return (tied[0] if tied else None), False

    initial_limiting, is_stoich_balanced_feed = _find_limiting(initial_moles)

    for step in range(params.steps + 1):
        if step > 0:
            max_fwd_extent = min(current_moles[sp.symbol] / sp.stoich_coeff for sp in reactants)
            max_rev_extent = min(current_moles[sp.symbol] / sp.stoich_coeff for sp in products)

            d_fwd = k_f * max_fwd_extent
            d_rev = k_r * max_rev_extent
            net_extent = d_fwd - d_rev

            for sp in species:
                if sp.role == SpeciesRole.REACTANT:
                    current_moles[sp.symbol] = max(0.0, current_moles[sp.symbol] - sp.stoich_coeff * net_extent)
                else:
                    current_moles[sp.symbol] = max(0.0, current_moles[sp.symbol] + sp.stoich_coeff * net_extent)

        step_masses = {sp.symbol: current_moles[sp.symbol] * sp.molar_mass for sp in species}
        total_output_mass = sum(step_masses.values())
        mass_residual = total_output_mass - total_input_mass
        mass_residual_pct = (
            (mass_residual / total_input_mass * 100.0) if total_input_mass > 1e-12 else 0.0
        )
        mass_tol = max(1e-6, 1e-4 * max(total_input_mass, total_output_mass, 1.0))
        is_mass_conserved = abs(mass_residual) <= mass_tol and is_eq_balanced

        for sp in species:
            result.species_mass_history[sp.symbol].append(step_masses[sp.symbol])
            result.species_mole_history[sp.symbol].append(current_moles[sp.symbol])

        states: list[SpeciesStepState] = []
        for sp in species:
            in_mass = sp.input_mass
            out_mass = step_masses[sp.symbol]
            in_mol = initial_moles[sp.symbol]
            out_mol = current_moles[sp.symbol]
            share_pct = (out_mass / total_output_mass * 100.0) if total_output_mass > 1e-12 else 0.0

            if sp.role == SpeciesRole.REACTANT:
                if out_mass <= 1e-6 and in_mass > 0.0:
                    status_code = SpeciesStatusCode.DEPLETED_LIMITING
                elif is_stoich_balanced_feed:
                    status_code = SpeciesStatusCode.STOICHIOMETRIC
                elif initial_limiting == sp.symbol:
                    status_code = SpeciesStatusCode.LIMITING_REACTANT
                else:
                    status_code = SpeciesStatusCode.EXCESS_REACTANT
            else:
                status_code = (
                    SpeciesStatusCode.EQUILIBRIUM_PRODUCT if reversible else SpeciesStatusCode.PRODUCT
                )

            states.append(
                SpeciesStepState(
                    symbol=sp.symbol,
                    name=sp.name,
                    role=sp.role,
                    stoich_coeff=sp.stoich_coeff,
                    stoich_ratio=sp.stoich_coeff / min_coeff,
                    molar_mass=sp.molar_mass,
                    input_mass=in_mass,
                    output_mass=out_mass,
                    delta_mass=out_mass - in_mass,
                    input_moles=in_mol,
                    output_moles=out_mol,
                    mass_fraction_pct=share_pct,
                    status_code=status_code,
                )
            )

        if not is_eq_balanced:
            status_msg = TranslatableMessage("status_unbalanced", eq_error=eq_error, delta=mass_residual)
        elif is_mass_conserved:
            status_msg = TranslatableMessage("status_conserved", delta=mass_residual)
        else:
            status_msg = TranslatableMessage("status_discrepancy", delta=mass_residual)

        result.step_states.append(states)
        result.step_summaries.append(
            MassBalanceSummary(
                step_index=step,
                total_steps=params.steps,
                total_input_mass=total_input_mass,
                total_output_mass=total_output_mass,
                mass_residual=mass_residual,
                mass_residual_pct=mass_residual_pct,
                reactant_stoich_mass=reactant_stoich_mass,
                product_stoich_mass=product_stoich_mass,
                equation_mass_error=eq_error,
                is_equation_balanced=is_eq_balanced,
                is_mass_conserved=is_mass_conserved,
                limiting_reactant=initial_limiting,
                is_limiting_stoichiometric=is_stoich_balanced_feed,
                reaction_equation=equation,
                status_message=status_msg,
            )
        )

    return result


def get_presets() -> dict[str, SimulationParams]:
    return {
        "weight_exchange": SimulationParams(
            preset_id="weight_exchange",
            reaction_name="Weight Reaction (A ⇌ B)",
            species=[
                SpeciesSpec("A", "Container A", SpeciesRole.REACTANT, 1.0, 1.0, 200.0),
                SpeciesSpec("B", "Container B", SpeciesRole.PRODUCT, 1.0, 1.0, 0.0),
            ],
            forward_rate_pct=10.0,
            reverse_rate_pct=20.0,
            steps=30,
        ),
        "water_synthesis": SimulationParams(
            preset_id="water_synthesis",
            reaction_name="Water Synthesis (2 H₂ + O₂ → 2 H₂O)",
            species=[
                SpeciesSpec("H₂", "Hydrogen", SpeciesRole.REACTANT, 2.0, 2.016, 10.0),
                SpeciesSpec("O₂", "Oxygen", SpeciesRole.REACTANT, 1.0, 31.998, 64.0),
                SpeciesSpec("H₂O", "Water", SpeciesRole.PRODUCT, 2.0, 18.015, 0.0),
            ],
            forward_rate_pct=25.0,
            reverse_rate_pct=0.0,
            steps=20,
        ),
        "methane_combustion": SimulationParams(
            preset_id="methane_combustion",
            reaction_name="Methane Combustion (CH₄ + 2 O₂ → CO₂ + 2 H₂O)",
            species=[
                SpeciesSpec("CH₄", "Methane", SpeciesRole.REACTANT, 1.0, 16.043, 32.0),
                SpeciesSpec("O₂", "Oxygen", SpeciesRole.REACTANT, 2.0, 31.998, 128.0),
                SpeciesSpec("CO₂", "Carbon Dioxide", SpeciesRole.PRODUCT, 1.0, 44.009, 0.0),
                SpeciesSpec("H₂O", "Water Vapor", SpeciesRole.PRODUCT, 2.0, 18.015, 0.0),
            ],
            forward_rate_pct=30.0,
            reverse_rate_pct=0.0,
            steps=20,
        ),
        "haber_bosch": SimulationParams(
            preset_id="haber_bosch",
            reaction_name="Haber-Bosch (N₂ + 3 H₂ ⇌ 2 NH₃)",
            species=[
                SpeciesSpec("N₂", "Nitrogen", SpeciesRole.REACTANT, 1.0, 28.014, 56.0),
                SpeciesSpec("H₂", "Hydrogen", SpeciesRole.REACTANT, 3.0, 2.016, 15.0),
                SpeciesSpec("NH₃", "Ammonia", SpeciesRole.PRODUCT, 2.0, 17.031, 0.0),
            ],
            forward_rate_pct=15.0,
            reverse_rate_pct=5.0,
            steps=40,
        ),
    }