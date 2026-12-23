// SPDX-License-Identifier: GPL-3.0-or-later
namespace ProtonVPN.Client.Logic.Auth.Contracts;

public interface IQrSignInView
{
    Task ShowCodeAsync(byte[] png, DateTimeOffset expiresAt, CancellationToken token);
    Task<bool> ConfirmAsync(string account, CancellationToken token);
}
