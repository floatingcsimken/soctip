from app.extraction.indicators import Indicator, find_indicators


def kinds(text: str) -> list[tuple[str, str]]:
    return [(i.kind, i.value) for i in find_indicators(text)]


def test_the_usual_values_of_an_alert():
    text = (
        r"User CORP\jdoe on WS-0231.corp.local downloaded invoice.exe from hxxps://evil[.]com/a.zip "
        "(SHA-256 9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08), "
        r"it ran C:\Users\jdoe\AppData\Local\Temp\x.ps1 and connected to 185.220.101[.]4 and 10.0.0.5. "
        "Mail came from attacker@phish.example.org; beacon to update-check.net."
    )
    assert kinds(text) == [
        ("account", r"CORP\jdoe"),
        ("host", "WS-0231.corp.local"),
        ("file", "invoice.exe"),
        ("url", "hxxps://evil[.]com/a.zip"),
        ("hash", "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"),
        ("path", r"C:\Users\jdoe\AppData\Local\Temp\x.ps1"),
        ("ip", "185.220.101[.]4"),
        ("ip", "10.0.0.5"),
        ("email", "attacker@phish.example.org"),
        ("domain", "update-check.net"),
    ]


def test_no_false_values_in_plain_text():
    text = (
        "At 10:20:30 the attacker used T1059.001 (PowerShell), e.g. via cmd, version 1.2.3; "
        "see notes.txt. A támadó 999.1.1.1-ről? Nem, 12345678901234567890123456789012 egy szám."
    )
    assert kinds(text) == [("file", "notes.txt")]


def test_each_value_once_and_ipv6():
    assert find_indicators("8.8.8.8 then 8.8.8.8 and fe80::1ff:fe23:4567:890a") == [
        Indicator("ip", "8.8.8.8"),
        Indicator("ip", "fe80::1ff:fe23:4567:890a"),
    ]
