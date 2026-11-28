# MagMate für Windows 1.5

MagMate Windows ist eine lokale Desktop-App für die Magazinverwaltung. Python ist in der **MagMate-Windows-1.5.exe** enthalten. Die Datenbank liegt unter **%LOCALAPPDATA%\MagMate\windows.sqlite3**.

## Start und Update

1. Die neue EXE aus dem [GitHub-Release](https://github.com/heinrichheinrichson-bit/MagMate/releases/tag/windows-v1.5.0) herunterladen.
2. Falls eine frühere MagMate-Version bereits genutzt wird, unter **Datenbank sichern** eine Sicherung erstellen und die alte App schließen.
3. Die neue EXE starten. Bestehende Lagerplätze, Bestände, QR-Codes und Buchungen bleiben erhalten. Beim direkten Update von 1.0 werden alte Fächer als Plätze im Hauptlager übernommen. Anschließend dieselbe Datenbank mit Version 1.5 verwenden.

Die portable EXE ist ein unsignierter Windows-Testbuild. Windows kann beim ersten Start einen Hinweis anzeigen. PC und Android verwenden eigene Datenbanken. Neue Windows-Lagerplätze und Umbuchungen sind lokal am PC gespeichert.

## Besorgungsliste

1. Unter **Besorgungsliste → Neue Anfrage** ein Kürzel oder einen Namen, Artikel und Größe, Menge und Holplatz eingeben. Eine Notiz ist optional.
2. **Holansicht** öffnen. MagMate fasst offene Mengen je Artikelvariante und Lagerplatz zusammen. Über **Holliste als PDF** kannst du die Liste ohne Namen ausdrucken.
3. **Geholte Menge buchen** zieht die tatsächlich geholte Menge vom gewählten Lagerplatz ab und markiert sie als **Bereit**. Bei einer Teilmenge werden die zuerst erfassten Anfragen zuerst bedient. Fehlende Stücke bleiben offen.
4. Unter **Anfragen** stehen die Mengen pro Person. **Ausgabe bestätigen** setzt die übergebene Menge auf **Ausgegeben**. Dieselbe Menge wird dabei nicht erneut vom Lager abgezogen.

Bei einem Engpass hilft **Holplatz ändern**, solange für die Anfrage keine Menge mehr bereitliegt. Über **Offen streichen** kannst du eine offene Menge absagen. **Zurück ins Lager** bucht bereitgelegte Stücke wieder am ursprünglichen Platz ein. Abgeschlossene Anfragen sind über **Erledigte anzeigen** erreichbar.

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

1. Unter **Nachschub** zeigt MagMate den Gesamtbestand, die Menge **Unterwegs** und den zusätzlichen Vorschlag unter **Bestellen**. Sinkt der Gesamtbestand einschließlich offener Mengen auf oder unter den Meldebestand, schlägt MagMate die Differenz zum Auffüllziel vor.
2. Sobald eine Bestellung aufgegeben wurde, die Variante markieren und **Bestellposition erfassen** wählen. Lieferant, Menge und optional eine Bestellreferenz eingeben. Jede Position gehört zu einer Artikelvariante. Mehrere Positionen derselben Bestellung können dieselbe Referenz verwenden.
3. Unter **Bestellungen** die Position auswählen und **Wareneingang buchen** öffnen. Zielplatz im Hauptlager und tatsächlich gelieferte Menge eingeben. Eine Teillieferung erhöht den Bestand nur um die erhaltene Menge. Der Rest bleibt unterwegs.
4. Falls eine Restmenge ausfällt, **Rest stornieren** wählen. Bereits gebuchte Lieferungen bleiben im Lager. In **Alle Positionen** sind auch gelieferte und stornierte Positionen sichtbar.

Beispiel frische Demo: Der Sicherheitsschuh in Größe 44 startet mit 2 Paar. Bei Meldebestand 4 und Auffüllziel 12 schlägt MagMate 10 Paar vor. Werden 10 bestellt und 2 geliefert, zeigt die App 4 auf Lager und 8 unterwegs. Fallen die 8 aus und werden storniert, erscheinen sie wieder als Vorschlag.

## Lagerplätze und Umbuchung in der Vorführung

Eine frische Installation enthält die **Arbeitsjacke · M** mit **10 Stück im Hauptlager** und **1 Stück am Ausgabeplatz A01 in Halle 2**.

1. **Lagerplätze** öffnen. Dort findest du Platz, Halle und Typ sowie die Artikel vor Ort. Mit **Neuer Lagerplatz** kannst du einen leeren Platz anlegen und sein QR-Etikett als PDF speichern.
2. Unter **Nachschub → Intern auffüllen** die Arbeitsjacke wählen. Mit Meldebestand 2 und Auffüllziel 4 schlägt MagMate 3 Stück vor.
3. **Auswahl umbuchen** öffnen und bestätigen. Die Plätze haben danach 7 und 4 Stück. Der Gesamtbestand bleibt bei 11 und der Buchungsverlauf zeigt Quelle und Ziel.

Bei aus Version 1.0 übernommenen Daten kannst du dein eigenes Beispiel anlegen. Erstelle einen Platz vom Typ **Ausgabeplatz**. Wähle im **Lager** eine Artikelvariante und nutze **Umbuchen**. Mit **Vorrat am Ausgabeplatz** stellst du ein, ab wann der Ausgabeplatz Nachschub braucht. Die Grenzwerte gelten für genau diese Variante an diesem Platz.

## Bestände und Nachschub

- **Entnahme**, **Zugang** und **Inventurkorrektur** gelten jeweils für den gewählten Platz. Der Gesamtbestand wird mitgeführt.
- **Intern auffüllen** zeigt den Bedarf bis zum lokalen Auffüllziel und die dafür verfügbare Menge im Hauptlager. Der Vorschlag wird nach jeder Buchung neu berechnet. Bei mehreren Quellfächern kannst du die Menge in mehreren Schritten umbuchen.
- **Lieferantennachschub** berücksichtigt den Gesamtbestand und die noch offenen Bestellmengen. Der **Nachschub am Ausgabeplatz** richtet sich nach der Menge, die tatsächlich vor Ort verfügbar ist.
- **Neuer Artikel** unterstützt neue Kategorien und mehrere kommagetrennte Varianten. Beim Anlegen kannst du einen vorhandenen Lagerplatz wählen oder einen neuen Fachcode eingeben. Ein so neu erstelltes Fach wird zunächst dem Hauptlager zugeordnet. Halle und Typ kannst du unter **Lagerplätze** bearbeiten.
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
