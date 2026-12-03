# Test bestaande bots eerst, train later

Er bestaan bots die in 1 tegen 1 tot 15 punten volgens hun makers ver boven de gevraagde 65% tegen de waardebot zitten (**93 tot 99%**), maar **niets daarvan is door ons nagespeeld**, en geen van die cijfers geldt onder precies de regels van onze botmatch. Zelf gemeten haalt maar één speler de lat: een eenvoudige uitrolbot op onze Rust-motor wint **72,5% ± 4,4 over 400 spellen** met alleen toegelaten informatie. Die is ongeveer **20.000 keer trager per beslissing** dan de Rust-waardebot en dus onbruikbaar als speler binnen de simulaties, maar wel bruikbaar als sterkere maatstaf, leraar of zettenvoorsteller. **Op dit moment voldoet geen enkele bot aantoonbaar aan alle vier de eisen tegelijk.** Mijn advies is nog niets te trainen: bevestig eerst welke regels je echte spellen gebruiken, meet dan in enkele dagen de goedkoopste externe kandidaten in onze eigen opstelling, en beslis daarna tussen overzetten naar Rust en zelf een kleine neurale waardefunctie trainen.

In dit rapport betekent **zelf gemeten** dat het op deze pc is gemeten (Ryzen 7 3700X, 16 GB, RTX 3060 Ti, Windows 11). **Gemeld** betekent dat het van de maker of auteur komt en niet is nagespeeld. **Schatting** is rekenwerk of mijn oordeel. Er is geen externe botcode uitgevoerd en er is geen extern model- of pickle-bestand geladen. Stand van zaken: 3 december 2026.

## Alleen de uitrolbot haalt 65% in onze eigen metingen

Alle duels hieronder zijn 1v1 tot 15, zonder ruilen tussen spelers, op dezelfde kaarten met gewisselde kleuren, met de standaardregels van de motor. De eerste drie rijen bestonden al in het project ([botmatch.json](../review/botmatch.json)). De rest is voor dit onderzoek gemeten met [duel.py](../experiments/bot-onderzoek/duel.py), op dezelfde kaarten (20000 en hoger). De tijden zijn in Python gemeten terwijl 16 processen tegelijk liepen.

| Zelf gemeten duel | Spellen | Winst eerste bot (95%-marge) | ms per beslissing (eerste / tegenstander) |
|---|---|---|---|
| contender tegen waardebot (bestaand) | 400 | 47,8% ± 4,9 | 4,8 / 4,8 |
| AlphaBeta diepte 2 tegen waardebot (bestaand) | 400 | 53,8% ± 4,9 | 94 / 5,1 |
| AlphaBeta tegen contender (bestaand) | 400 | 58,0% ± 4,8 | 90 / 5,0 |
| AlphaBeta diepte 1 tegen waardebot | 400 | 42,2% ± 4,8 | 8,3 / 5,4 |
| AlphaBeta diepte 2 met snoeien tegen waardebot | 400 | 44,2% ± 4,9 | 40 / 5,2 |
| AlphaBeta diepte 2, herhaling | 400 | 55,8% ± 4,9 | 96 / 5,1 |
| AlphaBeta diepte 2 op een herschudde wereld | 400 | 57,5% ± 4,8 | 89 / 4,8 |
| Uitrolbot, 8 werelden, tegen waardebot | 200 | 58,0% ± 6,8 | 40 / 4,3 |
| **Uitrolbot, 32 werelden, tegen waardebot** | **400** | **72,5% ± 4,4** | 133 / 3,9 |
| Uitrolbot, 128 werelden, tegen waardebot | 100 | 82,0% ± 7,5 | 507 / 4,1 |
| Uitrolbot, 32 werelden, tegen AlphaBeta diepte 2 | 200 | 67,5% ± 6,5 | 141 / 82 |

De uitrolbot neemt de vijf beste zetten volgens de waardefunctie, speelt elke zet uit in N werelden uit `sample_world` met de Rust-waardebot, en kiest de zet met de meeste winsten. Bij 32 werelden ligt de ondergrens rond 68%, dus de sterkte-eis is gehaald. De 82% bij 128 werelden is veelbelovend maar telt maar 100 spellen. Eén kanttekening weegt zwaar: **de waardebot is ook het tegenstandermodel van de uitrolbot**. Tegen de waardebot voorspelt hij zijn tegenstander dus precies, wat hem vleit. De 67,5% tegen AlphaBeta toont dat de winst niet alleen uitbuiting is, maar een advies van deze bot veronderstelt wel dat de tegenstander als de waardebot speelt.

