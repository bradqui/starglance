# German (`de`)

Translated by a machine on 2026-12-24 and waiting for somebody who speaks German and plays the game to read it through. The file is `web/src/lang/de.json`. See [README.md](README.md) for how to help.

The form of address is "du", as the game's German uses.

## Terms

| English | German |
|---|---|
| cockpit / fleet / hub / agent | Cockpit / Flotte / Hub / Agent |
| wing / standing / pick-up | Staffel / feste Staffel / spontane Staffel |
| Wingmates (the panel) | Mitflieger |
| op, ops | Einsatz, Einsätze |
| after-action report | Einsatzbericht |
| Actions / use an action | Aktionen / eine Aktion nutzen |
| guarded actions | gesicherte Aktionen |
| Full control | Vollzugriff |
| layout / theme / design | Layout / Theme / Design |
| Settings' tabs | Aussehen, Layout, Darstellung, Alarme, Agent |
| panel / gauge / dial | Panel / Anzeige / Rundskala |
| part | Baustein |
| roster | Mitgliederliste |
| card / Cards | Karte / Karten |
| contract / objective | Auftrag / Ziel |
| prep / ready check | Vorbereitung / Bereitschaftscheck |
| commander / deputy / lead | Kommandant / Stellvertreter / Lead |
| slot / reserve / waitlist | Platz / Reserve / Warteliste |
| sign up (for an op) / sign in | sich eintragen / anmelden |
| invite / device / pairing | Einladung / Gerät / koppeln |
| link this PC / unlink | Diesen PC verknüpfen / Verknüpfung aufheben |
| tray | Tray |
| problem report / mark | Problembericht / markieren |
| rank / officer | Rang / Offizier |
| warning / caution | Warnung / Vorsicht |
| armistice zone | Waffenstillstandszone |
| quantum travel / landing gear | Quantenflug / Fahrwerk |
| coupled / decoupled | gekoppelt / entkoppelt |
| decoy / noise | Köder / Störung |
| incapacitated | kampfunfähig |
| wallet | Brieftasche |
| tool, Tools (the view) | Werkzeug, Werkzeuge |
| Quarry / Refinery / Market | Steinbruch / Raffinerie / Markt |
| Requisitions / Ledger | Beschaffung / Hauptbuch |
| session / run | Sitzung / Tour |
| records | Aufzeichnungen |
| mining / mined | Bergbau / abgebaut |
| job (at a refinery) | Job |
| refine / refined | raffinieren / raffiniert |
| collect / collected | abholen / abgeholt |
| yield / inert | Ertrag / inert |
| ore / raw ore | Erz / Roherz |
| bag / crate / box | Sack / Kiste / Kiste |
| rack / bag slots | Halterung / Sackplätze |
| on the rack / stowed | an der Halterung / verstaut |
| carrier (a ship that carries bags) | Träger |
| hold | Frachtraum |
| Update contents / Capture Cargo | Inhalt aktualisieren / Fracht erfassen |
| clear (what was typed) | verwerfen |
| list / line | Liste / Posten |
| met (a line) / stop | erfüllt / Stopp |
| buy / rent / craft | kaufen / ausleihen / herstellen |
| loot, looted | erbeutet |
| shop | Laden |
| price lists / section | Preislisten / Kategorie |
| recipe / blueprint | Rezept / Bauplan |
| item | Gegenstand |
| your rates / unrated | deine Preise / ohne Preis |
| entered / assumed, worked out | eingetragen / angenommen, errechnet |
| used / sold / handed in / lost / gone | verbraucht / verkauft / abgegeben / verloren / weg |
| process (a refinery's) | Verfahren |
| reputation | Ruf |

The five designs and the themes keep their names. Layouts are translated: Mittelpunkt, Raster, Kontext-Deck, Eigenes, Kompakt.

The five tools' names go into sentences as `{tool}`. Where the English names one tool, the German takes its gender: "den {tool}", "im {tool}" and "aus dem {tool}" for Markt, "im {tool}" for Steinbruch, "die {tool}" for Beschaffung, "ins {tool}" for Hauptbuch. Where it can be any tool, the sentence needs no article: "unter {tool}", "{tool} öffnen". A new name for a tool has to fit those, or they change with it.

Short times are "{h} h {m} min" and "3 Tg.", "5 Mon.", "2 J." for a price's age. The price lists' sections keep their English letters (SHIP, FPS, ARM), since the section's English name stands beside them.

The game's German HUD writes "WKM" for SCM, so this file does too. Some short forms have no German that fits and stay as they are: JUMP, SPOOL, ETA, V/S, STL, QT, and the warning codes PWR to MISL.

## What to read first

1. **WKM or SCM,** and the short forms left in English.
2. **The made-up chips of three to five letters:** WSZ, SPR, VRL, SCHF, TREFF, TANK, VORB., FEHLT.
3. **The loan words:** Lead, Tray, Panel, Theme, Look, Button, Handy. Would "Infobereich" or "Schaltfläche" be expected?
4. **"Einsatz" for op and "Staffel" for wing,** and "Mitflieger" for Wingmates.
5. **"Anzeige" for gauge** beside the Settings tab "Darstellung", and "Tempo" on labels against "Geschwindigkeit" in sentences.
6. **The game's own words that sound odd outside it:** Herausschleudern, Verbrecherstufe, CommLink-Reichweite, Grüßen, Brieftasche.
7. **The trust questions:** Other devices, Actions from a fleet's page, linking a fleet, Discord sign-in, opening somebody else's file.
8. **A ship takes "die"** ("an Bord der {ship}"), which is wrong for a ground vehicle.
9. **The tools' names:** Steinbruch, Beschaffung and Hauptbuch are this file's own. Would "Mine", "Bedarf" or "Bestand" be expected?
10. **"Sack" for a mining bag,** where the game's German says "Erzkapsel" for an ore pod, and "Halterung" for the rack the bags sit on.
11. **"Raffinieren" and "raffiniert",** where the game's own terminal says "Erz verarbeiten", and "Job" for a refinery job, since "Auftrag" is a contract.
12. **"Herstellen" for craft, "Bauplan" for blueprint and "erbeutet" for looted:** the game's German has no settled word for them yet. "Ausleihen" for rent is the game's own.
13. **"Posten" for a line** of a list or of a ship's contents, and "Tour" for a mining run.
14. **"Deine Preise" for your rates** in Steinbruch, beside the shops' prices in Markt.
15. **Short ones made to fit:** "ITEM" on a tile, "+ Dazu" for + Add, "Nachtrag" for a session entered afterwards, "Ohne Angabe" for Not entered, "In Arbeit" for Refining, "Minimal" and "Maximal" for the lowest and best quality.
16. **The trust questions in the tools:** UEX's price lists, pictures from FleetYards, Capture Cargo's screenshots, starting new records, and what removing a ship or a bag loses.
