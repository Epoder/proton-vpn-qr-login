# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline tests using Proton Core's real session/SSO code and a memory-only keyring."""
import asyncio
from concurrent.futures import Future
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

from proton.session.exceptions import ProtonAPIError, ProtonAPINotReachable
from proton.session.transports import TransportFactory
from proton.vpn.app.gtk import Gtk
from proton.vpn.app.gtk.services import qr_login as qr
from proton.vpn.app.gtk.widgets.login.login_form import LoginForm
from proton.vpn.app.gtk.widgets.login.qr_dialog import qr_texture
from proton.vpn.core.api import ProtonVPNAPI
from proton.vpn.core.session_holder import ClientTypeMetadata, SessionHolder
from proton.vpn.session.dataclasses import (
    LoginResult, VPNCertificate, VPNInfo, VPNLocation, VPNSettings
)
from tests.unit.testing_utils import process_gtk_events


CHALLENGE = {"UserCode": "DEMO1234", "Selector": "private-selector"}
APPROVAL = {
    "UID": "test-session", "AccessToken": "fake-access", "RefreshToken": "fake-refresh",
    "Scopes": ["vpn"], "UserID": "test-id", "Code": 1000
}
IDENTITY = {"User": {"ID": "test-id", "Name": "example", "Email": "example@proton.me"}}


def error(code):
    return ProtonAPIError(422, {}, {"Code": code, "Error": "test error"})


@pytest.fixture
def flow(tmp_path, monkeypatch):
    # No real network, keyring, account locks, server list, or VPN caches.
    store = {}
    transport = Mock()
    transport.async_api_request = AsyncMock()
    monkeypatch.setattr(qr, "POLL_SECONDS", 0)
    with patch.object(TransportFactory, "__call__", return_value=transport), \
            patch("proton.sso.sso.Keyring.get_from_factory", return_value=store), \
            patch("proton.utils.ExecutionEnvironment") as env, \
            patch("proton.vpn.session.session.VPNSessionFetcher", autospec=True) as factory:
        env.return_value.path_runtime = str(tmp_path)
        fetch = factory.return_value
        fetch.fetch_vpn_info.return_value = VPNSettings(
            VPNInfo(1, "vpn-name", "example", "g", 1, "free", "Free", 0, 1, [], False),
            1, 0, 0, 0, 0, "USD", []
        )
        fetch.fetch_certificate.return_value = VPNCertificate(
            "1", "f", "k", "c", 1, 1, "", "", "", ""
        )
        fetch.fetch_location.return_value = VPNLocation("", "US", "", None, None)
        fetch.fetch_server_list.return_value = Mock()
        fetch.fetch_feature_flags.return_value = {"Example": True}
        api = Mock(spec=ProtonVPNAPI)
        api._session_holder = SessionHolder(ClientTypeMetadata(type="gui"))
        api._load_session_data = ProtonVPNAPI._load_session_data.__get__(api)
        api._update_default_settings = Mock()
        yield SimpleNamespace(
            api=api, store=store, request=transport.async_api_request,
            fetch=fetch, holder=api._session_holder, code=Mock(), account=Mock()
        )


def attempt(flow, replies, accept=True):
    flow.request.side_effect = replies
    answer = Future()

    def confirm(name):
        flow.account(name)
        assert not flow.store
        if accept is not None:
            answer.set_result(accept)

    return asyncio.run(qr.sign_in(flow.api, flow.code, confirm, answer))


@pytest.mark.parametrize("extra", [{}, {"Payload": None}, {"Payload": ""}])
def test_receive_and_restore_native_session(flow, extra):
    result = attempt(flow, [
        CHALLENGE, error(2001), ProtonAPINotReachable("offline"),
        {**APPROVAL, **extra, "AccountName": "untrusted", "Environment": "untrusted"},
        IDENTITY
    ])
    assert result.success
    assert flow.code.call_args.args[0] == "0:DEMO1234::linux-vpn-gui"
    flow.account.assert_called_once_with("example")
    assert [call.args[0] for call in flow.request.await_args_list] == [
        qr.FORKS, *([qr.FORKS + "/private-selector"] * 3), "/core/v4/users"
    ]
    assert flow.holder.session.logged_in and flow.holder.session.loaded
    flow.api._update_default_settings.assert_called_once()
    flow.fetch.fetch_certificate.assert_awaited_once()
    restored = flow.holder._proton_sso.get_default_session()
    assert restored.UID == APPROVAL["UID"] and restored.AccountName == "example"
    assert restored.AccessToken == APPROVAL["AccessToken"]
    assert restored.__getstate__()["RefreshToken"] == APPROVAL["RefreshToken"]
    assert "vpn" in restored.__getstate__()
    for secret in ("DEMO1234", "private-selector", "test-id", "Payload", "untrusted"):
        assert secret not in repr(flow.store)


