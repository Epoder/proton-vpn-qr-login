// SPDX-License-Identifier: GPL-3.0-or-later
using System.Text.Json;
using ProtonVPN.Client.EventMessaging.Contracts;
using ProtonVPN.Client.Settings;
using ProtonVPN.Client.Settings.Files;
using ProtonVPN.Client.Settings.Repositories;
using ProtonVPN.Logging.Contracts;
using ProtonVPN.QrLauncher;

// All paths, mutexes and values belong to this temporary fixture. No network calls.
string root = Directory.CreateTempSubdirectory("QrProfileTest").FullName;
string file = Path.Combine(root, "GlobalSettings.json");
string name = Guid.NewGuid().ToString();
const string Initial = """{"Language":"en-US","UserId":null,"UnauthAccessToken":"opaque"}""";
int count = 0;
try
{
    Reject<ProfileException>(() => new Profile(file, name));
    foreach (string field in new[] { "AccessToken", "RefreshToken", "UserId", "UniqueSessionId", "userid" })
    {
        File.WriteAllText(file, JsonSerializer.Serialize(new Dictionary<string, string> { [field] = "existing" }));
        Reject<ProfileException>(() => new Profile(file, name));
    }
    File.WriteAllText(file, """{"Language":"a","language":"b"}""");
    Reject<InvalidDataException>(() => new Profile(file, name));
    foreach (string invalid in new[] { "[]", "null", "{}", """{"UserId":42}""" })
    {
        File.WriteAllText(file, invalid);
        Reject<InvalidDataException>(() => new Profile(file, name));
        Check(File.ReadAllText(file) == invalid);
    }
    File.WriteAllText(file, "bad format");
    Reject<JsonException>(() => new Profile(file, name));
    File.WriteAllText(file, Initial);
    using (Mutex held = new(false, name))
        Reject<ProfileException>(() => new Profile(file, name));
    Profile profile = new(file, name);
    Reject<InvalidDataException>(profile.Commit);
    Check(File.ReadAllText(file) == Initial);

    if (OperatingSystem.IsWindows())
    {
        // This exercises Proton's actual cache and Windows data protection.
        profile.Settings.UserId = "fixture-user";
        profile.Settings.AccessToken = "fixture-access";
        profile.Settings.UniqueSessionId = "fixture-session";
        profile.Settings.RefreshToken = "fixture-refresh";
        Check(File.ReadAllText(file) == Initial);
        using (Mutex held = new(false, name)) Reject<ProfileException>(profile.Commit);
        File.WriteAllText(file, Initial + " ");
        Reject<ProfileException>(profile.Commit);
        Check(File.ReadAllText(file) == Initial + " ");
        File.WriteAllText(file, Initial);
        profile.Commit();
        string result = File.ReadAllText(file);
        Check(!result.Contains("fixture-"));
        var values = JsonSerializer.Deserialize<Dictionary<string, string?>>(result)!;
        Check(values.Count == 6 && values["Language"] == "en-US" && values["UnauthAccessToken"] == "opaque");
        var reader = new TestReader(values);
        GlobalSettings loaded = new(new GlobalSettingsCache(new NullLogger(),
            new ProtonVPN.Serialization.Json.JsonSerializer([]), reader, reader));
        Check(loaded.UserId == "fixture-user" && loaded.AccessToken == "fixture-access" &&
            loaded.UniqueSessionId == "fixture-session" && loaded.RefreshToken == "fixture-refresh");
        Reject<ProfileException>(() => new Profile(file, name));
        Check(Directory.GetFiles(root).Length == 1);
    }
    else Console.WriteLine("Run on Windows to include DPAPI and file replacement checks.");

    Console.WriteLine($"Passed {count} profile checks.");
}
finally { Directory.Delete(root, true); }

void Check(bool valid)
{
    if (!valid) throw new Exception($"Profile check {count + 1} failed.");
    count++;
}

void Reject<T>(Action operation) where T : Exception
{
    try { operation(); }
    catch (T) { count++; return; }
    throw new Exception($"Expected {typeof(T).Name} at check {count + 1}.");
}

sealed class TestReader(IDictionary<string, string?> data) : IGlobalSettingsFileReaderWriter, IEventMessageSender
{
    public IDictionary<string, string?> Read() => data;
    public void Write(IDictionary<string, string?> dictionary) => throw new InvalidOperationException();
    public void Send<T>(T message) where T : class { }
    public void Send<T>() where T : class { }
}
