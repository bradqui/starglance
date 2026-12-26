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
| NPC / defence turret | NPC / Verteidigungsgeschütz, as the game says it |
| nav point / party member / point of interest | Navigationspunkt / Gruppenmitglied / Interessanter Ort |
| refined material | raffiniertes Material |
| uninstall | deinstallieren, and „entfernen“ where Windows' box says remove |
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
9. **What you share** (`agent.share.*`), the pairing page (`pair.*`) and the hub's sign-in messages (`hubpage.*`): they say what is shared and who is let in, so they must say exactly what the English says. `hubpage.no_account.text` names the invite page's button as this file has it, „Mit Discord beitreten“.
10. **An op report's lines** (`opreport.line.*`): they start with a name and have no full stop. A hostile ship is "{who} hat einen Feind zerstört: {target}", so that the ship's name needs no article.
11. **The tools' names:** Steinbruch, Beschaffung and Hauptbuch are this file's own. Would "Mine", "Bedarf" or "Bestand" be expected?
12. **"Sack" for a mining bag,** where the game's German says "Erzkapsel" for an ore pod, and "Halterung" for the rack the bags sit on.
13. **"Raffinieren" and "raffiniert",** where the game's own terminal says "Erz verarbeiten", and "Job" for a refinery job, since "Auftrag" is a contract.
14. **"Herstellen" for craft, "Bauplan" for blueprint and "erbeutet" for looted:** the game's German has no settled word for them yet. "Ausleihen" for rent is the game's own.
15. **"Posten" for a line** of a list or of a ship's contents, and "Tour" for a mining run.
16. **"Deine Preise" for your rates** in Steinbruch, beside the shops' prices in Markt.
17. **Short ones made to fit:** "ITEM" on a tile, "+ Dazu" for + Add, "Nachtrag" for a session entered afterwards, "Ohne Angabe" for Not entered, "In Arbeit" for Refining, "Minimal" and "Maximal" for the lowest and best quality.
18. **The trust questions in the tools:** UEX's price lists, pictures from FleetYards, Capture Cargo's screenshots, starting new records, and what removing a ship or a bag loses.

## Errors

What the hub and the agent answer when something can't be done (the keys that start with `error.`). The terms the table above doesn't have:

