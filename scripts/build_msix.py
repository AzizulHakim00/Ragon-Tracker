"""Generate a manifest when the publisher supplies their own Store identity."""
import re
from xml.sax.saxutils import quoteattr


def make_manifest(identity_name, publisher, publisher_display_name, display_name, version):
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]{2,49}", identity_name)
            or identity_name.lower() in {"changeme", "yourcompany.app"}):
        raise ValueError("Supply your registered package identity")
    if not publisher.startswith("CN=") or len(publisher) <= 3:
        raise ValueError("Supply your publisher certificate subject")
    if not publisher_display_name.strip() or not display_name.strip():
        raise ValueError("Publisher and app display names are required")
    if not re.fullmatch(r"\d+\.\d+\.\d+\.\d+", version) or any(int(part) > 65535 for part in version.split(".")):
        raise ValueError("MSIX requires a four-part numeric version")
    return f'''<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
 xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
 xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
 IgnorableNamespaces="uap rescap">
 <Identity Name={quoteattr(identity_name)} Publisher={quoteattr(publisher)} Version={quoteattr(version)} ProcessorArchitecture="x64"/>
 <Properties><DisplayName>{_xml_text(display_name)}</DisplayName><PublisherDisplayName>{_xml_text(publisher_display_name)}</PublisherDisplayName><Logo>Assets/StoreLogo.png</Logo></Properties>
 <Dependencies><TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.22000.0" MaxVersionTested="10.0.26100.0"/></Dependencies>
 <Resources><Resource Language="en-us"/></Resources>
 <Applications><Application Id="App" Executable="Rajon_Tracker.exe" EntryPoint="Windows.FullTrustApplication">
 <uap:VisualElements DisplayName={quoteattr(display_name)} Description={quoteattr(display_name)} BackgroundColor="transparent" Square150x150Logo="Assets/Square150x150Logo.png" Square44x44Logo="Assets/Square44x44Logo.png"/>
 </Application></Applications>
 <Capabilities><rescap:Capability Name="runFullTrust"/></Capabilities>
</Package>'''


def _xml_text(value):
    from xml.sax.saxutils import escape
    return escape(value)
