// SPDX-License-Identifier: GPL-3.0-or-later
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Automation.Peers;
using Microsoft.UI.Xaml.Automation.Provider;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Data;
using Microsoft.UI.Xaml.Media.Imaging;
using ProtonVPN.Client.Logic.Auth.Contracts;
using QRCoder;

namespace ProtonVPN.Client.UI.Login.Pages;

public sealed class VisibilityConverter : IValueConverter
{
    public object Convert(object value, Type targetType, object parameter, string language) =>
        value is true ? Visibility.Visible : Visibility.Collapsed;
    public object ConvertBack(object value, Type type, object parameter, string language) =>
        throw new NotSupportedException();
}

// No real service, profile or account is touched. Use production XAML and QR event handlers.
public sealed class Fixture
{
    internal enum Scenario { WaitForScan, Expire, Fail, ApproveOnPhone, ExistingSession }
    internal Scenario Next { get; set; }
    public Labels Localizer { get; } = new();
    public bool IsSigningIn => false;
    public bool IsSignInFormEnabled => true;
    public bool IsSrpFormType => true;
    internal int Attempts { get; private set; }
    internal int Accepted { get; private set; }

    public async Task SignInWithQrAsync(IQrSignInView view, CancellationToken token)
    {
        Attempts++;
        Scenario scenario = Next;
        if (scenario == Scenario.ExistingSession)
        {
            view.ReportStep(QrStep.ExistingSession);
            throw new InvalidOperationException("Private detail");
        }
        byte[] image = PngByteQRCodeHelper.GetQRCode("offline-test-only", QRCodeGenerator.ECCLevel.M, 6);
        await view.ShowCodeAsync(image, DateTimeOffset.UtcNow.AddMinutes(1), token);
        switch (scenario)
        {
            case Scenario.WaitForScan:
                await Task.Delay(Timeout.Infinite, token);
                return;
            case Scenario.Expire:
                throw new TimeoutException();
            case Scenario.Fail:
                view.ReportStep(QrStep.Identity);
                throw new InvalidOperationException("Synthetic detail that must stay out of the UI");
        }
        if (await view.ConfirmAsync("sample@example.invalid", token)) Accepted++;
    }
}

public sealed partial class SignInPageView : Page
{
    public Fixture ViewModel { get; } = new();
    public SignInPageView() => InitializeComponent();

    private static void Invoke(Button button)
    {
        if (!button.IsEnabled || button.Visibility != Visibility.Visible)
            throw new InvalidOperationException("Action unavailable: " + button.Content);
        ((IInvokeProvider)new ButtonAutomationPeer(button)).Invoke();
    }

    private static async Task Until(Func<bool> condition, string stage)
    {
        for (int i = 0; i < 160; i++)
        {
            if (condition()) return;
            await Task.Delay(35);
        }
        throw new TimeoutException(stage);
    }

    private bool Cleared() =>
        QrImage.Source == null && QrImage.Visibility == Visibility.Collapsed &&
        QrAccount.Text == "" && QrAccount.Visibility == Visibility.Collapsed &&
        QrConfirm.Visibility == Visibility.Collapsed;

    private bool ReturnedToForm() =>
        Cleared() && QrPanel.Visibility == Visibility.Collapsed && CredentialsPanel.Visibility == Visibility.Visible;

    private bool AwaitingConfirmation() =>
        QrPanel.Visibility == Visibility.Visible && QrConfirm.Visibility == Visibility.Visible &&
        QrImage.Source == null && QrAccount.Text == "sample@example.invalid" && ViewModel.Accepted == 0;

    public async Task CheckAsync()
    {
        await Until(() => IsLoaded, "page load");
        Button start = (Button)CredentialsPanel.Children[0];
        ViewModel.Next = Fixture.Scenario.WaitForScan;
        Invoke(start);
        await Until(() => QrImage.Source is BitmapImage { PixelWidth: > 0 } &&
            QrPanel.Visibility == Visibility.Visible && CredentialsPanel.Visibility == Visibility.Collapsed,
            "QR presentation");
        Invoke(QrCancel);
        await Until(ReturnedToForm, "cancellation cleanup");

        ViewModel.Next = Fixture.Scenario.Expire;
        Invoke(start);
        await Until(() => Cleared() && QrRetry.Visibility == Visibility.Visible &&
            QrInstructions.Text == ViewModel.Localizer.Get("SignIn_Qr_Expired"), "expired code");

        ViewModel.Next = Fixture.Scenario.Fail;
        Invoke(QrRetry);
        await Until(() => Cleared() && QrRetry.Visibility == Visibility.Visible &&
            QrInstructions.Text == ViewModel.Localizer.Get("SignIn_Qr_Error") + " [Identity / State]", "safe stage without exception details");

        ViewModel.Next = Fixture.Scenario.ApproveOnPhone;
        Invoke(QrRetry);
        await Until(AwaitingConfirmation, "identity and image clearance");
        Invoke(QrCancel);
        await Until(ReturnedToForm, "declined account cleanup");
        if (ViewModel.Accepted != 0) throw new InvalidOperationException("Decline accepted an account");

        Invoke(start);
        await Until(AwaitingConfirmation, "fresh approval after decline");
        Invoke(QrConfirm);
        await Until(() => ViewModel.Accepted == 1 && ViewModel.Attempts == 5 && ReturnedToForm(), "confirmation");

        ViewModel.Next = Fixture.Scenario.ExistingSession;
        Invoke(start);
        await Until(() => Cleared() && QrPanel.Visibility == Visibility.Visible &&
            QrRetry.Visibility == Visibility.Collapsed && QrCancel.IsEnabled &&
            QrInstructions.Text == ViewModel.Localizer.Get("SignIn_Qr_ExistingSession") + " [ExistingSession / State]",
            "existing session has a safe explanation and no retry");
        Invoke(QrCancel);
        await Until(ReturnedToForm, "return from existing session warning");
    }
}
