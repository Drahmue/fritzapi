"""
fritzbox_geraete.py

Verwaltung der AVM FRITZ!Box 7580 Geräteliste via TR-064 API.
Auslesen, filtern, exportieren und inaktive Einträge anzeigen.

Verwendung:
    python src/fritzbox_geraete.py
    python src/fritzbox_geraete.py --config config/fritzbox_geraete.ini
"""

import csv
import hashlib
import logging
import os
import sys
import xml.etree.ElementTree as ET
from configparser import ConfigParser
from datetime import datetime
from ipaddress import ip_address
from pathlib import Path

import requests as req_lib

from fritzconnection.core.exceptions import (
    FritzAuthorizationError,
    FritzConnectionException,
)
from fritzconnection.lib.fritzhosts import FritzHosts
from tabulate import tabulate

# ---------------------------------------------------------------------------
# Globaler Logger — wird in setup_logging() konfiguriert
# ---------------------------------------------------------------------------
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Konfiguration
# ---------------------------------------------------------------------------

def load_config(config_path: str) -> ConfigParser:
    """
    Lädt und validiert die INI-Konfigurationsdatei.

    Args:
        config_path (str): Pfad zur INI-Datei.

    Returns:
        ConfigParser: Geladene Konfiguration.

    Raises:
        SystemExit: Wenn Datei nicht gefunden oder Pflichtfeld fehlt.
    """
    config = ConfigParser(inline_comment_prefixes=('#', ';'))
    if not config.read(config_path, encoding='utf-8'):
        print(f"FEHLER: Konfigurationsdatei nicht gefunden: {config_path}")
        sys.exit(1)

    required = [
        ('fritzbox', 'ip'),
        ('fritzbox', 'password'),
        ('output', 'log_file'),
        ('output', 'csv_file'),
        ('filter', 'dhcp_pool_limit'),
    ]
    for section, key in required:
        if not config.has_option(section, key) or not config.get(section, key).strip():
            print(f"FEHLER: Pflichtfeld fehlt in INI: [{section}] {key}")
            sys.exit(1)

    return config


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

def setup_logging(log_file: str) -> None:
    """
    Richtet FileHandler für den globalen Logger ein (UTF-8, INFO-Level).

    Args:
        log_file (str): Pfad zur Log-Datei. Verzeichnis wird bei Bedarf erstellt.
    """
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format='[%(asctime)s] %(levelname)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
        ],
    )


def screen_and_log(message: str) -> None:
    """
    Gibt eine Nachricht auf dem Bildschirm aus und schreibt sie ins Log.

    Args:
        message (str): Auszugebende Nachricht.
    """
    print(message)
    logger.info(message)


# ---------------------------------------------------------------------------
# Verbindung
# ---------------------------------------------------------------------------

def connect_to_fritzbox(ip: str, password: str) -> FritzHosts:
    """
    Stellt Verbindung zur Fritzbox her und gibt FritzHosts-Instanz zurück.
    FritzConnection ist intern über fh.fc erreichbar.

    Args:
        ip (str): IP-Adresse der Fritzbox.
        password (str): Fritzbox-Passwort.

    Returns:
        FritzHosts: Verbundene Instanz.

    Raises:
        SystemExit: Bei Authentifizierungs- oder Verbindungsfehlern.
    """
    screen_and_log(f"Verbinde mit Fritzbox {ip} ...")
    try:
        fh = FritzHosts(address=ip, password=password)
        screen_and_log(f"Verbunden mit: {ip} ({fh.modelname})")
        return fh
    except FritzAuthorizationError as e:
        logger.critical(f"Authentifizierungsfehler — Passwort prüfen: {e}")
        print("FEHLER: Authentifizierung fehlgeschlagen — Passwort in der INI-Datei prüfen.")
        sys.exit(1)
    except FritzConnectionException as e:
        logger.critical(f"Verbindungsfehler — Fritzbox unter {ip} nicht erreichbar: {e}")
        print(f"FEHLER: Fritzbox unter {ip} nicht erreichbar.")
        print("Hinweis: TR-064 muss aktiviert sein: Heimnetz -> Netzwerk -> Einstellungen -> "
              '"Zugriff fuer Anwendungen zulassen"')
        sys.exit(1)


# ---------------------------------------------------------------------------
# Lua SID-Authentifizierung
# ---------------------------------------------------------------------------

