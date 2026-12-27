# Konzept: ClipWeaver Studio

Browser-App zum Gestalten, Speichern und Rendern von Musikvideos, mit KI-generierten Effekten.
Stand: 26.12.2026. Phase 0 und die Grundlage aus Phase 1 und 2 sind umgesetzt, siehe Abschnitt 9.

## 1. Ziel

1. Song, Cover und Lyrics hochladen und das Video im Browser mit Live-Vorschau gestalten.
2. Alles als Projekt speichern, wieder öffnen, duplizieren und als Vorlage verwenden.
3. Einen Stil in eigenen Worten beschreiben („verregnetes Neon-Tokio, Bass lässt die Pfützen beben“) und dafür neue Effekte generieren lassen, nicht nur aus Presets wählen.
4. Das fertige MP4 sieht aus wie die Vorschau.

Nicht im ersten Wurf: Mehrbenutzerbetrieb, Cloud-Hosting, KI-Videogenerierung, freier Videoschnitt.

## 2. Ausgangslage

Heute entsteht aus einer JSON-Datei ein einziger FFmpeg-Aufruf: Standbild, `showspectrum` oder `showwaves`, Untertitel, Text.

| Baustein | Verwendung in der Web-App |
|---|---|
| `mastering.py` | übernehmen; Fortschrittsmeldung ergänzen |
| `make_ass.py` | Parser für LRC, Suno-Abschnitte und aeneas übernehmen; Ausgabe zusätzlich als Zeilenliste mit Zeiten |
| `timeline.py`, `app_config.py` | übernehmen |
| `runner.py` | erweitern: Fortschritt, Abbruch (heute nur `print`) |
| `config.py` | bleibt für alte Projekte; dient als Import ins neue Format |
| `ffmpeg_builder.py` | bleibt für den CLI-Weg; für neue Effekte ungeeignet |

Beim Lesen aufgefallen, relevant für den Import alter Projekte:

- Die Auflösung ist fest auf 1280x720 gesetzt (`ffmpeg_builder.py:64`). Hochformat ist nicht möglich.
- `output.audio_bitrate` ist im README dokumentiert, wird aber nicht gelesen.
- `waves_centered` wird gelesen, hat aber keine Wirkung. Bei `waves` wird auch `position` ignoriert.
- Overlay-Text geht ohne Escaping in den Filter. Ein Apostroph im Titel zerlegt den Filterausdruck.

## 3. Zentrale Entscheidung: Effekte als Shader statt als FFmpeg-Filter

FFmpeg-Filter bieten wenige feste Looks und lassen sich im Browser nicht live anzeigen. Effekte werden deshalb **GLSL-Shader**, die der Browser mit Three.js (WebGL2) zeichnet.

- **Vielfalt:** Partikel, Fraktale, Flüssigkeiten, Glitch, Retro, Tunnel. Ein Shader ist ein kurzer Text, den ein Sprachmodell gut schreiben kann.
- **Gleiches Bild:** Vorschau und Export benutzen denselben Renderer.
- **Eingrenzbar:** Ein Shader hat keinen Zugriff auf Dateien oder Netzwerk. Von der KI erzeugtes JavaScript oder Python wird nie ausgeführt.

| Alternative | Warum nicht |
|---|---|
| KI erzeugt FFmpeg-Filtergraphen | begrenzte Looks, keine Live-Vorschau |
| KI erzeugt p5.js- oder Three.js-Code | mächtig, führt aber fremdes JavaScript aus |
| Text-zu-Video-Modelle | teuer pro Songminute, kaum taktgenau; später als Hintergrundclip denkbar |

### Renderer: Three.js

Three.js ist die Grundlage des Renderers, nicht die Sprache der KI. Es übernimmt Texturen, Uniforms und Render-Targets, läuft im Worker auf einem `OffscreenCanvas` und meldet Shaderfehler über einen Callback, den die KI-Korrekturschleife braucht. Vor allem ermöglicht es echte 3D-Effekte: Partikel, Spektrum-Landschaften, Kamerafahrten.

| Alternative | Warum nicht |
|---|---|
| WebGL2 direkt | mehr eigener Code; 3D müssten wir selbst bauen |
| PixiJS | stark bei Sprites, Text und 2D-Filtern; wir haben nur wenige Ebenen und brauchen eher 3D |
| Three.js und PixiJS zusammen | zwei Renderer für ein Bild ohne echten Gewinn |