### Als speler in de simulaties is hij veel te traag

Er zijn twee verschillende soorten bruikbaarheid. Een **uitspeelbot** speelt elke stoel in elke gesimuleerde partij, typisch zo'n 476.000 simulaties per review bij 1024 werelden. Een **maatstaf, leraar of zettenvoorsteller** hoeft alleen op de echte beslissingen te draaien.

Zelf gemeten kost de uitrolbot met 32 werelden gemiddeld 97 ms per beslissing in één proces (mediaan 81 ms, [rollout_time.json](../experiments/bot-onderzoek/rollout_time.json)). De Python-waardebot doet dat in 3,8 ms op vergelijkbare stellingen, een factor 26. De Rust-waardebot, die de reviews echt gebruiken, doet het in ongeveer 5 µs ([speed_measure.json](../experiments/bot-onderzoek/speed_measure.json)), een factor van ongeveer 20.000. Het grootste deel daarvan zit in het uitspelen zelf, dus overzetten naar Rust lost dit niet op.

Twaalf bewaarde Rust-reviews met 1024 werelden duurden 32 tot 163 seconden, gemiddeld 69 ([web/games](../web/games)). Bij het opnieuw draaien van spel 113 ging ongeveer de helft van de tijd naar het klaarzetten van werelden in Python op één thread ([review_split.json](../experiments/bot-onderzoek/review_split.json)). Daaruit volgt als **schatting** voor een gemiddelde review: ongeveer 35 + 35 × N seconden, waarbij N zegt hoeveel trager de uitspeelbot per zet is dan de Rust-waardebot.

| N (schatting) | Voorbeeld | Review bij 1024 werelden | Bij 64 werelden |
|---|---|---|---|
| 1 | waardebot nu | ruim 1 minuut | enkele seconden |
| 5 tot 10 | klein eigen netwerk in Rust | 3,5 tot 6,5 minuten | onder 30 seconden |
| 13 tot 19 | AlphaBeta, als het in Rust dezelfde verhouding houdt | 8 tot 12 minuten | onder 1 minuut |
| 100 | graafnetwerk op GPU in batches | ongeveer 1 uur | ongeveer 4 minuten |
| 20.000 | uitrolbot met 32 werelden | ongeveer 8 dagen | ongeveer 12 uur |

Een bot die alleen in Python bestaat, kan alleen de Python-motor gebruiken. Daar duurde één adaptieve review van spel 101 al 79 minuten met de waardebot, en bij 1024 werelden zou dat uren zijn. **Een nieuwe uitspeelbot moet dus in de praktijk in Rust leven.** Als zettenvoorsteller is de uitrolbot daarentegen nu al haalbaar: bij ongeveer 100 beslissingen komt 32 werelden neer op zo'n 10 seconden extra per spel, 128 werelden op ongeveer een minuut (schatting). Of de winkansen en labels van een review merkbaar veranderen met een sterkere speler, is niet getest. Het getal betekent dan ook iets anders: de winkans bij sterker vervolgspel.

De tijden van na ongeveer 23.00 uur (uitrolbot 8 en 128, de enkelprocesmeting en de opsplitsing van spel 113) kunnen vertekend zijn doordat een andere sessie in de map actief was. Op de winstpercentages heeft dat geen betekenisvolle invloed.

### AlphaBeta gluurt vooruit, maar dat verklaart de 53,8% niet