def get_lua_sid(ip: str, password: str) -> str | None:
    """
    Authentifiziert an der Fritzbox via login_sid.lua (Challenge-Response)
    und gibt eine gültige Session-ID zurück.

    Die SID wird für Lua-Endpoints (query.lua) benötigt, die nicht über
    TR-064/SOAP erreichbar sind. Gültigkeitsdauer: 60 Minuten Inaktivität.

    Args:
        ip (str): IP-Adresse der Fritzbox.
        password (str): Fritzbox-Passwort.

    Returns:
        str | None: Gültige SID oder None bei Fehler.
    """
    base = f"http://{ip}"
    try:
        # Schritt 1: Challenge und letzten Benutzernamen abrufen
        # Seit Fritz!OS 7.24 ist ein Benutzername Pflicht
        r = req_lib.get(f"{base}/login_sid.lua", timeout=10)
        root = ET.fromstring(r.text)
        sid = root.findtext('SID')

        if sid and sid != '0000000000000000':
            return sid  # bereits eingeloggt

        challenge = root.findtext('Challenge')
        if not challenge:
            logger.warning("Lua-Auth: Kein Challenge erhalten.")
            return None

        # Letzten eingeloggten Benutzer ermitteln (last="1")
        username = ''
        for user_el in root.findall('.//User'):
            if user_el.get('last') == '1' and user_el.text:
                username = user_el.text.strip()
                break
        # Fallback: ersten verfügbaren Benutzer nehmen
        if not username:
            first = root.find('.//User')
            if first is not None and first.text:
                username = first.text.strip()

        logger.info(f"Lua-Auth: Verwende Benutzer '{username}'")

        # Schritt 2: Response berechnen (UTF-16LE MD5, AVM-Standard)
        to_hash = f"{challenge}-{password}".encode('utf-16-le')
        response = f"{challenge}-{hashlib.md5(to_hash).hexdigest()}"

        # Schritt 3: Login mit Benutzername
        r = req_lib.get(
            f"{base}/login_sid.lua",
            params={'username': username, 'response': response},
            timeout=10,
        )
        root = ET.fromstring(r.text)
        sid = root.findtext('SID')

        if sid and sid != '0000000000000000':
            logger.info("Lua SID erfolgreich erhalten.")
            return sid

        logger.warning("Lua-Auth: SID ungültig nach Login — Passwort prüfen.")
        return None

    except Exception as e:
        logger.warning(f"Lua-Auth fehlgeschlagen: {e}")
        return None


def get_dhcp_reservations(ip: str, sid: str) -> dict[str, bool]:
    """
    Fragt query.lua ab und gibt ein Dict {MAC_UPPER: is_reserved} zurück.

    Das Feld static_dhcp=True bedeutet: Fritzbox-seitige DHCP-Reservation
    ("Immer dieselbe IP-Adresse zuweisen"). Verfügbar ab Fritz!OS 7.x.

    Args:
        ip (str): IP-Adresse der Fritzbox.
        sid (str): Gültige Session-ID von get_lua_sid().

    Returns:
        dict[str, bool]: MAC-Adresse (Großbuchstaben) → hat Reservation.
    """
    try:
        r = req_lib.get(
            f"http://{ip}/query.lua",
            params={
                'sid': sid,
                'network': 'landevice:settings/landevice/list(mac,static_dhcp)',
            },
            timeout=10,
        )
        data = r.json()
        return {
            d['mac'].upper(): bool(d.get('static_dhcp', False))
            for d in data.get('network', [])
            if d.get('mac')
        }
    except Exception as e:
        logger.warning(f"query.lua-Abfrage fehlgeschlagen, Reservation-Daten nicht verfügbar: {e}")
        return {}


# ---------------------------------------------------------------------------
# Geräteliste auslesen
# ---------------------------------------------------------------------------

