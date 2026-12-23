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
    public Labels Localizer { get; } = new();
    public bool IsSigningIn => false;
    public bool IsSignInFormEnabled => true;
    public bool IsSrpFormType => true;
    internal int Attempts { get; private set; }
    internal int Accepted { get; private set; }

    public async Task SignInWithQrAsync(IQrSignInView view, CancellationToken token)
    {
        Attempts++;
        if (Attempts == 2) throw new TimeoutException();
        byte[] image = PngByteQRCodeHelper.GetQRCode("offline-test-only", QRCodeGenerator.ECCLevel.M, 6);
        await view.ShowCodeAsync(image, DateTimeOffset.UtcNow.AddMinutes(1), token);
        if (Attempts == 1) await Task.Delay(Timeout.Infinite, token);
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

    public async Task CheckAsync()
    {
        await Until(() => IsLoaded, "page load");
        Button start = (Button)CredentialsPanel.Children[0];
        Invoke(start);
        await Until(() => QrImage.Source is BitmapImage { PixelWidth: > 0 } &&
            QrPanel.Visibility == Visibility.Visible && CredentialsPanel.Visibility == Visibility.Collapsed,
            "QR presentation");
        Invoke(QrCancel);
        await Until(() => QrImage.Source == null && QrPanel.Visibility == Visibility.Collapsed &&
            CredentialsPanel.Visibility == Visibility.Visible, "cancellation cleanup");
        Invoke(start);
        await Until(() => QrRetry.Visibility == Visibility.Visible &&
            QrInstructions.Text == ViewModel.Localizer.Get("SignIn_Qr_Expired"), "expired code");
        Invoke(QrRetry);
        await Until(() => QrConfirm.Visibility == Visibility.Visible && QrImage.Source == null &&
            QrAccount.Text == "sample@example.invalid", "identity and image clearance");
        if (ViewModel.Accepted != 0) throw new InvalidOperationException("Premature approval");
        Invoke(QrConfirm);
        await Until(() => ViewModel.Accepted == 1 && ViewModel.Attempts == 3 &&
            QrAccount.Text == "" && CredentialsPanel.Visibility == Visibility.Visible, "confirmation");
    }
}