def test_email_fallback(flow):
    identity = {"User": dict(IDENTITY["User"], Name=None)}
    assert attempt(flow, [CHALLENGE, APPROVAL, identity]).success
    flow.account.assert_called_once_with("example@proton.me")


@pytest.mark.parametrize("bad", [
    {"Selector": "../bad"}, {"UserCode": "a:b"}, {"UserCode": None},
    {"Selector": ""}, {"UserCode": "private-selector"}
])
def test_reject_bad_challenge(flow, bad):
    with pytest.raises(qr.InvalidResponse):
        attempt(flow, [dict(CHALLENGE, **bad)])
    flow.code.assert_not_called()
    assert not flow.store


@pytest.mark.parametrize("bad", [
    {"AccessToken": ""}, {"RefreshToken": None}, {"Scopes": []},
    {"Scopes": "vpn"}, {"Scopes": ["twofactor"]}, {"Payload": "unexpected"},
    {"Scopes": ["vpn", "TwoFactor"]}, {"Scopes": ["  "]}, {"Payload": False}
])
def test_reject_incomplete_or_unexpected_session(flow, bad):
    with pytest.raises(qr.InvalidResponse):
        attempt(flow, [CHALLENGE, dict(APPROVAL, **bad), {"Code": 1000}])
    flow.account.assert_not_called()
    assert not flow.store


@pytest.mark.parametrize("name", ["user\u202eabc", "user\nname", "a" * 255, " user"])
def test_reject_ambiguous_account_label(flow, name):
    user = {"User": {"ID": "test-id", "Name": name}}
    with pytest.raises(qr.InvalidResponse):
        attempt(flow, [CHALLENGE, APPROVAL, user, {"Code": 1000}])
    flow.account.assert_not_called()
    assert flow.request.await_args.args[4] == "DELETE"
    assert not flow.store


def test_reject_non_object_challenge(flow):
    with pytest.raises(qr.InvalidResponse):
        attempt(flow, [[]])
    flow.code.assert_not_called()
    assert not flow.store


def test_reject_mismatched_identity(flow):
    with pytest.raises(qr.InvalidResponse):
        attempt(flow, [CHALLENGE, APPROVAL, {"User": {"ID": "other"}}, {"Code": 1000}])
    assert flow.request.await_args.args[0] == "/auth"
    flow.account.assert_not_called()
    assert not flow.store


def test_no_retry_of_verification_error(flow):
    with pytest.raises(ProtonAPIError):
        attempt(flow, [CHALLENGE, error(9001)])
    assert flow.request.await_count == 2
    assert not flow.store


def test_no_plaintext_session_fallback(flow):
    with patch.object(qr, "KeyringBackendJsonFiles", dict), pytest.raises(qr.KeyringError):
        attempt(flow, [])
    flow.request.assert_not_awaited()


def test_expiry(flow, monkeypatch):
    monkeypatch.setattr(qr, "LIFETIME", 0)
    with pytest.raises(qr.Expired):
        attempt(flow, [CHALLENGE])
    assert not flow.store


@pytest.mark.parametrize("accept", [False, None])
def test_decline_and_confirmation_timeout_revoke_child(flow, monkeypatch, accept):
    monkeypatch.setattr(qr, "CONFIRM_SECONDS", 0.02)
    with pytest.raises(qr.Expired if accept is None else asyncio.CancelledError):
        attempt(flow, [CHALLENGE, APPROVAL, IDENTITY, {"Code": 1000}], accept)
    assert flow.request.await_args.args[0] == "/auth"
    assert flow.request.await_args.args[4] == "DELETE"
    assert not flow.store and not flow.holder.session.authenticated


def test_no_replacement_of_active_session(flow):
    assert attempt(flow, [CHALLENGE, APPROVAL, IDENTITY]).success
    session = flow.holder.session
    with pytest.raises(qr.SessionChanged):
        attempt(flow, [])
    assert flow.holder.session is session and session.logged_in


