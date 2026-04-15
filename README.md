# fritzbox_geraete

Verwaltung der AVM FRITZ!Box 7580 Geräteliste via TR-064 API (fritzconnection).

## Zweck

Liest alle bekannten Netzwerkgeräte aus der Fritzbox aus (aktive und inaktive),
zeigt sie gefiltert und sortiert an und ermöglicht den CSV-Export.

## Voraussetzungen

- Python 3.12
- FRITZ!Box 7580, Fritz!OS >= 7.24
- Abhängigkeiten installieren:

```
pip install -r requirements.txt
```

Enthält: `fritzconnection`, `tabulate`

## Konfiguration

INI-Datei aus Template erstellen und anpassen:

```
cp config/fritzbox_geraete.ini.template config/fritzbox_geraete.ini
```

Dann in `config/fritzbox_geraete.ini` eintragen:

```ini
[fritzbox]
ip = 192.168.178.1
password = DEIN_PASSWORT

[output]
log_file = logs/fritzbox_geraete.log
csv_file = data/fritzbox_geraete.csv

[filter]
dhcp_pool_limit = 200
```

Die INI-Datei ist per `.gitignore` vom Git-Tracking ausgenommen.

## Starten

```
python src/fritzbox_geraete.py
python src/fritzbox_geraete.py --config config/fritzbox_geraete.ini
```

## Menüoptionen

| Option | Beschreibung |
|--------|-------------|
| 1 | Alle Geräte, sortiert nach IP |
| 2 | Alle Geräte, sortiert nach Name |
| 3 | Alle Geräte, aktive zuerst |
| 4 | Nur Geräte mit Fritzbox-seitiger DHCP-Reservation |
| 5 | Nur inaktive Geräte |
| 6 | Nur Geräte mit IP-Endung > dhcp_pool_limit |
| 7 | Inaktive Geräte: Tabelle + CSV-Export + Löschanleitung |
| 8 | Vollständige Liste als CSV exportieren |
| 9 | Geräteliste neu laden (neuer API-Abruf) |
| 0 | Beenden |

## Angezeigte Spalten

| Spalte | Quelle | Bedeutung |
|--------|--------|-----------|
| Name | TR-064 FritzHosts | Gerätename (max. 24 Zeichen) |
| MAC | TR-064 FritzHosts | MAC-Adresse |
| IP | TR-064 FritzHosts | Aktuelle IP-Adresse |
| Aktiv | TR-064 FritzHosts | Gerät aktuell im Netz |
| IP-Typ | TR-064 address_source | `statisch` (geräteseitig) oder `DHCP` |
| Reserv. | Lua query.lua static_dhcp | Fritzbox-seitige DHCP-Reservation ("Immer dieselbe IP") |
| Speed | TR-064 X_AVM-DE_Speed | WLAN-Verbindungsgeschwindigkeit in Mbit/s |
| Gast | TR-064 X_AVM-DE_Guest | Gerät im Gastnetz |

## CSV-Export

- Trennzeichen: Semikolon (`;`)
- Encoding: UTF-8 mit BOM (`utf-8-sig`, für Excel-Kompatibilität)
- Dateiname: Basis-Pfad aus INI + Zeitstempel, z.B. `data/fritzbox_geraete_20260414_103045.csv`
- Felder: `name, mac, ip, active, interface_type, ip_type, dhcp_reservation, speed, guest`

## Technische Details

### Datenquellen

Das Skript kombiniert drei Quellen zu einer Hostliste (Merge-Key: MAC-Adresse):

1. **`FritzHosts.get_hosts_info()`** — Primärquelle: Name, MAC, IP, aktiv, Interface-Typ, IP-Typ
2. **`FritzHosts.get_hosts_attributes()`** — Ergänzung: Speed (`X_AVM-DE_Speed`), Gastnetz (`X_AVM-DE_Guest`)
3. **Lua `query.lua`** — DHCP-Reservation: Feld `static_dhcp` pro Gerät (benötigt SID-Auth)

### SID-Authentifizierung (Fritz!OS >= 7.24)

Fritz!OS >= 7.24 erfordert einen Benutzernamen beim Login. Das Skript:
1. Ruft `login_sid.lua` ab und parst den XML-Baum
2. Liest den Benutzernamen mit `last="1"` (zuletzt eingeloggt) aus
3. Berechnet MD5-Response: `MD5(f"{challenge}-{password}".encode('utf-16-le'))`
4. Sendet Login mit Benutzername + Response-Hash

### DHCP-Reservation — wichtige Unterscheidung

- `IP-Typ = statisch`: Das **Gerät selbst** hat eine statische IP konfiguriert
- `IP-Typ = DHCP`: Gerät bekommt IP per DHCP — **egal ob mit oder ohne Fritzbox-Reservation**
- `Reserv. = JA`: Fritzbox hat "Immer dieselbe IP" für dieses Gerät konfiguriert

Die TR-064-API unterscheidet Fritzbox-DHCP-Reservierungen nicht von dynamischem DHCP.
Deshalb wird `query.lua` mit dem Feld `static_dhcp` als zusätzliche Quelle verwendet.

### Bekannte Einschränkungen

- **Geräte löschen**: Über TR-064 nicht möglich (kein Delete-Action im Hosts1-Service).
  Manuelle Löschung: Fritzbox-Oberfläche → Heimnetz → Netzwerk → Alle Geräte
- **Letzter Kontakt / Last Seen**: Nicht über TR-064 oder Lua-Endpoints verfügbar
- **DHCP-Lease-Restlaufzeit**: Fast immer 0, nicht zuverlässig nutzbar

## Projektstruktur

```
fritzapi/
├── src/
│   └── fritzbox_geraete.py       # Hauptskript
├── config/
│   ├── fritzbox_geraete.ini      # Echte Konfig (gitignored)
│   └── fritzbox_geraete.ini.template
├── data/                         # CSV-Exporte (gitignored)
├── logs/                         # Log-Dateien (gitignored)
├── requirements.txt
├── SPECIFICATION.md              # Vollständige Projektspezifikation
└── README.md
```

## Mögliche Erweiterungen

- Änderungshistorie: Geräteliste periodisch speichern und Diffs anzeigen
- Benachrichtigung bei neuen/unbekannten Geräten
- Filter nach Interface-Typ (WLAN vs. LAN)
- Anzeige des aktiven WLAN-Bands (2.4 GHz / 5 GHz) — sofern API dies liefert