Text und Lyrics werden per Canvas 2D gezeichnet und als Textur eingeblendet.

FFmpeg bleibt für Mastering, Audioanalyse und das Zusammenführen von Bild und Ton zuständig.

## 4. Architektur

Lokale App: `clipweaver studio` startet einen Server auf `127.0.0.1` und öffnet den Browser.

```
Browser (Vue, TypeScript, Vite)            Server (Python, FastAPI)
┌───────────────────────────────┐          ┌─────────────────────────────┐
│ Editor: Ebenen, Regler, Zeit  │◄────────►│ Projekte (Ordner auf Platte)│
│ Renderer (Three.js + 2D-Text) │          │ Audioanalyse                │
│ KI-Panel, Variantengalerie    │◄────────►│ KI-Dienst ──► Claude API    │
│ Export (WebCodecs im Worker)  │─Video───►│ FFmpeg: Mastering, Muxen    │
└───────────────────────────────┘          └─────────────────────────────┘
```

- **Server in Python**, weil Mastering und Lyrics-Logik schon da sind. Die Abhängigkeiten kommen in ein optionales Extra (`poetry install --all-extras`); die CLI bleibt schlank.
- **Keine Datenbank.** Projekte sind Ordner unter dem vorhandenen `project_root_dir`, also kopierbar und git-tauglich.
- **Ein Schema:** Pydantic-Modelle definieren das Projektformat; die TypeScript-Typen in `frontend/src/project.ts` sind von Hand gespiegelt. Der Server lehnt unbekannte Felder ab, damit Abweichungen auffallen.

### Audioanalyse

Einmal pro Song, vorab auf dem Server, als Datei gespeichert. Je Videoframe: Lautstärke, Bass, Mitten, Höhen, Spektrum, Wellenform, Onset-Stärke; dazu Beats. Vorschau und Export lesen dieselben Werte. Damit ist das Ergebnis wiederholbar und hängt nicht davon ab, wie schnell der Rechner gerade zeichnet.

### Export

1. Der Browser zeichnet Frame für Frame und kodiert mit WebCodecs (Bibliothek: Mediabunny). Die Zeit ergibt sich aus der Framenummer, nie aus einer Echtzeituhr.
2. Die Videodaten gehen stückweise an den Server, damit lange Songs nicht den Speicher füllen.
3. FFmpeg fügt den gemasterten Ton hinzu, ohne das Bild neu zu kodieren.

Folge: Beim Export muss ein Browser laufen. Für CLI und Batch startet der Server später ein Chromium ohne Fenster mit demselben Renderer. Zielbrowser sind zunächst Chrome und Edge.

## 5. Projektformat

```
mein-song/
  studio.json         Einstellungen, versioniert ("version": 2)
  assets/             Audio, Hintergrundbild, Schriften
  cache/              Audioanalyse, gemastertes Audio, Vorschaubild
  exports/
```

Die Datei heißt `studio.json`, weil ältere Projektordner schon eine `project.json` für die Kommandozeile enthalten.

```json
{
  "version": 2,
  "title": "Mein Song",
  "audio": "assets/song.wav",
  "background": { "clips": [{ "src": "assets/cover.jpg", "duration": 8 }], "transition": 1, "fit": "cover", "brightness": 0.75, "color": "#000000" },
  "effect": { "id": "neonregen", "name": "Neonregen", "blend": "screen", "params": {}, "shader": "…" },
  "effect_opacity": 1,
  "visualizer": { "enabled": false, "style": "bars" },
  "images": { "enabled": true, "mode": "together", "repeat": true, "fade": 0, "items": [{ "src": "assets/logo.png", "size": 30, "x": 0.5, "y": 0.5 }] },
  "text": { "enabled": true, "mode": "together", "repeat": true, "fade": 0, "items": [{ "content": "{title}", "seconds": 8, "style": {} }] },
  "lyrics": { "enabled": true, "text": "[00:12.50] Erste Zeile", "offset": 0, "fade": 0.25, "style": {} },
  "canvas": { "width": 1920, "height": 1080, "fps": 30 },
  "export": { "filename": "", "video_mbit": 10, "audio_kbps": 256 },
  "mastering": { "enabled": true }
}
```

