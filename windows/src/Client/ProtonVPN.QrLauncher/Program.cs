// SPDX-License-Identifier: GPL-3.0-or-later
namespace ProtonVPN.QrLauncher;

internal static class Program
{
    [STAThread]
    static void Main()
    {
        ApplicationConfiguration.Initialize();
        using Mutex mutex = new(true, "VpnPhoneSignIn.SingleInstance", out bool first);
        if (!first)
        {
            MessageBox.Show("Phone sign-in is already open.", "VPN phone sign-in");
            return;
        }
        Application.Run(new PhoneForm(() => new Client.Logic.Auth.QrSignIn()));
    }
}
