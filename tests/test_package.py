"""Smoke test: the package is installed and importable.

This is the only test that exists before any real code. It proves the
toolchain works end to end (uv installs the package, pytest finds it, CI
runs it). Delete it once real tests cover the package.
"""

import de_power_forecast


def test_package_exposes_version() -> None:
    assert de_power_forecast.__version__