Das Beispiel ist gekürzt; alle Felder stehen in `clipweaver/studio/projects.py`. Das Format ist bewusst flach: ein Hintergrund (Bilder und Videos als Schleife), ein Effekt, mehrere Bilder und Texte davor (jeweils gleichzeitig oder nacheinander). Szenen und beliebige Ebenen kommen erst mit Phase 3 und einer neuen Versionsnummer. Der Effekt ist vollständig eingebettet, damit ein Projekt nicht von der Bibliothek abhängt.

- **`mod` koppelt einen Regler an die Musik.** Die Kopplung steht in den Daten statt im Shader und ist im Editor verstellbar.
- **Positionen sind relativ (0–1)**, damit ein Projekt in 16:9, 9:16 und 1:1 funktioniert.
- `{title}` im Text steht für den Projekttitel.
- Alte Configs lassen sich importieren. Spektrum und Wellenform übernimmt der Visualizer, ähnlich, aber nicht pixelgleich.

Gespeichert wird automatisch. Jeder funktionierende KI-Effekt landet als eigener Eintrag in der Bibliothek, sodass die vorherige Fassung erhalten bleibt.

## 6. Effekt-Schnittstelle

Mitgelieferte und generierte Effekte folgen demselben Vertrag. Es gibt drei feste Typen; die KI liefert nur Shader und Daten, den Three.js-Code dahinter schreiben wir:

| Typ | Inhalt des Effekts | Beispiele | Ab Phase |
|---|---|---|---|
| `fullscreen` | Fragment-Shader | Flüssigkeiten, Glitch, Tunnel, Fraktale | 1 |
| `particles` | Vertex- und Fragment-Shader, Anzahl | Funken, Schnee, Partikelwolken | 2 |
| `mesh` | Vertex- und Fragment-Shader, Grundform, Kamerafahrt als Daten | Spektrum-Landschaft, Cover als 3D-Objekt | 3 |

Partikelpositionen werden aus Zeit, Index und Seed berechnet, nicht von Frame zu Frame fortgeschrieben. So bleibt das Springen in der Zeitleiste exakt.

Schnittstelle am Beispiel `fullscreen`:

```glsl
// Von der App bereitgestellt
uniform vec2  u_resolution;
uniform float u_time, u_progress, u_seed;
uniform float u_level, u_bass, u_mid, u_treble, u_onset, u_beat;
uniform sampler2D u_spectrum, u_waveform;
uniform sampler2D u_image;   // Hintergrund, schon eingepasst
uniform sampler2D u_prev;    // voriger Frame, für Spuren und Nachleuchten
uniform vec3  u_palette[5];

// Vom Effekt deklariert, erscheint als Regler
uniform float p_density;

vec4 effect(vec2 uv);        // muss der Effekt liefern (vormultipliziertes Alpha)
```

Die App ergänzt Kopf und `main()` und übergibt das Ergebnis als `RawShaderMaterial` (GLSL 3) an Three.js. `particles` und `mesh` erhalten dieselben Uniforms und zusätzlich eine Vertex-Funktion.

`effect.json` beschreibt Typ, Name, Stichworte, Parameter (Typ, Bereich, Standardwert, Beschriftung) und die Standard-Musikkopplung. Daraus baut der Editor die Regler automatisch.

Effekte mit `u_prev` hängen von früheren Frames ab. Jeder dieser Effekte gibt an, wie lange seine Spuren sichtbar bleiben (`historySeconds`). Beim Springen in der Zeitleiste rechnet die Vorschau genau diese Zeit als Vorlauf nach.

## 7. KI-Unterstützung

### Drei Stufen

| Stufe | Beispiel | Was die KI liefert |
|---|---|---|
| Anpassen | „ruhiger, wärmere Farben“ | geänderte Parameter und Palette |
| Komponieren | „Lo-Fi-Look, Refrain kräftiger“ | Szenen und Ebenen aus vorhandenen Effekten |
| Erfinden | „Tinte, die sich im Takt im Wasser ausbreitet“ | Effekttyp, neuer Shader und Regler |

