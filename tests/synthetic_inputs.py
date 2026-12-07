"""Reusable synthetic IWFM inputs for maintained tests."""

from datetime import datetime
from pathlib import Path

from iwfm_input_adapter import C2VSIMFG_ALIASES, IWFMInputAdapter, UnitBasis


def create_adapter_inputs(directory: Path) -> Path:
    """Write the two-element root-zone and acreage fixture; return its root file."""
    directory.mkdir(parents=True, exist_ok=True)
    root = directory / "root.dat"
    root.write_text(
        "#4.11\n0.001\n100\n0.083333\n0\n"
        "nonponded.dat / AGNPFL\nurban.dat / URBFL\n"
        "1 0.1 0.2 0.4 0.5 1 1 1 1 1 0 0 0 1\n"
        "2 0.1 0.2 0.4 0.5 1 1 1 1 1 0 0 0 1\n",
        encoding="utf-8",
    )
    (directory / "nonponded.dat").write_text(
        "3 / NCROP\n1 / FLDMD\nOR / CCODE[1]\nGR / CCODE[2]\nAL / CCODE[3]\n"
        "nonponded_area.dat / LUFLNP\n2 / NBCROP\nAL / BCCODE[1]\nOR / BCCODE[2]\n"
        " / CLWUBUDFL\n / CRZBUDFL\nroots.dat / RZFRACFL\n1 / FACT\n"
        "1 2 1\n2 2 1\n3 2 1\n"
        "0 60 60 60\n0 1 1 1\n0 0 0 0\n0 1 1 1\n"
        "min.dat / MINSMFL\n0 1 1 1\n / TRGSMFL\n"
        "0 0 0 0\n0 0 0 0\n / DPFL\n0 0.5 0.2 0.2 0.2\n",
        encoding="utf-8",
    )
    (directory / "urban.dat").write_text(
        "urban_area.dat / LUFLU\n1\n2\npop.dat\nwater.dat\nspec.dat\n"
        "0 0.3 60 1 1 0.5 1 0 0 1\n0 0.5 0.2\n",
        encoding="utf-8",
    )
    (directory / "nonponded_area.dat").write_text(
        "43560 / FACTLNNP\n1 / NSPLNNP\n0 / NFQLNNP\n / DSSFL\nC data\n"
        "09/30/2019_24:00 2 44 55 66\n1 11 22 33\n"
        "09/30/2020_24:00 1 0 2 3\n2 4 5 6\n",
        encoding="utf-8",
    )
    (directory / "urban_area.dat").write_text(
        "43560\n1\n0\n / DSSFL\nC data\n03/31/2019_24:00 1 0\n2 10\n03/31/2020_24:00 2 20\n1 0\n",
        encoding="utf-8",
    )
    return root


def adapter_for_directory(directory: Path, **kwargs) -> IWFMInputAdapter:
    """Create the adapter for the standard two-element synthetic inputs."""
    return IWFMInputAdapter(
        directory / "root.dat",
        working_directory=directory,
        element_ids={1, 2},
        unit_basis=UnitBasis("square_feet", "synthetic fixture declared square feet"),
        coverage_start=datetime(2018, 10, 1),
        legacy_aliases=C2VSIMFG_ALIASES,
        **kwargs,
    )


def create_two_element_mesh(
    directory: Path,
    *,
    nodes_name: str = "nodes.dat",
    elements_name: str = "elements.dat",
    preprocessor_name: str = "pp.in",
) -> tuple[Path, Path, Path]:
    """Write the standard two-triangle mesh and preprocessor input."""
    directory.mkdir(parents=True, exist_ok=True)
    nodes = directory / nodes_name
    elements = directory / elements_name
    preprocessor = directory / preprocessor_name
    nodes.write_text(
        "4\n3.2808\n1 500000 4400000\n2 500100 4400000\n3 500100 4400100\n4 500000 4400100\n",
        encoding="utf-8",
    )
    elements.write_text(
        "2\n1\nRegion / RNAME1\n1 1 2 3 0 1\n2 1 3 4 0 1\n",
        encoding="utf-8",
    )
    preprocessor.write_text(
        "Fixture\n / 1: BINARY\n"
        f"{elements.name} / 2: ELEMENT\n{nodes.name} / 3: NODE\n"
        " / 4: STRATA\n / 5: STREAM\n / 6: LAKE\n0\n0\n1\n"
        "FEET\n0.000022957\nACRES\n",
        encoding="utf-8",
    )
    return nodes, elements, preprocessor
