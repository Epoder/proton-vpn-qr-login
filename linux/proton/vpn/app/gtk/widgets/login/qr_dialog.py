# SPDX-License-Identifier: GPL-3.0-or-later
"""Native sign-in dialog. Render the code in memory and clear it on every exit."""
from __future__ import annotations

import math
import time
from concurrent.futures import Future, InvalidStateError

import qrcode
from gi.repository import Gdk, GLib, GObject, Pango

from proton.keyring.exceptions import KeyringError
from proton.session.exceptions import ProtonAPIError, ProtonAPINotReachable
from proton.vpn.app.gtk import Gtk
from proton.vpn.app.gtk.services import qr_login
from proton.vpn.app.gtk.translator import C_
from proton.vpn.app.gtk.utils.safe_signal_connect import safe_signal_connect
from proton.vpn.app.gtk.utils.window import register_proton_window


def qr_texture(content: str) -> Gdk.Texture:
    """Integer-sized modules and a four-module quiet zone, independent of GTK theme."""
    code = qrcode.QRCode(border=4, error_correction=qrcode.constants.ERROR_CORRECT_M)
    code.add_data(content, optimize=0)
    matrix = code.get_matrix()
    scale = max(1, 264 // len(matrix))
    size = scale * len(matrix)
    black, white = b"\x00" * (3 * scale), b"\xff" * (3 * scale)
    pixels = b"".join(
        b"".join(black if dark else white for dark in row) * scale for row in matrix
    )
    return Gdk.MemoryTexture.new(
        size, size, Gdk.MemoryFormat.R8G8B8, GLib.Bytes.new(pixels), size * 3
    )


def _message(error: Exception) -> str:
    if isinstance(error, KeyringError):
        return C_("message", "Unlock your desktop keyring and reopen Proton VPN to sign in.")
    if isinstance(error, qr_login.Expired):
        return C_("message", "Sign-in timed out. Get a new code to try again.")
    if isinstance(error, qr_login.SessionChanged):
        return C_("message", "Another session is active. Reopen Proton VPN to continue.")
    if isinstance(error, (ProtonAPINotReachable, TimeoutError)):
        return C_("message", "Couldn’t reach Proton. Check your connection and try again.")
    if isinstance(error, ProtonAPIError) and error.http_code == 429:
        return C_("message", "Too many requests. Wait a few minutes before trying again.")
    return C_("message", "Couldn’t sign in with this code. Try again or use your password.")


def _label() -> Gtk.Label:
    label = Gtk.Label(wrap=True, max_width_chars=41, justify=Gtk.Justification.CENTER)
    label.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
    return label


class QRDialog(Gtk.Window):
    """One sign-in at a time. Only GTK's main thread touches widgets."""

    @GObject.Signal(arg_types=(object,))
    def finished(self, result):
        """A completed login Future, or None after cancellation."""

    def __init__(self, parent, controller):
        super().__init__(
            title=C_("title", "Proton VPN"), transient_for=parent, modal=True,
            destroy_with_parent=True, resizable=False, default_width=384
        )
        register_proton_window(self)
        self._controller = controller
        self._job = None
        self._timer = None
        self._committing = False
        self._asking = False
        self._answer = None
        self._deadline = 0

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        body.set_margin_top(24)
        body.set_margin_bottom(20)
        body.set_margin_start(24)
        body.set_margin_end(24)
        self.set_child(body)
        self._heading = _label()
        self._instructions = _label()
        self._picture = Gtk.Picture(can_shrink=False, halign=Gtk.Align.CENTER)
        if hasattr(Gtk, "ContentFit"):
            self._picture.set_content_fit(Gtk.ContentFit.SCALE_DOWN)
        self._picture.set_alternative_text(C_("message", "Scan with your signed-in Proton app"))
        self._spinner = Gtk.Spinner(width_request=32, height_request=32)
        self._status = _label()
        self._status.add_css_class("dim-label")
        for widget in (self._heading, self._instructions, self._spinner,
                       self._picture, self._status):
            body.append(widget)

        actions = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        self._cancel = Gtk.Button(label=C_("button", "Cancel"))
        self._cancel.add_css_class("secondary")
        self._action = Gtk.Button()
        self._action.add_css_class("primary")
        actions.append(self._cancel)
        actions.append(self._action)
        body.append(actions)
        safe_signal_connect(self._cancel, "clicked", self.cancel)
        safe_signal_connect(self._action, "clicked", self._on_action)
        safe_signal_connect(self, "close-request", self.cancel)
        keys = Gtk.EventControllerKey()
        safe_signal_connect(keys, "key-pressed", self._on_key)
        self.add_controller(keys)

    def _on_key(self, _keys, keyval, *_):
        if keyval == Gdk.KEY_Escape:
            return self.cancel()
        return False

    def _page(self, title, instructions="", status="", action="", busy=False):
        self._heading.set_markup(f"<big><b>{GLib.markup_escape_text(title)}</b></big>")
        self._instructions.set_text(instructions)
        self._instructions.set_visible(bool(instructions))
        self._status.set_text(status)
        self._status.set_visible(bool(status))
        self._spinner.set_visible(busy)
        self._spinner.set_spinning(busy)
        self._action.set_label(action)
        self._action.set_visible(bool(action))
        self._cancel.set_visible(not self._committing)

    def start(self):
        """Start a new attempt on explicit user action."""
        self._page(C_("title", "Getting a QR code…"), busy=True)
        answer = self._answer = Future()
        self._job = qr_login.start_sign_in(
            self._controller,
            lambda value, end: GLib.idle_add(self._show_code, answer, value, end),
            lambda name: GLib.idle_add(self._show_account, answer, name),
            answer
        )
        self._job.add_done_callback(lambda job: GLib.idle_add(self._finished, job))
        self.present()

    def _show_code(self, answer, value, deadline):
        if answer is not self._answer:
            return
        self._deadline = deadline
        self._page(
            C_("title", "Sign in with your phone"),
            C_("message", "In a signed-in Proton app, open Settings → Sign in on another "
               "device → Scan QR code."),
            C_("message", "Waiting for your phone…")
        )
        try:
            self._picture.set_paintable(qr_texture(value))
        except Exception as error:
            self._stop()
            self._error(error)
            return
        if self._tick():
            self._timer = GLib.timeout_add_seconds(1, self._tick)

    def _tick(self):
        left = math.ceil(self._deadline - time.monotonic())
        if left <= 0:
            self._timer = None
            self._stop()
            self._error(qr_login.Expired())
            return GLib.SOURCE_REMOVE
        remaining = f"{left // 60}:{left % 60:02}"
        self._status.set_text(C_("message", "Code expires in {time}").format(time=remaining))
        return GLib.SOURCE_CONTINUE

    def _clear_code(self):
        self._picture.set_paintable(None)
        if self._timer is not None:
            GLib.source_remove(self._timer)
            self._timer = None

    def _show_account(self, answer, name):
        if answer is not self._answer:
            return
        self._clear_code()
        self._asking = True
        self._page(
            C_("title", "Is this your account?"), name,
            C_("message", "Confirm within 90 seconds only if this account matches your phone."),
            C_("button", "Sign in")
        )

    def _on_action(self, _):
        if self._job is None:
            self.start()
            return
        if not self._asking:
            return
        self._asking = False
        try:
            self._answer.set_result(True)
        except InvalidStateError:
            return  # The worker has already timed out.
        self._committing = True
        self.set_deletable(False)
        self._page(C_("title", "Signing in…"), busy=True)

    def _stop(self):
        self._clear_code()
        self._asking = False
        self._answer = None
        job, self._job = self._job, None
        if job is not None:
            job.cancel()

    def cancel(self, *_):
        """Close or Escape stops polling. After explicit approval, finish the import."""
        if not self._committing:
            self._stop()
            self.destroy()
            self.emit("finished", None)
        return True

    def _error(self, error):
        self._committing = False
        self.set_deletable(True)
        self._page(
            C_("title", "QR sign-in stopped"), _message(error),
            action=C_("button", "Get a new code")
        )

    def _finished(self, job):
        if job is not self._job:
            return
        self._stop()
        if job.cancelled():
            self._committing = False
            self.cancel()
        elif job.exception() is not None:
            self._error(job.exception())
        else:
            self.destroy()
            self.emit("finished", job)
