# MagMate für Windows 1.38

MagMate Windows ist eine lokale Desktop-App für die Magazinverwaltung. Python ist in der **MagMate-Windows-1.38.exe** enthalten. Die Datenbank liegt unter **%LOCALAPPDATA%\MagMate\windows.sqlite3**.

## Darstellung

Unter **Einstellungen** wechselst du zwischen **Hell** und **Dunkel**. Die Auswahl gilt für sämtliche Windows-Module und bleibt beim nächsten Start erhalten. Die Oberfläche ist auf Deutsch. Englisch ist als weitere Sprache vorgesehen.

## Start und Update

1. Die neue EXE aus dem [GitHub-Release](https://github.com/heinrichheinrichson-bit/MagMate/releases/tag/windows-v1.38.0) herunterladen.
2. Falls eine frühere MagMate-Version bereits genutzt wird, unter **Datenbank sichern** eine Sicherung erstellen und die alte App schließen.
3. Die neue EXE starten. Bestehende Lagerplätze, Bestände, QR-Codes und Buchungen bleiben erhalten. Beim direkten Update von 1.0 werden alte Fächer als Plätze im Hauptlager übernommen. Anschließend dieselbe Datenbank mit Version 1.38 verwenden.

Die portable EXE ist ein unsignierter Windows-Testbuild. Windows kann beim ersten Start einen Hinweis anzeigen. PC und Android verwenden eigene Datenbanken. Neue Windows-Lagerplätze und Umbuchungen sind lokal am PC gespeichert.

## Kontakte

Unter **Kontakte** kannst du nach Namen, Firmen, E-Mail-Adressen, Telefonnummern und Notizen suchen. Klicke auf eine Spaltenüberschrift, um die Liste zu sortieren. Für einen neuen Kontakt genügt der Name. Firma, E-Mail, Telefon und Notiz sind optional. Kontakte lassen sich bearbeiten oder nach Rückfrage löschen.

Wähle einen Eintrag und klicke unten auf die E-Mail-Adresse. Windows öffnet einen Entwurf in der für E-Mail-Links eingerichteten App. Über **E-Mail kopieren** oder **Telefon kopieren** übernimmst du die jeweilige Angabe in die Zwischenablage.

Beim ersten Start mit dieser Version erscheinen drei fiktive Musterkontakte mit reservierten Beispieldomains. Du kannst sie bearbeiten oder löschen. Kontakte liegen lokal in der MagMate-Datenbank und werden mitgesichert.

## Notizen & Ideen

Auf der **Übersicht** öffnet **Notizen & Ideen** deine lokale Sammlung. Über **Neuer Eintrag** genügt ein Titel. Längere Gedanken kannst du als Notiz ergänzen. Zuletzt bearbeitete Einträge stehen oben. Wähle einen Eintrag, um seinen Text zu lesen, oder öffne ihn per Doppelklick zum Bearbeiten. Einträge sind Teil der MagMate-Datensicherung.

## Rundgänge

Die **Übersicht** zeigt bei fälligen Rundgängen die Anzahl der Kontrollpunkte und betroffenen Räume. **Rundgänge öffnen** führt direkt zu **Heute**. Der Hinweis umfasst fällige und überfällige Einträge dieser Woche.

Die **Übersicht** zeigt die drei ältesten offenen Maßnahmen samt Ort und Meldedatum. Ein Klick öffnet den Eintrag. **Alle Maßnahmen** zeigt die vollständige Liste.

- **Heute** zeigt Räume mit fälligen Punkten dieser Woche oder offenen Maßnahmen. Klicke einen Raum an, um ihn direkt zu öffnen.
- **Wochenplan** zeigt geplante, fällige, überfällige und erledigte Prüftermine der gewählten Woche. Über **Raum öffnen** gelangst du zu allen Kontrollen am Ort.
- **Räume** zeigt eine sichtbare Liste nach Halle und erlaubt es, Orte anzulegen oder umzubenennen und Kontrollpunkte zu verschieben, zu bearbeiten oder zu deaktivieren. Die Haken bei den Wochentagen bestimmen den Rhythmus. Ohne Haken bleibt ein Punkt für Zusatzkontrollen verfügbar. Deaktivierte Punkte behalten ihren Verlauf.
- Speichere **In Ordnung** oder eine nötige Maßnahme direkt am Kontrollpunkt. Unter **Mehr …** findest du Notizen, weitere Ergebnisse und die Bearbeitung. Die letzte Schnellkontrolle kannst du im Raum rückgängig machen. Ein planmäßiger Termin kann ausdrücklich als erledigt markiert werden, auch vorzeitig. Eine Zusatzkontrolle lässt den Wochenplan bestehen. Über **Alle in Ordnung** kannst du einen ganzen Raum erfassen. Vorhandene offene Maßnahmen werden dadurch nicht geschlossen.
- **Maßnahmen** enthält Nachfüll-, Leerungs- und andere Meldungen. Im **Verlauf** bleiben Kontrollen sowie der Erledigungsstatus daraus entstandener Maßnahmen sichtbar.

Bei leerer Raumliste lädt **Beispiele laden** bearbeitbare Muster für Halle 31, 34 und 79. Seife und Papier haben beispielhafte Prüftage. Spezialabfälle sind ohne Prüftage hinterlegt. Trage dafür die betrieblich festgelegten Intervalle ein.

Unter **Raum verwalten → Raum löschen** oder am Kontrollpunkt unter **Mehr … → Kontrollpunkt löschen** kannst du Einträge dauerhaft entfernen. Die Rückfrage zeigt, wie viele zugehörige Kontrollen und Maßnahmen mitgelöscht werden.

## Abfallmanagement

Die **Übersicht** der zentralen Müllinsel zeigt die nächsten Abholungen innerhalb von 90 Tagen und den noch offenen Ersatzbedarf.

- Unter **Abholtermine → Neue Abholung** legst du Abfallart, Datum, Uhrzeit und bei Bedarf eine Wiederholung fest. Die Abholung erscheint im Kalender. Änderungen oder Löschungen greifen an beiden Stellen. Bei Serien gelten Änderungen für die ganze Serie.
- Unter **Ersatzbedarf → Defekten Behälter vormerken** trägst du Typ und benötigte Stückzahl ein. Die Statusfolge lautet **Offen → Bestellt → Erledigt**. Der Status dokumentiert deine Anforderung.


**Abfallmanagement → Standortbehälter → Abfallarten** verwaltet die Auswahl, etwa Papier, Kunststoff und Restmüll. Im Rundgang kannst du diese Vorschläge direkt unter **Kontrollpunkt** wählen oder einen eigenen Namen eingeben. Die Auswahl einer Abfallart stellt den Kontrolltyp auf **Behälter**. Eine konkret benannte Variante wie **Papier · neben der Tür** kann dieselbe Abfallart verwenden.

Unter **Neuer Behälter** wählst du die Abfallart und einen bestehenden Raum oder Standort. Der Behälter ist sofort auch im Rundgang sichtbar. Eine über den Rundgang gemeldete **Leerung nötig** erscheint als offene Maßnahme beim Behälter. Vorhandene Behälter mit einem Namen, der einer Abfallart entspricht, erscheinen direkt in der Übersicht.

Unter **Standortbehälter** grenzt der Filter **Abfallart** die Liste ein. Ein Klick auf eine Spaltenüberschrift sortiert nach Standort, Behältername, Abfallart oder Status. Ein zweiter Klick kehrt die Reihenfolge um.

## Kalender

Wechsle oben zwischen **Monat**, **Woche** und **Tag**. Die Auswahl des Tages bleibt dabei erhalten. Vorwärts und zurück springen jeweils um den gewählten Zeitraum. **Heute** setzt die Auswahl auf den aktuellen Tag. Wochenenden und das heutige Datum sind separat markiert. In allen drei Ansichten bleibt rechts die Agenda. Links wechseln Monatsraster, Wochenliste und Tagesablauf mit Uhrzeiten. Abholungen sind als solche gekennzeichnet.

Über **Neuer Termin** trägst du Titel und Datum ein. Uhrzeit und Notiz sind optional. Ohne Uhrzeit gilt der Termin als ganztägig. Klicke einen Termin in der Agenda an, um ihn zu bearbeiten oder nach Rückfrage zu löschen. Termine werden lokal in der Windows-Datenbank gespeichert und sind in der Datensicherung enthalten.

Auf der **Übersicht** stehen die Termine von heute, morgen und den restlichen Tagen bis Sonntag. Am Sonntag ist auch der kommende Montag als **Morgen** sichtbar. Ein Doppelklick auf einen Termin öffnet ihn im Kalender.

Für Serientermine wählst du im Terminformular **Wiederholung**. Das Datum bestimmt den ersten oder frühestmöglichen Termin. Die Vorschau zeigt die Regel in Worten. Beispiele:

- **Wöchentlich am selben Wochentag** mit einem Montag für die Abholung der Arbeitskleidung.
- **Monatlich am selben Kalendertag** für den 15. jedes Monats.
- **Monatlich: gleicher Wochentag (1.–5.)** mit einem ersten Freitag für jeden ersten Freitag im Monat.
- **Monatlich: letzter gleicher Wochentag** mit einem Montag für jeden letzten Montag im Monat.
- **Jährlich am selben Datum** mit dem 28. Februar.

Fehlt ein Kalendertag oder der gewählte fünfte Wochentag in einem Monat, entfällt der Termin für diesen Monat. Änderungen und Löschungen an einem Serientermin gelten für die ganze Serie.

## Lagerplätze ohne feste Fachnummern

Unter **Lagerplätze → Neuer Lagerplatz** kannst du einen ganzen Ausgaberaum, einen Kasten, ein Regal oder einen anderen Lagerort anlegen. Gib als Bezeichnung ein, was ihr tatsächlich verwendet, etwa **Linker Kasten (bei der Tür)**. Halle oder Bereich sind optional. Die Rolle beschreibt, ob der Ort zum Hauptlager oder zur Ausgabe gehört.

Für alltägliche Buchungen genügt die Bezeichnung. Ein Etikett kannst du bei Bedarf später exportieren. MagMate vergibt die Kennung dafür selbst und hält sie beim Umbenennen stabil. Vorhandene Lagerorte und Etiketten funktionieren weiter. In der Inhaltsliste stehen **Artikel / Variante** und **Menge hier**.

## Lagerübersicht

**Lager** zeigt jede Variante an jedem zugeordneten Lagerort in einer eigenen Zeile. **Menge hier** gilt für den Lagerort in derselben Zeile. **Gesamt** zeigt die Summe über alle Lagerorte und steht einmal pro Variante in ihrer ersten sichtbaren Zeile. Das gilt auch beim Suchen und Sortieren. **Status** gilt für die Variante insgesamt.

Klicke eine Spaltenüberschrift zum Sortieren an. Die ausgewählte Lagerortzeile zeigt unten Lagerort und Menge. **Entnahme** und **Zugang** öffnen dort die Buchung für diesen Platz. Über **Artikeldetails**, Doppelklick oder Enter öffnest du Bestand, Buchungsaktionen und QR-Codes zur gewählten Variante.

Zum Ausprobieren lege **MagMate-Demo-starten.cmd** neben **MagMate-Windows-1.38.exe** und öffne die CMD-Datei. Sie startet eine getrennte lokale Demo mit eigenen Daten. Unter **Lager** zeigen Arbeitshose 52, Arbeitsjacke M und Sicherheitsschuh 42 jeweils Bestand im Hauptlager und an der Ausgabe A01 in Halle 2.

- **In Ordnung** zeigt Varianten ohne aktuellen Bestellbedarf und offene Bestellung.
- **Bestellt** bedeutet, dass Ware unterwegs ist und zurzeit keine zusätzliche Bestellung vorgeschlagen wird.
- **Bestellen** weist auf zusätzlichen Nachschubbedarf hin. Bereits unterwegs befindliche Mengen werden dabei mitgerechnet.

## Besorgungsliste

1. **Besorgungsliste → Erfassen** öffnen. Kürzel oder Name, Kategorie, Modell und Größe wählen. Die Menge startet bei 1, die Notiz ist optional. **Hinzufügen** speichert den Wunsch ohne Lagerplatz. Das Kürzel bleibt für weitere Wünsche derselben Person stehen. Direkt unter **Für wen?** kannst du über **Artikel suchen** nach Begriffen wie `Schuh 44` oder einem Artikelcode suchen. Wähle einen Treffer über die Auswahlliste. Bei genau einem Treffer reicht Enter.
2. Eine Anfrage auswählen. Unter der Liste zeigt MagMate die aktuellen Bestände je Halle und Lagerplatz. Wenn du die Ware direkt übergibst, klicke **Sofort ausgeben** und bestätige Platz und Menge. Die Ausgabe wird dann direkt gebucht.
3. Unter **Holgang planen** fasst MagMate den noch ungeplanten Bedarf je Variante zusammen. MagMate zeigt je Fach die frei planbare Menge und trägt einen passenden Vorschlag ein. Klicke beim gewünschten Fach direkt **Auf die Holliste**. Wenn du nur einen Teil dort holen willst, ändere die Zahl vorher in derselben Zeile.
4. **Holansicht** zeigt die gewählten Stopps nach Halle und Fach. Die **Holliste als PDF** enthält keine Namen oder Notizen. **Geholte Menge buchen** ändert den Bestand erst beim Holen und legt die Menge für die zuerst erfassten Anfragen bereit. Eine nicht geholte Teilmenge bleibt offen.
5. Zurück unter **Erfassen** bei der Übergabe **Ausgabe bestätigen** klicken. Der Bestand wurde beim Holen schon gebucht. Mehrere bereite Zeilen kannst du mit den Kästchen oder der Leertaste markieren und gemeinsam ausgeben. Dabei wird je Zeile die gesamte bereite Menge bestätigt. Für eine Teilausgabe ohne Häkchen die einzelne Zeile öffnen. Bereitgelegte Mengen kannst du auch an ihre ursprünglichen Plätze zurückbuchen.

Unter **Holansicht → Planung aufheben** kannst du einen Stopp wieder aus der Planung nehmen. Die dazugehörigen Wünsche bleiben offen. Beim Update von 1.5 werden bisherige offene Holplätze als bestehende Planung übernommen. Erfasste, bereitgelegte und ausgegebene Mengen bleiben erhalten.

## Erstausstattung

Öffne **Besorgungsliste → Erstausstattung**, gib das Kürzel oder den Namen ein und wähle den Arbeitsplatz. MagMate übernimmt alle Artikel aus dem gewählten Arbeitsplatzprofil in den Vorschlag, einschließlich der Einträge mit Tragepflicht. Die Kennzeichnung steht direkt am Artikel und bleibt als Notiz in der Besorgungsliste sichtbar.

Wähle die Größen und passe bei Bedarf die mit 1 vorbelegten Mengen an. **Alles zur Besorgungsliste** erfasst die Ausstattung gemeinsam. Sie bleibt bis zur Ausgabe oder Holplanung offen. Beim Erfassen wird noch kein Lagerbestand gebucht. Die Musterprofile sind als fiktive Beispiele gekennzeichnet.

## Arbeitsplatzprofile

1. **Arbeitsplatzprofile → Neuer Arbeitsplatz** öffnen. Einen Namen eingeben. Eine Halle oder ein Bereich ist optional.
2. Den Arbeitsplatz auswählen und **Artikel zuordnen** wählen. Ein Artikelmodell aus dem Lager wählen und **Ausgabe**, **Tragepflicht** oder beide Optionen aktivieren.
3. Über **Varianten im Lager** gelangst du zu den vorhandenen Größen und Ausführungen des Modells. Bestand und Ausgabe werden wie gewohnt im Lager gebucht.

Profile und Zuordnungen lassen sich bearbeiten und entfernen. Beim ersten Start mit Version 1.4 werden zwei als fiktiv gekennzeichnete Musterprofile angelegt. Sie dienen zur Vorführung und enthalten keine verbindlichen PSA-Vorgaben.

## Geführte Inventur

1. **Inventur** öffnen und einen Lagerplatz auswählen. Alternativ unter **Lagerplätze** den Platz markieren und **Inventur** wählen.
2. Eine Zeile auswählen und die gezählte Menge eingeben. **Enter** wechselt zur nächsten Zeile. Ein leeres Feld gilt als ungezählt. **0** bedeutet, dass gezählt wurde und nichts vorhanden ist.
3. **Abweichungen prüfen** öffnen. Erst **Inventur abschließen** bucht die Abweichungen gemeinsam. Ungezählte Artikel behalten ihren Bestand.

Wurde seit dem Laden am selben Platz eine der gezählten Varianten bewegt, lässt sich der Durchgang zunächst nicht abschließen. Schließe die Vorschau und wähle **Liste laden / aktualisieren**. MagMate markiert die veränderte Zeile als **Neu zählen** und behält die anderen Eingaben. Bis zum Abschluss bleiben die Eingaben für den geöffneten App-Durchgang erhalten. Beim Schließen der App wird der Entwurf verworfen.

## Bestellungen und Wareneingänge

1. Unter **Nachschub** zeigt MagMate **Auf Lager**, **Bestellt, noch offen** und den **Bestellvorschlag**. Sinkt der Gesamtbestand einschließlich offener Mengen auf oder unter den Wert bei **Nachbestellen ab**, schlägt MagMate die Differenz zum Auffüllziel vor.
2. Sobald eine Bestellung aufgegeben wurde, die Variante markieren und **Bestellposition erfassen** wählen. Lieferant, Menge und optional eine Bestellreferenz eingeben. Jede Position gehört zu einer Artikelvariante. Mehrere Positionen derselben Bestellung können dieselbe Referenz verwenden.
3. Unter **Bestellungen** die Position auswählen und **Wareneingang buchen** öffnen. Zielplatz im Hauptlager und tatsächlich gelieferte Menge eingeben. Eine Teillieferung erhöht den Bestand nur um die erhaltene Menge. Der Rest bleibt unterwegs.
4. Haben mehrere offene Positionen denselben Lieferanten und dieselbe Bestellreferenz, erscheint **Lieferung buchen**. Trage die tatsächlich gelieferten Mengen und bei Bedarf unterschiedliche Zielplätze ein. Leere Felder bleiben offen.
5. Falls eine Restmenge ausfällt, **Rest stornieren** wählen. Bereits gebuchte Lieferungen bleiben im Lager. In **Alle Positionen** sind auch gelieferte und stornierte Positionen sichtbar.

Beispiel frische Demo: Der Sicherheitsschuh in Größe 44 startet mit 2 Paar. Bei **Nachbestellen ab** 4 und Auffüllziel 12 schlägt MagMate 10 Paar vor. Werden 10 bestellt und 2 geliefert, zeigt die App 4 auf Lager und 8 unterwegs. Fallen die 8 aus und werden storniert, erscheinen sie wieder als Vorschlag.

## Bestellungen im Überblick

Die Liste zeigt Bestelldatum, Artikel, Lieferant, Referenz, bestellte und noch offene Menge sowie den Status. Standardmäßig stehen die neuesten offenen Positionen oben. Per Klick auf eine Spaltenüberschrift sortierst du, ein weiterer Klick kehrt die Reihenfolge um. Mit **Alle Positionen** findest du auch gelieferte und stornierte Positionen. Die Suche findet Artikel, Artikelcodes, Lieferanten, Referenzen und Status.

Beim Erfassen einer Einzel- oder Sammelbestellung ist heute vorausgefüllt. Wenn du eine frühere Bestellung nachträgst, kannst du das tatsächliche Bestelldatum eintragen.

Im **Nachschub** kannst du nach Bestellbedarf oder Ware unterwegs filtern und die Spalten sortieren. **Auf Lager** zeigt den Bestand an allen Lagerorten. **Bestellt, noch offen** ist die noch nicht gelieferte Menge. **Bestellvorschlag** ist die zusätzlich empfohlene Bestellmenge.

## Bestellungen per Freitext

Unter **Nachschub → Freitext erfassen** oder **Bestellungen → Freitext erfassen** gibst du Bezeichnung, Lieferant und Menge ein. Größe und Ausführung kannst du direkt in die Bezeichnung schreiben. Bestelldatum und Referenz funktionieren wie bei Lagerartikeln. Die Position ist in derselben Bestellliste sichtbar und kann auch bei Teillieferung oder Stornierung weiterverfolgt werden.

Bei **Lieferung erfassen** wird die gelieferte Menge zur Bestellposition vermerkt. Freitextpositionen haben keinen Lagerbestand. Teile aus Freitext und Lagerartikeln mit derselben Referenz und demselben Lieferanten lassen sich gemeinsam als Lieferung erfassen.

Im **Nachschub** findest du unter **Manuelle Bestellung** die beiden Schaltflächen **Lagerartikel erfassen** und **Freitext erfassen**. Bei der ersten stehen alle aktiven Varianten zur Auswahl, auch wenn für sie kein Bestellvorschlag angezeigt wird. Beide Wege stehen auch bei einer leeren Nachschubliste zur Verfügung.

## Sammelbestellung im Nachschub

Öffne **Nachschub → Sammelbestellung**. Hake die Varianten an, die du beim selben Lieferanten bestellt hast. Die Vorschlagsmengen sind vorausgefüllt und können angepasst werden. Die Auswahl zeigt die Bestellvorschläge aus der aktuellen Suche und Kategorie.

Gib den Lieferanten einmal ein und klicke **Bestellung erfassen**. Ohne eigene Referenz vergibt MagMate bei mehreren Positionen eine gemeinsame Referenz. Die Positionen stehen danach unter **Bestellungen**. Bei einer gemeinsamen Lieferung kannst du dort **Lieferung buchen** verwenden. Falls du bei mehreren Lieferanten bestellst, erfasse je Lieferant eine Sammelbestellung.

## Lagerplätze und Umbuchung in der Vorführung

Eine frische Installation enthält die **Arbeitsjacke · M** mit **10 Stück im Hauptlager** und **1 Stück am Ausgabeplatz A01 in Halle 2**.

1. **Lagerplätze** öffnen. Dort findest du Platz, Halle und Typ sowie die Artikel vor Ort. Mit **Neuer Lagerplatz** kannst du einen leeren Platz anlegen und sein QR-Etikett als PDF speichern.
2. Unter **Nachschub → Intern auffüllen** die Arbeitsjacke wählen. Mit **Auffüllen ab** 2 und Auffüllziel 4 schlägt MagMate 3 Stück vor.
3. **Auswahl umbuchen** öffnen und bestätigen. Die Plätze haben danach 7 und 4 Stück. Der Gesamtbestand bleibt bei 11 und der Buchungsverlauf zeigt Quelle und Ziel.

Bei aus Version 1.0 übernommenen Daten kannst du dein eigenes Beispiel anlegen. Erstelle einen Platz vom Typ **Ausgabeplatz**. Wähle im **Lager** eine Artikelvariante und nutze **Umbuchen**. Mit **Vorrat am Ausgabeplatz** stellst du ein, ab wann der Ausgabeplatz Nachschub braucht. Die Grenzwerte gelten für genau diese Variante an diesem Platz.

## Bestände und Nachschub

Unter **Lager → Artikeldetails → Bearbeiten** stellst du **Nachbestellen ab** und **Auffüllziel** je Variante ein. Für den Bestellvorschlag zählen der Lagerbestand und die noch offenen Bestellmengen. Unter **Vorrat am Ausgabeplatz** stellst du **Auffüllen ab** und **Auffüllziel** je Platz ein. Für den internen Vorschlag zählt der Bestand an diesem Platz.

- **Entnahme**, **Zugang** und **Inventurkorrektur** gelten jeweils für den gewählten Platz. Der Gesamtbestand wird mitgeführt.
- **Intern auffüllen** zeigt den Bedarf bis zum lokalen Auffüllziel und die dafür verfügbare Menge im Hauptlager. Der Vorschlag wird nach jeder Buchung neu berechnet. Bei mehreren Quellfächern kannst du die Menge in mehreren Schritten umbuchen.
- **Lieferantennachschub** berücksichtigt den Gesamtbestand und die noch offenen Bestellmengen. Der **Nachschub am Ausgabeplatz** richtet sich nach der Menge, die tatsächlich vor Ort verfügbar ist.
- **Neuer Artikel** unterstützt neue Kategorien und mehrere kommagetrennte Varianten. Beim Anlegen kannst du einen vorhandenen Lagerplatz wählen oder einen Namen für einen neuen Lagerplatz eingeben. Der neue Platz wird zunächst dem Hauptlager zugeordnet. Halle und Rolle kannst du unter **Lagerplätze** bearbeiten.
- **Archivieren** blendet eine Variante aus der aktiven Auswahl aus. Der Buchungsverlauf bleibt sichtbar. Über **Archiv anzeigen** kannst du sie reaktivieren.
- **QR-Etiketten** exportiert Fach- und Artikelcodes als A4-PDF. Die Artikelcodes bleiben bei Umbuchungen gleich.
- **Datenbank sichern** erstellt eine SQLite-Kopie. Zum Wiederherstellen MagMate schließen, den laufenden Datenstand separat sichern und die Sicherung unter **windows.sqlite3** in den Datenordner legen.

**Strg+F** fokussiert die Lagersuche. **Strg+N** öffnet das Formular für einen neuen Artikel.

## Aus dem Quellcode starten

Im Ordner **windows** mit Python 3.14 und Tkinter:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Mit installiertem PyInstaller lässt sich die portable EXE mit **build.ps1** erzeugen. Die EXE liegt unter **.magmate-build/dist**. Über die Umgebungsvariable **MAGMATE_DATA_DIR** kannst du eine getrennte Testdatenbank anlegen.
