# Italian (`it`)

Translated by a machine on 2026-12-24 and waiting for somebody who speaks Italian and plays the game to read it through. The file is `web/src/lang/it.json`. See [README.md](README.md) for how to help.

The form of address is "tu", as the game's Italian uses. The apostrophe is ’ and quotes are «…».

## Terms

| English | Italian |
|---|---|
| cockpit / fleet / hub / agent | cockpit / flotta / hub / agente |
| wing / wingmates / wing lead | stormo / compagni di stormo / capostormo |
| standing wing / pick-up wing | stormo permanente / stormo improvvisato |
| op, ops | operazione, Operazioni |
| Actions / use an action | Azioni / usare un’azione |
| guarded actions | azioni protette |
| Full control | Controllo completo |
| layout / theme / design / look | layout / tema / design / aspetto |
| Center stage / Grid / Context deck / Custom | Centro scena / Griglia / Ponte contestuale / Personalizzato |
| panel / gauge / dial / part | pannello / indicatore / quadrante / elemento |
| roster | roster |
| card / tab | card / scheda |
| contract / objective | contratto / obiettivo |
| prep / ready check | preparazione / verifica di prontezza |
| commander / deputy / lead | comandante / vice / capo |
| team / slot / place | squadra / slot / posto |
| invite / device / pair | invito / dispositivo / associare |
| tray / taskbar | area di notifica / barra delle applicazioni |
| Settings' tabs | Aspetto, Layout, Visualizzazione, Avvisi, Agente |
| member / officer / admin | membro / ufficiale / amministratore |
| rank | grado |
| sign in / sign up for an op | accedere / iscriversi |
| Link this PC / unlink | Collega questo PC / Scollega |
| problem report / mark a moment | segnalazione / segnare |
| warning / caution | allarme / attenzione |
| handle | alias |
| armistice zone | zona d’armistizio |
| quantum travel / landing gear | viaggio quantico / carrello d’atterraggio |
| coupled / decoupled | accoppiata / disaccoppiata |
| shields | scudi |
| decoy / noise | inganno / rumore |
| incapacitated | stato di incapacità |
| NPC / defence turret | PNG / torretta di difesa |
| party (the game's) / party member | squadrone / membro dello squadrone |
| nav point / point of interest | punto di navigazione / punto d’interesse |
| camera (a phone's) | fotocamera |

The game's Italian HUD has its own short forms, and this file uses them: MCS (SCM), VQ (QT), AEV (EVA), PLA (ESP). NAV stays NAV. The warning codes (PWR, WPN, SHLD) stay as they are, since the game's Italian has its own for only four of the ten. The designs are Precisione, Holo, Vetro, Strumento, Audace.

## What to read first

1. **MCS, VQ, AEV and PLA** against SCM, QT, EVA and ESP. If Italian players read the English forms, it's a handful of strings to change.
2. **"stormo" for wing,** with "capostormo". The game says "squadrone" for a party, and "ala" was the other choice.
3. **"card" for a card and "scheda" for a tab.** "Scheda" is the natural word for both, so one had to give.
4. **Words kept from English:** roster, slot, layout, hub. And "alias" for handle, which is the game's word.
5. **"segnare" beside "segnalazione".** Mark and report share a root and sit together in several sentences.
6. **"allarme" and "attenzione"** for warning and caution, above all "un’attenzione" as a noun.
7. **The trust questions:** linking a PC, Full control, sharing, Discord sign-in, deleting an account.
8. **Short labels cut to fit:** "Disaccopp.", "Supp. vitale", "Carr. giù / su", "Allar.", "Atten.", "Interrutt."
9. **Masculine forms for the player:** "Sono pronto", "Ricercato", "Seduto".
10. **Windows' own words,** which were written from memory of its Italian interface.

## Errors

The `error.` keys are what the hub and the agent answer when something can't be done. Where an answer is for a program (a bot, a script), the names it sends (`action`, `grants`, `kind`) stay as they are and only the sentence around them is Italian.

| English | Italian |
|---|---|
| No such … | … inesistente |
| screenshot / Print Screen | screenshot / Stamp |
| Capture Cargo, the tool | Capture Cargo |
| cargo panel / cargo list | pannello del carico / elenco del carico |
| key bindings | assegnazioni dei tasti |
| crewmate / crew Actions | compagno d’equipaggio / Azioni dell’equipaggio |
| a wing's lead / a team's lead / team leads | capo dello stormo / capo della squadra / capisquadra |
| membership | appartenenza |
| mining ship / carrier | nave da estrazione / nave da trasporto |
| bag / bag slot | sacca / slot per sacche |
| attached / stowed / rack | agganciata / stivata / rastrelliera |
| ore / rate | minerale / tariffa |
| tool records | registri dei tuoi strumenti |
| secure address | indirizzo sicuro |
| certificate / authority / request | certificato / autorità di certificazione / richiesta di certificato |
| checksum / code-signed / publisher | checksum / con la firma del codice / autore |
| scope of an API key | ambito |

Read these first:

1. **Why a key couldn't be used.** The fourteen `error.capture.none_taken*` and `error.capture.switch_to_game*` begin with the sentence Actions shows ("Star Citizen non è la finestra in primo piano.", "Troppo veloce. Puoi usare al massimo 10 azioni al secondo."). Actions' own sentences are the `act.status.` keys, and both must say the same.
2. **SCU.** The game's Italian writes UCS. The file already said SCU on the ops pages, so the errors do too.
3. **Mining's words:** "sacca", "slot per sacche", "rastrelliera", "tariffa". The Tools pages aren't translated yet, so nothing on a page settles them. The game calls a ship's ore pod "capsula per minerali".
4. **"Capture Cargo"** is left in English for the same reason: it's the tool's name on a page that is still English.
5. **"Stamp" for Print Screen** and "Strumento di cattura" for Windows' Snipping Tool (`error.capture.none_appeared`).
6. **"autore" for publisher** (`error.update.other_publisher`), as Windows' Italian says of a signed program, and "con la firma del codice" for code-signed.
7. **Who may do what.** These are short on purpose and may not be softened: "Solo chi pianifica le operazioni le annulla.", "Le persone le invitano il comandante, il vice e i capisquadra."
8. **Sentences turned to avoid a gender:** "Ti hanno rimosso dalla flotta.", "Non hai ricevuto un invito.", "Non hai un’iscrizione a questa operazione.", "Non puoi sospenderti."
9. **"Non è in corso."** stands for both "It isn't live." and "It isn't running.", since the page says "In corso" for both.
10. **Two that are hard in any language:** `error.tools.holder_is_single` ("Ciò che contiene altre cose esiste in un solo esemplare.") and `error.looks.too_deep` ("niente è annidato così in profondità").