Das Modell nimmt die kleinste passende Stufe: Anpassen ist schneller, billiger und zerstört nichts.

### Ablauf beim Erfinden

1. **Eingabe:** Prompt, optional Referenzbild, dazu automatisch Cover, Tempo, Lautstärkeverlauf und Lyrics.
2. **Stilrichtungen:** Das Modell entwirft vier bewusst verschiedene Richtungen in je zwei Sätzen. Das verhindert vier fast gleiche Varianten.
3. **Code:** Je Richtung wählt das Modell einen verfügbaren Effekttyp und liefert Shader und `effect.json` als strukturierte Ausgabe.
4. **Technische Prüfung im Browser:** Kompilieren, Testframes, Zeitmessung. Fehler gehen mit Compilermeldung zurück, höchstens zwei Korrekturrunden.
5. **Sichtprüfung:** Das Modell bekommt Standbilder von einer leisen, einer lauten und einer Beat-Stelle und bessert einmal nach, falls das Bild leer, überstrahlt oder am Prompt vorbei ist.
6. **Auswahl:** Vier Vorschauen laufen parallel zum Song. Übernehmen, verwerfen oder weiterentwickeln („wie 2, aber mit Regen aus 4“).
7. **Bibliothek:** Gute Effekte landen mit Prompt und Herkunft in der eigenen Sammlung und stehen in allen Projekten bereit.

### Technik

- Aufruf der KI nur vom Server; der Schlüssel erreicht den Browser nie. Anbieter (Claude, OpenRouter, OpenAI-kompatible Endpunkte) und Schlüssel verwaltet die Admin-Seite; Schlüssel stehen nur in der `.env` neben der globalen `config.json`.
- Modell: `claude-opus-5-6`, in den Einstellungen umstellbar. Es setzt eine Datenspeicherung von 30 Tagen bei Anthropic voraus.
- Ein fester Systemprompt mit Schnittstelle, Regeln und einigen Beispielshadern wird per Prompt-Caching wiederverwendet.
- Ein schmales Interface (`propose_styles`, `write_effect`, `repair_effect`, `edit_scene`) kapselt den Anbieter.
- **Kosten, grobe Schätzung:** Bei 4 $ / 20 $ pro Million Eingabe-/Ausgabetoken und angenommenen je 6.000 Token kostet ein Shader-Aufruf rund 0,15 $. Vier Varianten mit je einer Korrektur liegen bei etwa 1,20 $. Die App zeigt die tatsächlichen Kosten je Projekt an; in Phase 0 wird gemessen.
- **Datenschutz:** Prompt, Lyrics, Cover und Standbilder gehen an die API, die Audiodatei nicht. Lyrics und Cover sind abschaltbar.

### Schutzmaßnahmen

- **GPU-Hänger:** Probelauf in kleiner Auflösung, feste Obergrenzen für Schleifen, Partikelzahl und Geometrie, Renderer im Worker. Geht der Grafikkontext verloren, wird der Effekt deaktiviert und das Projekt bleibt offen.
- **Blitzlicht:** Messung starker Helligkeitswechsel. Bei mehr als drei Blitzen pro Sekunde Warnung und Dämpfung.
- **Lokaler Server:** nur `127.0.0.1`, Prüfung von Host und Origin, Dateizugriff nur innerhalb der Projektordner.

## 8. Oberfläche

```
┌ Projekt ▾   Gespeichert                         16:9 ▾   Exportieren ┐
├──────────────┬───────────────────────────────┬───────────────────────┤
│ Ebenen       │                               │ Regler │ KI           │
│  Lyrics      │         Live-Vorschau         │ Glow    ▬▬●▬▬  ♪ Bass │
│  Neon Rain   │                               │ Dichte  ▬●▬▬▬  ♪ –    │
│  Cover       │                               │ Palette ■ ■ ■ ■ ■     │
│ + Ebene      │                               │                       │
├──────────────┴───────────────────────────────┴───────────────────────┤
│ ▶ 0:42  Wellenform mit Beats, Lyrics-Zeilen und Szenen               │
└──────────────────────────────────────────────────────────────────────┘
```

