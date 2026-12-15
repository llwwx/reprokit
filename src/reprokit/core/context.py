"""Project context model, naming normalization, and validation."""

from __future__ import annotations

import keyword
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Literal

PresetType = Literal["minimal", "paper"]
LicenseId = Literal["MIT", "Apache-2.0", "BSD-3-Clause", "TBD"]

VALID_PRESETS: tuple[PresetType, ...] = ("minimal", "paper")
VALID_LICENSES: tuple[LicenseId, ...] = ("MIT", "Apache-2.0", "BSD-3-Clause", "TBD")

_LICENSE_LOOKUP: dict[str, LicenseId] = {lic.lower(): lic for lic in VALID_LICENSES}
_PY_VERSION_RE = re.compile(r"^(\d+)\.(\d+)$")


def normalize_preset(preset: str) -> PresetType:
    """Validate and normalize preset name."""
    cleaned = preset.strip().lower()
    if cleaned not in VALID_PRESETS:
        raise ValueError(
            f"Unsupported preset '{preset}'. Choose from: {', '.join(VALID_PRESETS)}."
        )
    return cleaned  # type: ignore[return-value]


def normalize_license(license_id: str) -> LicenseId:
    """Validate and normalize license identifier."""
    cleaned = license_id.strip().lower()
    if cleaned not in _LICENSE_LOOKUP:
        raise ValueError(
            f"Unsupported license '{license_id}'. Choose from: {', '.join(VALID_LICENSES)}."
        )
    return _LICENSE_LOOKUP[cleaned]


def slugify(name: str) -> str:
    """Convert a project name into a clean kebab-case directory/repo slug."""
    raw = name.strip().lower()
    if not raw:
        raise ValueError("Project name cannot be empty.")
    slug = re.sub(r"[^a-z0-9]+", "-", raw).strip("-")
    if not slug:
        raise ValueError(
            f"Project name '{name}' must contain at least one ASCII letter or digit."
        )
    return slug


def to_package_name(name: str) -> str:
    """Derive a valid snake_case Python package identifier from a project name."""
    slug = slugify(name)
    pkg = slug.replace("-", "_")
    if pkg[0].isdigit():
        pkg = f"pkg_{pkg}"
    if keyword.iskeyword(pkg):
        pkg = f"{pkg}_pkg"
    return validate_package_name(pkg)


def validate_package_name(package_name: str) -> str:
    """Validate that ``package_name`` is a safe snake_case Python identifier."""
    cleaned = package_name.strip()
    if not cleaned:
        raise ValueError("Package name cannot be empty.")
    if not cleaned.isidentifier():
        raise ValueError(
            f"Invalid Python package name '{package_name}'. "
            "Use ASCII letters, digits, and underscores, and do not start with a digit."
        )
    if keyword.iskeyword(cleaned):
        raise ValueError(
            f"Invalid Python package name '{package_name}': cannot be a Python keyword."
        )
    return cleaned


def validate_python_version(version: str) -> str:
    """Validate ``major.minor`` Python version string (must be >= 3.10)."""
    cleaned = version.strip()
    match = _PY_VERSION_RE.match(cleaned)
    if not match:
        raise ValueError(
            f"Invalid Python version '{version}'. Expected format like '3.10' or '3.12'."
        )
    major, minor = int(match.group(1)), int(match.group(2))
    if (major, minor) < (3, 10):
        raise ValueError(
            f"Python version '{version}' is not supported; minimum required is 3.10."
        )
    return f"{major}.{minor}"


def default_use_dl(preset: PresetType) -> bool:
    """Return the default DL module setting for a given preset."""
    return preset == "paper"


@dataclass(frozen=True)
class ProjectContext:
    """Normalized template rendering context for ``reprokit init``."""

    project_name: str
    project_slug: str
    package_name: str
    description: str
    author_name: str
    author_email: str
    license_id: LicenseId
    python_version: str
    preset: PresetType
    use_logging: bool
    use_config: bool
    use_tests: bool
    use_dl: bool
    init_git: bool
    paper_title: str
    venue: str
    repo_url: str
    year: int

    @classmethod
    def create(
        cls,
        *,
        project_name: str,
        preset: str = "minimal",
        package_name: str | None = None,
        description: str | None = None,
        author_name: str = "",
        author_email: str = "",
        license_id: str = "MIT",
        python_version: str = "3.10",
        use_logging: bool = True,
        use_config: bool = True,
        use_tests: bool = True,
        use_dl: bool | None = None,
        init_git: bool = True,
        paper_title: str | None = None,
        venue: str | None = None,
        repo_url: str | None = None,
        year: int | None = None,
    ) -> "ProjectContext":
        """Build a validated and normalized ``ProjectContext``."""
        norm_preset = normalize_preset(preset)
        norm_license = normalize_license(license_id)
        norm_py = validate_python_version(python_version)

        cleaned_name = project_name.strip()
        if not cleaned_name:
            raise ValueError("Project name cannot be empty.")

        slug = slugify(cleaned_name)
        pkg = (
            validate_package_name(package_name)
            if package_name is not None and package_name.strip()
            else to_package_name(cleaned_name)
        )

        resolved_dl = default_use_dl(norm_preset) if use_dl is None else use_dl
        resolved_desc = (
            description.strip()
            if description and description.strip()
            else f"Reproducible Python project for {cleaned_name}."
        )
        resolved_author = author_name.strip() or "Author Name"
        resolved_email = author_email.strip()
        resolved_paper_title = (
            paper_title.strip() if paper_title and paper_title.strip() else cleaned_name
        )
        resolved_venue = (
            venue.strip() if venue and venue.strip() else "Preprint / Under Review"
        )
        resolved_repo_url = (
            repo_url.strip()
            if repo_url and repo_url.strip()
            else f"https://github.com/<your-username>/{slug}"
        )
        resolved_year = year if year is not None else datetime.now(timezone.utc).year

        return cls(
            project_name=cleaned_name,
            project_slug=slug,
            package_name=pkg,
            description=resolved_desc,
            author_name=resolved_author,
            author_email=resolved_email,
            license_id=norm_license,
            python_version=norm_py,
            preset=norm_preset,
            use_logging=use_logging,
            use_config=use_config,
            use_tests=use_tests,
            use_dl=resolved_dl,
            init_git=init_git,
            paper_title=resolved_paper_title,
            venue=resolved_venue,
            repo_url=resolved_repo_url,
            year=resolved_year,
        )

    def to_template_vars(self) -> dict[str, Any]:
        """Convert context to a plain dictionary for Jinja2 rendering."""
        data = asdict(self)
        data["is_paper"] = self.preset == "paper"
        data["is_minimal"] = self.preset == "minimal"
        data["is_license_tbd"] = self.license_id == "TBD"
        return data
