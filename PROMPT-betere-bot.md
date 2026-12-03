# Opdracht: zoek een sterkere Catan-bot voor onze review-engine

## Doel
Zoek een bot of AI die in **1 tegen 1 Catan tot 15 punten** duidelijk sterker is
dan wat we nu gebruiken, en die bruikbaar is in de simulaties van onze review.
Deze opdracht is onderzoek en meten. Bouw of train nog niets groots: rapporteer
eerst en wacht op een beslissing.

## Het project (map `C:\Users\roelb\catan-review`)
Een review in de stijl van chess.com: per beslissing van een speler wordt de
winkans geschat door veel mogelijke werelden uit te spelen.

- Lees eerst `README.md` en `PLAN.md`.
- `catanatron/`: spelregels en bots (Python, GPL-3.0).
- `rust/`: Rust-versie van de regels en de waardebot; standaard motor als ze gebouwd is.
- `review/analyze.py`: kandidaten, simulaties, labels.
- `review/infoset.py`: maakt werelden zonder verborgen informatie.
- `review/botmatch.py`: laat bots tegen elkaar spelen (uitslag in `review/botmatch.json`).

## Wat we al weten
Hardware: Ryzen 7 3700X (8 cores, 16 threads), 16 GB RAM, RTX 3060 Ti, Windows 11.

Botmatch, 400 spellen per duel, 1v1 tot 15, zonder ruilen tussen spelers:

| Duel | Winst eerste bot (95%-marge) | Tijd per beslissing (Python) |
|---|---|---|
| contender tegen waardebot | 47,8% ± 4,9 | beide ongeveer 5 ms |
| AlphaBeta (diepte 2) tegen waardebot | 53,8% ± 4,9 | 94 ms tegen 5 ms |
| AlphaBeta tegen contender | 58,0% ± 4,8 | 90 ms tegen 5 ms |

Nog te controleren aanwijzingen uit zoekresultaten (alleen samenvattingen gezien):
- https://github.com/bcollazo/catanatron
- https://github.com/Eli6th/catan-rl (Rust, zelfspel, 4 spelers, eigen cijfers)
- https://github.com/rafxrs/carla (deep RL, 4 spelers)
- https://arxiv.org/pdf/2008.07079 (neuraal netwerk, beter dan JSettlers)
- https://www.lamsade.dauphine.fr/~cazenave/papers/DeepCatan.pdf (MCTS met netwerk)
- https://arxiv.org/html/2506.04651v2 (LLM-agent tegen AlphaBeta)

## Stappen
1. **Zoeken.** Lees de bronnen hierboven echt en zoek verder: GitHub, papers,
   Hugging Face, JSettlers, Colonist-community. Zoek ook naar bruikbare
   datasets met menselijke spellen.
2. **Beoordelen.** Noteer per kandidaat: aanpak, spelregels (aantal spelers,
   punten, ruilen), gemelde sterkte met aantal spellen en tegenstander, of code
   en gewichten beschikbaar zijn, licentie, taal, snelheid per beslissing,
   laatste activiteit en hoeveel werk de koppeling vraagt.
3. **Kiezen.** Geef hoogstens drie kandidaten die de moeite van testen waard zijn,
   en vergelijk ze met "zelf een neurale waardefunctie trainen".
4. **Rapporteren** in `BOT-ONDERZOEK.md`, met een duidelijk advies, de geschatte
   inspanning en de kans op succes. Stop daarna.

## Eisen aan een bruikbare bot
- Wint in 1v1 tot 15 minstens **65%** tegen de waardebot over minstens 400
  spellen, met beide kleuren op dezelfde kaarten.
- Gebruikt alleen informatie die de speler op dat moment kon weten.
- Snel genoeg voor simulaties: geef aan hoeveel trager hij is dan de waardebot
  en wat dat betekent voor de duur van een review.
- Draait op deze PC.

## Regels
- Houd gemelde en zelf gemeten cijfers gescheiden. Vermeld bronnen als link.
  Zeg het erbij als je iets niet kon controleren.
- Download vreemde code in een aparte, lege map. Voer niets uit voor je het
  bekeken hebt, en laad geen onbekende pickle- of modelbestanden die code
  kunnen uitvoeren.
- Vraag eerst toestemming voor grote installaties (zoals PyTorch of CUDA),
  betaalde diensten, accounts of lange trainingen.
- Stuur geen persoonlijke gegevens, projectbestanden of speldata naar externe diensten.
- Wijzig de bestaande motor niet. Experimenten horen in een nieuwe map of branch.
  Er kunnen andere sessies in deze map werken: kijk eerst met `git status`.
- Raak de homeserver niet aan.
- Houd rekening met licenties: Catanatron is GPL-3.0.
