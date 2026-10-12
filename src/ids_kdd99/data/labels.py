"""Mapowanie szczegółowych ataków na pięć klas używanych w projekcie."""

from enum import StrEnum


class AttackClass(StrEnum):
    """Klasy ruchu sieciowego wykorzystywane w klasyfikacji."""

    NORMAL = "Normal"
    DOS = "DoS"
    PROBE = "Probe"
    R2L = "R2L"
    U2R = "U2R"


_ATTACKS_BY_CLASS = {
    AttackClass.NORMAL: {"normal"},
    AttackClass.DOS: {
        "apache2",
        "back",
        "land",
        "mailbomb",
        "neptune",
        "pod",
        "processtable",
        "smurf",
        "teardrop",
        "udpstorm",
    },
    AttackClass.PROBE: {
        "ipsweep",
        "mscan",
        "nmap",
        "portsweep",
        "saint",
        "satan",
    },
    AttackClass.R2L: {
        "ftp_write",
        "guess_passwd",
        "imap",
        "multihop",
        "named",
        "phf",
        "sendmail",
        "snmpgetattack",
        "snmpguess",
        "spy",
        "warezclient",
        "warezmaster",
        "worm",
        "xlock",
        "xsnoop",
    },
    AttackClass.U2R: {
        "buffer_overflow",
        "httptunnel",
        "loadmodule",
        "perl",
        "ps",
        "rootkit",
        "sqlattack",
        "xterm",
    },
}

ATTACK_TO_CLASS = {
    attack: attack_class.value
    for attack_class, attacks in _ATTACKS_BY_CLASS.items()
    for attack in attacks
}
