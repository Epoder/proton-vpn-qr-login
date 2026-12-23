// SPDX-License-Identifier: GPL-3.0-or-later
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Media.Imaging;
using ProtonVPN.Client.Logic.Auth.Contracts;

namespace ProtonVPN.Client.UI.Login.Pages;

public sealed partial class SignInPageView : IQrSignInView
{
    private QrStep _step;
    private CancellationTokenSource? _qrAttempt;
    private TaskCompletionSource<bool>? _qrDecision;

    private async void OnQrClick(object sender, RoutedEventArgs e)
    {
        if (_qrAttempt != null || ViewModel.IsSigningIn) return;
        using CancellationTokenSource attempt = new();
        _step = QrStep.Start;
        _qrAttempt = attempt;
        CredentialsPanel.Visibility = Visibility.Collapsed;
        QrPanel.Visibility = Visibility.Visible;
        QrRetry.Visibility = Visibility.Collapsed;
        QrCancel.IsEnabled = true;
        QrInstructions.Text = ViewModel.Localizer.Get("SignIn_Qr_Loading");
        QrCancel.Focus(FocusState.Programmatic);
        bool showRetry = false;
        try
        {
            await ViewModel.SignInWithQrAsync(this, attempt.Token);
        }
        catch (OperationCanceledException) { }
        catch (Exception error)
        {
            // No exception details or URLs from the private pairing request in logs or UI.
            showRetry = !attempt.IsCancellationRequested;
            QrInstructions.Text = ViewModel.Localizer.Get(_step == QrStep.ExistingSession
                ? "SignIn_Qr_ExistingSession" : error is TimeoutException ? "SignIn_Qr_Expired" : "SignIn_Qr_Error");
            if (_step != QrStep.Start || error is not TimeoutException)
                QrInstructions.Text += $" [{_step} / {FailureCategory(error)}]";
        }
        finally
        {
            ClearQr();
            _qrAttempt = null;
            if (showRetry)
            {
                QrRetry.Visibility = _step == QrStep.ExistingSession ? Visibility.Collapsed : Visibility.Visible;
                QrCancel.IsEnabled = true;
            }
            else RestoreCredentials();
        }
    }

    public void ReportStep(QrStep step) => _step = step;

    // Never use an exception message or a server-provided string as a label.
    private static string FailureCategory(Exception error) => error switch
    {
        System.Net.Http.HttpRequestException { StatusCode: System.Net.HttpStatusCode.TooManyRequests } => "Rate limit",
        System.Net.Http.HttpRequestException { HttpRequestError: System.Net.Http.HttpRequestError.SecureConnectionError } => "TLS",
        System.Net.Http.HttpRequestException => "Network",
        System.Text.Json.JsonException => "Format",
        InvalidDataException => "Unexpected response",
        IOException => "Storage",
        InvalidOperationException => "State",
        TimeoutException => "Timeout",
        _ => "Client"
    };

    public async Task ShowCodeAsync(byte[] png, DateTimeOffset expiresAt, CancellationToken token)
    {
        using MemoryStream data = new(png);
        using var stream = data.AsRandomAccessStream();
        BitmapImage bitmap = new();
        await bitmap.SetSourceAsync(stream);
        token.ThrowIfCancellationRequested();
        QrInstructions.Text = ViewModel.Localizer.Get("SignIn_Qr_Scan");
        QrImage.Source = bitmap;
        QrImage.Visibility = Visibility.Visible;
    }

    public async Task<bool> ConfirmAsync(string account, CancellationToken token)
    {
        ClearQr();
        token.ThrowIfCancellationRequested();
        QrInstructions.Text = ViewModel.Localizer.Get("SignIn_Qr_Confirm");
        QrAccount.Text = account;
        QrAccount.Visibility = QrConfirm.Visibility = Visibility.Visible;
        QrCancel.Focus(FocusState.Programmatic);
        _qrDecision = new(TaskCreationOptions.RunContinuationsAsynchronously);
        try { return await _qrDecision.Task.WaitAsync(token); }
        finally { ClearQr(); }
    }

    private void OnQrConfirm(object sender, RoutedEventArgs e)
    {
        if (_qrDecision?.TrySetResult(true) != true) return;
        _step = QrStep.Finish;
        QrCancel.IsEnabled = false;
        QrInstructions.Text = ViewModel.Localizer.Get("SignIn_Qr_Finishing");
    }

    private void OnQrCancel(object sender, RoutedEventArgs e) => CancelQr();

    private void CancelQr()
    {
        ClearQr();
        _qrAttempt?.Cancel();
        if (_qrAttempt == null) RestoreCredentials();
    }

    private void ClearQr()
    {
        _qrDecision = null;
        QrAccount.Text = string.Empty;
        QrImage.Source = null;
        QrImage.Visibility = QrAccount.Visibility = QrConfirm.Visibility = Visibility.Collapsed;
    }

    private void RestoreCredentials()
    {
        QrPanel.Visibility = Visibility.Collapsed;
        CredentialsPanel.Visibility = Visibility.Visible;
    }
}
