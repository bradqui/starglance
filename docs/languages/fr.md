# French (`fr`)

Translated by a machine in December 2026, a page at a time as each was moved, and waiting for somebody who speaks French and plays the game to read it through. The file is `web/src/lang/fr.json`. See [README.md](README.md) for how to help.

The form of address is "vous". The apostrophe is ’, and a no-break space stands before `:` `?` `!` `;` `%` and inside « ».

## Terms

| English | French |
|---|---|
| cockpit / fleet / hub / agent | cockpit / flotte / hub / agent |
| wing / pick-up wing | escadrille / escadrille improvisée (also "éphémère": pick one) |
| op, ops | opération in sentences, "Ops" as the deck's and section's name |
| Actions / use an action | Actions / utiliser une action |
| guarded actions | Actions protégées |
| Full control | Contrôle total |
| layout / theme / design | disposition / thème / design |
| Center stage / Grid / Context deck / Custom | Scène centrale / Grille / Pont contextuel / Personnalisée |
| Settings' tabs | Apparence, Disposition, Affichage, Alertes, Agent |
| panel / gauge / part | panneau / cadran / élément |
| roster | effectif |
| card / Cards | carte / Cartes |
| contract / objective | contrat / objectif |
| prep / ready check | préparation / appel de préparation |
| commander / deputy / lead | commandant / adjoint / chef |
| slot / tag | poste / sigle |
| invite / device / pair | invitation / appareil / associer |
| Link this PC / unlink | Lier ce PC / Délier |
| tray | zone de notification |
| passphrase | phrase secrète |
| rank (in an org) / rank (with a faction, from the game) | grade / rang |
| warning / caution | alerte / attention |
| armistice zone | zone d’armistice |
| quantum travel | voyage quantique |
| decoys / noises | leurres / brouilleurs |
| gimbals | cardans |
| kills | éliminations |
| GitHub issue | ticket GitHub |
| Quarry / Refinery / Market / Requisitions / Spacedock / Ledger | The same: the tools' names, the same in every language (decision 422.1), with no article ("dans Ledger", "Ouvrir Market", "votre Ledger"). A refinery in the game is "une raffinerie" |
| pod (a mining pod; "bag" before) / rack / stowed / hold | nacelle (féminin) / support / en soute / soute |
| mining ship / carrier | vaisseau de minage / vaisseau de transport |
| refinery job / process / yield | tâche / procédé / rendement |
| shop / craft / rent | boutique / fabriquer / louer |
| looted / picked up by hand, off a rack or the ground | pillé / ramassé |
| a tool's records | relevés |
| Received (the Ledger's page) / purchase / Gone | Reçus / achat / Partis |
| tracked / Tracking | suivi / Suivi |
| On me (the place) / on you | Sur moi / sur vous |
| blueprint / reputation / faction | plan / réputation / faction |
| commodity / rented / worked out | marchandise / loué / déduit |
| the game's log / the game's files | le journal du jeu / les fichiers de votre jeu |
| remove (a purchase) / restore | retirer l’achat / rétablir |
| loadout (Spacedock) / a part of the one on show / on its button / the part another is compared with | équipement / Dans cet équipement / Incluse / la pièce actuelle |
| assigned to a list / to assign / owned, not owned / mark as / confirm a sale | affecté à une liste / affecter / possédé, non possédé / marquer comme / confirmer la vente |
| unassign / mark obtained / source / target quality / no shop listed / in progress | retirer l’affectation / marquer comme obtenu / source / qualité visée / aucune boutique répertoriée / en cours |
| mark as collected / input / output (of a job) / role (of a ship) / pod type / delete a job | marquer comme récupérée / entrée / sortie / rôle / type de nacelle / supprimer la tâche |
| commodity / refined commodities | marchandise / marchandises raffinées |

## What to read first

1. **States the game has its own French for,** which this file guessed: "À terre", "Hors de combat", "Mort", "Apparition", and "Réapparition".
2. **"alerte" and "attention"** for warning and caution as nouns. "Une attention est mineure" is stiff.
3. **Pick-up wing:** the file says both "improvisée" and "éphémère". It should be one.
4. **The trust questions:** "Contrôle total", "Actions protégées", "associer", linking a fleet, Discord sign-in, the update channel.
5. **Short labels cut to fit:** "Refroid.", "Gén. boucl.", "Vit. vert.", "Survie", "Train ↑ / ↓" for the landing gear, "Sécurité G", "SAUT", "FURTIF", "Go" for GB.
6. **Long labels in narrow tiles:** "Éliminations", "Vaisseaux perdus", "Portefeuille".
7. **Ops words:** "Lancer", "Prêt", "Rassemblement", "Prendre acte" for acknowledge, "Impossible" for can't.
8. **Windows' and Discord's own words,** which were written from memory of their French interfaces.
9. **Gender:** the masculine is used throughout ("Vous êtes invité").
10. **What a tool says it did** (`error.*.did_*`, `error.capture.note_*`): one sentence serves one bag and several, and a thing of either gender, so many are written without a word that has to agree ("Retiré : {bags}", "Laissé à {place} : …", "Détaché, en transit : {bags}"), and the past participle of a single thing is masculine ("{name} : vendu."). "Déjà présent" stands for "Already had", "Matériau inerte" for the game's Inert material, and "le minerai inconnu (lu …)" for a line the list still calls "Unknown ore (read …)". Stowed is "en soute" here and "rangés" in `error.mining.bad_how`: it should be one.
