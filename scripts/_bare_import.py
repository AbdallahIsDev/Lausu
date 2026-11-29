"""Import ``voice_typer`` pieces from a BARE interpreter (no app dependencies).

Why this exists
---------------
The CI jobs that assemble / manifest / publish / verify a runtime pack run on
a stock ``setup-python`` interpreter with NONE of the project's dependencies
installed (no numpy, sounddevice, onnxruntime, pystray...). They still need
the app's OWN pack schema and validators, because the publisher must consume
exactly what the downloader consumes (E7: one authoritative schema, never a
copy).

``voice_typer/server/service/__init__.py`` is the app's SERVICE FACADE. It
composes every mixin (history, model, TTS, onboarding, microphone test,
vocabulary, template, status, dictation, privacy, config mutation, chat), and
that composition correctly pulls numpy / sounddevice / onnxruntime / pystray
in for the running app. None of it is needed by a release script that only
touches ``voice_typer.server.service.offline_pack`` — a dependency-free leaf
package (schema types, manifest validation, compatibility checks, atomic
install).

Importing the leaf therefore used to import the facade, and CI died with
``ModuleNotFoundError: No module named 'numpy'`` (owner run 46198730552,
Windows leg, "Resolve canonical zip name + assemble the runtime pack").

``service_submodule()`` installs ONE shim module object under
``voice_typer.server.service`` whose ``__path__`` is the real package
directory. Submodules then resolve through the normal import machinery
(``voice_typer.server.service.offline_pack`` -> the real file on disk) while
the facade ``__init__`` never executes.

Contract (pinned by ``tests/release/test_bare_interpreter_scripts.py``)
----------------------------------------------------------------------
* ONLY ``_ALLOWED_SUBMODULES`` may be reached this way. The allowlist is the
  point of the helper: it keeps the seam narrow instead of turning "skip the
  facade" into a general-purpose escape hatch.
* If ``voice_typer.server.service`` was ALREADY imported for real (dev venv,
  test suite, any app process), the shim refuses to install and the caller
  gets the ordinary module.
* The shim is removed again as soon as the leaf import finishes, so a later
  ``from voice_typer.server.service import LausuService`` in the same process
  loads the real facade instead of seeing an empty stand-in. CI behaviour is
  unchanged: the caller keeps the imported leaf module object.
* Asking for a non-package attribute (e.g. ``LausuService``) raises the
  standard facade ``AttributeError`` path rather than returning a module.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parents[1]
SERVICE_PACKAGE = "voice_typer.server.service"
SERVICE_ATTR = "service"

#: Dependency-free leaves of the service package. Adding a name here is a
#: deliberate statement that the leaf must not import the facade or any
#: third-party runtime package; the regression test enforces that.
_ALLOWED_SUBMODULES: frozenset[str] = frozenset({"offline_pack"})

_shim: ModuleType | None = None
_NOT_SET = object()
_parent_attr_before: object = _NOT_SET


class BareImportError(RuntimeError):
    """Raised when a caller asks for a submodule outside the allowlist."""


def _service_package_dir() -> Path:
    """Locate the real ``voice_typer`` tree without importing it."""
    folder = REPO_ROOT / "voice_typer" / "server" / "service"
    if not (folder / "__init__.py").is_file():
        raise BareImportError(f"service package directory not found: {folder}")
    return folder


def _install_shim() -> ModuleType:
    """Register a directory-only stand-in for ``voice_typer.server.service``."""
    global _shim
    if _shim is not None and sys.modules.get(SERVICE_PACKAGE) is _shim:
        return _shim

    import voice_typer  # noqa: F401  (package marker: no heavy imports)
    import voice_typer.server  # noqa: F401

    global _parent_attr_before
    parent = sys.modules.get("voice_typer.server")
    _parent_attr_before = getattr(parent, SERVICE_ATTR, _NOT_SET) if parent is not None else _NOT_SET

    folder = _service_package_dir()
    shim = ModuleType(SERVICE_PACKAGE)
    shim.__path__ = [str(folder)]  # type: ignore[attr-defined]
    shim.__package__ = SERVICE_PACKAGE
    shim.__file__ = str(folder / "__init__.py")
    shim.__doc__ = (
        "Directory-only stand-in installed by scripts/_bare_import.py so the "
        "dependency-free leaves resolve on an interpreter without app deps. "
        "The real facade (LausuService + mixins) is NOT loaded."
    )
    sys.modules[SERVICE_PACKAGE] = shim
    # ``import voice_typer.server.service.X`` also sets the attribute on the
    # parent package; keep both views pointing at the same object so a later
    # ``from voice_typer.server import service`` sees the shim too.
    setattr(voice_typer.server, SERVICE_ATTR, shim)
    _shim = shim
    return shim


def _release_shim() -> None:
    """Remove our stand-in so a later real facade import is not shadowed."""
    global _shim, _parent_attr_before
    if _shim is None:
        return
    if sys.modules.get(SERVICE_PACKAGE) is _shim:
        del sys.modules[SERVICE_PACKAGE]
    parent = sys.modules.get("voice_typer.server")
    if parent is not None and getattr(parent, SERVICE_ATTR, None) is _shim:
        if _parent_attr_before is _NOT_SET:
            delattr(parent, SERVICE_ATTR)
        else:
            setattr(parent, SERVICE_ATTR, _parent_attr_before)
    _shim = None
    _parent_attr_before = _NOT_SET


def service_submodule(name: str) -> ModuleType:
    """Return ``voice_typer.server.service.<name>`` without the facade.

    On an interpreter that already has the real facade imported this is a
    plain ``importlib.import_module`` — the helper only changes behaviour
    where the dependency-free path is required.
    """
    if name not in _ALLOWED_SUBMODULES:
        raise BareImportError(
            f"{name!r} is not an allowlisted dependency-free service leaf "
            f"(allowed: {', '.join(sorted(_ALLOWED_SUBMODULES))})"
        )
    owned = SERVICE_PACKAGE not in sys.modules
    if owned:
        _install_shim()
    try:
        return importlib.import_module(f"{SERVICE_PACKAGE}.{name}")
    finally:
        if owned:
            # The caller keeps the leaf module object; the stand-in itself must
            # not outlive this call in a process that may later load the facade.
            _release_shim()


__all__ = ["BareImportError", "REPO_ROOT", "SERVICE_PACKAGE", "service_submodule"]
