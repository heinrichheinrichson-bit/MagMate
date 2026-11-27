# MagMate für Windows

MagMate Windows ist eine lokale Desktop-App für die Magazinverwaltung. Die Version 1.0 enthält einen fiktiven Demobestand und speichert Änderungen in SQLite.

## Start

1. **MagMate-Windows.exe** aus dem GitHub-Release herunterladen.
2. Die Datei per Doppelklick starten. Python ist in der EXE enthalten.
3. Die erste Ausführung legt die Datenbank unter **%LOCALAPPDATA%\MagMate\windows.sqlite3** an.

Die EXE ist ein unsignierter Windows-Testbuild. Windows kann beim ersten Start einen Hinweis anzeigen. Die App arbeitet lokal. PC und Android verwenden eigene Datenbanken. Die Demovarianten haben auf beiden Geräten dieselben QR-Codes.

## Erster Rundgang

- **Lager** öffnen und nach **44** suchen. Einen Artikel auswählen. Rechts stehen Lagerbestand, Meldebestand, Auffüllziel und die Buchungsaktionen.
- **Neuer Artikel** legt ein neues Modell an. Unter **Kategorie** kann ein vorhandener oder neuer Begriff eingegeben werden. Mehrere Größen lassen sich in einem Schritt als kommagetrennte Liste eingeben. Der Anfangsbestand und die Grenzwerte gelten zunächst je Variante.
- **Variante hinzufügen** am Artikel öffnet die Eingabe für weitere Größen oder Ausführungen. Mit **Bearbeiten** lassen sich Fach und Bestandsgrenzen je Variante anpassen. Artikelname und Kategorie gelten für alle Varianten des Artikels.
- **Entnahme**, **Zugang** und **Inventurkorrektur** schreiben den Bestand und den Verlauf gemeinsam. Die Inventurkorrektur nimmt den gezählten Bestand und verlangt einen Grund.
- **Nachschub** zeigt jede aktive Variante ab Erreichen ihres Meldebestands. Der Vorschlag ist die Differenz zum Auffüllziel.
- **QR-Etiketten** speichert ein A4-PDF mit den aktiven Fach- und Artikelcodes. Über die Detailansicht geht das auch für eine einzelne Variante. Neue PC-Varianten können in der jeweiligen lokalen Datenbank verwendet werden. Die Android-App erhält sie erst mit einem künftigen Datenaustausch.
- **Archivieren** blendet eine Variante aus der aktiven Auswahl aus. Die Buchungen bleiben im Verlauf. Über **Archiv anzeigen** kannst du sie später reaktivieren.
- **Datenbank sichern** schreibt eine SQLite-Kopie an einen frei wählbaren Ort. Zum Wiederherstellen MagMate schließen, den laufenden Stand separat sichern und die Sicherungsdatei als **windows.sqlite3** im oben genannten Ordner ablegen.

**Strg+F** fokussiert die Lagersuche. **Strg+N** öffnet das Formular für einen neuen Artikel.

## Aus dem Quellcode starten

Im Ordner **windows** mit Python 3.14 und Tkinter:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Mit PyInstaller lässt sich die portable EXE aus dem Ordner **windows** erzeugen. In der aktivierten Python-Umgebung PyInstaller installieren und **build.ps1** ausführen. Die EXE liegt unter **.magmate-build/dist**.

Mit der Umgebungsvariable **MAGMATE_DATA_DIR** kann eine separate Test- oder Demo-Datenbank angelegt werden.
