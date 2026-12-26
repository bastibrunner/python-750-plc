# Konzept: DALI und Home Assistant

Stand: 26.12.2026. Status: Teil 1 bis 4 (Protokoll, Lampen, Gruppen und Szenen, Einrichtung und Diagnose) sind umgesetzt. Teil 1 bis 3 sind an der echten Anlage geprüft, von Teil 4 Auslesen, Blinken und Dimmzeit, der Rest nur in der Simulation. Grundlagen sind das Handbuch zum 750-641 (Version 1.2.0), der frühere Code in `src/wg750xxx/modules/dali` (bis Version 0.2.6) und die OpenHAB-Regeln.

## Ziel

- Alles, was das Modul kann, ist als Python-Funktion aufrufbar.
- Eine spätere Home-Assistant-Integration nutzt nur diese Bibliothek und muss DALI nicht kennen.
- Lampen, Gruppen und Szenen lassen sich in Home Assistant anlegen und benutzen.

## Was im bisherigen Code angelegt ist

Das Vorhaben ist gut zu erkennen:

- Lampen werden am Bus gesucht und als Kanäle angelegt. Dazu gibt es 16 Gruppen (`groups`) und alle Lampen zusammen (`all`), mit denselben Funktionen wie eine einzelne Lampe.
- Funktionen sind aufgeteilt in Befehle, `status` und `setup`, jeweils für Lampe und Modul.
- Die README beschreibt einfache Aufrufe wie `add_to_group`, `create_scene` und `set_group_level`. Diese drei gibt es im Code noch nicht.

Diese Aufteilung bleibt. Fast alle Befehle sind vorhanden, einige aber unvollständig oder falsch:

| Funktion                                      | Problem                                                                                        |
| --------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| Szene, Dimmzeit, Grenzwerte speichern         | Es fehlt der Weg, den Wert vorher zu übergeben (`save_scene_parameter` sendet keine Parameter) |
| `reassignment_short_address` an einer Lampe   | Sendet Parameter 0. Laut Handbuch werden damit **alle** Lampen neu adressiert                  |
| `replace_short_address`                       | Die neue Adresse fehlt                                                                         |
| `get_current_max_value`                       | Fragt nichts ab, sondern schaltet die Lampe auf den Höchstwert                                 |
| `get_application_specific_extension_commands` | Beginnt bei Befehl 192 statt 224                                                               |
| `query_network_status`                        | Sendet 54 statt 36 (`0x24`)                                                                    |
| `query_lamp_failure`                          | Gibt kein Ergebnis zurück                                                                      |
| `send_device_type_specific_dali_commands`     | Ohne Parameter                                                                                 |

## Aufbau

```text
Home-Assistant-Integration (eigenes Projekt)
        │  Lampen, Gruppen, Szenen, Rückrufe
DaliModule ── lamps / groups / scenes / all / setup
        │  Befehle und Abfragen
Befehlswarteschlange: genau ein Dialog mit dem Modul zur Zeit
        │
Hub und Client (vorhanden)
```

### Aufrufe

```python
dali = hub.dali[0]
await dali.start()                    # erst ab hier wird DALI benutzt

lamp = dali.lamps[14]
await lamp.set_level(180)             # 0 bis 254
await lamp.turn_off()
lamp.level                            # letzter bekannter Wert, ohne Netzwerk
lamp.subscribe(callback)

kitchen = dali.groups[2]
await kitchen.set_members([11, 12, 13])
await kitchen.set_level(120)

evening = dali.scenes[0]
await evening.store({14: 80, 15: 0})  # Lampe: Helligkeit
await evening.recall()                # alle Lampen gleichzeitig
await kitchen.recall_scene(0)         # nur in dieser Gruppe

await lamp.setup.query_status()       # Lampenausfall, Vorschaltgerät …
await lamp.setup.query_settings()     # Grenzwerte, Dimmzeit …
await lamp.setup.set_fade_time(2.0)
await lamp.blink()                    # Lampe suchen, auch für Gruppen

await dali.setup.assign_new_lamps()   # neue Lampen anlernen
await dali.setup.change_number(3, 20)
```

