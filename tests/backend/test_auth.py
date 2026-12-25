"""Lösenordshashning, sessionstoken och inloggningsspärr (FR-13, NFR-01)."""

import pytest
from helpers import FakeClock
from ssrms.auth import LoginThrottle, SessionSigner, has_role, hash_password, validate_new_credentials, verify_password


def test_lösenord_hashas_med_salt_och_kan_verifieras():
    first = hash_password("ett-langt-losenord")
    second = hash_password("ett-langt-losenord")
    assert first != second  # olika salt
    assert first.startswith("scrypt$")
    assert verify_password("ett-langt-losenord", first)
    assert not verify_password("fel-losenord", first)
    assert not verify_password("x", "trasig-hash")


def test_session_token_verifieras_och_går_ut():
    clock = FakeClock()
    signer = SessionSigner("h" * 40, max_age_s=3600, clock=clock)
    token = signer.issue("anna")
    assert signer.verify(token) == "anna"
    clock.advance(3601)
    assert signer.verify(token) is None


def test_manipulerad_token_avvisas():
    signer = SessionSigner("h" * 40, max_age_s=3600)
    token = signer.issue("anna")
    payload, sig = token.split(".")
    forged = SessionSigner("annan-nyckel" * 4, max_age_s=3600).issue("admin")
    assert signer.verify(forged) is None
    assert signer.verify(payload + "." + sig[:-2] + "AA") is None
    assert signer.verify("skräp") is None
    assert signer.verify(None) is None


def test_för_kort_hemlig_nyckel_nekas():
    with pytest.raises(ValueError):
        SessionSigner("kort", 60)


def test_inloggning_spärras_efter_fem_misslyckanden():
    clock = FakeClock()
    throttle = LoginThrottle(max_failures=5, window_s=300, clock=clock)
    for _ in range(5):
        assert not throttle.blocked("anna|1.2.3.4")
        throttle.failure("anna|1.2.3.4")
    assert throttle.blocked("anna|1.2.3.4")
    clock.advance(301)
    assert not throttle.blocked("anna|1.2.3.4")


def test_roller_har_rangordning():
    assert has_role("admin", "operator")
    assert has_role("operator", "viewer")
    assert not has_role("viewer", "operator")
    assert not has_role("okänd", "viewer")


@pytest.mark.parametrize(
    "username, password, role",
    [("a", "langt-losenord", "admin"), ("anna", "kort", "admin"), ("anna", "langt-losenord", "chef")],
)
def test_nya_användaruppgifter_valideras(username, password, role):
    with pytest.raises(ValueError):
        validate_new_credentials(username, password, role)
