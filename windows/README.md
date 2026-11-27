# MagMate für Windows 1.1

MagMate Windows ist eine lokale Desktop-App für die Magazinverwaltung. Python ist in der **MagMate-Windows-1.1.exe** enthalten. Die Datenbank liegt unter **%LOCALAPPDATA%\MagMate\windows.sqlite3**.

## Start und Update

1. Die neue EXE aus dem [GitHub-Release](https://github.com/heinrichheinrichson-bit/MagMate/releases/tag/windows-v1.1.0) herunterladen.
2. Falls MagMate 1.0 bereits genutzt wird, unter **Datenbank sichern** eine Sicherung erstellen und die alte App schließen.
3. Die neue EXE starten. MagMate übernimmt alte Fachcodes und Bestände als Plätze im Bereich **Hauptlager**. Artikelcodes und bisherige Buchungen bleiben erhalten. Anschließend dieselbe Datenbank mit Version 1.1 verwenden.

Die portable EXE ist ein unsignierter Windows-Testbuild. Windows kann beim ersten Start einen Hinweis anzeigen. PC und Android verwenden eigene Datenbanken. Neue Windows-Lagerplätze und Umbuchungen sind lokal am PC gespeichert.

## Lagerplätze und Umbuchung in der Vorführung

Eine frische Installation enthält die **Arbeitsjacke · M** mit **10 Stück im Hauptlager** und **1 Stück am Ausgabeplatz A01 in Halle 2**.

1. **Lagerplätze** öffnen. Dort findest du Platz, Halle und Typ sowie die Artikel vor Ort. Mit **Neuer Lagerplatz** kannst du einen leeren Platz anlegen und sein QR-Etikett als PDF speichern.
2. Unter **Nachschub → Intern auffüllen** die Arbeitsjacke wählen. Mit Meldebestand 2 und Auffüllziel 4 schlägt MagMate 3 Stück vor.
3. **Auswahl umbuchen** öffnen und bestätigen. Die Plätze haben danach 7 und 4 Stück. Der Gesamtbestand bleibt bei 11 und der Buchungsverlauf zeigt Quelle und Ziel.

Bei aus Version 1.0 übernommenen Daten kannst du dein eigenes Beispiel anlegen. Erstelle einen Platz vom Typ **Ausgabeplatz**. Wähle im **Lager** eine Artikelvariante und nutze **Umbuchen**. Mit **Vorrat am Ausgabeplatz** stellst du ein, ab wann der Ausgabeplatz Nachschub braucht. Die Grenzwerte gelten für genau diese Variante an diesem Platz.

## Bestände und Nachschub

- **Entnahme**, **Zugang** und **Inventurkorrektur** gelten jeweils für den gewählten Platz. Der Gesamtbestand wird mitgeführt.
- **Intern auffüllen** zeigt den Bedarf bis zum lokalen Auffüllziel und die dafür verfügbare Menge im Hauptlager. Der Vorschlag wird nach jeder Buchung neu berechnet. Bei mehreren Quellfächern kannst du die Menge in mehreren Schritten umbuchen.
- **Lieferantennachschub** verwendet Meldebestand und Auffüllziel für den Gesamtbestand. Die App zeigt einen Vorschlag zum Bestellen.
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
