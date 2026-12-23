// SPDX-License-Identifier: GPL-3.0-or-later
using System;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.VisualStudio.TestTools.UnitTesting;
using NSubstitute;
using ProtonVPN.Client.Logic.Auth.Contracts;
using ProtonVPN.Client.Settings.Contracts;

namespace ProtonVPN.Client.Logic.Auth.Tests;

[TestClass]
public sealed class QrSignInTests
{
    private const string Challenge = """{"Code":1000,"Selector":"local_secret","UserCode":"AB12CD34"}""";
    private const string Session = """{"Code":1000,"UserID":"expected","UID":"new","AccessToken":"access","RefreshToken":"refresh","Scopes":["vpn"]}""";
    private const string Account = """{"Code":1000,"User":{"ID":"expected","Name":"test-user"}}""";

    private sealed class Api : HttpMessageHandler
    {
        public int Requests, Polls, Revokes;
        public string Start = Challenge, Grant = Session, Identity = Account;
        public int WaitCode = 2001;
        public bool WaitForever, RateLimit, OfflineOnce;

        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage req, CancellationToken token)
        {
            Requests++;
            string path = req.RequestUri.AbsolutePath;
            bool authorized = path == "/core/v4/users" || path == "/auth/v4";
            Assert.AreEqual(authorized ? "Bearer access" : null, req.Headers.Authorization?.ToString());
            Assert.AreEqual(authorized, req.Headers.Contains("x-pm-uid"));
            if (authorized) Assert.AreEqual("new", req.Headers.GetValues("x-pm-uid").Single());
            Assert.AreEqual(path == "/auth/v4" ? HttpMethod.Delete : HttpMethod.Get, req.Method);
            switch (path)
            {
                case "/auth/v4/sessions/forks":
                    return Response(Start);
                case "/auth/v4/sessions/forks/local_secret":
                    Polls++;
                    if (RateLimit) return Response("{}", 429);
                    if (OfflineOnce && Polls == 1) throw new HttpRequestException(HttpRequestError.ConnectionError);
                    return Polls == 1 || WaitForever ? Response($"{{\"Code\":{WaitCode}}}", 422) : Response(Grant);
                case "/core/v4/users":
                    return Response(Identity);
                case "/auth/v4":
                    Revokes++;
                    return Response("""{"Code":1000}""");
                default:
                    throw new AssertFailedException("Unexpected URL");
            }
        }

