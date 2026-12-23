// SPDX-License-Identifier: GPL-3.0-or-later
using System.Net;
using ProtonVPN.Client.Logic.Auth;
using ProtonVPN.Client.Logic.Auth.Contracts;

namespace ProtonVPN.QrLauncher;

internal sealed class PhoneForm : Form, IQrSignInView
{
    private static readonly Color Ink = Color.FromArgb(245, 244, 255);
    private static readonly Color Muted = Color.FromArgb(198, 196, 220);
    private static readonly Color Accent = Color.FromArgb(121, 232, 201);
    private readonly Func<QrSignIn> _newAttempt;
    private readonly Label _title;
    private readonly Label _body;
    private readonly Label _status;
    private readonly Label _account;
    private readonly PictureBox _picture;
    private readonly Button _primary;
    private readonly Button _back;
    private readonly System.Windows.Forms.Timer _timer = new() { Interval = 500 };
    private DateTimeOffset _expiry;
    private CancellationTokenSource? _active;
    private TaskCompletionSource<bool>? _decision;
    private bool _closeRequested;
    private bool _done;

    public PhoneForm(Func<QrSignIn> newAttempt)
    {
        _newAttempt = newAttempt;
        Text = "VPN phone sign-in";
        AutoScaleDimensions = new SizeF(96, 96);
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(456, 602);
        AutoScroll = true;
        BackColor = Color.FromArgb(25, 24, 40);
        ForeColor = Ink;
        Font = new Font("Segoe UI", 11);
        FormBorderStyle = FormBorderStyle.FixedSingle;
        StartPosition = FormStartPosition.CenterScreen;
        MaximizeBox = false;
        MinimizeBox = true;
        DoubleBuffered = true;
        ShowIcon = false;
        Label caption = AddText(20, 26, 10, true, Accent);
        caption.Text = "PROTON VPN  /  UNOFFICIAL COMPANION";
        _title = AddText(53, 56, 20, true, Ink);
        _body = AddText(110, 82, 11, false, Muted);
        _picture = new PictureBox
        {
            AccessibleName = "Scan with your signed-in Proton app",
            Bounds = new Rectangle(96, 207, 264, 264),
            SizeMode = PictureBoxSizeMode.Zoom,
            BackColor = Color.White,
            Visible = false
        };
        Controls.Add(_picture);
        _account = AddText(198, 220, 14, true, Ink);
        _account.AutoEllipsis = false;
        _account.Visible = false;
        _status = AddText(478, 42, 10, false, Accent);
        _primary = AddButton("Sign in on this PC", 30, 244, Color.FromArgb(104, 67, 225));
        _back = AddButton("Cancel", 284, 142, Color.FromArgb(59, 57, 82));
        _primary.Visible = false;
        _primary.Click += async (_, _) =>
        {
            if (_decision != null) _decision.TrySetResult(true);
            else if (_active == null && !_done) await StartAsync();
        };
        _back.Click += (_, _) => Close();
        CancelButton = _back;
        _timer.Tick += (_, _) =>
        {
            TimeSpan left = _expiry - DateTimeOffset.UtcNow;
            _status.Text = left > TimeSpan.Zero ? $"Code expires in {left:mm\\:ss}" : "Code expired";
        };
        Shown += async (_, _) => await StartAsync();
        FormClosing += (_, e) =>
        {
            if (_active == null || e.CloseReason == CloseReason.WindowsShutDown) return;
            e.Cancel = true;
            _closeRequested = true;
            _primary.Enabled = _back.Enabled = false;
            ClearSensitiveViews();
            _active.Cancel();
        };
        FormClosed += (_, _) => _timer.Dispose();
    }

    private Label AddText(int y, int height, float size, bool bold, Color color)
    {
        Label label = new()
        {
            Bounds = new Rectangle(28, y, 400, height),
            Font = new Font("Segoe UI", size, bold ? FontStyle.Bold : FontStyle.Regular),
            ForeColor = color,
            TextAlign = ContentAlignment.MiddleCenter,
            UseMnemonic = false
        };
        Controls.Add(label);
        return label;
    }

    private Button AddButton(string label, int x, int width, Color color)
    {
        Button button = new()
        {
            Text = label,
            Bounds = new Rectangle(x, 530, width, 46),
            FlatStyle = FlatStyle.Flat,
            BackColor = color,
            ForeColor = Ink,
            Cursor = Cursors.Hand,
            UseVisualStyleBackColor = false
        };
        button.FlatAppearance.BorderSize = 0;
        Controls.Add(button);
        return button;
    }