def get_all_hosts(fh: FritzHosts, ip: str = '', password: str = '') -> list[dict]:
    """
    Liest alle Hosts aus der Fritzbox aus und normalisiert die Daten.

    Drei Quellen, per MAC zusammengeführt:
    - get_hosts_info()       → Primärquelle (TR-064)
    - get_hosts_attributes() → speed, guest (Lua/XML)
    - get_dhcp_reservations()→ dhcp_reservation via query.lua (static_dhcp-Feld)

    Felder: name, mac, ip, active, interface_type, ip_type,
            dhcp_reservation, speed, guest.

    Args:
        fh (FritzHosts): Verbundene FritzHosts-Instanz.
        ip (str): IP-Adresse der Fritzbox (für Lua-Zugriff).
        password (str): Passwort (für SID-Auth).

    Returns:
        list[dict]: Liste normalisierter Host-Dicts.

    Raises:
        SystemExit: Bei API-Fehlern.
    """
    screen_and_log("Lese Geräteliste von Fritzbox ...")
    try:
        raw_hosts = fh.get_hosts_info()
    except FritzConnectionException as e:
        logger.critical(f"Fehler beim Auslesen der Geräteliste: {e}")
        print("FEHLER: Geräteliste konnte nicht ausgelesen werden.")
        sys.exit(1)

    # Sekundärquelle 1: get_hosts_attributes() für speed und guest
    try:
        attrs_by_mac = {
            a['MACAddress']: a
            for a in fh.get_hosts_attributes()
            if a.get('MACAddress')
        }
    except FritzConnectionException as e:
        logger.warning(f"get_hosts_attributes() nicht verfügbar: {e}")
        attrs_by_mac = {}

    # Sekundärquelle 2: query.lua für DHCP-Reservierungen (Fritzbox-seitig)
    reservations: dict[str, bool] = {}
    if ip and password:
        sid = get_lua_sid(ip, password)
        if sid:
            reservations = get_dhcp_reservations(ip, sid)
        else:
            logger.warning("SID nicht verfügbar — dhcp_reservation bleibt leer.")

    hosts = []
    for h in raw_hosts:
        mac = h['mac'] or ''
        extra = attrs_by_mac.get(mac, {})
        hosts.append({
            'name': h['name'] or '',
            'mac': mac,
            'ip': h['ip'] or '',
            'active': bool(h['status']),
            'interface_type': h['interface_type'] or '',
            'ip_type': 'statisch' if h['address_source'] == 'Static' else 'DHCP',
            'dhcp_reservation': reservations.get(mac.upper(), False),
            'speed': int(extra.get('X_AVM-DE_Speed') or 0),
            'guest': bool(extra.get('X_AVM-DE_Guest', False)),
        })

    screen_and_log(
        f"Geräte gesamt: {len(hosts)} | "
        f"Aktiv: {sum(1 for h in hosts if h['active'])} | "
        f"Inaktiv: {sum(1 for h in hosts if not h['active'])} | "
        f"Mit DHCP-Reservation: {sum(1 for h in hosts if h['dhcp_reservation'])}"
    )
    return hosts


# ---------------------------------------------------------------------------
# Filtern & Sortieren
# ---------------------------------------------------------------------------

def filter_hosts(
    hosts: list[dict],
    dhcp_only: bool = False,
    inactive_only: bool = False,
    outside_pool_only: bool = False,
    pool_limit: int = 200,
) -> list[dict]:
    """
    Filtert Hosts nach den angegebenen Kriterien (AND-Logik).

    Args:
        hosts (list[dict]): Vollständige Hostliste.
        dhcp_only (bool): Nur Hosts mit DHCP-Reservation.
        inactive_only (bool): Nur inaktive Hosts.
        outside_pool_only (bool): Nur Hosts mit IP-Endung > pool_limit.
        pool_limit (int): Grenze des DHCP-Pools (letztes Oktett).

    Returns:
        list[dict]: Gefilterte Hostliste.
    """
    result = hosts

    if dhcp_only:
        result = [h for h in result if h['dhcp_reservation']]

    if inactive_only:
        result = [h for h in result if not h['active']]

    if outside_pool_only:
        def _outside_pool(h: dict) -> bool:
            if not h['ip']:
                return False
            try:
                last_octet = int(h['ip'].split('.')[-1])
                return last_octet > pool_limit
            except (ValueError, IndexError):
                return False
        result = [h for h in result if _outside_pool(h)]

    return result


def sort_hosts(hosts: list[dict], sort_by: str = 'ip') -> list[dict]:
    """
    Sortiert Hosts nach dem angegebenen Kriterium.

    Args:
        hosts (list[dict]): Zu sortierende Hostliste.
        sort_by (str): 'ip' (numerisch), 'name' (alphabetisch), 'active' (aktiv zuerst).

    Returns:
        list[dict]: Sortierte Hostliste.
    """
    if sort_by == 'ip':
        return sorted(
            hosts,
            key=lambda h: ip_address(h['ip']) if h['ip'] else ip_address('0.0.0.0')
        )
    elif sort_by == 'name':
        return sorted(hosts, key=lambda h: h['name'].lower())
    elif sort_by == 'active':
        return sorted(hosts, key=lambda h: (not h['active'], h['name'].lower()))
    return hosts


# ---------------------------------------------------------------------------
# Anzeige
# ---------------------------------------------------------------------------

