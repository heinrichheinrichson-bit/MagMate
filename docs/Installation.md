# MagMate für Android 1.3

MagMate ist eine native Android-Demo für das Galaxy S22 und andere Geräte ab Android 11. Eine vorhandene MagMate-Testversion kannst du direkt aktualisieren. Die gespeicherten Daten bleiben erhalten. Python und SQLite sind in der App enthalten. Die App speichert alles auf dem Handy und kann im Flugmodus verwendet werden.

## Auf dem Galaxy S22 installieren

1. **MagMate-S22-1.3.apk** herunterladen oder per USB ins Verzeichnis **Download** auf dem Handy kopieren.
2. In **Eigene Dateien → Downloads** auf die APK tippen. Falls Android nachfragt, die Installation für **Eigene Dateien** erlauben und bestätigen. Hinweise zu Samsungs **Automatischer Sperre** stehen in der Gerätehilfe. [Samsung-Installationshilfe](https://www.samsung.com/us/support/troubleshoot/TSG10001914/)
3. **MagMate** über das App-Symbol öffnen. Beim ersten Einsatz von **QR-Kamera öffnen** den Kamerazugriff zulassen.

## Besorgungsliste

Öffne **Übersicht → Besorgungsliste → Anfragen erfassen**. Gib Name oder Kürzel ein und tippe beispielsweise **Hosen → Arbeitshose → 52**. Prüfe die Menge, ergänze bei Bedarf eine Notiz und tippe **Hinzufügen**. Für weitere Artikel bleibt die Person ausgewählt. **Person wechseln** beginnt eine Erfassung für jemand anderen.

Unter **Zur Besorgungsliste** siehst du die gespeicherten Anfragen und kannst sie bei Bedarf entfernen. Die Erfassung lässt den Lagerbestand unverändert und funktioniert offline. Die Android-Anfragen liegen lokal auf dem Handy, getrennt von Windows.

## Erstausstattung

Unter **Besorgungsliste → Erstausstattung** wählst du ein fiktives Arbeitsplatzprofil. Gib Name oder Kürzel an, wähle Größen und passe Mengen an. Entferne den Haken bei Artikeln, die schon vorhanden sind. **Hinzufügen** speichert alle ausgewählten Positionen gemeinsam in der lokalen Besorgungsliste.

## Kurzer Test

- Am PC die mitgelieferten **QR-Testetiketten** anzeigen oder drucken. In der App findest du die Etiketten unter **Lager → QR-Testetiketten drucken**. Dort kannst du über den Android-Druckdialog auch **Als PDF speichern** wählen.
- Auf dem Handy **Entnahme → QR-Kamera öffnen** wählen und **FACH-B-04** scannen. Unter den sieben Schuhgrößen **Sicherheitsschuh · 44** auswählen, Menge **1** und **Buchen**. Auf dem frischen Demodatenstand sinkt der Bestand von 2 auf 1.
- Danach **Auffüllen → QR-Kamera öffnen** wählen und **ART-03-05** scannen. Größe 44 ist bereits ausgewählt. Mit Menge **3** steigt der Bestand auf 4. Das ist der Meldebestand. MagMate meldet weiterhin Nachschub und schlägt 8 Paar bis zum Auffüllziel von 12 vor. Nach einem weiteren Paar liegt der Bestand bei 5 und der Hinweis entfällt.
- Die Codes können in beiden Dialogen auch eingetippt werden. Alternativ unter **Artikelvariante** direkt auswählen.
- **Kalender** und **Mehr → Kontaktbuch** unterstützen Anlegen, Bearbeiten und Löschen. **Arbeit** enthält Rundgänge mit Checklisten und die Arbeitsplanung mit einmaligen oder wiederkehrenden Aufgaben.
- **Mehr → Arbeitsplatzprofile** zeigt fiktive Beispiele für Ausgabe und Tragepflicht. Sie enthalten keine verbindlichen PSA-Vorgaben. Alle Kontakte und Lagerdaten sind Demodaten.

Die App legt beim ersten Start eine eigene SQLite-Datenbank an. Ein Update der Android-App übernimmt deren bisherigen Datenstand. Windows verwendet eine eigene Datenbank. Beim Deinstallieren oder Löschen der App-Daten wird dieser lokale Datenstand gelöscht.

## Bestandsanzeige

Unter **Auf Lager** siehst du die aktuell gebuchte Menge. Sobald der **Meldebestand** erreicht oder unterschritten ist, schlägt MagMate die fehlende Menge bis zum **Auffüllziel** vor. Das Auffüllziel gilt beim Nachfüllen. Dazwischen genügt ein Bestand oberhalb der Meldeschwelle.

## Teststand

Die ausgelieferte APK wurde unter Android 16 im Emulator installiert und gestartet. Geprüft wurden QR-Scans mit eingespeistem Kamerabild in beiden Buchungsdialogen, die manuelle Fachauswahl, die Druckvorschau, die Speicherung von Terminen und Kontakten, Checklisten, wiederkehrende Aufgaben sowie der Datenstand nach dem Neustart. Der Test mit der physischen Kamera eines Galaxy S22 steht noch aus.


Für Version 1.1 wurde das Update über Version 1.0 im Emulator geprüft. Der Datenstand blieb erhalten. Für den Sicherheitsschuh in Größe 44 wurde der Hinweis oberhalb, genau auf und unter dem Meldebestand geprüft.

Für Version 1.2 wurden Installation über Version 1.1, Schnellerfassung, Mengenwahl, Neustart und Entfernen einer Anfrage im Emulator geprüft. Die Lagerbestände blieben bei der Anfrage unverändert.