    private void FitWindow(int height, bool singleButton = false)
    {
        SuspendLayout();
        var area = Screen.FromControl(this).WorkingArea;
        int center = Top + Height / 2;
        int h = LogicalToDeviceUnits(height);
        ClientSize = new Size(LogicalToDeviceUnits(456), h);
        _primary.Top = _back.Top = h - LogicalToDeviceUnits(72);
        _status.Top = h - LogicalToDeviceUnits(124);
        _back.Left = LogicalToDeviceUnits(singleButton ? 30 : 284);
        _back.Width = LogicalToDeviceUnits(singleButton ? 396 : 142);
        if (Height > area.Height)
        {
            Height = area.Height;
            Width += SystemInformation.VerticalScrollBarWidth;
        }
        Top = Math.Max(area.Top, Math.Min(center - Height / 2, area.Bottom - Height));
        ResumeLayout(true);
    }

    private void ClearSensitiveViews()
    {
        _timer.Stop();
        _picture.Visible = false;
        _picture.Image?.Dispose();
        _picture.Image = null;
        _account.Text = string.Empty;
        _account.Visible = false;
        _status.Text = string.Empty;
    }

    private async Task StartAsync()
    {
        using CancellationTokenSource stop = new();
        _active = stop;
        _primary.Visible = false;
        FitWindow(334, singleButton: true);
        _back.Text = "Cancel";
        _title.Text = "Sign in with your phone";
        _body.Text = "Checking your signed-out Windows profile…";
        try
        {
            Profile profile = Profile.Open();
            _body.Text = "Getting a private code from Proton…";
            using QrSignIn service = _newAttempt();
            await service.RunAsync(profile.Settings, this, profile.Commit, stop.Token);
            _done = true;
            FitWindow(334, singleButton: true);
            _title.Text = "Your account is ready";
            _body.Text = "Close this window and open Proton VPN. The app will finish signing in and check your VPN access.";
            _back.Text = "Done";
            _status.Text = "You can sign out in Proton VPN at any time.";
        }
        catch (OperationCanceledException) when (stop.IsCancellationRequested) { }
        catch (Exception error)
        {
            ClearSensitiveViews();
            FitWindow(306);
            _title.Text = "Sign-in paused";
            _body.Text = error switch
            {
                ProfileException profile => profile.Message,
                TimeoutException => "The request timed out. Start again for a new code.",
                HttpRequestException { StatusCode: HttpStatusCode.TooManyRequests } =>
                    "Proton has limited requests. Wait a few minutes before trying again.",
                HttpRequestException => "Couldn’t reach Proton securely. Check your connection and your PC’s clock.",
                InvalidDataException => "The profile or the reply from Proton was unexpected. You can still sign in through Proton VPN.",
                _ => "Couldn’t complete phone sign-in. Try again or use the regular Proton VPN app."
            };
            _primary.Text = "Try again";
            _primary.Visible = true;
            _back.Text = "Close";
        }
        finally
        {
            _active = null;
            if (_closeRequested) Close();
        }
    }

    public Task ShowCodeAsync(byte[] png, DateTimeOffset expiresAt, CancellationToken token)
    {
        token.ThrowIfCancellationRequested();
        using MemoryStream stream = new(png);
        using Image image = Image.FromStream(stream);
        FitWindow(602, singleButton: true);
        _picture.Image = new Bitmap(image);
        _picture.Visible = true;
        _expiry = expiresAt;
        _body.Text = "In your Proton app, open Settings. Choose Sign in on another device, then Scan QR code. Only approve your own PC. Keep the code private.";
        _status.Text = "Waiting for your phone…";
        _timer.Start();
        return Task.CompletedTask;
    }

    public async Task<bool> ConfirmAsync(string account, CancellationToken token)
    {
        ClearSensitiveViews();
        token.ThrowIfCancellationRequested();
        _title.Text = "Is this your account?";
        _body.Text = "Continue only if this matches your phone. Confirming saves this sign-in in your Windows Proton VPN profile.";
        bool longName = account.Length > 60;
        FitWindow(longName ? 546 : 440);
        _account.Height = LogicalToDeviceUnits(longName ? 218 : 110);
        _account.Font = new Font("Segoe UI", longName ? 10 : 14, FontStyle.Bold);
        _account.Text = account;
        _account.Visible = true;
        _status.Text = "Confirm within 90 seconds.";
        _decision = new(TaskCreationOptions.RunContinuationsAsynchronously);
        _primary.Text = "Sign in on this PC";
        _primary.Visible = true;
        _back.Focus();
        try { return await _decision.Task.WaitAsync(token); }
        finally
        {
            _decision = null;
            _primary.Visible = false;
            ClearSensitiveViews();
        }
    }
}