def test_vpn_initialization_failure_clears_session(flow):
    flow.fetch.fetch_certificate.side_effect = RuntimeError("simulated failure")
    with pytest.raises(RuntimeError, match="simulated failure"):
        attempt(flow, [CHALLENGE, APPROVAL, IDENTITY, {"Code": 1000}])
    assert not flow.holder._proton_sso.sessions
    assert not flow.holder.session.authenticated
    assert "fake-access" not in repr(flow.store)


def test_preserve_native_human_verification(flow):
    flow.fetch.fetch_vpn_info.side_effect = ProtonAPIError(422, {}, {
        "Code": 9001, "Error": "verify",
        "Details": {"HumanVerificationToken": "test",
                    "WebUrl": "https://example.com/?methods=captcha"}
    })
    result = attempt(flow, [CHALLENGE, APPROVAL, IDENTITY])
    assert result.authenticated and result.human_verification_required
    assert not result.success and result.human_verification.token_type == "captcha"


def test_render_texture():
    texture = qr_texture("0:DEMO1234::linux-vpn-gui")
    assert texture.get_width() == texture.get_height() == 264


@pytest.fixture
def window():
    parent = Gtk.Window()
    form = LoginForm(Mock(), Mock(), Mock())
    parent.set_child(form)
    parent.present()
    process_gtk_events()
    with patch.object(qr, "start_sign_in") as start:
        start.side_effect = lambda *_: Future()
        yield form, start
    parent.destroy()
    process_gtk_events()


def test_cancel_invalidates_pending_gtk_callbacks(window):
    form, start = window
    form.password = "dummy"
    form._qr_button.emit("clicked")
    dialog = form._qr_dialog
    job = dialog._job
    assert not form.password
    start.call_args.args[1]("0:DEMO1234::linux-vpn-gui", qr.time.monotonic() + 40)
    dialog.close()
    process_gtk_events()
    assert job.cancelled() and form._qr_dialog is None
    assert dialog._picture.get_paintable() is None
    assert dialog._timer is None


def test_qr_retry_then_account_confirmation_and_login_signal(window):
    form, start = window
    logged_in = Mock()
    form.connect("user-authenticated", logged_in)
    form._qr_button.emit("clicked")
    dialog = form._qr_dialog
    dialog._job.set_exception(RuntimeError("private-selector"))
    process_gtk_events()
    assert "private-selector" not in dialog._instructions.get_text()
    dialog._action.emit("clicked")
    _, show, confirm, answer = start.call_args.args
    show("0:DEMO1234::linux-vpn-gui", qr.time.monotonic() + 50)
    process_gtk_events()
    assert dialog._picture.get_paintable() is not None and not answer.done()
    confirm("example")
    process_gtk_events()
    assert not answer.done() and dialog._picture.get_paintable() is None
    dialog._action.emit("clicked")
    assert answer.result(timeout=0) is True
    dialog._job.set_result(LoginResult(True, True, False))
    process_gtk_events()
    logged_in.assert_called_once_with(form, False)
    assert form._qr_dialog is None


def test_parent_hide_cancels(window):
    form, _ = window
    form._qr_button.emit("clicked")
    job = form._qr_dialog._job
    form.get_root().set_visible(False)
    process_gtk_events()
    assert job.cancelled() and form._qr_dialog is None


def test_cancel_during_pending_poll(flow):
    async def run():
        polling = asyncio.Event()

        async def respond(path, *_args, **_kwargs):
            if path == qr.FORKS:
                return CHALLENGE
            polling.set()
            await asyncio.Event().wait()

        flow.request.side_effect = respond
        task = asyncio.create_task(qr.sign_in(flow.api, flow.code, flow.account, Future()))
        await asyncio.wait_for(polling.wait(), timeout=1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(run())
    flow.account.assert_not_called()
    assert not flow.store


def test_expired_code_is_removed_and_cannot_sign_in(window):
    form, start = window
    form._qr_button.emit("clicked")
    dialog = form._qr_dialog
    job = dialog._job
    _, show, confirm, answer = start.call_args.args
    show("0:DEMO1234::linux-vpn-gui", qr.time.monotonic() - 1)
    confirm("late")
    process_gtk_events()
    assert job.cancelled() and dialog._timer is None
    assert dialog._picture.get_paintable() is None
    assert not answer.done() and "late" not in dialog._instructions.get_text()
    dialog.cancel()
