// SPDX-License-Identifier: GPL-3.0-or-later
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using ProtonVPN.Client.EventMessaging.Contracts;
using ProtonVPN.Client.Settings;
using ProtonVPN.Client.Settings.Contracts;
using ProtonVPN.Client.Settings.Files;
using ProtonVPN.Client.Settings.Repositories;
using ProtonVPN.Configurations.Defaults;
using ProtonVPN.Logging.Contracts;

namespace ProtonVPN.QrLauncher;

// Only a fresh session is passed through Proton's settings cache. Existing values
// are opaque and are never passed to decryption or to the QR receiver.
internal sealed class Profile : IGlobalSettingsFileReaderWriter, IEventMessageSender
{
    private static readonly string[] Fields = [nameof(IGlobalSettings.UserId), nameof(IGlobalSettings.UniqueSessionId),
        nameof(IGlobalSettings.AccessToken), nameof(IGlobalSettings.RefreshToken)];
    private readonly string _file;
    private readonly string _mutexName;
    private readonly byte[] _initialHash;
    private Dictionary<string, string?> _staged = new();
    public GlobalSettings Settings { get; }

    public static Profile Open() => new(Path.Combine(DefaultConfiguration.StorageFolder, "GlobalSettings.json"),
        AppInstanceConstants.SINGLE_INSTANCE_MUTEX_NAME);

    internal Profile(string file, string mutexName)
    {
        _file = file;
        _mutexName = mutexName;
        using Mutex app = ExcludeClient();
        _ = ReadSignedOut(out _initialHash);
        Settings = new GlobalSettings(new GlobalSettingsCache(new NullLogger(),
            new Serialization.Json.JsonSerializer([]), this, this));
    }

    private Mutex ExcludeClient()
    {
        Mutex app = new(false, _mutexName, out bool first);
        if (first) return app;
        app.Dispose();
        throw new ProfileException("Quit Proton VPN from its system tray menu, then try again.");
    }

    private Dictionary<string, string?> ReadSignedOut(out byte[] hash)
    {
        if (!File.Exists(_file))
            throw new ProfileException("Open Proton VPN once. At the sign-in screen, quit it from the system tray and try again.");
        FileInfo info = new(_file);
        if (info.Attributes.HasFlag(FileAttributes.ReparsePoint) || info.Length is 0 or > 16 * 1024 * 1024)
            throw new InvalidDataException();
        byte[] bytes = File.ReadAllBytes(_file);
        hash = SHA256.HashData(bytes);
        using MemoryStream data = new(bytes);
        using StreamReader reader = new(data, new UTF8Encoding(false, true));
        using JsonDocument document = JsonDocument.Parse(reader.ReadToEnd());
        if (document.RootElement.ValueKind != JsonValueKind.Object)
            throw new InvalidDataException();
        Dictionary<string, string?> values = new(StringComparer.OrdinalIgnoreCase);
        foreach (var item in document.RootElement.EnumerateObject())
        {
            if (item.Value.ValueKind is not (JsonValueKind.String or JsonValueKind.Null))
                throw new InvalidDataException();
            string? value = item.Value.GetString();
            if (Fields.Contains(item.Name, StringComparer.OrdinalIgnoreCase) &&
                (!string.IsNullOrEmpty(value) || !Fields.Contains(item.Name)))
                throw new ProfileException("This profile already has sign-in data. Open Proton VPN and sign out there first.");
            if (!values.TryAdd(item.Name, value)) throw new InvalidDataException();
        }
        if (values.Count == 0) throw new InvalidDataException();
        return values;
    }

    // Verify only the newly staged fields. Seal the verified bytes explicitly
    // for the current Windows user, with no machine-wide fallback on disk.
    private void CheckStaged()
    {
        if (_staged.Count != Fields.Length) throw new InvalidDataException();
        string?[] expected = [Settings.UserId, Settings.UniqueSessionId, Settings.AccessToken, Settings.RefreshToken];
        for (int i = 0; i < Fields.Length; i++)
        {
            if (!_staged.TryGetValue(Fields[i], out string? encrypted) || string.IsNullOrEmpty(encrypted) ||
                string.IsNullOrEmpty(expected[i])) throw new InvalidDataException();
            byte[] check = ProtectedData.Unprotect(Convert.FromBase64String(encrypted), null, DataProtectionScope.CurrentUser);
            try
            {
                if (Encoding.UTF8.GetString(check) != expected[i]) throw new InvalidDataException();
                _staged[Fields[i]] = Convert.ToBase64String(ProtectedData.Protect(check, null, DataProtectionScope.CurrentUser));
            }
            finally { CryptographicOperations.ZeroMemory(check); }
        }
    }

    public void Commit()
    {
        CheckStaged();
        using Mutex app = ExcludeClient();
        var values = ReadSignedOut(out byte[] current);
        if (!current.SequenceEqual(_initialHash))
            throw new ProfileException("Your Proton VPN settings changed. Close Proton VPN and start again.");
        foreach (string field in Fields) values[field] = _staged[field];

        string temp = _file + "." + Guid.NewGuid().ToString("N") + ".tmp";
        bool created = false;
        try
        {
            using (FileStream stream = new(temp, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            {
                created = true;
                JsonSerializer.Serialize(stream, values, new JsonSerializerOptions { WriteIndented = true });
                stream.Flush(true);
            }
            if (!SHA256.HashData(File.ReadAllBytes(_file)).SequenceEqual(current)) throw new IOException();
            File.Replace(temp, _file, null);
            created = false;
        }
        finally
        {
            if (created) File.Delete(temp);
        }
    }

    IDictionary<string, string?> ISettingsFileReaderWriter.Read() => new Dictionary<string, string?>();
    void ISettingsFileReaderWriter.Write(IDictionary<string, string?> dictionary) => _staged = new(dictionary);
    void IEventMessageSender.Send<T>(T message) { }
    void IEventMessageSender.Send<T>() { }
}

internal sealed class ProfileException(string reason) : Exception(reason);