def display_hosts(hosts: list[dict], sort_by: str = 'ip', title: str = '') -> None:
    """
    Gibt Hosts als formatierte Tabelle auf dem Bildschirm aus.

    Args:
        hosts (list[dict]): Anzuzeigende Hosts.
        sort_by (str): Sortierkriterium: 'ip', 'name', 'active'.
        title (str): Optionaler Titel über der Tabelle.
    """
    sorted_hosts = sort_hosts(hosts, sort_by)

    sort_labels = {'ip': 'IP aufsteigend', 'name': 'Name A-Z', 'active': 'Aktiv zuerst'}
    if title:
        screen_and_log(title)
    screen_and_log(f"Sortierung: {sort_labels.get(sort_by, sort_by)} | Anzahl: {len(sorted_hosts)}")
    screen_and_log('-' * 78)

    if not sorted_hosts:
        screen_and_log("(Keine Geräte gefunden)")
        return

    rows = []
    for i, h in enumerate(sorted_hosts, start=1):
        speed = f"{h['speed']} Mbit/s" if h['speed'] else '—'
        rows.append([
            i,
            h['name'][:24] if h['name'] else '(kein Name)',
            h['mac'] or '—',
            h['ip'] or '—',
            'JA' if h['active'] else 'nein',
            h['ip_type'],
            'JA' if h['dhcp_reservation'] else 'nein',
            speed,
            'JA' if h['guest'] else 'nein',
        ])

    headers = ['Nr', 'Name', 'MAC', 'IP', 'Aktiv', 'IP-Typ', 'Reserv.', 'Speed', 'Gast']
    table = tabulate(rows, headers=headers, tablefmt='simple')
    screen_and_log(table)


# ---------------------------------------------------------------------------
# CSV-Export
# ---------------------------------------------------------------------------

def export_to_csv(hosts: list[dict], csv_base_path: str) -> str:
    """
    Exportiert Hosts als CSV-Datei (UTF-8-BOM, Semikolon-getrennt).
    Dateiname erhält einen Zeitstempel.

    Args:
        hosts (list[dict]): Zu exportierende Hosts.
        csv_base_path (str): Basis-Pfad (ohne Zeitstempel), z.B. 'data/fritzbox_geraete.csv'.

    Returns:
        str: Tatsächlicher Dateipfad der erstellten CSV.

    Raises:
        SystemExit: Bei Schreibfehlern.
    """
    base = Path(csv_base_path)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    csv_path = base.parent / f"{base.stem}_{timestamp}{base.suffix}"
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = ['name', 'mac', 'ip', 'active', 'interface_type',
                  'ip_type', 'dhcp_reservation', 'speed', 'guest']

    try:
        with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=';', extrasaction='ignore')
            writer.writeheader()
            for h in sort_hosts(hosts, 'ip'):
                row = dict(h)
                row['active'] = 'JA' if h['active'] else 'nein'
                row['dhcp_reservation'] = 'JA' if h['dhcp_reservation'] else 'nein'
                row['guest'] = 'JA' if h['guest'] else 'nein'
                writer.writerow(row)
    except OSError as e:
        logger.error(f"CSV-Export fehlgeschlagen: {e}")
        print(f"FEHLER: CSV konnte nicht geschrieben werden: {csv_path}")
        sys.exit(1)

    screen_and_log(f"CSV exportiert: {csv_path}")
    return str(csv_path)


# ---------------------------------------------------------------------------
# Inaktive Geräte anzeigen (Option B: Anleitung statt Löschen)
# ---------------------------------------------------------------------------

def show_inactive_hosts(hosts: list[dict], csv_base_path: str, fritzbox_ip: str) -> None:
    """
    Zeigt inaktive Geräte an, exportiert sie als CSV und leitet den Nutzer
    zur manuellen Löschung in der Fritzbox-Oberfläche an.

    Hintergrund: Das Löschen von Hosts ist via TR-064 nicht möglich
    (kein Delete-Action im Hosts1-Service von fritzconnection 1.15.1).

    Args:
        hosts (list[dict]): Vollständige Hostliste.
        csv_base_path (str): Basis-Pfad für CSV-Export.
        fritzbox_ip (str): IP-Adresse der Fritzbox für die Anleitung.
    """
    inactive = filter_hosts(hosts, inactive_only=True)
    screen_and_log(f"\nInaktive Geräte: {len(inactive)}")

    if not inactive:
        screen_and_log("Keine inaktiven Geräte gefunden.")
        return

    display_hosts(inactive, sort_by='name', title="Inaktive Geräte:")
    csv_path = export_to_csv(inactive, csv_base_path)

    screen_and_log('')
    screen_and_log("Diese Geräte können manuell in der Fritzbox-Oberfläche gelöscht werden:")
    screen_and_log(f"  → http://{fritzbox_ip}/ → Heimnetz → Netzwerk → Alle Geräte")
    screen_and_log(f"  → Liste exportiert nach: {csv_path}")


