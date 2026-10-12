"""Testy podstawowych informacji o pakiecie."""

from ids_kdd99 import __version__


def test_package_has_version() -> None:
    """Pakiet powinien udostępniać niepusty numer wersji."""
    assert __version__
