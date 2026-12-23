// SPDX-License-Identifier: GPL-3.0-or-later
using System.Net;
using System.Net.Http.Headers;
using System.Net.Security;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text.Json;
using ProtonVPN.Client.Logic.Auth.Contracts;
using ProtonVPN.Client.Settings.Contracts;
using ProtonVPN.Configurations.Defaults;
using QRCoder;

[assembly: InternalsVisibleTo("ProtonVPN.Client.Logic.Auth.Tests")]

namespace ProtonVPN.Client.Logic.Auth;

// Receiver for Proton Easy Device Migration. Only the local, freshly issued UserCode
// is shown. Never accept a selector, a callback URL or a session from the UI.
public sealed class QrSignIn : IDisposable
{
    private const string Forks = "/auth/v4/sessions/forks";
    private readonly HttpClient _client;
    private readonly TimeSpan _pollInterval;
    private readonly TimeSpan _lifetime;
    private readonly TimeSpan _confirmationTime;

    public QrSignIn() : this(CreateClient(), TimeSpan.FromSeconds(10),
        TimeSpan.FromMinutes(9), TimeSpan.FromSeconds(90))
    { }

    internal QrSignIn(HttpClient client, TimeSpan pollInterval, TimeSpan lifetime, TimeSpan confirmationTime)
    {
        _client = client;
        _pollInterval = pollInterval;
        _lifetime = lifetime;
        _confirmationTime = confirmationTime;
    }

    private static HttpClient CreateClient()
    {
        // The normal client logs request paths and automatically refreshes the
        // active session. Neither is appropriate for a one-time pending fork.
        Uri origin = new(DefaultUrlsConfigurationFactory.Create().ApiUrl);
        var pins = DefaultConfiguration.TlsPinning.PinnedDomains.Single(p => p.Name == origin.Host).PublicKeyHashes;
        HttpClientHandler handler = new()
        {
            AllowAutoRedirect = false,
            UseCookies = false,
            ServerCertificateCustomValidationCallback = (request, cert, _, errors) =>
                errors == SslPolicyErrors.None && cert != null &&
                request.RequestUri?.Scheme == Uri.UriSchemeHttps && request.RequestUri.Host == origin.Host &&
                pins.Contains(Convert.ToBase64String(SHA256.HashData(cert.PublicKey.ExportSubjectPublicKeyInfo())))
        };
        HttpClient client = new(handler)
        {
            BaseAddress = origin,
            Timeout = TimeSpan.FromSeconds(30),
            MaxResponseContentBufferSize = 256 * 1024
        };
        string version = DefaultConfiguration.ClientVersion;
        string arch = RuntimeInformation.OSArchitecture.ToString().ToLowerInvariant();
        client.DefaultRequestHeaders.Add("x-pm-appversion", $"{DefaultConfiguration.ApiClientId}@{version}+{arch}");
        client.DefaultRequestHeaders.Add("x-pm-apiversion", DefaultConfiguration.ApiVersion);
        client.DefaultRequestHeaders.Add("User-Agent", $"{DefaultConfiguration.UserAgent}/{version} (Windows; {arch})");
        client.DefaultRequestHeaders.Accept.Add(new("application/json"));
        client.DefaultRequestHeaders.CacheControl = new() { NoCache = true, NoStore = true };
        return client;
    }

    /// <summary>
    /// Receive one sign-in on this PC. Only persist after a matching identity,
    /// explicit confirmation and a second signed-out check. On failure, revoke
    /// the received session without touching the previous account.
    /// </summary>
    public async Task RunAsync(IGlobalSettings settings, IQrSignInView view, Action commit, CancellationToken token)
    {
        CheckSignedOut(settings);
        token.ThrowIfCancellationRequested();
        using CancellationTokenSource scan = CancellationTokenSource.CreateLinkedTokenSource(token);
        scan.CancelAfter(_lifetime);
        DateTimeOffset expires = DateTimeOffset.UtcNow + _lifetime;
        Reply? session = null;
        bool accepted = false;
        try
        {
            Reply challenge = await GetAsync(Forks, scan.Token);
            if (!ValidCode(challenge.UserCode, 64) || !ValidCode(challenge.Selector, 256) ||
                challenge.UserCode == challenge.Selector)
                throw new InvalidDataException();

            // Version zero with an empty payload key. VPN needs no mailbox password.
            view.ReportStep(QrStep.Code);
            byte[] png = PngByteQRCodeHelper.GetQRCode($"0:{challenge.UserCode}::{DefaultConfiguration.ApiClientId}",
                QRCodeGenerator.ECCLevel.M, 8);
            try { await view.ShowCodeAsync(png, expires, scan.Token); }
            finally { CryptographicOperations.ZeroMemory(png); }

            view.ReportStep(QrStep.Approval);
            session = await PollAsync($"{Forks}/{challenge.Selector}", scan.Token);
            view.ReportStep(QrStep.Session);
            if (!HasAuthorization(session) || string.IsNullOrWhiteSpace(session.RefreshToken) ||
                string.IsNullOrWhiteSpace(session.UserID) || !string.IsNullOrEmpty(session.Payload) ||
                session.Scopes is not { Length: > 0 } ||
                session.Scopes.Any(x => string.IsNullOrWhiteSpace(x) || x.Trim().Equals("twofactor", StringComparison.OrdinalIgnoreCase)))
                throw new InvalidDataException();

            view.ReportStep(QrStep.Identity);
            Account? user = (await GetAsync("/core/v4/users", scan.Token, session)).User;
            view.ReportStep(QrStep.Account);
            if (user == null || user.ID != session.UserID) throw new InvalidDataException();
            string? name = string.IsNullOrWhiteSpace(user.Name) ? user.Email : user.Name;
            if (string.IsNullOrWhiteSpace(name) || name.Length > 254 || name.Trim() != name ||
                name.Any(c => char.IsControl(c) || c is '\u2028' or '\u2029' ||
                    char.GetUnicodeCategory(c) == System.Globalization.UnicodeCategory.Format))
                throw new InvalidDataException();

            scan.Token.ThrowIfCancellationRequested();
            if (DateTimeOffset.UtcNow >= expires) throw new TimeoutException();
            DateTimeOffset confirmBy = DateTimeOffset.UtcNow + _confirmationTime;
            using CancellationTokenSource confirmation = CancellationTokenSource.CreateLinkedTokenSource(token);
            confirmation.CancelAfter(_confirmationTime);
            view.ReportStep(QrStep.Confirmation);
            if (!await view.ConfirmAsync(name, confirmation.Token).WaitAsync(confirmation.Token))
                throw new OperationCanceledException(token);
            confirmation.Token.ThrowIfCancellationRequested();
            if (DateTimeOffset.UtcNow >= confirmBy) throw new TimeoutException();
            view.ReportStep(QrStep.Save);
            CheckSignedOut(settings);
            try
            {
                settings.UserId = session.UserID;
                settings.AccessToken = session.AccessToken;
                settings.UniqueSessionId = session.UID;
                settings.RefreshToken = session.RefreshToken;
                if (settings.UserId != session.UserID || settings.AccessToken != session.AccessToken ||
                    settings.UniqueSessionId != session.UID || settings.RefreshToken != session.RefreshToken)
                    throw new IOException();
                confirmation.Token.ThrowIfCancellationRequested();
                commit();
                accepted = true;
            }
            catch
            {
                settings.UserId = settings.UniqueSessionId = settings.AccessToken = settings.RefreshToken = null;
                throw;
            }
        }
        catch (OperationCanceledException ex) when (!token.IsCancellationRequested && ex.CancellationToken != token)
        {
            throw new TimeoutException();
        }
        finally
        {
            if (!accepted && session != null && HasAuthorization(session))
                await RevokeAsync(session);
        }
    }