Seiten: Projektübersicht, Editor, Effektbibliothek, Einstellungen (Pfade, Kostengrenze), Admin (Anbieter, Modelle, API-Schlüssel).
Mastering bekommt ein eigenes Panel mit mitgelieferten und eigenen Profilen, Zielwerten und dem Ergebnis der vorhandenen Loudness-Prüfung.

## 9. Umsetzung in Phasen

| Phase | Inhalt | Fertig, wenn |
|---|---|---|
| 0 Machbarkeit | Three.js-Renderer im Worker, ein Song, drei handgeschriebene Shader, Export; 20 KI-Shader als Test | ein 4-Minuten-Song in 1080p synchron exportiert ist und Trefferquote sowie Kosten der KI-Shader gemessen sind |
| 1 Studio-Grundlage | Server, Projektformat, Editor mit Reglern, 8 `fullscreen`-Effekte, Text, Lyrics, Mastering, Export, Import alter Configs | ein Video ohne JSON-Bearbeitung entsteht und das Projekt nach Neustart unverändert öffnet |
| 2 KI | Anpassen und Erfinden, Effekttyp `particles`, Prüfkette, Variantengalerie, Bibliothek, Kostenanzeige | aus einem Prompt vier verschiedene, lauffähige Effekte kommen |
| 3 Dramaturgie | Effekttyp `mesh`, mehrere Szenen, Übergänge, „Komponieren“ | der Refrain anders aussieht als die Strophe |
| 4 Ausbau | Batch ohne Browserfenster, generierte Hintergrundbilder (z. B. lokales ComfyUI), Lyrics-Editor | nach Bedarf |

Phase 0 kommt zuerst, weil dort die beiden größten Unbekannten liegen: ein stabiler Export langer Songs und die Qualität der generierten Shader. Scheitert der Export im Browser, ist der Ausweichweg das Rendern im fensterlosen Chromium, das Frames direkt an FFmpeg gibt. Projektformat und Effekte blieben gleich.

### Stand der Umsetzung (26.12.2026)

| Phase | Vorhanden | Offen |
|---|---|---|
| 1 | Projektverwaltung, Editor mit allen Einstellungen, Lyrics mit Zeitstempeln beim Hören oder automatisch per Spracherkennung (Whisper, lokal), Mastering, Export, Import alter Configs | 5 der 8 geplanten mitgelieferten Effekte |
| 2 | Erfinden mit bis zu vier Richtungen, Ändern vorhandener Effekte, Prüfkette, Bibliothek, Monatslimit | Test mit der echten API, `particles`, Referenzbilder; Lyrics und Cover als Kontext |

### Ergebnisse Phase 0 (26.12.2026)

Gemessen mit Chrome 159, AMD RX 9060 XT und einem synthetischen Testsong von 4 Minuten, 30 Bilder/s.

| Frage | Ergebnis |
|---|---|
| Export 1080p, 4 Minuten | 42 s (Synchrontest), 49 s (Tinte), 88 s (Neonregen) |
| Synchronität | 399 von 399 Beats getroffen, höchstens 17 ms Abweichung, kein Drift |
| Vorschau gleich Export | ja, geprüft an „Tinte im Wasser“; mittlere Farbabweichung unter 1 von 255 |
| Shaderfehler abfangen | ja, mit Zeilennummer; danach läuft der Renderer weiter |
| 20 KI-Shader, Trefferquote und Kosten | Test gebaut und mit simulierter API geprüft; bezahlter Lauf **offen** (`python -m clipweaver.studio.shader_test`) |

- Der Hardware-H.264-Encoder meldete sich als unterstützt, lieferte aber nie ein Bild. Exportiert wird deshalb mit dem Software-Encoder.
- `u_beat` reagiert auf starke Anschläge und ist keine Tempoerkennung. Bei dichter Musik muss sich das noch bewähren.

## 10. Offene Entscheidungen

1. **Lokal oder gehostet?** Empfehlung: lokal, ein Benutzer. Hosting bräuchte Anmeldung, Speicher und Kostenkontrolle und würde den Aufbau spürbar verändern.
2. **Alter FFmpeg-Renderer?** Empfehlung: für bestehende Configs unverändert behalten, neue Funktionen nur im Studio.
3. **Mehrere Szenen schon in Phase 1?** Empfehlung: nein. Das Format sieht sie vor, die Oberfläche folgt in Phase 3.
