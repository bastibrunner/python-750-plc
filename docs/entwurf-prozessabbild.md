# Entwurf: neue Datenstruktur mit Prozessabbild

Stand: 26.12.2026. Status: Alle Schritte sind umgesetzt (`wg750xxx.core`), der alte Code ist entfernt. „Heute“ und „bisher“ meinen im Folgenden den Stand davor. An echter Hardware sind digitale und analoge Eingänge sowie Zähler lesend getestet, DALI auch schreibend.

## Warum umbauen?

Digitale und analoge Kanäle sind einfach: Ein Kanal ist eine Adresse, der Wert steht im Prozessabbild. Dafür passt die heutige Struktur.

DALI und der Zähler passen nicht hinein. Sie sind kein Wert an einer Adresse, sondern ein Dialog: Befehl schreiben, auf ein Bestätigungsbit warten, Antwort lesen. Heute läuft dieser Dialog am Zustand der Verbindung vorbei, und parallel fragt ein Hintergrund-Thread dieselben Wörter ab.

Dazu kommt, was sich über die Zeit angesammelt hat:

- `Words`, `Bytes`, `Bits`, `Register` und `ModbusState` rechnen Byte-Reihenfolgen mehrfach und unterschiedlich um. Daher kamen die acht Fehler in den Umrechnungen und der falsch gelesene Zähler.
- Fast alles existiert doppelt, sync und async. Die Async-Hälfte ist unfertig: `AsyncPLCHub` scheitert schon beim Verbinden mit `NotImplementedError`.
- Wieder verbunden wird nur bei `BrokenPipeError`, nicht bei Timeouts oder anderen Abbrüchen.

## Grundidee

Zwei klar getrennte Wege über eine gemeinsame Verbindung:

```text
Hub
 ├─ Client          einzige Stelle, die Modbus spricht
 ├─ ProcessImage    letzter bekannter Zustand, vier Bereiche
 ├─ Poller          liest zyklisch, vergleicht, meldet Änderungen
 └─ Module
     ├─ einfache Kanäle (digital, analog)  → lesen und schreiben über das Prozessabbild
     └─ Dialog-Module (DALI, Zähler)       → eigene Befehlswarteschlange
```

Alles ist async. Es gibt keine Threads und keine zweite, synchrone Variante.

## Bausteine

### Client

Dünne Hülle um `AsyncModbusTcpClient`. Nur hier stehen WAGO-Eigenheiten:

- Ausgänge werden ab Adresse 0 geschrieben und ab 512 zurückgelesen.
- Große Bereiche werden aufgeteilt, denn eine Modbus-Anfrage liest höchstens 125 Register oder 2000 Bits. Heute wird immer alles auf einmal gelesen.
- Jede Fehlerantwort wird zu einer Ausnahme. Nach einem Abbruch wird mit wachsender Wartezeit neu verbunden.
- Nach dem Neuverbinden werden **keine** alten Ausgangswerte erneut geschrieben. Sonst könnte ein veralteter Befehl Licht oder Verbraucher schalten.

### ProcessImage

Vier Listen: `coil` und `discrete` als `bool`, `input` und `holding` als `int` (16 Bit). Mehr nicht, also kein `memoryview`, kein numpy und keine eigenen Registerklassen.

```python
@dataclass(frozen=True)
class Slot:
    area: Area      # COIL, DISCRETE, INPUT, HOLDING
    address: int
    length: int = 1
```

Ein Modul bekommt bei der Erkennung seine Slots zugeteilt. `image.update(area, start, values)` liefert die geänderten Adressen zurück.

### Umrechnung (Codec)

Das Umrechnen zwischen Wörtern und Werten sind reine Funktionen in einer einzigen Datei:

| Codec           | Wörter | Verwendung                                 |
| --------------- | ------ | ------------------------------------------ |
| `uint16`        | 1      | derzeit unbenutzt                          |
| `int16`         | 1      | alle analogen Kanäle                       |
| `uint32_low`    | 2      | Zähler 750-404, niederwertiges Wort zuerst |
| `byte_low/high` | 1      | zwei 8-Bit-Kanäle in einem Wort            |

Bisher hieß der Kanal `Int16`, lieferte aber Werte von 0 bis 65535, negative Messwerte kamen also falsch an. Laut den Handbüchern zu 451, 453, 455, 457, 459, 460, 557 und 559 stehen die Werte im Zweierkomplement, und einpolige Bereiche wie 0–10 V enden bei 32767. Alle analogen Kanäle benutzen deshalb `int16`. Für die übrigen analogen Module ist das angenommen, nicht nachgelesen.

### Einfache Kanäle

```python
channel.value                 # letzter bekannter Wert, ohne Netzwerk
await channel.write(True)     # kehrt zurück, wenn die Steuerung bestätigt hat
unsubscribe = channel.subscribe(callback)
```

- Zwei 8-Bit-Kanäle teilen sich ein Wort (die Kanalklassen gibt es, bisher nutzt sie kein Modul). Das Ändern eines Bytes läuft deshalb unter einer Sperre, damit gleichzeitige Schreibvorgänge sich nicht überschreiben.
- Rückrufe bekommen immer `(kanal, neu, alt)`. Das Zählen der Parameter über `__code__` entfällt. Ein Fehler in einem Rückruf wird protokolliert und stoppt das Abfragen nicht.
- Das Update-Intervall bleibt. Der letzte Wert wird per Timer nachgereicht, also auch ohne weitere Abfrage.

### Dialog-Module: DALI und Zähler

Jedes dieser Module hat genau eine Aufgabe (`asyncio.Task`), die Befehle nacheinander abarbeitet:

```python
await lamp.set_level(128)
level = await lamp.query_level()
```

1. Der Aufruf legt einen Befehl in die Warteschlange und wartet auf dessen Ergebnis.
2. Die Aufgabe schreibt den Befehl, wartet auf das Bestätigungsbit und liest die Antwort. Dabei liest sie die Wörter ihres Moduls direkt.
3. Ein Timeout betrifft nur diesen Befehl, der nächste läuft normal weiter.
4. Meldet DALI von sich aus etwas, wird es als Ereignis zugestellt. Heute führt das zu einem `DaliError`.

Der Zähler braucht keine eigene Aufgabe: Den Zählerstand liest der Poller mit, und Befehle laufen nacheinander unter einer Sperre. Solange das Bit „Zähler setzen“ an ist, steht der Zähler. Deshalb wird es auch nach einem Verbindungsabbruch sicher zurückgenommen.

Das Modul kennt kein Vorzeichen: Rückwärts von 0 aus springt es auf `0xFFFFFFFF`. Mit `signed: true` in der Konfiguration des Kanals gibt der Hub solche Stände als negative Werte aus.

Die Wörter des DALI-Moduls überspringt der Poller, damit beide sich nicht in die Quere kommen. Andere Module laufen weiter, während DALI wartet, weil die Verbindung nur für einzelne Anfragen belegt ist und nicht für den ganzen Dialog.

Zusätzlich gilt für DALI:

- Bei schnellen Dimmbefehlen für dieselbe Lampe zählt nur der letzte noch nicht gesendete.
- Befehle, die doppelt gesendet werden müssen, sind ein einziger Eintrag. Es kann nichts dazwischengeraten.
- Helligkeiten werden im Hintergrund mit niedriger Priorität abgefragt.

## Was bleibt, was geht

| Bleibt                                              | Entfällt                                            |
| --------------------------------------------------- | --------------------------------------------------- |
| Modulerkennung und Modul-Kennungen                  | `Words`, `Bytes`, `Bits`, `Register`, `ModbusState` |
| `HubConfig`, `ModuleConfig`, `ChannelConfig`        | Update- und Watchdog-Thread                         |
| DALI-Befehle und Statusbits (Codes und Bedeutungen) | alle `Async…`-Doppelklassen                         |
| Tastererkennung (`EventButtonChannel`)              | der bisherige Ordner `modbus2`                      |
| Bestehende Tests als Beschreibung des Verhaltens    | numpy als Abhängigkeit                              |

Aus dem Branch `wip/modbus2-umbau` übernehmen wir keinen Code. Gute Ideen daraus, vor allem mehrere Rückrufe pro Kanal, stecken in diesem Entwurf.

## Reihenfolge

Der neue Code entsteht neben dem alten. Nach jedem Schritt sind alle Tests grün.

1. **Fundament:** Client, ProcessImage, Codecs. Dazu eine simulierte Steuerung für die Tests, die sich wie das Gerät verhält.
2. **Hub und digitale Kanäle:** Erkennung, Abfragen, Rückrufe, Wiederverbinden, Taster. Danach ein erster Test an der echten Steuerung, nur lesend.
3. **Analoge Kanäle**, einschließlich Vorzeichen.
4. **Zähler** als erstes und einfachstes Dialog-Modul.
5. **DALI:** erst Helligkeit und Abfragen, dann Szenen, Gruppen und Einrichtung. Details im [DALI-Konzept](konzept-dali.md).
6. **Aufräumen:** `ControllerInfo` (Firmware, MAC-Adresse) übernehmen, alten Code entfernen, README, Paketdaten und CI. Eine Seriennummer stellt der Koppler nicht bereit.

Tests an echter Hardware haben eine eigene Markierung und laufen nur auf ausdrücklichen Aufruf: `WAGO750_HOST=… pytest -m hardware`.

## Ideen für später

**Variante des Zählers 750-404 erkennen.** Die Steuerung meldet für alle Varianten nur 404. Ein kurzer Test könnte aus den Reaktionen des Moduls auf die Variante schließen. Laut Handbuch gilt dabei:

- Das normale 750-404 und `/000-001` haben dieselben Steuer- und Statusbits. Durch einen Test sind sie nicht zu unterscheiden, sie werden aber auch gleich bedient.
- `/000-003` (Frequenz) bestätigt eine Bereichsauswahl über die Statusbits 0 und 1. `/000-002` (Torzeit) und `/000-005` (zwei 16-Bit-Zähler) reagieren anders auf die Steuerbits 4 und 5.
- `/000-004` schaltet mit den Steuerbits 0 und 1 seine Ausgänge abhängig vom Zählerstand.

Der Test muss also Steuerbits schreiben. Dabei kann der Zähler kurz stehen, seinen Stand verlieren oder einen Ausgang schalten. Er gehört deshalb nicht in die automatische Erkennung, sondern in einen eigenen Aufruf, zum Beispiel bei der Einrichtung. Das Ergebnis kommt in die Konfiguration.

## Offene Entscheidungen

1. **Nur async?** Vorschlag: ja. Skripte wie `example/main.py` müssen dann mit `asyncio.run()` arbeiten. Falls du noch synchrone Programme hast, die diese Bibliothek nutzen, brauchen sie eine Anpassung.
2. **Home-Assistant-Felder in den Kanälen** (`platform`, `icon`, `value_template`)? Vorschlag: vorerst in der Konfiguration lassen, aber aus der Kanal-Logik heraushalten.
3. **Bruch der bisherigen Schnittstelle?** Vorschlag: ja, als Version 0.3.0, ohne Übergangsschicht.