        private static Task<HttpResponseMessage> Response(string body, int httpStatus = 200) =>
            Task.FromResult(new HttpResponseMessage((HttpStatusCode)httpStatus) { Content = new StringContent(body) });
    }

    private sealed class Screen(IGlobalSettings settings) : IQrSignInView
    {
        public int Codes, Confirmations;
        public QrStep Step;
        public void ReportStep(QrStep step) => Step = step;
        public Func<CancellationToken, Task<bool>> Answer = _ => Task.FromResult(true);

        public Task ShowCodeAsync(byte[] png, DateTimeOffset expiresAt, CancellationToken token)
        {
            Codes++;
            Assert.IsTrue(png.AsSpan().StartsWith(new byte[] { 137, 80, 78, 71, 13, 10, 26, 10 }));
            return Task.CompletedTask;
        }

        public Task<bool> ConfirmAsync(string account, CancellationToken token)
        {
            Assert.AreEqual("test-user", account);
            Assert.IsNull(settings.AccessToken);
            Assert.IsNull(settings.UserId);
            Confirmations++;
            return Answer(token);
        }
    }

    private readonly Api _api = new();
    private readonly IGlobalSettings _settings = Substitute.For<IGlobalSettings>();
    private readonly Screen _screen;
    private int _writes;

    public QrSignInTests()
    {
        _settings.UserId = _settings.AccessToken = _settings.RefreshToken = _settings.UniqueSessionId = null;
        _screen = new(_settings);
    }

    private async Task Run(CancellationToken token = default, int lifetime = 3000, int confirm = 1500, Action save = null)
    {
        using QrSignIn login = new(new HttpClient(_api) { BaseAddress = new Uri("https://example.invalid") },
            TimeSpan.FromMilliseconds(2), TimeSpan.FromMilliseconds(lifetime), TimeSpan.FromMilliseconds(confirm));
        await login.RunAsync(_settings, _screen, save ?? (() => _writes++), token);
    }

    private void Empty()
    {
        Assert.AreEqual(0, _writes);
        Assert.IsNull(_settings.UserId);
        Assert.IsNull(_settings.AccessToken);
        Assert.IsNull(_settings.RefreshToken);
        Assert.IsNull(_settings.UniqueSessionId);
    }

    [TestMethod]
    [DataRow(false)]
    [DataRow(true)]
    public async Task OnlyVerifiedAndConfirmedAccountIsStored(bool lostConnection)
    {
        _api.OfflineOnce = lostConnection;
        await Run();
        Assert.AreEqual(1, _screen.Codes);
        Assert.AreEqual(2, _api.Polls);
        Assert.AreEqual(1, _screen.Confirmations);
        Assert.AreEqual(1, _writes);
        Assert.AreEqual("expected", _settings.UserId);
        Assert.AreEqual("new", _settings.UniqueSessionId);
        Assert.AreEqual("access", _settings.AccessToken);
        Assert.AreEqual("refresh", _settings.RefreshToken);
        Assert.AreEqual(0, _api.Revokes);
    }

    [TestMethod]
    public async Task RefusalRevokesOnlyTheNewSession()
    {
        _screen.Answer = _ => Task.FromResult(false);
        await Assert.ThrowsAsync<OperationCanceledException>(() => Run());
        Empty();
        Assert.AreEqual(1, _api.Revokes);
    }

    [TestMethod]
    public async Task CanceledScanStopsPolling()
    {
        using CancellationTokenSource stop = new();
        _api.WaitForever = true;
        Task attempt = Run(stop.Token);
        stop.Cancel();
        await Assert.ThrowsAsync<OperationCanceledException>(() => attempt);
        Empty();
        Assert.AreEqual(0, _api.Revokes);
    }

    [TestMethod]
    public async Task PendingScanExpires()
    {
        _api.WaitForever = true;
        await Assert.ThrowsAsync<TimeoutException>(() => Run(lifetime: 80));
        Empty();
    }

    [TestMethod]
    public async Task LateConfirmationCannotCommit()
    {
        TaskCompletionSource<bool> late = new();
        _screen.Answer = _ => late.Task;
        await Assert.ThrowsAsync<TimeoutException>(() => Run(confirm: 40));
        late.SetResult(true);
        Empty();
        Assert.AreEqual(1, _api.Revokes);
    }

    [TestMethod]
    [DataRow("../other")]
    [DataRow("AB12CD34")]
    [DataRow("bad:input")]
    [DataRow("")]
    public async Task MalformedSelectorNeverReachesScreen(string selector)
    {
        _api.Start = Challenge.Replace("local_secret", selector);
        await Assert.ThrowsAsync<InvalidDataException>(() => Run());
        Assert.AreEqual(0, _screen.Codes);
        Assert.AreEqual(1, _api.Requests);
        Empty();
    }

    [TestMethod]
    public async Task UnrelatedVerificationChallengeStopsPolling()
    {
        _api.WaitCode = 9001;
        await Assert.ThrowsAsync<InvalidDataException>(() => Run());
        Assert.AreEqual(1, _api.Polls);
        Assert.AreEqual(QrStep.Approval, _screen.Step);
        Empty();
    }

    [TestMethod]
    public async Task RateLimitDoesNotRetry()
    {
        _api.RateLimit = true;
        await Assert.ThrowsAsync<HttpRequestException>(() => Run());
        Assert.AreEqual(1, _api.Polls);
        Assert.AreEqual(QrStep.Approval, _screen.Step);
        Empty();
    }

    [TestMethod]
    [DataRow("twofactor")]
    [DataRow("payload")]
    [DataRow("mismatch")]
    [DataRow("incomplete")]
    [DataRow("no-scope")]
    [DataRow("no-name")]
    [DataRow("bidi")]
    [DataRow("line-break")]
    [DataRow("padded")]
    [DataRow("too-long")]
    [DataRow("mixed-scope")]
    public async Task InvalidApprovalIsRevoked(string reason)
    {
        switch (reason)
        {
            case "twofactor": _api.Grant = Session.Replace("vpn", "twofactor"); break;
            case "payload": _api.Grant = Session.Replace("{", "{\"Payload\":\"unexpected\","); break;
            case "mismatch": _api.Identity = Account.Replace("expected", "another"); break;
            case "incomplete": _api.Grant = Session.Replace("refresh", ""); break;
            case "no-scope": _api.Grant = Session.Replace("[\"vpn\"]", "[]"); break;
            case "bidi": _api.Identity = Account.Replace("test-user", "test\u202euser"); break;
            case "line-break": _api.Identity = Account.Replace("test-user", "test\u2028user"); break;
            case "padded": _api.Identity = Account.Replace("test-user", " test-user"); break;
            case "too-long": _api.Identity = Account.Replace("test-user", new string('a', 255)); break;
            case "mixed-scope": _api.Grant = Session.Replace("vpn", " TwoFactor "); break;
            case "no-name": _api.Identity = Account.Replace("test-user", ""); break;
        }
        await Assert.ThrowsAsync<InvalidDataException>(() => Run());
        Empty();
        bool invalidGrant = reason is "twofactor" or "payload" or "incomplete" or "no-scope" or "mixed-scope";
        Assert.AreEqual(invalidGrant ? QrStep.Session : QrStep.Account, _screen.Step);
        Assert.AreEqual(0, _screen.Confirmations);
        Assert.AreEqual(1, _api.Revokes);
    }

    [TestMethod]
    public async Task ExistingSessionIsLeftAlone()
    {
        _settings.UserId = "other";
        await Assert.ThrowsAsync<InvalidOperationException>(() => Run());
        Assert.AreEqual("other", _settings.UserId);
        Assert.AreEqual(0, _api.Requests);
    }

    [TestMethod]
    public async Task ConcurrentSignInWins()
    {
        _screen.Answer = _ => { _settings.UserId = "other"; return Task.FromResult(true); };
        await Assert.ThrowsAsync<InvalidOperationException>(() => Run());
        Assert.AreEqual(1, _api.Revokes);
        Assert.AreEqual("other", _settings.UserId);
        Assert.AreEqual(0, _writes);
    }

    [TestMethod]
    public async Task FailedSaveClearsStagedValues()
    {
        await Assert.ThrowsAsync<IOException>(() => Run(save: () => throw new IOException()));
        Empty();
        Assert.AreEqual(1, _api.Revokes);
    }
}
