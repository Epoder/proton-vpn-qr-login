// SPDX-License-Identifier: GPL-3.0-or-later
namespace ProtonVPN.Client.Logic.Auth.Contracts;

// These names are the only pairing diagnostics the UI can display.
// They carry no response text, request paths, identifiers or account information.
public enum QrStep
{
    Start, Code, Approval, Session, Identity, Account, Confirmation, Save, Finish, ExistingSession
}

public interface IQrSignInView
{
    void ReportStep(QrStep step) { }
    Task ShowCodeAsync(byte[] png, DateTimeOffset expiresAt, CancellationToken token);
    Task<bool> ConfirmAsync(string account, CancellationToken token);
}