Nummern sind in Python wie auf dem Bus: Lampen 0–63, Gruppen und Szenen 0–15. Namen vergibt erst Home Assistant.

### Warteschlange

- Ein Eintrag ist ein vollständiger Vorgang. Befehle, die zweimal gesendet werden müssen, können deshalb nicht unterbrochen werden.
- Werte werden mit den Makros des Moduls eingerichtet (Wert laden, speichern, wiederholen) statt in einzelnen Schritten.
- Schaltbefehle gehen vor Abfragen. Beim Dimmen zählt nur der letzte noch nicht gesendete Wert derselben Lampe.
- Fehler des Moduls werden zu Ausnahmen, unerwartete Meldungen zu Ereignissen.
- Nach einem Verbindungsabbruch wird kein alter Befehl wiederholt.

In OpenHAB wartet jeder Lampenbefehl 2 Sekunden, bevor der nächste gesendet wird. Künftig wartet die Warteschlange nur auf die Bestätigung des Moduls.

### Reaktionszeit

Diese Anforderungen gelten verbindlich und werden durch Tests geprüft:

- **Langsames DALI bremst nichts anderes.** Beim Warten auf eine Bestätigung ist die Modbus-Verbindung frei. Belegt wird sie immer nur für eine einzelne kurze Anfrage. Taster und andere Module werden also im gewohnten Takt weiter abgefragt.
- **Andere Abfragen bremsen DALI nicht.** Ein DALI-Befehl wartet höchstens auf die eine Modbus-Anfrage, die gerade läuft, nicht auf den ganzen Abfragezyklus.
- **Licht hat Vorrang.** Schaltbefehle überholen alle wartenden DALI-Abfragen und Einrichtungsbefehle. Sie warten höchstens auf den einen Vorgang, den das Modul gerade ausführt.
- **Die Bestätigung wird direkt gelesen**, nicht erst mit dem nächsten Abfragezyklus. Sonst würde jeder Befehl um bis zu einen Takt langsamer.

Eine Grenze setzt das Modul selbst: Während es ein langes Makro ausführt, zum Beispiel Lampen neu adressiert, nimmt es keine anderen Befehle an.

### Zustand der Lampen

Der Hub sendet von sich aus nichts an das DALI-Modul, auch keine Abfragen. Erst `dali.start()` sucht die Lampen und verfolgt ihren Zustand. So kann der Hub neben OpenHAB laufen, solange OpenHAB noch das Licht steuert.

Home Assistant braucht zu jeder Lampe den aktuellen Zustand, auch nach Gruppen- und Szenenbefehlen.

1. Beim Start werden Lampen, Helligkeiten, Dimmzeiten und Gruppen einmal gelesen. Die Szenen folgen im Hintergrund, weil das 16 Abfragen pro Lampe braucht. `await dali.wait_for_scenes()` wartet darauf. Lampen aus der Konfiguration bleiben auch dann erhalten, wenn sie nicht antworten.
2. Nach einem Befehl wird der erwartete Wert sofort gemeldet und nach der Dimmzeit durch eine Abfrage geprüft. Bei Gruppen und Szenen gilt das für alle betroffenen Lampen.
3. Im Hintergrund fragt der Hub jede Sekunde ab, welche Lampen an sind. Dafür genügen zwei Abfragen für alle 64 Adressen. Genauso geht es einmal pro Minute für Lampenausfall und Vorschaltgeräte. Außerdem wird pro Sekunde reihum die Helligkeit einer Lampe gelesen.

### Gruppen und Szenen speichern