    private static bool ValidCode(string? value, int limit) =>
        !string.IsNullOrEmpty(value) && value.Length <= limit &&
        value.All(c => char.IsAsciiLetterOrDigit(c) || c is '_' or '-');

    private static bool HasAuthorization(Reply reply) =>
        !string.IsNullOrWhiteSpace(reply.UID) && !string.IsNullOrWhiteSpace(reply.AccessToken);

    private static void CheckSignedOut(IGlobalSettings s)
    {
        if (!string.IsNullOrEmpty(s.AccessToken) || !string.IsNullOrEmpty(s.RefreshToken) ||
            !string.IsNullOrEmpty(s.UserId) || !string.IsNullOrEmpty(s.UniqueSessionId))
            throw new InvalidOperationException();
    }

    private async Task<Reply> PollAsync(string path, CancellationToken token)
    {
        while (true)
        {
            token.ThrowIfCancellationRequested();
            try
            {
                Reply reply = await GetAsync(path, token, polling: true);
                if (reply.Code == 1000) return reply;
            }
            catch (HttpRequestException e) when (e.HttpRequestError is HttpRequestError.ConnectionError
                or HttpRequestError.NameResolutionError or HttpRequestError.ResponseEnded)
            { }
            catch (TaskCanceledException) when (!token.IsCancellationRequested) { }
            await Task.Delay(_pollInterval, token);
        }
    }

    private async Task<Reply> GetAsync(string path, CancellationToken token, Reply? session = null, bool polling = false)
    {
        using HttpRequestMessage request = new(HttpMethod.Get, path);
        if (session != null) Authorize(request, session);
        using HttpResponseMessage response = await _client.SendAsync(request, token);
        if (response.StatusCode == HttpStatusCode.TooManyRequests)
            throw new HttpRequestException(null, null, HttpStatusCode.TooManyRequests);
        Reply reply = JsonSerializer.Deserialize<Reply>(await response.Content.ReadAsByteArrayAsync(token))
            ?? throw new InvalidDataException();
        if (response.StatusCode == HttpStatusCode.OK && reply.Code == 1000) return reply;
        if (polling && response.StatusCode == HttpStatusCode.UnprocessableEntity && reply.Code == 2001)
            return reply;
        throw new InvalidDataException();
    }

    private static void Authorize(HttpRequestMessage request, Reply session)
    {
        request.Headers.Add("x-pm-uid", session.UID);
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", session.AccessToken);
    }

    private async Task RevokeAsync(Reply session)
    {
        try
        {
            using CancellationTokenSource timeout = new(TimeSpan.FromSeconds(5));
            using HttpRequestMessage request = new(HttpMethod.Delete, "/auth/v4");
            Authorize(request, session);
            using HttpResponseMessage response = await _client.SendAsync(request, timeout.Token);
        }
        catch (Exception) { /* Best effort only. Do not log request details. */ }
    }

    private sealed class Reply
    {
        public int Code { get; set; }
        public string? UserCode { get; set; }
        public string? Selector { get; set; }
        public string? UID { get; set; }
        public string? UserID { get; set; }
        public string? AccessToken { get; set; }
        public string? RefreshToken { get; set; }
        public string[]? Scopes { get; set; }
        public string? Payload { get; set; }
        public Account? User { get; set; }
    }

    private sealed class Account
    {
        public string? ID { get; set; }
        public string? Name { get; set; }
        public string? Email { get; set; }
    }

    public void Dispose() => _client.Dispose();
}
