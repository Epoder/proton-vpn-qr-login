// SPDX-License-Identifier: GPL-3.0-or-later
using Microsoft.UI.Xaml;
using ProtonVPN.Client.UI.Login.Pages;

namespace QrSmoke;

public partial class App : Application
{
    private Window? _window;

    public App() => InitializeComponent();

    protected override async void OnLaunched(LaunchActivatedEventArgs args)
    {
        try
        {
            SignInPageView page = new();
            _window = new Window { Content = page };
            _window.Activate();
            await page.CheckAsync().WaitAsync(TimeSpan.FromSeconds(35));
            File.WriteAllText("smoke-result.txt", "PASS: WinUI render, cancel, expiry, error, retry, decline, confirmation and cleanup");
        }
        catch (Exception ex)
        {
            File.WriteAllText("smoke-result.txt", ex.ToString());
            Environment.ExitCode = 1;
        }
        finally
        {
            _window?.Close();
            Exit();
        }
    }
}