De meegeleverde AlphaBeta heeft een fout in zijn vooruitkijken. Hij zet de verbeelde uitkomst in de actie zelf, terwijl de motor die negeert bij ontwikkelingskaarten en worpen ([tree_search_utils.py](../catanatron/catanatron/catanatron/players/tree_search_utils.py)). Ik heb dat vandaag met een klein testscript bevestigd: **alle vijf de takken voor "koop een kaart" trokken de echte bovenste kaart**, en de elf worptakken kregen willekeurige worpen die niet bij hun label pasten. De kansgewichten zijn wel op een toegelaten manier berekend, wat het lek verbergt. Twee open voorstellen upstream beschrijven hetzelfde ([PR #408](https://github.com/bcollazo/catanatron/pull/408), [PR #385](https://github.com/bcollazo/catanatron/pull/385)). Daarnaast bekijkt AlphaBeta bij de beurt van de tegenstander diens echte hand, inclusief ontwikkelingskaarten ([minimax.py](../catanatron/catanatron/catanatron/players/minimax.py)).

De bestaande 53,8% is dus gemeten met een bot die informatie gebruikte die hij niet mocht hebben. De zelf gemeten controle laat AlphaBeta beslissen op een herschudde wereld, waardoor kaartvolgorde, hand en toeval niet meer de echte zijn: **57,5% ± 4,8, tegenover 55,8% en 53,8% zonder die bescherming**. De marges overlappen, dus er is geen meetbaar voordeel van het lek en AlphaBeta blijft hoe dan ook onder de 65%. De rekenfout zelf zit ook in de beschermde variant. Hoe sterk een gerepareerde AlphaBeta is, is niet gemeten. De makers van een andere bot melden dat repareren in hun controles van 200 spellen geen meetbaar verschil gaf ([colonist-ai PLAN.md](https://github.com/OwenChen07/colonist-ai/blob/HEAD/PLAN.md)).

Ook de cijfers van anderen over AlphaBeta lopen sterk uiteen. De officiële ranglijst meldt 80% tegen de waardebot, maar over slechts 25 spellen ([documentatie](https://docs.catanatron.com/advanced/making-catanatron-stronger)). Een open melding komt in 1v1 op 35% met snoeien en 43% zonder, bij onbekend puntendoel ([issue #381](https://github.com/bcollazo/catanatron/issues/381)). Onze metingen passen bij het tweede beeld: ongeveer gelijkwaardig, en met snoeien slechter.

## Anderen melden ver boven 65%, onder andere regels

De meegeleverde Catanatron is gelijk aan de huidige upstream (commit `ecf9311`) en bevat geen getrainde gewichten ([repository](https://github.com/bcollazo/catanatron)). De auteur noemt zijn bots zelf niet bovenmenselijk ([blog](https://github.com/bcollazo/catanatron/blob/main/docs/BLOG_POST.md)). De vooruitgang zit in heel recente projecten van derden. Geen van de gevonden 1v1-bots ruilt met de tegenstander.

### Gemelde sterkte, niet nagespeeld

Alle rijen zijn 2 spelers. "F" is de Catanatron-waardebot, "AB:2" is AlphaBeta diepte 2.

| Kandidaat | Aanpak | Punten en regels | Gemelde sterkte (spellen, tegenstander) |
|---|---|---|---|
| [catanrl-v2](https://github.com/mcrco/catanrl-v2) | graafnetwerk van 0,54 miljoen parameters, zelfspel | 15; aflegen boven 9 | **95,06% tegen F** (5.000), eerlijk met gemiddelde over 16 werelden ([rapport](https://github.com/mcrco/catanrl-v2/blob/main/report/sections/recipe.typ)); nieuwere versie 96,52% (5.000) ([rapport](https://github.com/mcrco/catanrl-v2/blob/main/report/sections/deploy.typ)) |
| [catanrl, versie 1](https://github.com/mcrco/catanrl) | voorloper: eerst F nadoen, dan zelfspel | 15; aflegen boven 9 | 89,65% tegen F (2.000), eerlijk ([rapport](https://github.com/mcrco/catanrl/blob/HEAD/report/report.typ)) |
| [PeterLP123/catanatron-1v1](https://github.com/PeterLP123/catanatron-1v1) | zoekende planner in Rust met klein netwerk (NNUE-stijl) | 15; aflegen boven 9, vriendelijke rover, gebalanceerde dobbelstenen | 97,0% (291/300) en 97,3% (292/300) tegen F; 20/20 tegen AB:2 ([README](https://github.com/PeterLP123/catanatron-1v1#readme)) |
| [OwenChen07/colonist-ai](https://github.com/OwenChen07/colonist-ai) | netwerk met boomzoeken (AlphaZero-stijl) | 15; Colonist-regels zoals hierboven | latere netten 92,5 tot 97,25% tegen AB:2 (400 per net); eerdere stadia lager ([experimenten](https://github.com/OwenChen07/colonist-ai/blob/HEAD/archive/records-2026-10-22/experiments.md)) |
| [PR #407, "tactical player"](https://github.com/bcollazo/catanatron/pull/407) | handgeschreven heuristiek | **10**; verder onze regels | 75,1% tegen F (751/1.000), 72,1% tegen AB:2 (1.000) |
| [Team Blanc](https://github.com/AaravG42/catan-bot) | heuristiek, korte zoektocht, twee kleine netwerken | 10 | 83,5% tegen F (600) |
| [MakeNoMistakes](https://github.com/divyaanshNarkhede/catan-agent-makenomistakes) | één zet vooruit met geleerde winkansmodellen | 10 | 84,3% tegen F (1.000) |
| [Sai-durga-5](https://github.com/Sai-durga-5/Catan-Strategy-Bot) | handgeschreven evaluatie | 10 | 77,6% tegen F (1.000) |
| [CarterLagasse](https://github.com/CarterLagasse/catanatron-agents) | zelfspel in JAX | 10; eigen regelcorrecties | 74,6% tegen F (4.000) ([resultaten](https://github.com/CarterLagasse/catanatron-agents/blob/HEAD/catanatron/catanatron/jax_rl/RESULTS.md)) |
| [nauqs/rl-catan](https://github.com/nauqs/rl-catan) | zelfspel en zoeken | 10 | 48% tegen AB:2, 30 tot 43% tegen F |

### Beschikbaarheid, snelheid en koppelwerk

Snelheden komen van andere hardware en zijn niet vergelijkbaar met onze metingen. Het koppelwerk is een schatting.

| Kandidaat | Code en gewichten | Licentie | Taal | Gemelde snelheid | Laatste activiteit | Koppelwerk |
|---|---|---|---|---|---|---|
| catanrl-v2 | beide; gewichten als `.pt` in [releases](https://github.com/mcrco/catanrl-v2/releases) | **geen** | Python 3.11, C++, PyTorch | ongeveer 104 µs per zoeksimulatie op RTX 2070 Super | 3 dec 2026 | enkele dagen tot 2 weken |
| catanrl v1 | code; geen gewichten gevonden | **geen** | Python, C++ | 1.000 spellen in 13 tot 16 s, in batches op GPU | 10 okt 2026 | zelf trainen |
| PeterLP123 | beide; gewichten als JSON | GPL-3.0 | Rust, Python | 1,31 ms (97,0%) en 8,55 ms (97,3%) per beslissing | 1 dec 2026 | 3 tot 7 dagen |
| colonist-ai | code; geen gewichten gevonden | GPL-3.0 | Python | 1 tot 6 s per zet bij 800 simulaties | 29 okt 2026 | zelf trainen |
| PR #407 | code en kleine gewichtenfile | tak van GPL-3.0-project | Python | niet gevonden | 27 nov 2026 | uren om te meten |
| Team Blanc | beide (`.npz`) | GPL-3.0 | Python, C | tijdsbudget ongeveer 12,5 ms per beslissing | nov 2026 | 1 tot 3 dagen |
| MakeNoMistakes | beide | **geen** | Python | ongeveer 128 ms CPU per spel, zo gemeld | 1 dec 2026 | 1 tot 3 dagen, toestemming nodig |
| Sai-durga-5 | code | GPL-3.0 | Python | ongeveer 113 ms CPU per spel, zo gemeld | 4 nov 2026 | ongeveer 1 dag |
| CarterLagasse | beide (`.npz`) | GPL-3.0 | Python, JAX | niet gevonden | 6 nov 2026 | 2 tot 5 dagen |
| nauqs | code; gewichten niet nagekeken | MIT | Python, Rust | niet gevonden | 25 okt 2026 | niet de moeite |

De versies van catanrl mogen niet door elkaar worden gehaald. Versie 1 haalt 89,65% en heeft geen gepubliceerde gewichten. Versie 2 haalt rond 95% en heeft ze wel: dat heb ik vandaag op GitHub nagekeken, net als het ontbreken van een licentie. Het vrijgegeven net `puffer-graph2/full` ziet in ruwe vorm de ontwikkelingskaarten van de tegenstander en is alleen eerlijk met het middelen over werelden. De variant die dat niet nodig heeft (94,96%) zag niemand van ons tussen de releases.

Het bewijs van mcrco is het sterkste: duizenden spellen, beide stoelen en controles op verborgen informatie. PeterLP123 test op informatielekken, maar meet de kampioen tegen F op 300 spellen, minder dan onze eis van 400, en zijn logboek vermeldt eerder gevonden lekken en voorlopige cijfers ([RESULTS_LOG](https://github.com/PeterLP123/catanatron-1v1/blob/HEAD/docs/RESULTS_LOG.md)). De koppeling kopieert daar bovendien eerst de echte toestand en overschrijft daarna wat verborgen is ([lib.rs](https://github.com/PeterLP123/catanatron-1v1/blob/HEAD/catan_rs/src/lib.rs)), dus dat moet je zelf nalezen en testen. Een extra aanwijzing: een onafhankelijke auteur publiceert 5.000 spellen per koppel in 1v1 tot 15, waarin catanrl-v2 (met toestemming gebruikt) tegen vier andere netten 48 tot 55% haalt en tegen een vijfde slechts 36,6%, al zijn de zetten daar deels geloot voor afwisseling en spelen de bots dus niet op volle sterkte ([HexN Duel Corpus](https://huggingface.co/datasets/brsm/hexn-duel-corpus)). Er zijn dus mogelijk nog sterkere bots. Zijn auteur meldt in een niet-getoetste voorpublicatie 83,1% winst (74/89) tegen spelers uit de top 4% van een online ladder, waar de top 0,1% van de mensen tegen even sterke tegenstanders 62,7% haalt ([Zenodo](https://zenodo.org/records/24353439)). De code staat openbaar ([HexN](https://github.com/0xBrsm/HexN)), maar gewichten vond ik niet. De volledige paper is niet gelezen.

### De bronnen uit de opdracht brengen weinig op

De 82% van **Eli6th/catan-rl** is gemeten met 4 spelers tot 7 punten tegen eigen heuristieken ([experimenten](https://github.com/Eli6th/catan-rl/blob/HEAD/training/results/EXPERIMENTS.md)), en het zoeken kopieert de echte toestand met handen, kaartvolgorde en dobbeltoeval ([alpha.rs](https://github.com/Eli6th/catan-rl/blob/HEAD/rust/catan-env/src/alpha.rs)). Dat is geen eerlijk cijfer (MIT-licentie). **carla** is 4 spelers tot 10; de gepubliceerde 31,6% tegen drie waardebots (1.280 spellen) is van zijn handheuristiek, een getraind resultaat vond ik niet, en de repository heeft geen licentie ([benchmarks](https://github.com/rafxrs/carla/blob/HEAD/docs/benchmarks/README.md)). **Gendre en Kaneko** halen in 1v1 tot 10 een winst van 56,5% tegen JSettlers (10.000 spellen) na ongeveer 5 weken training; er is MIT-code voor de omgeving, geen gewichten ([arXiv](https://arxiv.org/pdf/2008.07079), [code](https://github.com/Swynfel/rust-catan)). **Deep Catan** is 4 spelers tot 10 en vergelijkt alleen met eigen eerdere versies (58% van 400), zonder code ([paper](https://www.lamsade.dauphine.fr/~cazenave/papers/DeepCatan.pdf)). De **LLM-studie** schrijft met taalmodellen een botprogramma en haalt in 1v1 tot 10 een winst van 54,1% tegen AlphaBeta, dat tegen zichzelf 51,0% haalt; die paper is maar deels via een samenvatting gelezen ([arXiv](https://arxiv.org/html/2506.04651v2)). **JSettlers** is regelgebaseerd Java (GPL-3.0) en vraagt veel koppelwerk ([repository](https://github.com/jdmonin/JSettlers2)). Ook de oudere 4-spelerprojecten met eigen motor, zoals [Charlesworth](https://settlers-rl.github.io/) (geen licentie, stil sinds 2022), vallen af.

## Bevestig eerst je spelregels

De botmatch en de reviews gebruiken alleen `vps_to_win=15`. De rest zijn motorstandaarden: **aflegen boven 7, geen vriendelijke rover, gewone dobbelstenen** ([game.py](../catanatron/catanatron/catanatron/game.py), [botmatch.py](../review/botmatch.py)). Colonist ranked 1v1 gebruikt volgens een gids op de Colonist-blog uit 2023 **aflegen boven 9, vriendelijke rover en gebalanceerde dobbelstenen** ([Colonist-blog](https://blog.colonist.io/ranked-1v1-comprehensive-strategy-guide-colonist-io)).

| Opstelling | Punten | Aflegen boven | Vriendelijke rover | Gebalanceerde dobbelstenen | Ruilen tussen spelers |
|---|---|---|---|---|---|
| Onze botmatch | 15 | 7 | nee | nee | nee |
| Onze bewaarde reviews | 15 | 7 | nee | nee | ja, eenvoudige 1-voor-1 |
| catanrl, basisregels | 15 | 9 | nee (een latere versie traint er wel op) | niet in de basisregels | nee |
| PeterLP123, colonist-ai, HexN-corpus | 15 | 9 | ja | ja | nee |
| PR #407 | 10 | 7 | nee | nee | nee |
| Colonist ranked 1v1 | 15 | 9 | ja | ja | door spelers |

De bewaarde 1v1-reviews die ik naliep, zijn partijen die de demogenerator zelf speelt ([generate.py](../review/generate.py)). **Welke regels gebruiken de spellen die je echt wil beoordelen?** Als het Colonist-regels zijn, is er werk dat losstaat van de botkeuze. Het spelbestand bewaart geen afleglimiet of roverinstelling ([gamefile.py](../review/gamefile.py)), ik vond geen gebalanceerde dobbelstenen in de meegeleverde motor, en de bestaande vriendelijke rover kijkt naar de **echte punten inclusief verborgen puntenkaarten** ([actions.py](../catanatron/catanatron/catanatron/models/actions.py)). Wie die aanzet, lekt dus informatie via de toegelaten zetten; mcrco meldt hetzelfde probleem ([rapport](https://github.com/mcrco/catanrl-v2/blob/main/report/sections/deploy.typ)).

Ruilen is een tweede aandachtspunt. Bewaarde spellen bevatten ruilvoorstellen en AlphaBeta kan die niet doorrekenen. Elke nieuwe bot moet ruilvragen zelf afhandelen of aan de waardebot doorgeven. Sterkte mét ruilen is voor geen enkele kandidaat bekend. Het kaartprobleem is in 1v1 wel klein: met een zichtbare bank is de grondstofhand van de tegenstander af te leiden, zodat alleen zijn ontwikkelingskaarten, de stapel en het toeval verborgen zijn. mcrco meet dat die kaarten kennen hooguit ongeveer een procentpunt waard is ([rapport](https://github.com/mcrco/catanrl/blob/HEAD/report/report.typ)).

## Drie kandidaten tegenover zelf trainen

Ik kies op bruikbaarheid voor ons, niet alleen op het hoogste cijfer. **PeterLP123** komt eerst: 15 punten, GPL-3.0 zoals onze motor, gewichten als JSON (geen code-uitvoering bij laden) en een evaluatie in Rust die in principe in onze motor past. **catanrl-v2** is tweede, als sterkste ijkpunt en mogelijke leraar. **PR #407** is derde als goedkope proef: gebouwd op exact onze commit en op onze regels behalve het puntendoel. Team Blanc is de reserve als PR #407 tegenvalt. Alle kansen en inspanningen hieronder zijn **mijn schatting**.

| Optie | Inspanning | Kans op 65% of meer in onze opstelling | Kans als uitspeelbot met aanvaardbare reviewtijd | Grootste risico |
|---|---|---|---|---|
| PeterLP123 RN v1 | 3 tot 7 dagen meten en koppelen; 1 tot 2 weken extra voor Rust | ongeveer 75 tot 80% | ongeveer 40% | getraind op andere regels; snelheid |
| catanrl-v2 | enkele dagen tot 2 weken | ongeveer 90% als het draait | ongeveer 15% | geen licentie; Windows niet bevestigd |
| PR #407 | een halve tot hele dag meten; dagen voor Rust | ongeveer 70% | laag tot matig | 10 punten; snelheid onbekend |
| Eigen kleine neurale waardefunctie in Rust | 1 tot 3 weken | ongeveer 35% in de eerste ronde, 60% na enkele rondes | hoog als de sterkte er is | sterkte niet bewezen |

Voor **PeterLP123** is 1,31 ms per beslissing gemeld. Zou dat in onze motor zo blijven, dan is N ongeveer 260: zo'n 2,5 uur per review bij 1024 werelden en 10 minuten bij 64. Dat is een ruwe schatting over verschillende hardware heen. De Rust-planner moet gebouwd worden (cargo staat er; extra bouwgereedschap kan een installatie vragen) en zijn code moet eerst gelezen zijn.

**catanrl-v2** vraagt PyTorch met CUDA, een C++-motor en eigen CUDA-kernels ([pyproject](https://github.com/mcrco/catanrl-v2/blob/main/pyproject.toml)). Dat is een grote installatie waarvoor eerst jouw toestemming nodig is. De `.pt`-bestanden zijn op pickle gebaseerd en mogen alleen met `weights_only=True` of in afzondering worden geladen. Als uitspeelbot zou een graafnetwerk alleen werken met duizenden simulaties tegelijk in batches op de GPU, wat onze motor niet kan. Uit het tempo van versie 1 volgt grofweg N rond 100, op andere hardware.

**Zelf trainen** heeft een goede startpositie. Zelf gemeten speelt de Rust-waardebot ongeveer **7.100 volledige spellen per seconde** op 16 threads, dus data maken is geen probleem. Er zijn 614 kenmerken per stelling in Python, maar nog geen kenmerken, opname of netwerk in Rust, en PyTorch staat niet geïnstalleerd. Of het past bij Python 3.14 in de projectomgeving is niet nagekeken. Een klein netwerk hoeft in de simulaties niet op de GPU: met de rekenstap handmatig in Rust schat ik N op 5 tot 10 (heel klein net) of 20 tot 50 (breder net). Het werk omvat kenmerken in Rust met een controletest, een dataopnemer, een trainingsscript, export, inferentie en botmatch.

Over de slaagkans spreken de aanwijzingen elkaar tegen, en dat komt door het recept. De auteur van Catanatron kreeg met een klein netwerk op 7 miljoen voorbeelden de handgeschreven waardefunctie niet geklopt ([logboek](https://github.com/bcollazo/catanatron/blob/main/docs/RESULTS_LOG.md)), en Team Blanc meldt dat een lagere voorspelfout niet altijd sterker spel gaf ([README](https://github.com/AaravG42/catan-bot#readme)). Daartegenover haalt mcrco met een graafnetwerk en herhaald zelfspel zonder nadoen 85 tot 87% tegen F in 8,75 uur op een RTX 2070 Super met 31 GB geheugen ([rapport](https://github.com/mcrco/catanrl/blob/HEAD/report/report.typ)). Een eenvoudig netwerk dat alleen uitkomsten van de waardebot leert, kan dus goed tekortschieten. Een lerende lus slaagt waarschijnlijker, maar met een graafnetwerk wordt de bot trager als uitspeelbot. Onze 16 GB is de helft van zijn geheugen, en de trainingstijd op deze pc is onbekend. De uitrolbot kan als leraar dienen: ongeveer 2.500 spellen per uur met beide stoelen op 32 werelden (schatting uit het zelf gemeten duel).

### Licenties bepalen wat we mogen overnemen

Catanatron en onze Rust-versie zijn **GPL-3.0**. Privégebruik is vrij; wie het geheel verspreidt, moet het onder GPL-3.0 met broncode doen. Code van PeterLP123, Team Blanc, Sai-durga-5, CarterLagasse en colonist-ai past daarbij. **Zonder licentie** (catanrl, catanrl-v2, MakeNoMistakes, carla, Charlesworth) geldt in principe "alle rechten voorbehouden": niet kopiëren, aanpassen of verspreiden zonder toestemming van de maker. Het graafnetwerk van catanrl v1 is bovendien overgezet uit Canopy, dat volgens mcrco zelf geen licentie heeft ([rapport](https://github.com/mcrco/catanrl/blob/HEAD/report/report.typ)); de Canopy-repository gaf vandaag een 404. Een methode zelf opnieuw bouwen is iets anders dan code overnemen. Dit is geen juridisch advies.

## Menselijke data helpen nauwelijks, en Colonist stelt grenzen

Ik vond **geen enkele openbare dataset met menselijke 1v1-spellen tot 15 punten**.

| Bron | Inhoud | Voorwaarden en status |
|---|---|---|
| [STAC-corpus](https://www.irit.fr/STAC/corpus.html) | 45 spellen met mensen op aangepaste JSettlers, vooral dialoogannotaties | CC BY-NC-SA 4.0; volledigheid van speltoestanden niet nagekeken |
| [STACSettlers](https://github.com/ruflab/StacSettlers) | databasedump met menselijk spelverloop | repository GPL-3.0; aantal spellen en datalicentie niet vermeld |
| [Dobre en Lascarides](https://cdn.aaai.org/ojs/13014/13014-52-16531-1-2-20201228.pdf) | 60 spellen, 4 spelers, door de auteurs zelf "very low" genoemd | gebruikt voor frequenties per actietype |
| [Catan-data](https://github.com/Catan-data) | 43.947 Colonist-spellen met 4 spelers, volgens een [derde project](https://github.com/eyalturgal/catan-strategizer) | offline (404); herkomst en rechten niet te controleren |
| [Catan Trainer](https://github.com/dglass211/catan-placement-data) | totalen over openingsplaatsingen uit 431 spellen met 4 spelers | CC BY 4.0; geen losse spellen |
| [TwoSheep.io-analyse](https://blog.twosheep.io/2024/02/secrets-of-1v1-masters.html) | totalen over 1v1: eerste speler wint 56% | geen download; kleine steekproef |
| [HexN Duel Corpus](https://huggingface.co/datasets/brsm/hexn-duel-corpus) | **105.000 volledige 1v1-spellen tot 15, van zes neurale bots, geen mensen** | CC BY-NC 4.0 (niet commercieel); andere regels en motor |

Kaggle en Hugging Face leverden verder alleen heel kleine, kunstmatige of niet-relevante sets op. Het HexN-corpus is de bruikbaarste vondst voor onderzoek, maar het is botdata onder niet-commerciële voorwaarden en met vriendelijke rover en gebalanceerde dobbelstenen.

De [Colonist-voorwaarden](https://colonist.io/terms) (volgens het onderzoek bijgewerkt op 6 oktober 2026) verbieden zonder schriftelijke toestemming het verzamelen van replays en statistieken, **ook handmatig**, het aanspreken van interne API's buiten de gewone interface, en **het gebruik van inhoud of data van de dienst om AI-modellen of automatische beslissystemen te trainen of te verbeteren**. Mijn lezing is dat dit ook trainen op je eigen replays kan raken. De README noemt een omzetter voor opnames met ColonyHistorian als volgende stap ([README](../README.md)): vraag daarvoor best eerst toestemming aan Colonist, en gebruik voor training alleen zelfspel. De tekst is via een samenvattend hulpmiddel gelezen, dus controleer de exacte bewoording op de pagina zelf. Colonist treedt intussen op tegen valsspeelbots, met 52 geblokkeerde botaccounts ([blog](https://blog.colonist.io/cheat-bots-in-colonist/)). De koppelingen waarmee sommige projecten live op Colonist speelden, nemen we niet over.

## Advies: meet enkele dagen, beslis dan

**Train nu nog niets en bouw de uitrolbot niet in als uitspeelbot.** Eerst heb ik van jou twee antwoorden nodig: welke regels de te beoordelen spellen gebruiken, en of je vooral betere winkansen wil (sterkere uitspeelbot) of vooral betere zetsuggesties (voorsteller op de echte beslissingen). Voor het tweede ligt er al een werkend bewijs: de uitrolbot, tegen een kost van seconden tot een minuut per spel.

| Stap | Wat | Inspanning (schatting) | Doorgaan als |
|---|---|---|---|
| 0 | Regels en doel bevestigen | jouw beslissing | |
| 1 | PR #407 in een aparte map nalezen en meten, minstens 400 gepaarde spellen op 15 punten | een halve tot hele dag | 65% of meer: bruikbaar ijkpunt en voorbeeld voor heuristieken |
| 2 | PeterLP123 RN v1 nalezen, bouwen, op informatielek testen en meten, onder zijn regels én de jouwe | 3 tot 5 dagen | 65% of meer onder jouw regels, en de snelheid in Rust ziet er haalbaar uit |
| 3a | Als stap 2 slaagt: evaluatie overzetten in onze Rust-motor | 1 tot 2 weken | reviewtijd blijft aanvaardbaar |
| 3b | Zo niet: eigen kleine waardefunctie trainen op zelfspel, met de uitrolbot als extra leraar | 1 tot 3 weken | 65% of meer over 400 spellen; PyTorch pas na jouw toestemming |

Los daarvan kun je zelf aan mcrco toestemming vragen om catanrl-v2 als ijkpunt te gebruiken; de HexN-auteur kreeg die blijkbaar. Ik heb niemand gecontacteerd. De kans dat dit traject een bot oplevert die in onze opstelling 65% haalt, schat ik hoog (ongeveer 85%). De kans dat die binnen enkele weken ook snel genoeg is voor reviews bij 1024 werelden, schat ik rond 50 tot 60%; bij 64 tot 256 werelden hoger.

Niet gecontroleerd zijn: elk extern sterktecijfer, de bouwbaarheid op Windows, de snelheid van externe bots op deze pc, Catan-discussies op Reddit en Discord, de betaalde MCTS-paper van Szita en anderen, en de sterkte van AlphaBeta op diepte 3 of na reparatie.

## Conclusie

De vraag is verschoven van "bestaat er een sterkere bot" naar "wat mag hij kosten". De waardebot is in 1v1 een zwakke bovengrens: onze eigen uitrolbot vindt al ongeveer 20 tot 30 procentpunten ruimte boven gelijk spel, en meerdere externe projecten melden nog veel meer. Dat betekent ook dat de huidige winkansen beschrijven wat er gebeurt als beide spelers daarna als de waardebot spelen. Een sterkere uitspeelbot kan zetten anders beoordelen, en dat is het toetsen waard op enkele bewaarde spellen voordat er weken in snelheid gaan.

Twee zaken verdienen aandacht, welke bot je ook kiest. Controleer elke externe bot zelf op informatielekken, want zelfs de meegeleverde AlphaBeta keek ongemerkt naar de volgende kaart. En leg de regels vast vóór de eerste training: een netwerk dat op de verkeerde afleglimiet of rover leert, moet je misschien opnieuw trainen. **Ik stop hier en wacht op je beslissing.**
