"""init.restricted -> --restricted true (spin-restricted mean field), and its manifest checks."""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import render_init_args as ria
import verify_manifest as vm
from _lib import load_manifest

REPO = Path(__file__).resolve().parents[1]

_SOLID = {
    "system": {"name": "x", "kind": "solid", "pseudo": "gth-pbe", "relativistic": "none",
               "geometry": {"lattice": {"a": 1.0, "vectors": [[1, 0, 0], [0, 1, 0], [0, 0, 1]]},
                            "atoms": [{"element": "Na", "frac": [0, 0, 0]}]}},
    "basis": {"name": "gth-dzvp-molopt-sr", "auxbasis": "none", "etb_beta": 2.5},
    "init": {"xc": "pbe"},
    "mesh": {"k": [2, 2, 2], "beta": 100},
    "methods": [{"type": "gw", "itermax": 30, "threshold": 1e-7}],
}


def _with_init(**init):
    m = copy.deepcopy(_SOLID)
    m["init"].update(init)
    return m


def _restricted_flag(args):
    return [args[i + 1] for i, a in enumerate(args) if a == "--restricted"]


def test_default_is_unrestricted_no_flag():
    assert _restricted_flag(ria.render(_SOLID)) == []


def test_restricted_false_emits_no_flag():
    assert _restricted_flag(ria.render(_with_init(restricted=False))) == []


def test_restricted_true_emits_flag():
    assert _restricted_flag(ria.render(_with_init(restricted=True))) == ["true"]


def test_verify_restricted_must_be_bool():
    assert vm.verify("x", _with_init(restricted=True)) == []
    assert any("boolean" in e for e in vm.verify("x", _with_init(restricted="yes")))


def test_verify_restricted_rejects_x2c1e():
    m = _with_init(restricted=True)
    m["system"]["relativistic"] = "x2c1e"
    assert any("x2c1e" in e for e in vm.verify("x", m))


def test_na_manifest_is_restricted():
    m = load_manifest(REPO / "systems/na/manifest.yaml")
    assert vm.verify("na", m) == []
    assert _restricted_flag(ria.render(m)) == ["true"]
