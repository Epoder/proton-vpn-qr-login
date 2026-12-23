# SPDX-License-Identifier: GPL-3.0-or-later
"""Receive a Proton Easy Device Migration session for the Linux VPN app.

The phone can approve a VPN session without transferring the mailbox passphrase.
Only the short user code goes into the QR. The selector stays in this coroutine.
"""
from __future__ import annotations

import asyncio
import re
import time
from concurrent.futures import Future
from typing import Callable

from proton.keyring.exceptions import KeyringError
from proton.keyring.textfile import KeyringBackendJsonFiles
from proton.session import Session
from proton.session.exceptions import ProtonAPIError, ProtonAPINotReachable
from proton.vpn.session.dataclasses import LoginResult

FORKS = "/auth/v4/sessions/forks"
POLL_SECONDS = 10
# Proton's mobile client gives a ten-minute challenge nine minutes of use.
LIFETIME = 9 * 60
CONFIRM_SECONDS = 90
REQUEST_TIMEOUT = 35
SESSION_FIELDS = ("UID", "AccessToken", "RefreshToken", "Scopes")


class Expired(Exception):
    """The QR or the local account confirmation timed out."""


class InvalidResponse(Exception):
    """Proton did not return a usable VPN sign-in."""


class SessionChanged(Exception):
    """Another sign-in has completed in the meantime."""


def start_sign_in(controller, show_code: Callable, show_account: Callable,
                  confirmation: Future) -> Future:
    """Use the app's own API object and its asyncio worker thread."""
    return controller.executor.submit(
        sign_in, controller._api, show_code, show_account, confirmation
    )


async def request(session: Session, path: str) -> dict:
    """Keep selectors out of VPNSession's per-endpoint logging."""
    reply = await asyncio.wait_for(
        session.async_api_request(path, method="GET"), REQUEST_TIMEOUT
    )
    if not isinstance(reply, dict):
        raise InvalidResponse
    return reply


def _challenge(data: dict, client: str) -> tuple[str, str]:
    code, selector = data.get("UserCode"), data.get("Selector")
    if not isinstance(code, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", code):
        raise InvalidResponse
    if not isinstance(selector, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,256}", selector):
        raise InvalidResponse
    if client != "linux-vpn-gui" or code == selector:
        raise InvalidResponse
    # Version 0, UserCode, empty encryption key, application name.
    return f"0:{code}::{client}", selector


async def _poll(session: Session, selector: str, deadline: float) -> dict:
    while time.monotonic() < deadline:
        try:
            result = await request(session, f"{FORKS}/{selector}")
        except ProtonAPIError as error:
            # 2001 is the pending fork response. Other 422s include verification
            # requests and must never be treated as evidence of approval.
            if (error.http_code, error.body_code) != (422, 2001):
                raise
        except ProtonAPINotReachable:
            pass  # The connection may come back before the QR expires.
        else:
            return result
        await asyncio.sleep(min(POLL_SECONDS, max(0, deadline - time.monotonic())))
    raise Expired


def _receive(session: Session, data: dict) -> str:
    """Allow only the documented session fields into Proton Core's state."""
    for field in ("UID", "AccessToken", "RefreshToken", "UserID"):
        if not isinstance(data.get(field), str) or not data[field].strip():
            raise InvalidResponse
    scopes = data.get("Scopes")
    if not isinstance(scopes, list) or not scopes or not all(
        isinstance(scope, str) and scope.strip() for scope in scopes
    ):
        raise InvalidResponse
    # Core 0.7.4's async_import_fork assumes Payload exists and drops UserID.
    # VPN deliberately doesn't request a payload. Retain UserID only in memory
    # until we have checked the identity on the new session.
    session.__setstate__({
        **{key: data[key] for key in SESSION_FIELDS},
        "Environment": session.environment.name,
    })
    # Reject ambiguous responses even when Core only recognizes exact scope names.
    if (session.needs_twofa or data.get("Payload") not in (None, "")
            or any(scope.strip().casefold() == "twofactor" for scope in scopes)):
        raise InvalidResponse
    return data["UserID"]


async def _account(session: Session, expected_id: str) -> str:
    user = (await request(session, "/core/v4/users")).get("User")
    if not isinstance(user, dict) or user.get("ID") != expected_id:
        raise InvalidResponse
    name = user.get("Name") or user.get("Email")
    # Render only a complete, unambiguous account label in the confirmation UI.
    if (not isinstance(name, str) or not 1 <= len(name) <= 254
            or not name.isprintable() or name.strip() != name):
        raise InvalidResponse
    return name


async def _discard(session: Session):
    """Best-effort revoke only the new child session. Never log the exception."""
    try:
        await asyncio.wait_for(session.async_logout(), 10)
    except Exception:  # logout may fail while offline
        pass
    finally:
        session.__setstate__({})


async def _install(api, source, child: Session, name: str) -> LoginResult:
    """Use the same account binding, keyring, verification and VPN setup as password login."""
    holder = api._session_holder
    if holder.session is not source or source.authenticated or holder._proton_sso.sessions:
        raise SessionChanged
    vpn = holder.get_session_for(name)
    if vpn.authenticated:
        raise SessionChanged
    vpn.__setstate__({**child.__getstate__(), "AccountName": name})
    # The VPN session now owns the tokens, including cleanup on failed initialization.
    child.__setstate__({})
    try:
        result = await asyncio.wait_for(
            api._load_session_data(
                vpn, LoginResult(success=True, authenticated=True, twofa_required=False)
            ),
            timeout=120
        )
        if not result.success and not result.human_verification_required:
            raise InvalidResponse
        return result
    except (Exception, asyncio.CancelledError):
        # fetch_session_data persists even on error. Use the VPN app's logout,
        # which also clears the keyring if the network is down.
        try:
            await asyncio.wait_for(vpn.logout(), 20)
        except asyncio.TimeoutError:
            await vpn._clear_session_locally(no_condition_check=False)
        raise


async def sign_in(api, show_code: Callable, show_account: Callable,
                  confirmation: Future) -> LoginResult:
    """Receive one explicitly approved session. No keyring writes before confirmation."""
    holder = api._session_holder
    if isinstance(holder._proton_sso._keyring, KeyringBackendJsonFiles):
        raise KeyringError("No desktop keyring")
    source = holder.session
    if source.authenticated or holder._proton_sso.sessions:
        raise SessionChanged
    child = Session(source.appversion, source.user_agent)
    child.environment = source.environment
    deadline = time.monotonic() + LIFETIME
    content, selector = _challenge(
        await request(child, FORKS), source.appversion.partition("@")[0]
    )
    show_code(content, deadline)
    try:
        user_id = _receive(child, await _poll(child, selector, deadline))
        if time.monotonic() >= deadline:
            raise Expired
        name = await _account(child, user_id)
        show_account(name)
        try:
            accepted = await asyncio.wait_for(asyncio.wrap_future(confirmation), CONFIRM_SECONDS)
        except asyncio.TimeoutError as error:
            raise Expired from error
        if accepted is not True:
            raise asyncio.CancelledError
        return await _install(api, source, child, name)
    finally:
        if child.authenticated:
            await _discard(child)