- Vor jeder Änderung wird gelesen, was in der Lampe steht. Geschrieben wird nur, was sich unterscheidet, um den Speicher der Vorschaltgeräte zu schonen.
- Nach dem Schreiben wird nachgelesen und bis zu dreimal wiederholt. Damit fällt auch auf, wenn eine Lampe eine Einstellung verpasst hat.
- Macht eine Lampe nicht mit, werden die übrigen trotzdem geändert. Der Fehler nennt die betroffenen Lampen.
- Die Helligkeit einer Gruppe ist der Mittelwert der eingeschalteten Lampen.

### Einrichtung und Diagnose

- **Lampe (`lamp.setup`):** Mindest- und Höchsthelligkeit, Helligkeit nach einem Stromausfall und bei gestörtem DALI-Bus, Dimmzeit und Dimmgeschwindigkeit, genauer Status, Gerätetyp und Langadresse, Zurücksetzen. Geschrieben und nachgelesen wird wie bei Gruppen und Szenen.
- **Modul (`dali.setup`):** neue Lampen anlernen, bereits nummerierte Lampen suchen, Nummer ändern oder löschen, Lampen mit gleicher Nummer trennen, alle neu nummerieren, Version.
- **Bestätigung:** Was Nummern oder Einstellungen verlieren kann, verlangt `confirm=True`.
- **Nach einer Neunummerierung** werden die betroffenen Lampen neu gelesen, denn eine Nummer kann danach zu einer anderen Lampe gehören. Verschwundene Lampen bleiben als „nicht erreichbar“ erhalten.
- **Licht wartet:** Während das Modul Lampen blinken lässt, nimmt es keine Schaltbefehle an. Bei der Nummernvergabe ist das wahrscheinlich genauso.

Nicht als eigene Funktion gibt es: Szene aus der aktuellen Helligkeit per Makro `0x10` (dafür `scene.store_current()`), Abfragetakte (`0x11`, `0x15`), Sensoren (`0x13`, `0x14`, `0x16`), DALI/DSI-Umschaltung (`0x0E`), das Modul-Reset (`0x0F`, unklar, für welche Lampen es gilt) und gerätespezifische Befehle (`0x12`). Sie lassen sich mit `dali.bus.send(macro(...))` direkt senden.

## Vollständiger Funktionsumfang

| Bereich          | Funktionen                                                                                 | Handbuch                                                     |
| ---------------- | ------------------------------------------------------------------------------------------ | ------------------------------------------------------------ |
| Lampe und Gruppe | Helligkeit setzen, aus, heller, dunkler, Stufen, Höchst- und Mindestwert, Szene abrufen    | Direktwert, 0–8, 16–31                                       |
| Status           | Gesamtstatus, Lampenausfall, Vorschaltgerät, Version, Gerätetyp und weitere Einzelabfragen | 144–155                                                      |
| Werte lesen      | Helligkeit, Grenzwerte, Einschaltwert, Fehlerwert, Dimmzeit, Szenen, Gruppen, Langadresse  | 160–165, 176–196                                             |
| Werte einrichten | Szenen, Gruppen, Dimmzeit und -geschwindigkeit, Grenzwerte, Einschaltwert, Fehlerwert      | Makros `0x01`, `0x10`; 32–47, 64–127                         |
| Adressen         | alle neu, nur neue Lampen, löschen, ersetzen, Lampe blinken lassen                         | Makros `0x02`–`0x05`; 128                                    |
| Übersicht am Bus | vorhandene Lampen, Ausfälle, eingeschaltete Lampen                                         | Makros `0x06`–`0x0D`                                         |
| Modul            | DALI/DSI, Abfragetakt, Version, Netzwerkstatus, Zurücksetzen                               | Makros `0x0E`, `0x0F`, `0x11`–`0x17`, `0x24`; Steuerbit Init |
| Besondere Geräte | gerätespezifische Befehle                                                                  | Makro `0x12`; 224–255                                        |

Funktionen, die Adressen, Gruppen oder Szenen **löschen können** (Neuadressierung, Zurücksetzen), liegen nur unter `setup`, heißen eindeutig und verlangen eine ausdrückliche Bestätigung im Aufruf.

## Home Assistant

