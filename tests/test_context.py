"""Unit tests for ProjectContext normalization and validation."""

from __future__ import annotations

import pytest

from reprokit.core.context import (
    ProjectContext,
    normalize_license,
    normalize_preset,
    slugify,
    to_package_name,
    validate_package_name,
    validate_python_version,
)


def test_slugify_normalizes_various_inputs() -> None:
    assert slugify("My Vision Exp") == "my-vision-exp"
    assert slugify("  Repro_Kit 2.0! ") == "repro-kit-2-0"
    with pytest.raises(ValueError):
        slugify("   ")
    with pytest.raises(ValueError):
        slugify("!!!")


def test_to_package_name_handles_digits_and_keywords() -> None:
    assert to_package_name("My Vision Exp") == "my_vision_exp"
    assert to_package_name("3d-nerf") == "pkg_3d_nerf"
    assert to_package_name("class") == "class_pkg"


def test_validate_package_name_rejects_invalid() -> None:
    assert validate_package_name("valid_pkg_1") == "valid_pkg_1"
    with pytest.raises(ValueError):
        validate_package_name("123bad")
    with pytest.raises(ValueError):
        validate_package_name("bad-name")
    with pytest.raises(ValueError):
        validate_package_name("return")


def test_validate_python_version() -> None:
    assert validate_python_version("3.10") == "3.10"
    assert validate_python_version("3.12") == "3.12"
    with pytest.raises(ValueError):
        validate_python_version("3.9")
    with pytest.raises(ValueError):
        validate_python_version("3.10.1")


def test_normalize_preset_and_license() -> None:
    assert normalize_preset("MINIMAL") == "minimal"
    assert normalize_preset(" paper ") == "paper"
    with pytest.raises(ValueError):
        normalize_preset("unknown")

    assert normalize_license("mit") == "MIT"
    assert normalize_license("apache-2.0") == "Apache-2.0"
    assert normalize_license("bsd-3-clause") == "BSD-3-Clause"
    assert normalize_license("tbd") == "TBD"
    with pytest.raises(ValueError):
        normalize_license("GPL-3.0")


def test_project_context_defaults_by_preset() -> None:
    minimal_ctx = ProjectContext.create(project_name="My Exp", preset="minimal")
    assert minimal_ctx.project_slug == "my-exp"
    assert minimal_ctx.package_name == "my_exp"
    assert minimal_ctx.use_dl is False
    assert minimal_ctx.to_template_vars()["is_minimal"] is True
    assert minimal_ctx.to_template_vars()["is_paper"] is False

    paper_ctx = ProjectContext.create(
        project_name="My Paper",
        preset="paper",
        license_id="TBD",
    )
    assert paper_ctx.use_dl is True
    assert paper_ctx.paper_title == "My Paper"
    tvars = paper_ctx.to_template_vars()
    assert tvars["is_paper"] is True
    assert tvars["is_license_tbd"] is True
