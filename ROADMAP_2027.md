# Security Center Roadmap 2027

![Security Center 2027](docs/images/security-center-2027.svg)

**Network, Hardware & Application Security Platform**

One platform. Total security. Local control.

## Visie

Van de gedeelde beveiligingsmodule voor Home Invest, HA-Bandwidth en Christmas Control Center naar één lokaal platform voor thuisnetwerken, homelabs en kleine serveromgevingen. Einddoel 2026: 1.0 als streefdoel. Einddoel 2027: 2.0 Total Security Platform. Dit zijn ontwikkeldoelen, geen beloofde releasedata.

![Platformarchitectuur](docs/images/architecture-2027.svg)

## Ontwikkelprogramma

69 ontwikkelpunten in acht fases, zonder vaste maanden. Iedere fase vereist succesvolle tests, beoordeling van beveiligingsrisico's, compatibiliteit en documentatie voordat een stabiele release volgt.

![Ontwikkelfases](docs/images/roadmap-2027.svg)

### Fase 1 · 1.1 — Network Security

- [ ] Automatische netwerkdetectie
- [ ] Interactieve netwerkkaart
- [ ] Onbekende apparaten signaleren
- [ ] Lokale poortscans op eigen geautoriseerde apparaten
- [ ] Verdacht netwerkverkeer detecteren
- [ ] VLAN- en gastnetwerkcontrole
- [ ] IPv4- en IPv6-beveiliging
- [ ] DNS Security en NextDNS
- [ ] Netwerksegmentatie analyseren

### Fase 2 · 1.2 — Router Security

- [ ] Uitgebreide OpenWrt-integratie
- [ ] Zyxel-integratie
- [ ] Firmwarecontrole
- [ ] Pakket- en CVE-controle
- [ ] Firewallanalyse
- [ ] BanIP-monitoring
- [ ] Veilige firmware-updates via ondersteunde methoden
- [ ] Automatische configuratieback-ups

### Fase 3 · 1.3 — Hardware Security

- [ ] Universele hardware-inventarisatie
- [ ] Firmwareversies uitlezen
- [ ] End-of-Life-detectie
- [ ] Philips Hue
- [ ] Twinkly
- [ ] Govee
- [ ] Smart TV's
- [ ] Computers en NAS-systemen
- [ ] IoT-beveiligingsadvies

### Fase 4 · 1.4 — Application Security

- [ ] Centrale beveiliging voor eigen apps
- [ ] Docker-containers scannen
- [ ] Softwarebibliotheken controleren
- [ ] SBOM-beheer
- [ ] API Security
- [ ] Databasebeveiliging
- [ ] GitHub-integratie
- [ ] Automatische CVE-herstelvoorstellen
- [ ] Geautomatiseerde tests en pull requests

### Fase 5 · 1.5 — Server & Cloud Security

- [ ] VPS-integratie
- [ ] Coolify-integratie
- [ ] Linux-beveiligingsupdates
- [ ] SSH-controle
- [ ] Cloudflare-integratie
- [ ] SSL-certificaatmonitor
- [ ] Back-upcontrole
- [ ] Docker-netwerkbeveiliging

### Fase 6 · 1.6 — Universal Update Center

- [ ] Alle beschikbare updates op één pagina
- [ ] Automatische updateprioriteiten
- [ ] Changelogs en beveiligingspatches
- [ ] Updateplanning
- [ ] Back-up vóór updates waar ondersteund
- [ ] Gefaseerde updates
- [ ] Herstelprocedure bij problemen
- [ ] Updategeschiedenis

### Fase 7 · 1.7 — Security Intelligence

- [ ] Optionele lokale AI via Ollama
- [ ] Afwijkend netwerkgedrag herkennen
- [ ] Risicoanalyse per apparaat
- [ ] Intelligent Fix Center
- [ ] Beveiligingsadvies
- [ ] Incidentenlogboek
- [ ] Automatische rapportages
- [ ] Home Assistant-notificaties

### Fase 8 · 2.0 — Total Security Platform

- [ ] Zelfstandige Home Assistant-app
- [ ] Zelfstandige Docker-installatie
- [ ] Meerdere locaties beheren
- [ ] Centraal dashboard
- [ ] Gebruikersbeheer en passkeys
- [ ] Pluginsysteem
- [ ] 24 officiële EU-talen
- [ ] Mobiele interface
- [ ] Volledige documentatie
- [ ] Stabiele release

## Dashboardconcept

![Voorbeeld van het dashboard](docs/images/dashboard-2027.svg)

Alle cijfers in de illustratie zijn fictief. Een score moet transparant, onderbouwd en voorzien zijn van de dekking en actualiteit van de metingen; onbekende apparaten zijn niet automatisch veilig.

## Installatie-edities

| Editie | Doelgroep |
|---|---|
| Embedded | Gedeelde module in eigen apps |
| Home | Zelfstandige Home Assistant-app |
| Server | Docker, Coolify en VPS |
| Multi-site | Meerdere netwerken en locaties |

## Veiligheids- en ontwerpprincipes

- Lokaal, opensource, privacyvriendelijk; geen verplichte cloud of abonnement.
- Alleen geautoriseerde netwerken en apparaten scannen. Passieve inventarisatie standaard; actieve scans begrenzen.
- Leesrechten standaard; wijzigingen uitsluitend met expliciete toestemming en minimale rechten. Geen automatische blootstelling van beheerinterfaces.
- Firmware alleen via ondersteunde fabrikantmethoden, met modelcompatibiliteit, integriteitscontrole, back-up en herstelplan waar mogelijk. OpenWrt: ondersteunde sysupgrade-methode, geen ongecontroleerde bulkupdates van pakketten.
- Gebruik Home Assistant-update-entiteiten en fabrikant-API's waar ondersteund. Toon anders onbekend of een handmatige updateverwijzing.
- Geen verborgen CVE's, geen fictieve patchstatus. Maak onderscheid tussen ernst, exploitatie, blootstelling, beschikbare fixes en ontbrekende scaninformatie.
- AI is optioneel en lokaal; voorstellen worden getest en beoordeeld, niet zelfstandig op productie uitgevoerd.
- Multi-site: expliciete koppeling, versleutelde communicatie en gescheiden rechten; geen centrale verzameling van privégegevens zonder toestemming.
- Hardwareondersteuning hangt af van beschikbare API's, firmware en fabrikantbeleid.

## Releasecriteria

- Geautomatiseerde tests, regressietests en beveiligingsscans groen; ontbrekende dekking expliciet.
- Geteste migraties, back-ups en herstelprocedures voor ondersteunde mutaties.
- Geen verslechtering van toegangsbeveiliging; compatibiliteit met ondersteunde apps en architecturen aantonen.
- Changelog, documentatie en herleidbaar bewijs bij iedere release.

Zie ook [de bestaande roadmap voor de gedeelde kern](ROADMAP.md).
