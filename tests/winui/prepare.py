# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a small offline WinUI host for the QR panel extracted from the patched client."""
import json
from pathlib import Path
import re
import shutil
import sys
import xml.etree.ElementTree as ET

root, out = map(Path, sys.argv[1:])
out.mkdir(parents=True, exist_ok=False)
client = root / "src/Client"
pages = client / "ProtonVPN.Client/UI/Login/Pages"
view = (pages / "SignInPageView.xaml").read_text(encoding="utf-8-sig")
panel = re.search(r'<ScrollViewer x:Name="QrPanel".*?</ScrollViewer>', view, re.S).group()
button = re.search(r'<Button [^>]+AutomationProperties.AutomationId="QrSignInButton"[^>]+/>', view, re.S).group()
resources = client / "Localization/ProtonVPN.Client.Localization/Strings/en-US/Resources.resw"
strings = {el.get("name"): el.findtext("value") for el in ET.parse(resources).iter("data")}
# Include conditional keys such as the two branches of the timeout message.
keys = set(re.findall(r"""['"]((?:SignIn_|Common_Actions_)\w+)['"]""", panel + button +
                      (pages / "SignInPageView.Qr.cs").read_text()))
for required in ("SignIn_Qr_Expired", "SignIn_Qr_Error"):
    if required not in keys:
        raise ValueError(f"Missing conditional QR resource {required}")
entries = [f"        [{json.dumps(k)}] = {json.dumps(strings[k])}," for k in sorted(keys)]
(out / "Labels.cs").write_text('''namespace ProtonVPN.Client.UI.Login.Pages;
public sealed class Labels
{
    private readonly Dictionary<string,string> _labels = new()
    {
''' + "\n".join(entries) + '''
    };
    public string Get(string key) => _labels[key];
}
''', encoding="utf-8")
template = Path(__file__).with_name("Page.template").read_text()
(out / "SignInPageView.xaml").write_text(template.replace("<!-- start -->", button)
                                        .replace("<!-- panel -->", panel), encoding="utf-8")
ET.parse(out / "SignInPageView.xaml")
for item in ("App.xaml", "App.xaml.cs", "SignInPageView.xaml.cs", "Smoke.csproj"):
    shutil.copyfile(Path(__file__).with_name(item), out / item)
for item in (pages / "SignInPageView.Qr.cs", client / "ProtonVPN.Client/app.manifest",
             client / "Logic/Auth/ProtonVPN.Client.Logic.Auth.Contracts/IQrSignInView.cs"):
    shutil.copyfile(item, out / item.name)
