// SPDX-License-Identifier: GPL-3.0-or-later
using ProtonVPN.Client.Logic.Auth.Contracts.Models;

namespace ProtonVPN.Client.Logic.Auth.Contracts;

// Keep QR-specific types in the client authentication assembly. The service
// also references the upstream Auth.Contracts assembly and must keep its ABI.
public interface IQrAuthenticator
{
    Task<AuthResult> LoginWithQrAsync(IQrSignInView view, CancellationToken token);
}
