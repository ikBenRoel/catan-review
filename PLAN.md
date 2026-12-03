# Plan: de simulaties van Catan Review herschrijven in Rust

## Doel

Een review veel sneller maken zonder de beoordelingen te veranderen.

## Uitgangspunt (gemeten)

- Bijna alle rekentijd zit in het uitspelen van spellen met de waardebot.
- Profiel van 15 gesimuleerde spellen op 1 core (delen overlappen):
  waardefunctie 43%, zetten uitvoeren 23%, spel kopiëren 20%,
  langste weg 19%, zetten opsommen 12%.
- Lopende review (adaptief, 16 workers, Windows): ongeveer 13 simulaties/s.

## Wat gaat naar Rust, wat blijft

| Naar Rust | Blijft in Python |
|---|---|
| Spelstatus, regels, zetten opsommen en uitvoeren | Webpagina en server |
| Waardefunctie en waardebot (alleen `base_fn`) | Spelbestanden laden en controleren |
| Uitspelen van een wereld, verdeeld over alle threads | Verborgen informatie (`infoset.py`) |
| | Kandidaten, stopregel, labels (`analyze.py`) |

Koppeling: Python maakt de wereld met `sample_world`, geeft de toestand en een
seed aan Rust (via PyO3) en krijgt per optie gewonnen/verloren terug.
De Python-motor blijft beschikbaar als terugval en als referentie.

## Stappen

| # | Stap | Klaar wanneer |
|---|---|---|
| 0 | Rust en C++ Build Tools installeren. Vaste set testposities en Python-tijden vastleggen. Nagaan of Python zelf bij dezelfde seed altijd hetzelfde geeft. | Referentiecijfers opgeslagen |
| 1 | Bord, kaart en spelstatus, plus het overzetten van een Python-toestand naar Rust | Elke testpositie komt veld voor veld gelijk over |
| 2 | Regels: mogelijke zetten en uitvoeren, inclusief langste weg, grootste leger, rover, ruilen, ontwikkelingskaarten | Over duizenden spellen bij elke stap dezelfde zetten en dezelfde toestand |
| 3 | Waardefunctie en bot | Zelfde score (op afrondingsruis na) en zelfde gekozen zet op elke positie |
| 4 | Uitspelen met alle threads | Snelheid gemeten: **beslismoment** |
| 5 | Koppelen aan `analyze.py`, met keuze Python of Rust | Bestaande tests slagen, lektest ook met Rust |
| 6 | Volledige review met beide motoren vergelijken | Winkansen verschillen niet meer dan de simulatieruis |
| 7 | Optioneel: `home` laten meerekenen via SSH | Alleen als het na stap 6 nog de moeite is |

## Beslismoment na stap 4

- Minstens 10 keer sneller per core: doorgaan.
- Minder: eerst profileren en bijsturen voor er gekoppeld wordt.

Mijn schatting is 20 tot 50 keer per core. Dat is niet gemeten.

## Aandachtspunten

- **Volgorde van zetten.** Bij gelijke score kiest de bot de eerste zet.
  Catanatron gebruikt op enkele plaatsen sets, waarvan de volgorde per
  Python-proces kan verschillen. Rust krijgt een vaste volgorde; stap 0 gaat
  na wat dat betekent voor de vergelijking.
- **Toeval.** Rust krijgt een eigen toevalsgenerator. Voor de vergelijking
  worden dobbelstenen, getrokken en gestolen kaarten meegegeven. Losse
  werelden geven daarna niet dezelfde uitslag als in Python, alleen dezelfde
  verdeling.
- **Gedrag van de bot.** De bot wordt eerst exact nagebouwd, ook waar het
  beter kan. Verbeteringen komen daarna, apart en meetbaar.
- **Licentie.** Catanatron is GPL-3.0. Een verspreide Rust-versie valt daar
  ook onder.
- **`home`.** Daar verandert niets zonder dat je dat vraagt.

## Resultaten (3 december 2026)

| # | Resultaat |
|---|---|
| 0 | 278 testposities. Python geeft bij dezelfde seed niet hetzelfde spel (45 van 48 spellen anders bij een andere hash seed); met vaste volgorde wel |
| 1 | Alle testposities veld voor veld gelijk |
| 2 | 5000 willekeurige spellen (8,1 miljoen stappen) en 32 opgeslagen spellen zonder verschil |
| 3 | 556 botspellen: dezelfde zetten, 327.156 scores exact gelijk |
| 4 | Ongeveer 700 keer sneller per core (gemeten terwijl de machine belast was) |
| 5 | Keuze op de importpagina en `build.py --engine`; Rust is de standaard zodra het gebouwd is |
| 6 | Review van 1v1 game 101: Python wijkt niet meer van de referentie af dan Rust zelf. Python 79 min op 16 workers, Rust gemiddeld 52 s op 16 threads |
| 7 | Niet gedaan: na stap 6 lijkt het niet nodig |

**Geleerd bij stap 6.** Welke van twee even goede zetten de bot neemt, verandert
de winkansen sterk (bijvoorbeeld 15% tegen 28%). Met de vaste volgorde uit
stap 0 slaagde stap 6 niet. De Rust-simulaties bootsen daarom de volgorde van
gewone Python na (`rust/src/pyorder.rs`).

**Nagebouwd, niet verbeterd.** Wordt een weg doorgesneden, dan kan Catanatron
de langste weg (2 punten) geven aan een weg korter dan 5.

## Later, los hiervan

- Zwakke opties vroeger laten vallen (`review/tune.py` meet dat).
- Een neuraal netwerk of GPU, alleen als Rust niet genoeg is.