| In Home Assistant | In der Bibliothek | Bedeutung                                          |
| ----------------- | ----------------- | -------------------------------------------------- |
| Licht             | `dali.lamps[n]`   | an, aus, Helligkeit                                |
| Licht (Gruppe)    | `dali.groups[n]`  | ein Befehl für alle Lampen der Gruppe              |
| Szene             | `dali.scenes[n]`  | ein Befehl, alle Lampen starten gleichzeitig       |
| Diagnose          | Status            | Lampenausfall, Fehler am Vorschaltgerät            |
| Aktionen          | `setup`           | Lampe blinken lassen, neue Lampen suchen, Dimmzeit |

### Gruppen und Szenen anlegen

Home Assistant hat eigene Gruppen und Szenen. Sie funktionieren mit den DALI-Lampen ohne weiteres Zutun, auch gemischt mit anderen Geräten. Home Assistant steuert dabei aber jede Lampe einzeln an, und eine Integration kann sich in diese Dialoge nicht einklinken. Bei vielen Lampen kann das Licht deshalb sichtbar nacheinander angehen.

Echte DALI-Gruppen und -Szenen sind in den Vorschaltgeräten gespeichert und reagieren gleichzeitig. **Vorschlag:** Die Integration bekommt dafür eigene Einträge „Gruppe hinzufügen“ und „Szene hinzufügen“ in ihrem Menü. Home Assistant sieht dafür Untereinträge vor ([Config subentries](https://developers.home-assistant.io/docs/core/integration/config_flow)).

- **Gruppe:** Name und Lampen auswählen. Die Integration sucht eine freie Nummer, speichert die Zuordnung in den Lampen und legt ein Licht an.
- **Szene:** Licht wie gewünscht einstellen, Name und Lampen auswählen, speichern. Die Integration legt eine [Szene](https://developers.home-assistant.io/docs/core/entity/scene/) an.

Danach lassen sich beide wie jedes andere Licht und jede andere Szene benutzen, auch in Automationen. Die Grenze sind 16 Gruppen und 16 Szenen pro DALI-Modul. Wer mehr braucht oder andere Geräte einbeziehen will, nimmt die normalen Gruppen und Szenen von Home Assistant.

### Festlegungen

- **Helligkeit:** Prozent werden wie heute in OpenHAB gleichmäßig auf 0–254 verteilt. Die Vorschaltgeräte haben laut Handbuch schon eine Kennlinie, die an das Auge angepasst ist.
- **Dimmzeit:** Sie ist eine Einstellung der Lampe und wird nicht bei jedem Schalten neu geschrieben, um den Speicher der Vorschaltgeräte zu schonen. Übergangszeiten pro Befehl kommen vorerst nicht.
- **Wahrheit:** Gruppen und Szenen gelten so, wie sie in den Lampen gespeichert sind. Home Assistant speichert nur die Namen. Bei Abweichungen gibt es einen Hinweis statt einer stillen Änderung.

## Reihenfolge

1. **Protokoll:** Warteschlange, alle Befehle als Tabelle, simuliertes Modul mit Lampen, Gruppen und Szenen.
2. **Lampen:** suchen, schalten, Zustand verfolgen, Rückrufe.
3. **Gruppen und Szenen.**
4. **Einrichtung und Diagnose:** alle übrigen Funktionen.
5. **Test an der echten Anlage.**
6. **Home-Assistant-Integration** als eigenes Projekt. Sie liegt in `../home-assistant-wago750`. Geräte, Gruppen und Szenen sind umgesetzt, die Aktionen aus der Tabelle noch nicht.

## Ergebnisse am echten Modul

Am 25.12.2026 wurde zunächst nur abgefragt. 16 Lampen (Adressen 0 bis 15) haben geantwortet.

- **Makro-Abfragen** (zum Beispiel „welche Lampen sind an“) beantwortet das Modul gleich mit der Bestätigung. Eine eigene Meldung über Bit 1 gibt es dabei nicht.
- **Abfragen an eine Lampe** werden nach 40 bis 60 ms bestätigt. Die Antwort folgt etwa 10 bis 40 ms später mit gewechseltem Bit 1 und enthält das Adressbyte.
- **Antwortet keine Lampe**, wird nur bestätigt. Bit 1 bleibt gleich, im Datenbyte steht noch der alte Wert.
- **Dauer** einer Abfrage mit Antwort: im Mittel 99 ms, höchstens 162 ms. Der Start dauert 8 s, nach 43 s sind auch alle Szenen bekannt. Die Abfrage der Taster lief dabei im Mittel weiter alle 100 ms, höchstens lagen 143 ms dazwischen.
- **Ausgänge zurücklesen:** Der Buskoppler liefert bis zu 15 ms nach dem Schreiben noch die alten Werte. Das betrifft alle Ausgänge. Der Hub ignoriert zurückgelesene Werte deshalb 100 ms lang.
- **Schalten und Dimmen** wurden am 26.12.2026 mit Lampe 15 geprüft: 100 %, 50 %, aus und wieder ein mit der letzten Helligkeit. Das Modul bestätigt nach 60 bis 180 ms. Der Befehl „aus“ wirkt sofort, sonst dimmt die Lampe etwa 1 s lang mit ihrer gespeicherten Dimmzeit. Der Hub meldet dabei nur den Zielwert, keine Zwischenwerte.
- **Gruppen und Szenen** wurden am 26.12.2026 mit Lampe 15, Gruppe 5 und Szene 15 geprüft: speichern, schalten, abrufen und wieder löschen. Jede Einstellung war beim ersten Versuch gespeichert. Der wiederholte Befehl war 63 bis 75 ms nach dem ersten bestätigt, also innerhalb der erlaubten 100 ms. Szenenwerte speichert das Makro `0x01`, ohne die Lampe zu schalten. Das Speichern der Szene dauerte knapp 4 s, weil dabei alle Lampen geprüft werden und im Hintergrund noch die Szenen gelesen wurden.
- **Auslesen** aller Einstellungen und Statuswerte klappt bei allen 16 Lampen. Es sind LED-Geräte nach DALI 2.0. Die Langadressen folgen in Viererblöcken aufeinander (0–3, 4–7, 8–11, 12–15), vermutlich sind es also vier Geräte mit je vier Kanälen.
- **Blinken** (dreimal, Lampe 15) bestätigt das Modul erst am Ende, nach 2,9 s. Solange führt es nichts anderes aus. Danach steht die Lampe auf der kleinsten Helligkeit, `blink()` stellt die vorherige wieder her.
- **Dimmzeit** wurde mit dem Makro `0x01` auf 2 s und zurück auf 1 s gestellt. Beide Male war der erste Versuch gespeichert, und die Lampe dimmte passend dazu. Das Makro dauert etwa 0,15 s.

## Am echten Modul noch zu klären

Auch Abfragen sind geschriebene Befehle. OpenHAB darf dabei nicht gleichzeitig DALI-Befehle senden, sonst stören sich beide. Im Betrieb darf ebenfalls nur ein Programm DALI steuern.

- Gruppen und Szenen mit mehreren Lampen gleichzeitig.
- Grenzwerte, Zurücksetzen und die Nummernvergabe. Offen ist vor allem, wie lange die Nummernvergabe dauert.
- Für „Ersetze Kurzadresse“ (`0x04`) nennt das Handbuch wieder eine Adressform, die an sich Gruppen meint. Verwendet wird die Form für einzelne Lampen, das Ergebnis wird geprüft.
- Das Handbuch widerspricht sich bei der Lage der Parameter für `0x10` (Szene speichern) und `0x11` (Abfragetakt).
- Beim Zuordnen von Gruppen per Makro `0x01` nennt es eine Adressform, die an sich Gruppen meint. Deshalb werden dafür die normalen Befehle doppelt gesendet, was zuverlässig funktioniert hat.