# ---------------------------------------------------------------------------
# Menü
# ---------------------------------------------------------------------------

def show_menu(hosts: list[dict], config: ConfigParser) -> None:
    """
    Interaktives Hauptmenü zur Geräteliste-Verwaltung.

    Args:
        hosts (list[dict]): Vollständige Hostliste.
        config (ConfigParser): Geladene Konfiguration.
    """
    fritzbox_ip = config.get('fritzbox', 'ip')
    csv_base = config.get('output', 'csv_file')
    pool_limit = config.getint('filter', 'dhcp_pool_limit')

    menu_items = [
        ('1', 'Alle Geräte anzeigen (sortiert nach IP)'),
        ('2', 'Alle Geräte anzeigen (sortiert nach Name)'),
        ('3', 'Alle Geräte anzeigen (Aktiv zuerst)'),
        ('4', 'Nur Geräte mit DHCP-Reservation (Fritzbox-seitig)'),
        ('5', 'Nur inaktive Geräte'),
        (f'6', f'Nur Geräte außerhalb DHCP-Pool (IP-Endung > {pool_limit})'),
        ('7', 'Inaktive Geräte anzeigen + CSV exportieren + Löschanleitung'),
        ('8', 'Vollständige Liste als CSV exportieren'),
        ('9', 'Geräteliste neu laden'),
        ('0', 'Beenden'),
    ]

    while True:
        screen_and_log('\n' + '-' * 78)
        screen_and_log('MENÜ')
        for key, label in menu_items:
            screen_and_log(f"  [{key}] {label}")
        screen_and_log('-' * 78)

        choice = input("Auswahl: ").strip()

        if choice == '1':
            display_hosts(hosts, sort_by='ip', title='\nAlle Geräte:')
        elif choice == '2':
            display_hosts(hosts, sort_by='name', title='\nAlle Geräte:')
        elif choice == '3':
            display_hosts(hosts, sort_by='active', title='\nAlle Geräte:')
        elif choice == '4':
            filtered = filter_hosts(hosts, dhcp_only=True)
            display_hosts(filtered, sort_by='ip', title='\nGeräte mit DHCP-Reservation:')
        elif choice == '5':
            filtered = filter_hosts(hosts, inactive_only=True)
            display_hosts(filtered, sort_by='name', title='\nInaktive Geräte:')
        elif choice == '6':
            filtered = filter_hosts(hosts, outside_pool_only=True, pool_limit=pool_limit)
            display_hosts(filtered, sort_by='ip', title=f'\nGeräte außerhalb DHCP-Pool (>{pool_limit}):')
        elif choice == '7':
            show_inactive_hosts(hosts, csv_base, fritzbox_ip)
        elif choice == '8':
            export_to_csv(hosts, csv_base)
        elif choice == '9':
            return 'reload'
        elif choice == '0':
            screen_and_log("Programm beendet.")
            sys.exit(0)
        else:
            screen_and_log("Ungültige Eingabe.")


# ---------------------------------------------------------------------------
# Hauptprogramm
# ---------------------------------------------------------------------------

def main() -> None:
    """
    Hauptprogramm: Konfiguration laden, Verbindung herstellen, Menü starten.
    """
    # UTF-8 auf Windows-Konsole erzwingen (verhindert UnicodeEncodeError bei Umlauten)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')

    # Konfigurationspfad: Argument oder Standard
    config_path = sys.argv[1] if len(sys.argv) > 1 else 'config/fritzbox_geraete.ini'

    config = load_config(config_path)
    setup_logging(config.get('output', 'log_file'))

    # Kopfzeile
    now = datetime.now().strftime('%d.%m.%Y %H:%M')
    screen_and_log('=' * 78)
    screen_and_log(f"Fritzbox Geräteverwaltung – {now}")
    screen_and_log('=' * 78)

    fritzbox_ip = config.get('fritzbox', 'ip')
    fritzbox_pw = config.get('fritzbox', 'password')

    fh = connect_to_fritzbox(ip=fritzbox_ip, password=fritzbox_pw)

    hosts = get_all_hosts(fh, ip=fritzbox_ip, password=fritzbox_pw)

    while True:
        result = show_menu(hosts, config)
        if result == 'reload':
            hosts = get_all_hosts(fh, ip=fritzbox_ip, password=fritzbox_pw)


if __name__ == '__main__':
    main()