| English | German |
|---|---|
| bag / bag type / bag slot (Mining) | Sack / Sacktyp / Sackplatz |
| attached / stowed / rack | angebracht / verstaut / Halterung |
| mining ship / carrier | Bergbauschiff / Träger |
| rate (aUEC per SCU) | Preis |
| tool records / mining records | Werkzeug-Aufzeichnungen / Bergbau-Aufzeichnungen |
| session | Sitzung |
| cargo panel / cargo list | Frachtpanel / Frachtliste |
| Print Screen (the key) | die Druck-Taste |
| key bindings | Tastenbelegung, as the game's menu says |
| name service / certificate / certificate authority | Namensdienst / Zertifikat / Zertifizierungsstelle |
| certificate request | Zertifikatsanforderung |
| checksum / signature / publisher | Prüfsumme / Signatur / Herausgeber |
| suspended (a membership) | gesperrt |
| crewmate / crew grant | Crewmitglied / Freigabe |
| starting rank | Startrang |
| prep item | Vorbereitungspunkt |
| time (a field's value) | Zeitpunkt |
| disk | Datenträger |
| inert material (the line's name) | Inertes Material, as the game's HUD says it |
| already had / corrected | Schon vorhanden / Korrigiert |
| left at (a place) | „Bei {place} gelassen: …“ |
| a list wants | verlangt ("gewünscht" stays for the amount wanted) |
| taken back (a sale) / undone | zurückgenommen / Rückgängig gemacht |
| what you already had (counted for a list) | aus deinem Bestand |
| loose ore | loses Erz |

What a tool says after a change (`error.<tool>.did_*`), Capture Cargo's notes (`error.capture.note_*`) and the tools' own errors were added on 2026-12-26, after the Tools pages, and use those pages' words: „Fracht erfassen“ in quotation marks, "Träger" for a carrier, "Posten" for a line. The eleven earlier strings that had other words were changed to these the same day: the seven `error.capture.none_taken*` ("Capture Cargo"), `error.mining.bad_amount_unnamed`, `bad_quality_unnamed` and `bad_line` ("Zeile"), and `error.mining.bad_role` ("Transporter"). `error.mining.bad_how` says "an der Halterung oder verstaut", as the page does.

In those lines a name that comes from the page (a ship, a bag, a list, a place) never has an article, so nothing has to agree with it: "in {ship}", "Frachtraum von {ship}", "bei {place}". A list of names stands with a participle, which is the same for one and for many ("{bags} entfernt.", "Bei {place} gelassen: {bags}."). What follows a ship in the same line says "Das Schiff" or "sein", never "sie".

An answer to a program (a bot, a script) keeps the field names it sends (`action`, `grants`, `kind`) and its lower-case start. A setting or a button named in a sentence stands in quotation marks („Diesen PC verknüpfen“), because German has no other way to show where the name ends.

Read these first:

1. **The seven sentences Actions says for a key that couldn't be used,** which begin the fourteen `error.capture.none_taken*` and `error.capture.switch_to_game*`. They had no German yet, so they were written here: "Die Taste konnte nicht ans Spiel gesendet werden.", "Star Citizen ist nicht das Fenster im Vordergrund.", "Tasten drücken funktioniert nur unter Windows." Actions' own statuses (`act.status.*`) say the same words: change them together.
2. **"Sack" for a mining bag** and "Sackplatz" for its slot. The game's item is an "Erzkapsel" (Ore Pod), and players may say "Saddlebag".
3. **`error.notice.you_on_fleet_page`** ("Du, auf der Seite von {org}") goes where a device's name goes, in front of "hat … genutzt", so the sentence reads "Du, auf der Seite von {org} hat … genutzt".
4. **`error.op.not_live`, `error.op.not_running` and `error.op.not_forming`:** "Er ist nicht live.", "Er läuft nicht.", "Er ist nicht beim Sammeln."
5. **`error.tools.holder_is_single`** ("Etwas, das Dinge enthält, gibt es nur einzeln.") and **`error.prep.bad_reading`** ("Vorbereitung, die das Spiel sieht, ist eines von: {options}."): the English is terse, and the German is a guess at the same thing.
6. **`error.update.bad_channel`** says "stable oder beta", the values a program sends, where Settings says "Stabil" and "Beta". `error.key.scope` keeps "Scope", the integration API's word.
7. **"gesperrt" for a suspended membership** against "blockiert" for what Windows or a port does.
8. **What a tool did, as short lines:** "{name}: verkauft.", "{bags} abgenommen: unterwegs.", "Abgebaut: {what} +{scu}; inert +{inert_scu}.", "Schon vorhanden: … (Frachtraum eines Trägers, also nicht abgebaut)." Do they read as a person would write them?
9. **"an {ship}" for a bag on a ship's rack** (`error.mining.did_bags_on`, `did_bag_added_on`) against "in {ship} verstaut", and "an der Halterung von {ship}".
10. **The lines that follow another** and lean on it: "Sein {count} Sack ist verloren." and "Seine Kosten wurden auch zurückgenommen." (the ship's, the job's), "{bags} darin verstaut, mit dem, was drin ist.", "{scu} SCU darin sind verloren; …" for one bag and for several.
11. **`error.mining.did_had_*_not_filling`,** "(wurde nicht befüllt, also nicht abgebaut)": the English "it" is whatever the ore was in, so the German names nothing.
12. **`error.shopping.did_not_all_counted`,** "Nicht das ganze Material dafür ({materials}) wurde hier gezählt.", and **`error.shopping.did_had_counted`,** "{amount} aus deinem Bestand gezählt."
13. **What a device did to a tool** (`error.notice.changed_cargo`, `changed_mining`, `changed_refinery`, `changed_shopping`): "hat dein Hauptbuch geändert", "hat deine Steinbruch-Aufzeichnungen geändert", "hat deine Listen in der Beschaffung geändert".
14. **The screenshots Capture Cargo deletes** (`error.capture.did_deleted_once_read`, `error.mining.did_capture_deleted`, `did_captures_deleted`, `did_captures_deleted_once_read`): they say files are gone from the PC, so they must say exactly what the English says.
