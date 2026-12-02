# MartinSnap — Die Abschluss-Regie

Ein Abschluss, ein dekorierter Hut und eine Blink Outdoor: Die lokale Party-Regie zeigt die Hut-Perspektive auf einem Beamer und ergänzt Konfetti, Bauchbinden, Bildlooks und spontane Aufgaben.

**Die Demo funktioniert sofort ohne Blink-Konto.** Mit einer Kamera aus dem vorhandenen Blink-Konto wurden Anmeldung, ein kurzzeitiges Livebild und ein JPEG-Schnappschuss lokal geprüft. Das genaue Outdoor-Modell und die Stabilität im längeren Betrieb müssen noch geprüft werden.

## Zugangsdaten bei Nutzung aus GitHub

Für die **Demo sind keine Zugangsdaten nötig**. Für ein echtes Kamerabild brauchst du die **E-Mail-Adresse und das Passwort des Blink-Kontos, in dem die Kamera eingerichtet ist**, sowie gegebenenfalls Zugriff auf den von Blink angeforderten Bestätigungscode.

- **Anmeldung in der Oberfläche:** Unter **Bildquelle → Blink Outdoor** anmelden und bei Bedarf den Bestätigungscode eingeben.
- **Optionale automatische Anmeldung:** Die mitgelieferte Vorlage `blink.local.example.toml` lokal nach `data/blink.local.toml` kopieren und dort die Zugangsdaten eintragen. Details stehen unter [Blink-Account vorab hinterlegen](#blink-account-vorab-hinterlegen).

Das GitHub-Repository enthält nur die leere Vorlage. Echte Zugangsdaten, gespeicherte Blink-Sitzungen, Datenbank und persönliche Fotos sind über `.gitignore` ausgeschlossen und werden bei einer frischen Installation nicht mitgeliefert. Jeder neue Rechner muss sich bei Blink anmelden.

## Start auf diesem Rechner

Im Projektverzeichnis in PowerShell:

```powershell
.\Start-MartinSnap.ps1
```

Danach [die Regie öffnen](http://127.0.0.1:8000). Ein anderer Port ist mit `-Port 8080` möglich. Beenden mit `Strg+C`.

In **Git Bash** funktioniert der Start direkt mit:

```bash
bash ./start-martinsnap.sh
```

Der fertige React-Build liegt unter `static/`. Zum normalen Start brauchst du keinen Node-Entwicklungsserver. Wenn die Anwendung bereits läuft, den Server mit `Strg+C` beenden und neu starten; im Browser gegebenenfalls `Strg+F5` drücken.

Die virtuelle Python-Umgebung und die benötigten Pakete sind auf diesem Rechner bereits eingerichtet. Falls PowerShell lokale Skripte blockiert, geht es auch direkt:

```powershell
.\.venv\Scripts\python.exe -m uvicorn hutcam.app:app --host 127.0.0.1 --port 8000 --no-access-log
```

## Frische Installation

Voraussetzung: Python 3.12 oder neuer. Das Frontend verwendet **React, TypeScript, Tailwind CSS und Vite**. Der fertige Build wird vom Python-Dienst ausgeliefert. Schrift und Icons sind lokal eingebunden; im Browser werden keine externen Skripte oder Schriftarten geladen. FFmpeg wird für Windows über `imageio-ffmpeg` mitgeliefert.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\Start-MartinSnap.ps1
```

## Hosting auf einem NVIDIA Jetson mit Docker

Das Projekt enthält `Dockerfile` und `compose.yaml` für einen Linux-Container. Auf dem Jetson werden native ARM64-Binaries verwendet. Python 3.12, FFmpeg und Chromium laufen im Container; die Python-Version des Jetson-Hostsystems muss dafür nicht verändert werden. Chromium wird für **Foto mit Effekten** mitinstalliert. Die Gesichtserkennung nutzt aktuell die CPU; CUDA, TensorRT und GPU-Freigaben werden für diesen Betrieb nicht benötigt.

Der vorgesehene Ausgangspunkt ist ein Jetson Orin mit aktuellem JetPack und funktionierendem Docker Engine samt Compose-Plugin. Modell und JetPack-Version müssen für den konkreten Jetson geprüft werden. Der Container wurde noch nicht auf Jetson-Hardware getestet. Ältere Nano-/TX-/Xavier-Systeme mit älterem JetPack sind damit nicht automatisch als unterstützt bestätigt. Playwright unterstützt unter anderem Debian 12 auf ARM64; darauf basiert der Container. Quellen: [NVIDIA: Docker auf Jetson](https://docs.nvidia.com/jetson/agx-orin-devkit/user-guide/latest/setup_docker.html), [Playwright: unterstützte Systeme](https://playwright.dev/python/docs/intro).

### Auf dem Jetson installieren und starten

Zuerst Docker Engine und das Compose-Plugin entsprechend der [Docker-Anleitung für Ubuntu](https://docs.docker.com/engine/install/ubuntu/) einrichten. Eine vorhandene NVIDIA-Docker-Konfiguration kann weiterverwendet werden. Docker-Versionen und Architektur prüfen:

```bash
uname -m
sudo docker version
sudo docker compose version
```

Auf einem ARM64-Jetson sollte `uname -m` den Wert `aarch64` anzeigen. Die folgenden Befehle im Terminal des Jetson ausführen; `DEINNAME` und `DEINREPO` durch das eigene GitHub-Repository ersetzen. Die Docker-Dateien müssen zuvor im Repository hochgeladen sein.

```bash
sudo apt-get update
sudo apt-get install -y git openssh-server
sudo systemctl enable --now docker ssh
git clone https://github.com/DEINNAME/DEINREPO.git doktor-tv
cd doktor-tv
sudo docker compose up -d --build
sudo docker compose ps
```

Der erste Build lädt die Pakete und kann auf dem Jetson einige Zeit benötigen. Das fertige Frontend aus `static/` wird verwendet. Nach eigenen Änderungen an React vorher `npm run build` ausführen und den aktualisierten Build mit hochladen. Der Docker-Build schließt lokale Zugangsdaten, Sitzungen, Fotos und Testdaten aus. Zugangsdaten sind auch nicht im Container-Image enthalten.

Bei laufendem Docker-Dienst startet der Container nach einem Neustart des Jetson automatisch, sofern er nicht ausdrücklich gestoppt wurde. Die Kamera-Liveansicht wird weiterhin manuell gestartet. Details zur Neustartregel und zum lokalen Port: [Docker Compose: Services](https://docs.docker.com/reference/compose-file/services/).

### Vom Laptop auf die Regie zugreifen

Die Weboberfläche bindet auf dem Jetson an `127.0.0.1:8000`. Für den Laptop einen SSH-Tunnel öffnen. In PowerShell auf dem Laptop ausführen; `JETSONBENUTZER` und `JETSON-IP` ersetzen:

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 8080:127.0.0.1:8000 JETSONBENUTZER@JETSON-IP
```

Das Terminal während der Bedienung geöffnet lassen. Danach am Laptop die Regie über **http://127.0.0.1:8080** öffnen und wie gewohnt die Beamer-Ausgabe starten. Bei einem direkt am Jetson angeschlossenen Bildschirm funktioniert **http://127.0.0.1:8000** im dortigen Browser. Der Webport bleibt vom übrigen Netzwerk abgeschirmt; SSH übernimmt Anmeldung und verschlüsselte Übertragung. Die Anwendung selbst hat keine eigene Benutzeranmeldung. Eine direkte Freigabe über `http://JETSON-IP:8000` ist in dieser Konfiguration nicht vorgesehen.

Der Jetson benötigt Internetzugang zur Blink-Cloud und muss für den SSH-Zugriff vom Laptop erreichbar sein. Nach dem Schließen des Tunnels läuft die Software auf dem Jetson weiter; automatische Fotos arbeiten weiter, solange ein Livebild verfügbar ist. Am Bildschirm gibt es ohne Tunnel keine neue Anzeige.

### Blink anmelden und Daten behalten

In der Regie unter **Bildquelle → Blink Outdoor** einmal auf dem Jetson anmelden und einen angeforderten Bestätigungscode eingeben. Die Windows-Datei `blink-session.dat` nicht auf den Jetson kopieren: Sie ist auf diesem Rechner mit Windows-DPAPI geschützt. Die Linux-Anmeldung wird im persistenten Docker-Volume `doktor-tv-data` gespeichert; dort liegen auch Einstellungen und Fotos. Rebuilds und Container-Neustarts behalten dieses Volume.

Eine lokale Passwortdatei ist für die Anmeldung in der Oberfläche nicht nötig. GitHub-Secrets werden nicht automatisch in diesen Container übertragen. Auf dem Jetson gelten für Sitzungstokens die unter [Bestätigte Blink-Anmeldung merken](#bestätigte-blink-anmeldung-merken) beschriebenen Linux-Dateirechte.

### Stoppen, aktualisieren und Fehler prüfen

Im geklonten Projektordner auf dem Jetson:

```bash
# Meldungen ansehen (mit Strg+C nur die Logansicht beenden)
sudo docker compose logs --tail=100 -f

# Software stoppen; Einstellungen, Fotos und Anmeldung bleiben erhalten
sudo docker compose stop

# Gestoppte Software wieder starten
sudo docker compose start

# Neue Projektversion von GitHub übernehmen und Container ersetzen
git pull --ff-only
sudo docker compose up -d --build
```

`docker compose down` entfernt den Container und behält das Datenvolume. Der Zusatz `--volumes` würde auch die gespeicherten Daten entfernen und gehört nicht zu einem normalen Update. Sicherungen sollten bei gestoppter Anwendung das komplette Volume umfassen, damit SQLite und Bilddateien zusammenpassen. Das Volume kann persönliche Bilder und Blink-Sitzungstokens enthalten und gehört nicht ins Repository.

## So funktioniert der Party-Abend

1. Unter **Einblendungen** auf den Namen klicken und Name sowie optionalen Titel anpassen. **Name & Titel im Bild** schaltet die gemeinsame Einblendung in Regie und Beamer an oder aus. Sie ist zunächst ausgeschaltet; die Texte bleiben gespeichert. Eingeschaltet steht die helle Schrift auf einer dunkelblauen Tafel mit goldenen Akzenten.
2. Mit dem **Testbild** Einblendungen, Schnappschüsse und Bildlooks ausprobieren. Unter **Filterrahmen** gibt es Doktorparty, Disco und Verrücktes Labor mit Motiven links und rechts. Die Bildmitte bleibt frei. Die Auswahl wird gespeichert und mit dem Beamer synchronisiert. Mit **Foto mit Effekten** landen Rahmen und Bildlook auch im gespeicherten Foto.
3. Die Bildquelle oben rechts an der Vorschau öffnen, **Blink Outdoor** wählen und die Zugangsdaten direkt in der lokalen Oberfläche eingeben. Falls Blink einen Bestätigungscode sendet, diesen im zweiten Schritt eingeben.
4. Die Kamera auf dem Hut auswählen und **Live-Ansicht starten** drücken.
5. **Beamer-Ausgabe** öffnet ein separates Fenster. Auf den angeschlossenen Beamer ziehen und mit **F11** den Browser ins Vollbild schalten. Die Regie bleibt auf dem Laptop. Das Beamer-Fenster lässt sich auch direkt über `http://127.0.0.1:8000/?display=1` öffnen.
6. Unter **Party-Tricks → Fotos speichern als** zwischen **Originalfoto** und **Foto mit Effekten** wählen. Dann mit der Kamera-Taste einzelne Bilder speichern oder die Fotobox starten. Die Galerie bietet Vorschau, Download und Löschen. Demo-Bilder bleiben ausdrücklich als Demo gekennzeichnet.

Name, Titel, Bauchbinde, Look und bis zu 100 Bilder bleiben lokal erhalten. Party-Uhr, Aufgaben und Kamera-Sitzung starten nach einem Serverneustart neu. Die Bildquelle startet als Testbild, außer wenn ein Blink-Account vorab hinterlegt oder eine bestätigte Anmeldung gespeichert ist. Regie und Beamer teilen sich ihren Zustand über Server-Sent Events; die Timer verwenden die Serverzeit.

## Anleitung und Tastenkürzel in der Software

Über **Anleitung** oben in der Regie oder das kleine Fragezeichen im Beamer öffnen sich eine Bedienungsanleitung und die Tastenübersicht. **H** oder **?** öffnet direkt die Übersicht. Im Beamer liegen Ton, Audioeinstellungen, Hilfe und Beenden in einer kleinen Leiste oben rechts. Nach knapp drei Sekunden ohne Mausbewegung blendet sie sich vollständig aus – auch wenn der Mauszeiger über ihr steht. Mausbewegung, kurzes Antippen des Bildes oder Tastaturfokus mit Tab machen sie wieder sichtbar. Lautstärke und Audiostatus öffnen sich erst über das Regler-Symbol; ein Klick außerhalb oder Esc schließt sie. Während der Tastaturbedienung oder bei geöffneten Audioeinstellungen bleibt die Leiste sichtbar. Die Audioausgabe bleibt unabhängig pro Fenster. Unter der Regie-Vorschau sind die Buttons als flache, dezente Leiste eingebunden.

Das gewünschte Browserfenster einmal anklicken, danach funktionieren diese Tasten auch im Beamer-Modus und im Browser-Vollbild (F11):

| Taste | Aktion |
| --- | --- |
| E | Emoji-Regen |
| D | Doktor-Modus an / aus |
| K | Konfetti |
| B | Bestanden!-Stempel |
| S | Spruchmaschine |
| F | Fotobox mit Countdown |
| P | Schnappschuss |
| N | Name und Titel an / aus |
| R | Nächster Filterrahmen, einschließlich aus |
| X | Aktuellen Party-Effekt beenden |
| H / ? | Tastenübersicht öffnen |
| Esc | Offenen Dialog bzw. Audioeinstellungen schließen; sonst Beamer verlassen |

Die Aktionskürzel sind beim Schreiben, bei geöffneten Dialogen, mit Strg/Alt/Windows-Taste und ohne Serververbindung pausiert. Gehaltene Tasten lösen nicht wiederholt aus. Ein fokussierter Button blockiert die Buchstabenkürzel nicht. Aktionen und die Schalter wirken auf alle verbundenen Anzeigen.

## Originalfoto oder Foto mit Effekten

Unter **Party-Tricks → Fotos speichern als** gilt die gespeicherte Auswahl gemeinsam für die Kamera-Taste, **P**, die Fotobox (**F**) und automatische Fotos. Standard ist **Originalfoto**: ein aktuelles Kamerabild mit der gewählten Logo-Blende; eingeschaltete Bildlooks, Rahmen und Texte verändern dieses Originalfoto nicht.

**Foto mit Effekten** erzeugt ein JPEG mit 1280 × 720 Pixeln aus derselben Darstellung wie auf dem Beamer: Bildlook, Filterrahmen, eingeschaltete Namen/Untertitel, Nachricht, eingeschaltete Doktor-Boxen und zum Aufnahmezeitpunkt aktive Party-Effekte einschließlich Konfetti. Kamerabild und Einstellungen werden beim Auslösen festgehalten; in der Fotobox geschieht das am Ende des Countdowns. Die Animation wird an diesem Zeitpunkt eingefroren. Bedienelemente, Statuszeilen, Uhr, Aufgaben, Countdown und Aufnahmeblitz kommen nicht auf das Foto. Die Ausgabe verwendet das feste 16:9-Format; bei einer anderen Kameraform bleiben wie in der Vorschau entsprechende Ränder frei.

Die Galerie markiert diese Bilder mit **Mit Effekten**. Bestehende Bilder bleiben unverändert und werden als Originalfotos behandelt. In der Demo bleiben Originalfotos SVG-Testbilder; Effektfotos werden als JPEG gespeichert und weiterhin als Testbild gekennzeichnet. Die Auswahl ändert nicht den direkten MJPEG-Stream.

Die Effekte werden im Python-Server mit einem kurzzeitig gestarteten Headless-Browser und ausschließlich lokalen Assets gerendert. Das funktioniert auch bei geschlossenem Bedienfenster und benötigt beim ersten Foto einige Sekunden. Auf diesem Rechner wird das vorhandene Chrome verwendet; Edge bzw. Chromium werden ebenfalls unterstützt. Die Python-Abhängigkeit `playwright` gehört zu `requirements.txt`. Auf einem Linux-Server entweder Chromium installieren oder nach der Paketinstallation `python -m playwright install --with-deps chromium` ausführen. Optional mit `HUTCAM_BROWSER` den absoluten Browserpfad angeben. Ohne verfügbaren Browser bleibt **Originalfoto** nutzbar; eine fehlgeschlagene Effektaufnahme wird als Fehler gemeldet und nicht unbemerkt als Original gespeichert.

## Party-Tricks und Logo-Blende

- **Emoji-Regen** lässt Doktorhüte, Applaus und Party-Emojis durchs Bild fallen.
- **Bestanden!** blendet für sechs Sekunden einen großen Prüfungsstempel ein.
- **Spruchmaschine** liefert zufällige Eilmeldungen aus der Hutredaktion, etwa „Statistisch signifikant gut drauf.“
- **3–2–1 Fotobox** startet einen gemeinsamen Countdown auf Regie und Beamer, speichert nach drei Sekunden einen Schnappschuss und löst Konfetti aus. Bei Blink muss ein aktuelles Livebild anliegen. Wird währenddessen die Bildquelle oder Kamera gewechselt oder fällt das Bild aus, erscheint ein Fehler statt eines falschen Fotos. Pro Zeitpunkt läuft nur ein Countdown; ein Serverstopp bricht ihn ab.
- Zu den Bildlooks kommen **Nachtsicht**, **Traumwelt** und **Comic**. Nachtsicht ist ein grüner Party-Look und verbessert nicht die Sicht bei Dunkelheit. Die Looks und Party-Einblendungen erscheinen in Regie und Beamer und bei **Foto mit Effekten** auch im gespeicherten Foto. Der direkte MJPEG-Endpunkt enthält diese Browser-Effekte nicht.

Unter **Logo-Blende → Blink-Logo ausblenden** ist standardmäßig eine kleine, undurchsichtige **DOKTOR TV**-Blende oben links aktiv. Ihre Größe lässt sich in vier Stufen einstellen. Sie ersetzt die Logopixel direkt im Kamerabild; deshalb gilt sie auch für den direkten MJPEG-Stream, neue Kamerafotos und deren Downloads. Das restliche Bild wird nicht zugeschnitten. Die Blende rekonstruiert keinen verdeckten Hintergrund. Bereits gespeicherte Fotos werden nicht nachträglich verändert. Einstellung und Größe bleiben nach einem Neustart erhalten; Änderungen am laufenden Stream greifen mit dem nächsten Bild.

Die temporären Party-Effekte enden automatisch und können mit **Effekt beenden** sofort ausgeblendet werden. Bei reduzierter Bewegung werden fallende Emojis statisch angezeigt und der Foto-Blitz entfällt.

## Automatische Fotos

Unter **Automatische Fotos** den **Abstand in Minuten** frei zwischen 1 und 60 eingeben und den Schalter einschalten. Voreingestellt sind fünf Minuten; die Funktion ist zunächst ausgeschaltet. Beim Einschalten wird der aktuell eingegebene Abstand übernommen. Mit **Übernehmen** lässt sich das Intervall auch während des Betriebs ändern; der Timer startet dann mit dem neuen Abstand neu. Änderungen an anderen Einstellungen setzen ihn nicht zurück.

Die Anzeige nennt die Zeit bis zum nächsten Foto und den Zeitpunkt der letzten automatischen Aufnahme. Der Timer läuft einmal im Python-Server, unabhängig von der Anzahl geöffneter Browser- und Beamerfenster, und arbeitet auch bei geschlossenem Browser weiter. Dafür muss die Software laufen und die Blink-Liveansicht gestartet sein. Der Timer startet selbst keine Kamera-Sitzung.

Ist zum Aufnahmezeitpunkt kein frisches Blink-Livebild verfügbar, wartet die Aufnahme auf das nächste aktuelle Bild. Demo-Bilder und veraltete Kamerabilder werden nicht automatisch gespeichert. Bei voller Galerie (100 Bilder) pausiert die Aufnahme, bis wieder Platz vorhanden ist. Ein laufender Fotobox-Countdown hat Vorrang. Nach einer Wartezeit wird ein einzelnes Foto aufgenommen; danach beginnt das normale Intervall erneut. Es werden keine verpassten Fotos gesammelt nachgeholt.

Automatische Fotos landen mit derselben Logo-Einstellung und derselben Auswahl **Originalfoto / Foto mit Effekten** wie manuelle Kamerafotos in der Galerie. Der Schalter und der Minutenabstand bleiben nach einem Neustart erhalten; der erste Termin wird ab dem Neustart neu berechnet. Ausschalten oder Beenden der Software stoppt den Timer.

## Blink-Account vorab hinterlegen

Für die optionale automatische Anmeldung eine lokale Datei `data/blink.local.toml` anlegen und E-Mail und Passwort dort einmalig eintragen. Diese Datei ist nicht im GitHub-Repository enthalten:

```toml
username = 'dein-konto@example.com'
password = 'dein-passwort'
```

Bei einer frischen Installation `blink.local.example.toml` nach `data/blink.local.toml` kopieren (den Ordner bei Bedarf anlegen). Einfache Anführungszeichen erhalten Sonderzeichen wie Backslashes unverändert. Enthält das Passwort selbst einen Apostroph, dreifache einfache Anführungszeichen verwenden: `password = '''dein'passwort'''`.

Danach MartinSnap neu starten. Die Anmeldung läuft automatisch im Hintergrund und die Bildquelle wechselt zu **Blink Outdoor**. Einen von Blink angeforderten Bestätigungscode unter **Bildquelle → Blink Outdoor** eingeben, anschließend die Kamera auswählen und die Live-Ansicht starten. Der Livestream startet nicht automatisch. Fehlgeschlagene Anmeldungen werden angezeigt und nicht automatisch wiederholt; die manuelle Anmeldung bleibt verfügbar.

**Die lokale Datei speichert dein Passwort im Klartext und ist von Git ausgeschlossen.** Sie wird nicht an den Browser ausgeliefert. Ohne diese Datei und ohne gespeicherte Sitzung startet die Demo. Bei `HUTCAM_DATA_DIR` wird die Datei im dort angegebenen Datenordner gesucht.

## Secrets teilen und für ein Deployment hinterlegen

Wenn eine andere Person dasselbe Blink-Konto nutzen soll, die Zugangsdaten gezielt über die verschlüsselte Freigabe eines Passwortmanagers teilen. Die Person meldet sich anschließend auf ihrem eigenen Rechner an. Die benutzergebundene Datei `blink-session.dat` ist nicht für die Weitergabe gedacht. Zugangsdaten gehören auch bei einem privaten Repository nicht in Quellcode, Commits, Issues oder die README. Siehe [GitHub: Zugangsdaten sicher verwalten](https://docs.github.com/en/rest/authentication/keeping-your-api-credentials-secure).

Für einen späteren Deployment-Workflow können Zugangsdaten im GitHub-Repository unter **Settings → Secrets and variables → Actions → New repository secret** hinterlegt werden, zum Beispiel als `BLINK_USERNAME` und `BLINK_PASSWORD`. Diese Namen sind Beispiele für einen zukünftigen Workflow, keine derzeit unterstützten Konfigurationsvariablen der Anwendung. GitHub-Actions-Secrets werden nicht mit einem Klon oder Download des Projekts ausgeliefert. Ein Workflow muss sie ausdrücklich verwenden und die benötigte Konfiguration auf dem Zielserver bereitstellen. Die Anwendung liest aktuell `blink.local.toml`; allein das Anlegen von GitHub-Secrets oder einer `.env`-Datei aktiviert keine automatische Anmeldung. Siehe [GitHub: Secrets in Actions verwenden](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets).

## Bestätigte Blink-Anmeldung merken

Nach einer erfolgreichen Anmeldung und gegebenenfalls einmaliger Code-Bestätigung speichert die Software die Gerätekennung und erneuerbare Sitzungstokens in `data/blink-session.dat`. Das Passwort und der Bestätigungscode werden nicht in diese Datei geschrieben. Beim nächsten Start wird zuerst die gespeicherte Sitzung erneuert; dafür muss `blink.local.toml` nicht mehr vorhanden sein. Auf diesem Windows-Rechner ist die Sitzungsdatei mit der benutzergebundenen Windows-DPAPI verschlüsselt. Auf Linux wird sie mit Dateirechten `0600` gespeichert; dort ist sie nicht zusätzlich verschlüsselt und sollte wie ein Zugangsschlüssel geschützt werden. Die Datei ist von Git ausgeschlossen und wird nicht an den Browser ausgeliefert.

Die Gerätekennung bleibt bei einer Wiederaufnahme gleich. Erneuerte Tokens werden automatisch und beim Beenden gespeichert. Die Software nutzt dafür den OAuth-v2-Erneuerungsweg von blinkpy. Das reduziert wiederholte Code-Abfragen, garantiert aber keine dauerhaft codefreie Anmeldung: Wenn Blink die Sitzung widerruft, Tokens ablehnt oder eine erneute Prüfung verlangt, ist eine neue Anmeldung beziehungsweise ein neuer Code nötig. Beim Umzug auf einen anderen Server oder Windows-Benutzer ist erneut anzumelden.

**Konto trennen** beendet die laufende Verbindung und behält die gespeicherte Anmeldung. **Abmelden & Gerät vergessen** beendet die Verbindung und entfernt die lokale Sitzungsdatei. Die optionale Passwortdatei `blink.local.toml` bleibt dabei erhalten; für einen Start ohne automatische Anmeldung diese Datei ebenfalls leeren oder entfernen. Die Löschung der lokalen Datei widerruft keine Sitzung in der Blink-App.

Falls Speichern oder Lesen der Sitzung scheitert, zeigt die Oberfläche eine Meldung; die Software fällt nicht unbemerkt auf eine ungeschützte Windows-Datei zurück. Bestehende Sitzungen aus älteren Softwareversionen können nicht nachträglich wiederhergestellt werden: Nach dem Update ist daher noch einmal anzumelden und gegebenenfalls ein Code zu bestätigen.

Quellen: [blinkpy: gespeicherte Anmeldungen](https://github.com/fronzbot/blinkpy/blob/v0.25.9/README.rst#saving-credentials), [Windows-DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata).

## Doktor-Modus

Der Schalter **Doktor-Modus** markiert jedes erkannte Gesicht mit einer grünen Bounding Box und dem festen Label **Doktor**. Es findet keine Identifizierung von Martin oder anderen Personen statt. Das Label ist ein Party-Effekt und keine aus dem Bild abgeleitete Aussage über einen akademischen Titel.

Die Erkennung verwendet **OpenCV YuNet** auf der CPU. Das kleine ONNX-Modell ist unter `models/` enthalten und wird vor dem Laden anhand seiner SHA-256-Prüfsumme geprüft. Es werden weder Gesichtsvorlagen angelegt noch Bilder zu einer Erkennungs-Cloud übertragen. Die Verarbeitung findet einmal im Python-Dienst statt; Regie und Beamer sehen dasselbe bereits markierte Videobild. Der Schalter bleibt nach einem Neustart erhalten.

**Mit Foto testen** verarbeitet ein lokal ausgewähltes JPEG oder PNG mit derselben Erkennung. Das Foto wird nicht gespeichert und verändert die laufende Kameraansicht nicht. Maximal 8 MB und 24 Megapixel. Das abstrakte Testbild enthält keine Gesichter und erhält daher keine erfundenen Boxen.

Bei einer bestehenden Installation zuerst die Python-Pakete aktualisieren und den Server neu starten:

```bash
./.venv/Scripts/python.exe -m pip install -r requirements.txt
bash ./start-martinsnap.sh
```

Falls die Modell-Datei fehlt:

```bash
./.venv/Scripts/python.exe scripts/fetch-face-model.py
```

Das Modell stammt aus [OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet); seine MIT-Lizenz liegt daneben. Hintergrund: [OpenCV-Gesichtsdetektion](https://docs.opencv.org/4.x/d0/dd4/tutorial_dnn_face.html).

Die Erkennung wird auf maximal 640 Pixel Bildkante ausgeführt und anschließend auf die ursprüngliche Bildgröße zurückgerechnet. Licht, Bewegungsunschärfe, Verdeckung und sehr kleine Gesichter beeinflussen die Treffer. Sie ist keine Garantie, jedes Gesicht in jedem Frame zu finden. Wenn die Erkennung ausfällt, läuft das Video ohne Boxen weiter und die Regie zeigt einen Hinweis. **Foto mit Effekten** übernimmt eingeschaltete Doktor-Boxen; **Originalfoto** speichert ohne Boxen.

## Die wichtige Grenze: Blink Outdoor ist keine Dauerkamera

Blink beschreibt für kabellose Kameras Live-Ansichten von zunächst 30 Sekunden, verlängerbar in der Blink-App auf insgesamt bis zu fünf Minuten. Das ist keine unbegrenzt laufende Streaming-Schnittstelle. Die Extended-Live-View-Funktion für bestimmte kabelgebundene Modelle ist keine Lösung für eine batteriebetriebene Outdoor auf dem Hut.

Die Anwendung versucht nach dem Ende einer Sitzung eine neue Verbindung. Zwischen dem Start zweier Live-View-Anfragen liegen mindestens 60 Sekunden. Nach drei aufeinanderfolgenden erfolglosen Sitzungen stoppt sie mit einer sichtbaren Fehlermeldung. Eine Sitzung mit mindestens 20 Sekunden und empfangenen Bildern setzt diesen Fehlerzähler zurück. **Unterbrechungen sind möglich und ein lückenloser permanenter Livestream wird nicht versprochen.**

Die Brücke verwendet `BlinkCamera.init_livestream()` aus **blinkpy 0.25.9** und unterstützt dessen `immis://`-Transport. Andere von Blink zurückgegebene Protokolle werden von dieser Version nicht unterstützt. Ob euer konkretes Outdoor-Modell und eure Kontokonfiguration diese Verbindung liefern, muss der Hardwaretest zeigen. blinkpy ist eine inoffizielle Bibliothek; Änderungen bei Blink können Anpassungen notwendig machen.

Die Browserausgabe besteht aus MJPEG mit bis zu 12 Bildern pro Sekunde und maximal 1280 Pixeln Breite. **Kameraton ist optional:** Unter dem Bild oder direkt im Beamerfenster auf „Ton einschalten“ klicken und die Lautstärke einstellen. Ton ist beim Öffnen immer aus; Regie und Beamer steuern ihre Ausgabe unabhängig. Am besten nur in einem Fenster einschalten, um Echo zu vermeiden. „Ton starten“ erlaubt einen erneuten Versuch, falls der Browser die Wiedergabe blockiert. Während einer Wiederverbindung pausiert der Ton ebenfalls. Das Testbild hat keinen Ton; die Blink-Kamera muss einen unterstützten Audiokanal liefern. Diese Funktion dient zum Zuhören, nicht als Gegensprechanlage; Fotos speichern keinen Ton.

Die lokale Browser-Brücke hat zusätzliche Dekodierlatenz. Bild und MP3-Ton werden getrennt ausgegeben und sind nicht garantiert lippensynchron. Die tatsächliche Bildrate und Verzögerung hängen von Kamera, Cloud, WLAN und Browserpufferung ab. Mehrere Browserfenster teilen sich einen Blink-Upstream und einen Video-Decoder. Nur solange jemand Ton anfordert, läuft zusätzlich ein gemeinsamer Audio-Decoder. Ausschalten beendet die Audioausgabe dieses Fensters; das Video läuft weiter. Fehlt ein Audiokanal, bleibt das Bild nutzbar und die Oberfläche meldet den fehlenden Ton.

Der lokale IMMI-Transport liest Paketkopf und Nutzdaten vollständig, auch wenn TCP/TLS sie auf mehrere Lesevorgänge verteilt. Damit führt ein teilweise angekommenes Paket nicht mehr sofort zum Abbruch wie beim ursprünglichen blinkpy-Leseverfahren. Die FFmpeg-Analysezeit ist für einen schnelleren Bildstart begrenzt. Authentifizierung und Blink-Kommandos verwendet die Brücke weiterhin aus blinkpy.

Beim Aufbau zeigt die Vorschau nacheinander das Aufwecken der Kamera, das Öffnen der Videoverbindung und das Warten auf das erste Bild. Während einer Wiederverbindung läuft ein Countdown. **Schnappschuss** wird freigegeben, sobald ein echtes Livebild empfangen wird; die Taste speichert ein aktuelles Videobild und löst keinen unabhängigen Blink-Fotobefehl aus. Bei wiederholten Abbrüchen erscheint eine Fehlermeldung statt einer endlosen Verbindungsanzeige. Nach einem Serverneustart kann Blink einen neuen Bestätigungscode verlangen.

Für den ersten Test: Kamera im Blink-Konto einrichten, gegebenenfalls benötigtes Sync Module bereithalten und am Veranstaltungsort WLAN, Internet und Funkreichweite beim Herumlaufen prüfen. Das genaue Outdoor-Modell steht noch aus. Wenn eine lückenlose Übertragung zwingend ist, muss die Kameraquelle eine dafür geeignete Streaming-Schnittstelle bereitstellen; die Party-Oberfläche kann weiterverwendet werden.

Quellen: [Blink: Live View](https://support.blinkforhome.com/en_GB/how-to-access-live-view), [blinkpy-Projekt und Nutzungshinweise](https://pypi.org/project/blinkpy/), [blinkpy Live-Stream-Implementierung](https://github.com/fronzbot/blinkpy/blob/dev/blinkpy/livestream.py).

## Lokaler Betrieb und Daten

- Der Start bindet ausschließlich an `127.0.0.1`. Ein am Laptop angeschlossener Beamer genügt. Die Mobilansicht ist responsiv; der Standardbetrieb stellt noch keinen Zugriff vom Handy oder aus dem Internet bereit.
- In der Oberfläche eingegebene Blink-Passwörter und Bestätigungscodes werden nicht gespeichert. Die bestätigte Anmeldung wird mit erneuerbaren Sitzungstokens und Gerätekennung in `data/blink-session.dat` gemerkt (unter Windows mit DPAPI verschlüsselt, unter Linux mit Dateirechten `0600`). Optional vorab hinterlegte Passwörter stehen im Klartext in `data/blink.local.toml`. Keine dieser Dateien wird an den Browser ausgeliefert; Tokens erscheinen weder in SQLite noch in URLs oder Browser-Storage. Beim Trennen und beim Beenden wird das Sitzungsobjekt im Arbeitsspeicher verworfen; die lokalen Dateien bleiben erhalten, bis sie ausdrücklich entfernt werden. Eine sichere Löschung physischer Speicherbereiche wird nicht garantiert.
- Keine Kamera-URLs oder Tokens werden an den Browser ausgegeben. Die private Videoverbindung endet im Python-Dienst. Blink-Debug-Logs sind deaktiviert; Validierungsfehler spiegeln keine eingegebenen Daten zurück.
- Mutierende Requests benötigen einen eigenen Header und werden bei fremder Origin abgelehnt. Erlaubte Hosts und eine Content Security Policy begrenzen den lokalen Zugriff. Die Anwendung ist nicht für eine Veröffentlichung im Internet eingerichtet.
- `data/party.sqlite3` speichert die Personalisierung und Bildmetadaten; `data/moments/` enthält Bilder. Beide sind über `.gitignore` ausgeschlossen. Den Personen im Bild sollte klar sein, dass die Hut-Kamera überträgt und Schnappschüsse möglich sind.

Optionale Umgebungsvariablen: `HUTCAM_DATA_DIR` für einen anderen lokalen Datenordner und `HUTCAM_FFMPEG` für den absoluten Pfad zu einem eigenen FFmpeg-Binary. `HUTCAM_FFMPEG` ist nur für die Video-Brücke nötig, wenn die mitgelieferte Version nicht verwendet werden soll.

## Entwicklung und Prüfung

Zum Ändern des Frontends ist Node.js ab **22.12** nötig. Die Paketversionen sind in `package-lock.json` festgehalten.

```bash
npm ci
npm run dev
```

Parallel den Python-Dienst auf Port 8000 starten. Vite zeigt seine lokale URL an und leitet `/api` an Python weiter. Für eine separat geöffnete Beamer-Ausgabe muss der Browser Pop-ups erlauben.

Nach Änderungen den Produktionsbuild neu erzeugen:

```bash
npm run build
```

Der Build prüft zuerst TypeScript und ersetzt anschließend ausschließlich das generierte Verzeichnis `static/`. Quelldateien liegen unter `frontend/src/`, öffentliche Assets unter `frontend/public/`. Die Party-Daten in `data/` werden nicht verändert.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe tests/browser_smoke.py
```

Die Backend-Tests prüfen Persistenz, Anfrage-Schutz, Fehlerausgaben ohne Zugangsdaten, Aufgaben-Timer, Bilddownload und Löschen, Ablehnung veralteter Kamerabilder, den OAuth-Zwei-Faktor-Ablauf, Verbindungsabbau, eine gemeinsame Stream-Sitzung und begrenzte Wiederverbindungen. Die Konfigurationstests prüfen zusätzlich die automatische Anmeldung, leere und fehlerhafte Dateien, Sonderzeichen im Passwort und den Verbindungsabbau während einer laufenden Anmeldung. Hinzu kommen echte YuNet-Erkennung mehrerer Gesichter, leere Bilder, beschädigte Modelle, Erkennungsfehler, der Foto-Upload und der gespeicherte Schalterzustand. Der Videotest prüft die TCP-zu-FFmpeg-zu-MJPEG-Kette sowohl ohne Effekt als auch mit tatsächlich erkannten und markierten Gesichtern. Dafür ist kein Blink-Konto nötig. Das öffentlich verfügbare Testfoto und seine Quellenangabe liegen unter `tests/fixtures/`.

Der Browser-Test verwendet das lokal installierte Chrome, einen separaten Testserver auf Port 8001 und einen eigenen Datenordner. Er prüft Desktop, 390-Pixel-Mobilansicht, Beamer-Synchronisierung, Personalisierung, Konfetti, Looks, Galerie, Download, Kamera-Fehlerzustand und einen simulierten Zwei-Faktor-Dialog. Zusätzlich prüft er, dass Änderungen aus einem Fenster mit verzögertem Zustandsabgleich keine anderen Einstellungen überschreiben. Auf anderen Systemen den Chrome-Pfad in `tests/browser_smoke.py` anpassen. Screenshots liegen in `test-results/`.

Weitere Regressionstests decken gleichzeitige Einstellungs- und Intervalländerungen sowie simulierte Datei- und Datenbankfehler beim Fotospeichern ab. Einstellungen aus der Oberfläche werden als einzelne Änderungen per `PATCH /api/settings` übertragen und auf dem Server gemeinsam mit dem Foto-Timer geordnet aktualisiert. `PUT /api/settings` bleibt für vollständige Einstellungen verfügbar.

Die Tests mit synthetischen Videosignalen prüfen die Browser-Brücke; zusätzliche Transporttests prüfen fragmentierte IMMI-Pakete, unvollständige Pakete, den Abbau laufender Aufgaben und Fehlerausgaben ohne Tokens. Ein erster lokaler Hardwaretest hat Anmeldung, kurzzeitiges Livebild und einen JPEG-Schnappschuss bestätigt. Das konkrete Outdoor-Modell, die Videolatenz und stabile Wiederverbindungen im längeren Betrieb bleiben zu prüfen.

```text
Browser-Regie + Beamer
        │ REST + Server-Sent Events / MJPEG
        ▼
FastAPI ── SQLite + lokale Bilder
        │
blinkpy / OAuth + 2FA
        │
Blink-Cloud ── Blink Outdoor auf dem Hut
        │
blinkpy TCP-Brücke ── FFmpeg ── ein JPEG-Puffer für alle Ansichten
```

`hutcam/app.py` enthält API und gemeinsamen Partyzustand, `hutcam/blink.py` den Kamera-Adapter und dessen Prozess-Lebenszyklus, `hutcam/storage.py` die Speicherung. Das React-Frontend liegt unter `frontend/`, sein fertiger Build unter `static/`.
