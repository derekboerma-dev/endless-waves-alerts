# Endless Waves – proces en keuzes

Centraal logboek van alle keuzes, zodat een volgend gesprek hier verder kan. Bijgewerkt: 9 november 2026.

## 1. Waar staat wat

| Wat | Waar |
|---|---|
| Repository (code, instellingen, data) | github.com/derekboerma-dev/endless-waves-alerts (openbaar) |
| iPhone-app (GitHub Pages) | https://derekboerma-dev.github.io/endless-waves-alerts/ (op beginscherm gezet) |
| Onderzoek "Endless Waves" (ranglijst 45 regio's) | Claude-doc "Endless Waves", tab Data-ranglijst |
| Methode van het onderzoek | Projectdocument `claude/Endless Waves methode.md` |
| Werking van het meldsysteem | `README.md` in de repository (ook als projectdocument) |
| Dit logboek | `PROCES.md` in de repository (ook als projectdocument) |
| Spotcriteria en drempels | `config/spots.json` |
| Quiver voor de app | `docs/quiver.json` |

## 2. Hoe het begon

1. **Gezinsvakantie juli–augustus.** Bali/Bingin-achtig, minder verwesterd, villa bij goede surf, iets voor de kinderen (5 en 7), koffie en yoga voor Dereks partner. Onderzocht: Lombok, Sumbawa, Sri Lanka, Siargao, Midden-Amerika, Mexico, Brazilië, Marokko, Portugal en meer.
2. **Werken op afstand, enkele weken, zonder gezin.** De criteria werden, in volgorde: golfconsistentie, golfkwaliteit, reisafstand, budget.
3. **Kritiek van Derek.** Taghazout was te hoog ingeschat, en de bronnen waren niet vergelijkbaar. Daarop is de **Endless Waves-methode** opgezet.

## 3. Endless Waves-methode (onderzoek)

- **Data:** ERA5-heranalyse (Open-Meteo), 2020–2024, elk uur. Golfpunt minstens 0,35° uit de kust in de richting van de swell.
- **Spotcriteria:** uit de Surfline spot guides. Waar die ontbreken: surf-forecast.com, met een zekerheidslabel (A: alleen Surfline, B: gemengd, C: alleen surf-forecast).
- **Goede dag:** minstens 2 ochtenduren (07–11) waarin alles klopt:
  - swellrichting binnen de bogen van de spot;
  - Tp ≥ 10 s;
  - Hs binnen het bereik van de spot;
  - offshore wind (±22,5° marge) of ≤ 6 kn.
- **Strenge variant:** Tp ≥ 12 s, 3 uur, geen windstilte-regel. Index = gemiddelde van basis en streng over de beste 3 maanden.
- **Getoetst** op Anchor Point en Coxos (seizoenen kloppen met Surfline). Vijf fouten gevonden en hersteld:
  - ontbrekende ERA5-data eind 2024;
  - golfpunt aan de lijzijde van eilanden;
  - verkeerd gelezen hoogteteksten;
  - big-wave-spots in de selectie;
  - aanvulling via surf-forecast nodig.
- **Uitkomst:**
  - Top wereldwijd: Lombok, Bali, Peru Lobitos, Mentawai, Oaxaca, Chicama.
  - Europa: Peniche (69% goede dagen jan–mrt) is beter dan Hossegor en Sagres (±60%), Taghazout (55%) en Ericeira (51%).
  - Taghazout is dus niet consistenter dan de Portugese westkust, wat past bij Dereks ervaring.
- **Bekende zwakte:** passaatwind-eilanden worden onderschat (Barbados, Malediven, Mauritius en andere).

## 4. Meldsysteem (Endless Waves Alerts)

### Waarom deze opzet
- Claudes cloudomgeving mag Open-Meteo niet bereiken, GitHub wel. Daarom haalt een **GitHub Action** de data op en bewaart die in de repository. Chrome, de computer en een inlog zijn niet nodig.
- Surfline-meldingen vergeleken: per spot en per moment, geen reeksen, geen vergelijking tussen bestemmingen en geen mate van zekerheid. **Keuze:** eigen systeem voor het vroege signaal en het vergelijken; Surfline (12 dagen) blijft de controle vóór het boeken.
- Bestaande GitHub-projecten bekeken (surfs-up, surf-check, Surf_Alert_Northsea, mcp-surf-forecast). Niets dekte de behoefte. Ideeën overgenomen: ntfy-push, daglicht en windstoten, strengere eisen bij langere termijn.

### Werking
1. **`scripts/fetch.py`** (dagelijks 07:40 UTC en na elke push op config/scripts) haalt van Open-Meteo, voor 16 dagen:
   - golven, apart voor ECMWF (`ecmwf_wam025`, ±15 dagen), GFS (`ncep_gfswave025`, 16 dagen) en sinds 16 nov DWD EWAM (`dwd_ewam`, ±5 km, ±3 dagen);
   - wind (`ecmwf_ifs025`, `gfs_seamless`, `icon_seamless`), met windstoten, zonsopkomst en zonsondergang;
   - getij per spot (`sea_level_height_msl`, ±9 dagen).
2. **`scripts/analyze.py`** doet het volgende:
   - toetst per spot en per dag (Endless Waves-definitie, alleen daglicht);
   - geeft een conditiegraad 0–4;
   - zoekt reeksen per regio en past de drempels per regio toe;
   - onthoudt wat al gemeld is in `state/alerted.json`;
   - schrijft `docs/data.json` voor de app, `out/alerts.json`, `out/report.html` en `out/ntfy.txt`.
3. **Push via ntfy** bij een nieuwe reeks, een reeks die zekerder wordt of een melding die vervalt. *Staat nog on hold* (zie §7).
4. **Archief:** elke dag `data/archive/<datum>.json.gz`, om later te meten hoe vaak meldingen uitkwamen.

### Zekerheid
- **Bevestigd:** begint over ≤ 3 dagen.
- **Waarschijnlijk:** begint over 4–7 dagen.
- **Kans:** begint over 8 dagen of later. Vanaf dag 8 telt een dag alleen als alle modellen met data het eens zijn. Heeft er maar één model data, dan moet die dag ook volgens de strenge variant goed zijn.

### Drempels per regio
Lager voor dichtbij en goedkoop, hoger voor ver en duur (keuze van Derek).

| Regio | Melden bij |
|---|---|
| Wijk aan Zee en Zandvoort (thuisspots) | 1 goede sessie, maximaal 3 dagen vooruit, hele daglichtperiode |
| Vendée (Bud Bud), Crozon (Lostmarc'h) | ≥ 2 dagen op rij |
| Cap Ferret | ≥ 3 dagen, waarvan ≥ 1 streng |
| Zuidwest-Frankrijk (Hossegor–Guéthary) | ≥ 3 dagen, waarvan ≥ 1 streng of krachtig |
| Peniche, Sagres | ≥ 3 dagen, waarvan op ≥ 2 dagen beide modellen eens |
| Taghazout | ≥ 4 dagen, ≥ 2 krachtig, op ≥ 2 dagen beide modellen eens |

### Spots en criteria

| Groep | Spot | Hs (m) | Getij | Bron richting |
|---|---|---|---|---|
| Nederland | Wijk aan Zee | 0,8–2,0 | half | eigen schatting (Tp ≥ 6 s) |
| Nederland | Zandvoort | 0,4–2,0 (op de spot) | alle (nog te leren) | eigen schatting, afgesteld op waarneming 22 nov |
| Frankrijk | Bud Bud | 1,0–2,1 | half, liefst opkomend | eigen regels (Bud Bud-skill) |
| Frankrijk | La Sauzaie | 1,0–2,5 | half | surf-forecast |
| Frankrijk | Lostmarc'h, La Palue | 1,0–2,1 | half | surf-forecast |
| Frankrijk | Cap Ferret, Le Truc Vert | 1,0–2,1 | half | surf-forecast |
| Frankrijk | La Gravière | 1,0–2,5 | half | surf-forecast (hoogte Surfline) |
| Frankrijk | Les Cavaliers | 1,0–2,1 | half | surf-forecast |
| Frankrijk | Lafitenia | 1,0–2,8 | half | surf-forecast (hoogte Surfline) |
| Portugal | Supertubos | 1,3–2,3 | laag–half | Surfline |
| Portugal | Lagide | 0,8–2,3 | half | surf-forecast (hoogte Surfline) |
| Portugal (Sagres) | Tonel | 0,8–2,3 | alle | surf-forecast (hoogte Surfline) |
| Portugal (Sagres) | Beliche | 1,2–3,5 (beschut: heeft meer swell op zee nodig) | half | surf-forecast |
| Taghazout | Anchor Point | 1,3–3,5 | alle | Surfline |
| Taghazout | Killer Point | 1,3–3,5 | alle | surf-forecast |
| Taghazout | Boilers | 1,3–3,0 | alle | surf-forecast (hoogte Surfline) |

- Hs-maximum 2,1 m voor beachbreaks is een keuze van Derek: hoger is vaak te groot. Riffen en points mogen hoger.
- Getijvoorkeuren zijn aannames, behalve Bud Bud (eigen regels) en Killer Point en Banana Point (surf-forecast).

### Conditiegraad (app)
- **Top:** goede dag én krachtig (Hs ≥ 1,5 m en Tp ≥ 12 s) of streng goed.
- **Goed:** voldoet aan de definitie.
- **Redelijk:** één voorwaarde net niet, of 1 goed uur.
- **Matig:** twee voorwaarden niet.
- **Slecht:** drie of meer niet (grijs, "niets te surfen").

### Beste tijd per dag
Het blok van 1–3 daglichturen waarin swellrichting, periode, golfhoogte en wind kloppen. Een blok met het juiste getij, zwakke offshore wind en langere periode gaat voor. Getijtijden zijn afgerond op het hele uur (±30 min).

### Plankadvies (Dereks quiver)

| Plank | Wanneer |
|---|---|
| Onfire 6'0 (35 L) | < 1,0 m (NL < 1,2 m) of Tp < 8 s |
| Morris 6'4 Waterskate (round tail, breed) | 1,0–2,2 m zachte, vollere golven (Tp < 10 s); niet bij hol (correctie van Derek: de Morris is een round tail, geen pintail) |
| Channel Islands Happy Everyday 5'11 | 1,0–1,8 m, schoon, langere periode |
| Bitch Boards 6'4 HP | ≥ 1,8 m, steil/hol of krachtige groundswell, ook grote dagen (geen echte step-up in de quiver) |
| Lost 7'2 (shaper Matt "Mayhem" Biolos) | < 0,8 m en korte periode: glijden op slappe dagen. Uitgezocht: met 20½ × 2⅝ (± 42 L) een mid-length, geen step-up en geen longboard |

### Wetsuitadvies (watertemperatuur overdag, Open-Meteo `sea_surface_temperature`)
| Water | Wetsuit |
|---|---|
| ≥ 24 °C | boardshort of lycra |
| 21–24 °C | shorty of 2 mm |
| 18–21 °C | 3/2 |
| 15–18 °C | 4/3 |
| 12–15 °C | 5/4 + booties |
| < 12 °C | 5/4 of 6/5 + booties, handschoenen en cap |

Bij luchttemperatuur onder 8 °C één stap dikker.

## 4b. Rekenmodel (stand 16 november 2026)

Dit is de hele rekenketen van ruwe modeldata tot graad en melding. De code staat in `scripts/analyze.py`; de instellingen in `config/spots.json`.

### Stap 1 – Ophalen (`fetch.py`, `buoy.py`)

| Wat | Bron | Bijzonderheden |
|---|---|---|
| Golven | Open-Meteo marine: ECMWF WAM, GFS Wave (16 dagen) en DWD EWAM (±5 km, ±3 dagen), per uur | Per regio één punt op zee (30–50 km uit de kust) en per spot een punt 0,3° zeewaarts van de spot. Plus de swell/windzee-verdeling voor ECMWF: EWAM, na dag 3 aangevuld met Météo-France MFWAM. Spots worden met 6 tegelijk opgehaald. |
| Wind | Open-Meteo: ECMWF IFS, GFS en DWD ICON, per uur, in knopen, plus zonsopkomst en -ondergang | De eerste 48 uur worden vervangen door een fijnmazig model: KNMI HARMONIE (NL), Météo-France AROME (FR), ICON-EU (PT, MA). |
| Getij | Open-Meteo `sea_level_height_msl` per spot (±9 dagen) | Bevat ook opzet door wind; hoog- en laagwater op het hele uur. |
| Watertemperatuur | Open-Meteo `sea_surface_temperature` | Voor het wetsuitadvies. |
| Metingen Wijk aan Zee | Rijkswaterstaat: boei IJgeul 1 (golf), IJmuiden buitenhaven (wind) | Alleen voor de thuisspot. Elke run 10 dagen terug; uurwaarden bewaard in `state/obs.json` (120 dagen). |

**Tijdzones.** Alle tijden worden omgerekend naar de kloktijd van de regio (`tz` per regio, `scripts/tzfix.py`). Dat gebeurt bij het ophalen en nog eens bij het rekenen, zodat ook oude archieven kloppen.

### Stap 2 – Welk golfpunt per spot (`marine_for`)

Het punt bij de spot telt alleen als het echt op zee ligt: mediane golfhoogte minstens 75 % van het regiopunt en een periode boven 0. Anders geldt het regiopunt. Reden: een rastercel die half op land valt, geeft 0 m of gedempte golven.

### Stap 3 – Golf op open zee per uur (`sea_state`)

- **ECMWF** levert alleen het totaal: hoogte, piekperiode en gemiddelde richting. Sinds 16 nov krijgt ECMWF de verdeling over swell, tweede swell en windzee van **DWD EWAM** (Europa, ±5 km; anders Météo-France MFWAM). Die verdeling wordt zo geschaald dat de totale energie gelijk blijft aan ECMWF (`with_partitions`).
- **GFS** levert ook de losse onderdelen: swell, tweede swell en windzee, elk met hoogte, periode en richting.
- **Periode.** ECMWF levert `wave_peak_period`. GFS levert alleen `wave_period`, en dat ís bij Open-Meteo de piekperiode (gecontroleerd: verhouding tot de ECMWF-piekperiode 0,99–1,02 in alle acht regio's). Er wordt dus niets omgerekend. Alleen als ECMWF op een uur geen piekperiode heeft, geldt gemiddelde periode × 1,2.
- **Richting** is steeds de richting waar de golven vandaan komen.

### Stap 4 – Hoogte op de spot (`surf_height`, `size_corr`)

Per onderdeel (bij ECMWF: het totaal):

1. **Breken:** Komar & Gaughan, `Hb = 0,39 · g^0,2 · (T · H²)^0,4`. Lange periode breekt groter.
2. **Richting:**
   - Hoe verder de golf van de ideale swellrichting van de spot afwijkt, hoe kleiner: wortel van de cosinus van de afwijking boven 15°.
   - **Van het land af** (sinds 16 nov): elke spot heeft een `facing`, de richting waar het strand naar de zee kijkt (Wijk aan Zee 285°, Supertubos 240°, Lagide 340° enzovoort). Wijkt de golfrichting meer dan 110° af van `facing`, dan loopt de golf van de kust weg en wordt de hoogte 0 m ("Flat"). Tussen 90° en 110° loopt de hoogte af.
   - Voorbeeld 26 nov, Wijk aan Zee: windzee uit het ONO (67°), 142° van `facing`, dus Flat. Eerder vergeleek de app met de swellboog (315°) en gaf 0,2 m.
3. **Beschutting en schaal:** × `exposure` van de spot × `surf_scale` (0,52).

Daarna:

4. **Optellen:** de onderdelen via energie (wortel van de som van de kwadraten). Periode en richting zijn die van het grootste onderdeel.
5. **Grootte-correctie**, één keer op het totaal: `1,2 · (h / 1,2)^1,14`. Grote dagen groeien bij Surfline sneller dan de formule.
6. **Weergave:** de dichtstbijzijnde Surfline-hoogteklasse (0,3–0,6 · 0,6–0,9 · 0,9–1,2 · 1,2–1,8 enzovoort). Onder 0,15 m op de spot staat er **Flat** in plaats van meters. Dat gebeurt vooral als de golven van de kust af lopen (16 nov, Derek).

De schaal, de grootte-correctie en `exposure` per spot zijn afgesteld op Surfline (9 en 11 november). Verschil met Surfline over dag 0–6: gemiddeld 0,3 m per spot per dag.

### Stap 5 – Is een uur goed? (`evaluate_spot`, `hourly_for`)

Een uur is goed als alle vier kloppen:

| Voorwaarde | Regel |
|---|---|
| Swellrichting | Binnen de swellboog van de spot. |
| Periode | Minstens 10 s (per spot afwijkend: Bud Bud 11 s, Wijk aan Zee 6 s). |
| Hoogte op de spot | Binnen het bereik van de spot. |
| Wind | Offshore (windboog van de spot + 22,5°, hooguit 22 kn), of zwak (hooguit 6 kn), of toegestane zijwind (alleen Wijk aan Zee: Z–ZZW tot 12 kn). Windstoten hooguit 28 kn; bij offshore hooguit 35 kn (`max_gust_offshore_kn`). |

Graad per uur: 4 voorwaarden goed = **goed**, en **top** als de golf ook krachtig is (op de spot minstens 1,5 m en 12 s; Wijk aan Zee 1,2 m en 8 s). 3 van de 4 met de wind in orde = redelijk; 3 van de 4 met de wind niet in orde = matig; minder = niets.

### Stap 6 – Graad per dag

- **Reisspots:** alleen de ochtend telt (07–11 u, binnen daglicht). **Wijk aan Zee:** alle uren met daglicht. Daglicht loopt sinds 16 nov van eerste tot laatste licht: zonsopkomst − 30 min tot zonsondergang + 30 min (`first_light_min`).
- Een dag is **goed** bij minstens 2 goede uren, en **top** als daar een krachtig uur bij zit of als de dag ook volgens de strenge variant goed is (12 s, 3 uren, alleen echte offshore).
- Drie modelketens: **ECMWF** (WAM + IFS), **GFS** (Wave + GFS) en **EWAM** (DWD EWAM + ICON, alleen dag 0–3).
- De graad in de app is het **gewogen** gemiddelde van de modellen, naar beneden afgerond (`combine`). Gewichten komen uit de modelscore (stap 9), alleen voor Wijk aan Zee; elders gelijk. "?" = de modellen verschillen 2 graden of meer.
- De app toont per dag "goed volgens x van y modellen".
- De hoogte op de tegel is het grootste (goede) uur van de ochtend.

### Stap 7 – Beste tijd, dagdelen, getij

- **Beste tijd** (`best_time`): het beste blok van 1–3 aaneengesloten goede daglichturen. Een blok met het juiste getij, offshore wind en lange periode gaat voor. Het getij bepaalt dus de beste tijd, maar niet de graad.
- **Dagdelen** op het startscherm: gemiddelde uurgraad over 07–10, 11–14 en 15–18 u, met de gemiddelde wind.
- **Getij** (`tide_series`): uitersten uit de uurwaarden. Twee uitersten die minder dan 8 cm schelen, tellen niet (rimpel).

### Stap 8 – Reeksen en meldingen (`find_runs`)

- Dag 0–7: een dag telt als minstens de helft van het (gewogen) modelgewicht hem goed geeft. Met twee modellen is dat één van de twee (zoals vóór 16 nov); met drie modellen (dag 0–3) twee van de drie. Vanaf dag 8: alle modellen, of één model dat ook streng goed is.
- Een reeks is een aantal goede dagen op rij op minstens één spot van de regio. De drempel per regio staat in §4 "Drempels per regio".
- Melding bij nieuw, zekerder (kans → waarschijnlijk → bevestigd) of vervallen. `state/alerted.json` onthoudt wat al gemeld is.

### Stap 9 – Zelf bijstellen

- **Boei** (alleen Wijk aan Zee): correctie op de golfhoogte op open zee, mediaan van 14 dagen, vanaf 3 dagen, hooguit ±15 %. Sinds 28 nov alleen uren met minstens 0,5 m op de boei en golven die niet van het land komen.
- **Modelscore** (`verify.py`, alleen Wijk aan Zee): elke bewaarde voorspelling (`data/archive/`) tegenover de metingen, per model en looptijd (vandaag, morgen, dag 2–3, 4–6, 7+), alleen 06–21 u.
  - Gemeten: afwijking van de golfhoogte op zee (boei) en of de windsoort klopte (offshore / zwak / zijwind / onshore, IJmuiden). In de eerste 48 uur telt de HARMONIE-wind, want daarmee rekent de app dan.
  - Gewicht = gemiddelde fout / eigen fout (0,5–1,5), vanaf 36 uur vergelijking, en pas na 224 uur (±14 dagen) volledig: `1 + (ruw − 1) × uren/224`.
  - In de app: blok "Modelscore" op de spotpagina van Wijk aan Zee.
- **Sessies:** hints per spot vanaf 3 sessies (`calibrate.py`).
- **Surfline-vergelijking:** handmatig, als Chrome openstaat.

### Bekende beperkingen (bewust zo gelaten)

1. **Geen bodemkaart.** Zandbanken, refractie en lokale schaduw zitten alleen in de vaste factor per spot.
2. ~~ECMWF splitst swell en windzee niet~~: opgelost op 16 nov met de verdeling van DWD EWAM (punt 31).
3. **Alleen de ochtend telt voor reisspots.** In de data van 15 november was op 20 van de 160 spot-dagen de ochtend niet goed, terwijl één model 's middags wel 2 of meer goede uren gaf. Die dagen zie je in de dagdeel-balkjes en de uurstrook, maar ze geven geen melding.
4. **Getij telt niet mee in de graad**, alleen in de beste tijd.
5. **Heel grote dagen** worden onderschat (La Palue 17 nov: Surfline 5 m, app 1,9 m).

## 5. App (iPhone, web-app op GitHub Pages)

Keuzes van Derek, in volgorde:
1. **Weinig tekst** op het startscherm.
2. **In de stijl van Surfline:**
   - per spot een rij en per dag een kolom;
   - de golfhoogte staat boven een gekleurde balk;
   - een open balk betekent onzeker;
   - een gemarkeerde dag hoort bij een melding.
3. **Details pas na het aantikken.** Per aangeraden dag:
   - beste tijd;
   - golf, periode en wind;
   - getij met hoog- en laagwatertijden;
   - plankadvies;
   - de modellen uitklapbaar.
4. **Per surfspot**, gegroepeerd: Nederland, Frankrijk, Portugal, Taghazout.
5. **Slecht is grijs.**
6. **Kopbalk:** vast bovenaan, grote titel (32 px).
7. **Opstartscherm** (zon met bewegende golven), zie punt 8.
8. **Opstartscherm 3 s** (was 4 s). Titelbalk toont "Data bijgewerkt <dag datum, tijd>" (moment van ophalen, niet van uploaden).
9. **Spotdetail toont ook:** watertemperatuur, luchttemperatuur, wetsuitadvies, zonsopkomst/-ondergang.
10. **Menubalk onderin:** Voorspelling, Alerts, Quiver en (sinds 23 nov) Instellingen. De quiver toont per board de maten, tail, vinnen, herkomst en wanneer je hem pakt, met een getekend silhouet. Foto's van internet zijn bewust niet gebruikt (auteursrecht); eigen foto's kunnen in `docs/img/`.

11. **Favorieten:** ster rechtsboven op een spotpagina; favorieten staan bovenaan het startscherm. Bewaard op het toestel zelf.
12. **Open in Surfline:** directe link bij Anchor Point en Bud Bud (Surfline-ID bekend); bij de andere spots de Surfline-kaart op de coördinaten van de spot. Directe links kunnen er komen zodra de Surfline-ID's bekend zijn (via Chrome).
13. **Sessie beoordelen:** na een sessie geef je dezelfde graad als de app (niets/matig/redelijk/goed/top), met de plank en een opmerking. De app opent een ingevuld GitHub-issue ("Sessie: <spot> <datum>"); jij tikt op "Submit new issue". De volgende run zet het in `docs/sessions.json`, samen met wat de app die dag voorspelde, en sluit het issue. Onder "Jouw sessies" op de spotpagina zie je ze terug. Doel: later drempels, getijvoorkeuren en plankadvies per spot bijstellen op echte ervaring in plaats van aannames. Let op: de repository is openbaar, dus ook deze issues.

14. **Startscherm = variant A "Tegels"** (gekozen uit vijf ontwerpen op het canvas "Endless Waves – startscherm varianten"): per spot een rij gekleurde tegels met de golfhoogte erin; open tegel = onzeker; omlijnd = hoort bij een melding.
15. **Bovenaan de spotpagina = variant B "Spotkaart met golfgrafiek"**: per dag een staafje (hoogte = golfhoogte, kleur = conditie) met de beste dag rechtsboven; tik op een staafje om naar die dag te springen.

16. **Spotkeuze 9 nov (Derek):** Banana Point, Grande Plage en Le Grand Crohot verwijderd; Tonel en Beliche (Sagres) en Cap Ferret toegevoegd. De Quiver-tab houdt de titel "Endless Waves".
17. **Persoonlijk maximum 2,1 m (Derek, 9 nov; sinds punt 18 over de hoogte op de spot):** `defaults.max_hs_personal` = 2,1 m. Dit kapt het hoogtebereik van elke spot af, behalve bij thuisspots (Wijk aan Zee). Het bereik per spot blijft in de config staan: zet je het maximum hoger of haal je het weg, dan geldt weer het spotbereik.
18. **Golfhoogte op de spot (Derek, 9 nov, optie 1).** Alle hoogtegrenzen gaan nu over de geschatte hoogte op de spot, zoals Surfline die toont, en niet meer over open zee (30–50 km uit de kust).
    - **Schatting** (`surf_height` in analyze.py):
      - brekerhoogte volgens Komar & Gaughan, met hoogte én periode;
      - minder hoogte als de swell schuin binnenkomt;
      - beschuttingsfactor `exposure` per spot: Bud Bud 0,9 · Lafitenia 0,85 · Lagide 0,8 · Tonel 0,9 · Beliche 0,6 · Anchor 0,7 · Killer 0,8 · Boilers 0,9;
      - algemene schaal `surf_scale` 0,85.
    - **Weergave:** een bereik van ±15 %.
    - **Omrekening:** de oude bereiken zijn omgerekend bij 11 s (Wijk aan Zee 7 s) met swell recht op de spot. Ze staan bewaard als `hs_open_zee_oud`.
    - **Wat over open zee blijft gaan:** "krachtig" (Hs ≥ 1,5 m en Tp ≥ 12 s).
    - **Plankadvies:** de grenzen zijn aangepast aan de spothoogte.
    - **App:** tegels en grafiek tonen de spothoogte. De dagkaart toont het bereik plus de hoogte op open zee.
    - **Sessiescore:** nieuw veld "Hoe hoog was het?". De kalibratie geeft vanaf 3 sessies per spot een hint om `exposure` bij te stellen.
    - **Te doen:** Derek vergelijkt thuis via Chrome een aantal dagen met Surfline. Daarna `surf_scale` en `exposure` per spot bijstellen.
19. **Persoonlijk maximum van 2,1 m geschrapt (Derek, 9 nov).** Het maximum per spot komt nu uit spotgidsen, als "holds up to" in hoogte op de spot. Bron per spot in `hs_max_bron`:
    - **2,5 m:** Bud Bud, Cap Ferret, Le Truc Vert, La Gravière (wannasurf).
    - **3,0 m:**
      - La Sauzaie, Lostmarc'h, La Palue, Supertubos, Lagide, Tonel (wannasurf);
      - Les Cavaliers (yeeew, zwakke bron);
      - Beliche (geen maximum gevonden, gelijk aan Tonel).
    - **3,5 m:**
      - Anchor Point (surfmaroc / mondo.surf);
      - Killer Point (surfholidays: tot dubbel overhead);
      - Boilers (mondo.surf: experts tot 12 ft+).
    - **4,0 m:** Lafitenia (wannasurf).
    - **Ondergrenzen:** ongewijzigd.
20. **Surfline-vergelijking en spotgidsen (9 nov, via Chrome met Dereks account).**
    - **Vergelijking:** de LOTUS-dagwaarden over 16 dagen naast de app gelegd. De app schatte gemiddeld 1,6 keer te hoog (mediaan Surfline/app 0,62).
      - `surf_scale` gaat van 0,85 naar 0,52.
      - `exposure` per spot is bijgesteld naar de verhouding van die spot. Opvallend: Bud Bud 0,55 en Boilers 0,37 (Surfline geeft Boilers veel minder dan Anchor).
      - Lostmarc'h staat niet op Surfline en krijgt de factor van La Palue.
      - Na de bijstelling liggen de dagen 0–7 binnen ±0,3 m van Surfline.
    - **Surfline-ID's:** voor alle spots behalve Lostmarc'h opgeslagen. De Surfline-knop opent nu de juiste pagina.
    - **Spotgidsen** (alleen beschikbaar voor Wijk aan Zee, de spots in het Baskenland/Landes, Portugal en Marokko):
      - een eigen Nederlandse samenvatting plus swell, wind, getij, hoogte, seizoen, niveau, bodem en gevaren in `guide`, met een blok "Spotgids" in de app;
      - hoogtebereik = de "ideal size" uit de gids, met een vertaaltabel: heup ≈ 0,9 m · schouder 1,2 · hoofd 1,5 · overhead 2,1 · dubbel overhead 3,0 (+ = 3,7) · 3x overhead 4,5;
      - swell- en windbogen overgenomen uit de gids (punt 1 van de open punten is daarmee afgerond voor deze spots).
    - **Franse spots zonder Surfline-gids** (Bud Bud, La Sauzaie, Lostmarc'h, La Palue, Cap Ferret, Truc Vert): ondergrens meegeschaald (minimaal 0,6 m), bovengrens van wannasurf.
21. **Uurstrook en GFS-reparatie (10 nov).**
    - **Uurstrook:** in de dagkaart staat een knop "Per uur". Die toont 06–20 u voor de eerste 7 dagen (`hourly_days`):
      - golfhoogte op de spot in de kleur van de graad per uur;
      - periode en swellrichting;
      - componenten op open zee;
      - wind en stoten (groen offshore, rood onshore);
      - getijcurve met hoog- en laagwater.
      Je kunt wisselen tussen ECMWF en GFS; ⚠︎ markeert uren waarin de modellen sterk verschillen.
    - **Gevonden:** GFS levert bij Open-Meteo geen piekperiode. Daardoor telde GFS sinds de start nooit mee: alle dagen waren alleen ECMWF, en dag 8+ moest dus altijd streng goed zijn.
      - Reparatie: `wave_period × 1,2` als piekperiode, en per component `*_wave_period`. GFS telt nu mee; verschil met Surfline op dag 1–6 gemiddeld 0,33 m (ECMWF 0,18 m).
      - Gevolg: dag 8+ vraagt nu dat beide modellen het eens zijn.
    - **ECMWF WAM** levert bij Open-Meteo geen losse swellcomponenten. Swell en windzee apart (stap 1) werkt daardoor alleen voor GFS; ECMWF rekent met het totaal.
22. **Meldingen rechtstreeks in de app (web push, 10 nov).**
    - In de app: 🔔 rechtsboven op het startscherm → "Aanzetten". De iPhone vraagt toestemming en de app toont daarna een code (het abonnement).
    - In GitHub komen twee secrets:
      - `VAPID_PRIVATE_KEY`: de privésleutel. Die staat alleen in het projectdocument, niet in de repository. De publieke sleutel staat in `docs/index.html`.
      - `WEBPUSH_SUB`: de code uit de app. Meerdere apparaten kan ook, als JSON-lijst.
    - Verzending: `scripts/webpush.py` (pywebpush), als stap in de workflow vóór ntfy. Ook "Test pushmelding" stuurt een web push.
    - Werkt alleen vanaf het beginscherm-icoon (iOS 16.4+). Een tik op een ntfy-melding opent Safari, niet de app. Daarom gaat ntfy sinds 10 nov alleen nog uit als de web push mislukt (reserve).
    - Geeft de stap 404 of 410, dan is het abonnement verlopen: in de app opnieuw 🔔 → Aanzetten en de secret vervangen.
    - ntfy-push staat sinds 10 nov aan (onderwerp in het projectdocument). Bekend iOS-probleem met ntfy: komen meldingen alleen binnen na verversen, verwijder dan het onderwerp en voeg het opnieuw toe.
23. **Top en windstilte (Derek, 10 nov).**
    - "Krachtig" gaat nu over de hoogte op de spot: minstens 1,5 m en 12 s; Wijk aan Zee 1,2 m en 8 s. Voorheen was het de hoogte op open zee, waardoor 0,8 m windswell al "top" werd.
    - Windstilte-grens Wijk aan Zee van 8 naar 6 kn.
    - Uitleg aan Derek: de dagscore is het gemiddelde van ECMWF en GFS, de uurstrook toont één model. "?" betekent dat de modellen sterk verschillen.
24. **Betrouwbaar starten (11 nov).** GitHub start geplande runs uren te laat of helemaal niet: de cron van 15:47 UTC startte pas om 21:25, die van 06:23 helemaal niet.
    - **Hoofdtrigger:** een geplande Claude-taak om 07:13 en 14:13 (NL-tijd) die `workflow_dispatch` start.
    - **Reserve:** GitHub-cron elk uur (:17). De job `check` slaat over als `data/latest.json` jonger is dan 6 uur, of als het nacht is (22–05 UTC).
    - **Vastleggen:** `git pull --rebase -X theirs` vóór de push. Lopen twee runs vlak na elkaar, dan wint de nieuwste data in plaats van een merge-conflict.
25. **Surfline-vergelijking 2 en nieuw startscherm (11 nov).**
    - **Gevonden:** het golfpunt per spot viel bij Cap Ferret, Truc Vert en Cavaliers op een kustcel die half op land ligt. GFS gaf daar 0 m en ECMWF gedempte golven; Bud Bud en Cap Ferret waren daardoor te laag.
      - Reparatie in de analyse: het spotpunt wordt alleen gebruikt als het minstens 75 % van de Hs van het regiopunt heeft en een periode boven 0.
      - Reparatie bij het ophalen: een punt 0,3° zeewaarts.
    - **Grootte-correctie:** grote dagen groeien bij Surfline sneller dan Komar-Gaughan aangeeft. Fit op 93 dagen: exponent 1,14 rond 1,2 m (`surf_size_exp`, `surf_pivot`). Daarna `exposure` per spot opnieuw bijgesteld, met maximaal 0,8–1,25 per keer. Verschil met Surfline over dag 0–6 gemiddeld 0,23 m; Bud Bud 0,15 m.
    - **Hoogte als Surfline-klasse:** 0,0–0,3 · 0,3–0,6 · 0,6–0,9 · 0,6–1,1 · 0,9–1,2 · 0,9–1,4 · 1,2–1,5 · 1,2–1,8 · 1,5–2,1 · 1,8–2,4 · 2,4–3,0 · 2,4–3,7 · 3,0–4,5 enzovoort.
    - **Startscherm zoals de Surfline-favorieten:**
      - een groepskeuze (alle spots, favorieten, land);
      - een kaart per spot met de naam erboven;
      - per dag een hoogteklasse, periode en richting;
      - 3 windpijlen (ochtend, middag, eind) in groen (offshore) of oranje (onshore);
      - 3 kleurbalkjes met de graad per dagdeel;
      - het getij als silhouet;
      - dagen die horizontaal synchroon scrollen.
    - **Getijgrafiek zoals Surfline:** een vloeiende curve met tijd en hoogte van hoog- en laagwater, de nacht gearceerd en een nu-markering. Hoogte ten opzichte van het laagste laagwater van de reeks. Staat in de dagkaart en in de uurstrook.
26. **Tabblad Alerts (11 nov; sinds dezelfde dag per surfspot in plaats van per regio).** Het staat tussen Voorspelling en Quiver; een bolletje op het tabblad toont het aantal alerts.
    - Eén tijdlijn van 16 dagen met per alert een kaart: vlag, regio, zekerheid en datums groot.
    - Daaronder een balk waarin de dagen van de reeks gekleurd zijn naar de graad van de beste spot, met de hoogte erin.
    - Reeksen onder de drempel staan grijs onder "Onder drempel".
    - Een tik opent de beste spot op de eerste dag.
27. **Wijk aan Zee bijgesteld op een waarneming (14 nov).** Een surfer ter plaatse meldde 's ochtends heuphoog en offshore, bij een Z–ZZW-wind van 7–9 kn (KNMI HARMONIE). De app gaf 0,5 m, "onshore" en de graad "niets". Surfline gaf 0,3–0,6 m.
    - Windboog van O–ZO (100° ± 45°) naar ZO–ZZW (150° ± 60°), vanwege de beschutting van de noordpier en de wind die daar schuin aflandig staat.
    - Ondergrens van 0,6 naar 0,4 m.
    - `exposure` van 0,64 naar 0,80.
    - Resultaat voor die ochtend: 0,6–0,7 m, offshore, graad goed.
28. **Metingen Rijkswaterstaat bij Wijk aan Zee (14 nov).**
    - **Bron:** `scripts/buoy.py` haalt via de DD-API 2.0 van Rijkswaterstaat (`ddapi20-waterwebservices.rijkswaterstaat.nl`, geen sleutel nodig) de laatste 36 uur op van de dichtstbijzijnde meetpunten:
      - golfhoogte Hm0 en periode Tm02: boei IJGeul 1, 6 km uit de kust;
      - golfrichting Th0: IJgeul 3, 19 km.
      Binnen 40 km is geen windmeting van Rijkswaterstaat gevonden.
    - **Opslag:** `data/buoy/latest.json` en per dag in `data/buoy/<datum>.json`.
    - **Eerste vergelijking, 14 nov 06–11 u:** boei 1,0–1,45 m tegenover ECMWF 1,2–1,3 m en GFS 1,1–1,2 m. De golven op zee kloppen dus. De fout van die ochtend zat in de omrekening naar de spot en in de wind (punt 27).
    - **Automatische correctie, alleen voor de thuisspot:**
      - per dag en model de mediaan van boei/model over 06–21 u (`state/buoy_bias.json`);
      - correctiefactor = mediaan van de laatste 14 dagen, pas vanaf 3 dagen, begrensd op 0,85–1,15;
      - werkt alleen op de golfhoogte op open zee, niet op de spotomrekening of de wind.
      - Waarom zo beperkt: eenvoudig te controleren en het model blijft stabiel. De spotomrekening blijft afhankelijk van sessies en waarnemingen.
    - **App:** blok "Gemeten" bij Wijk aan Zee (laatste meting plus correctie) en een rij "Boei" in de uurstrook van vandaag.
29. **Wind bij Wijk aan Zee kritisch herzien (Derek, 14 nov).** De wind van die ochtend was geen offshore, maar zijwind.
    - **Kustligging:** de kust loopt NNO–ZZW en het strand kijkt naar ±285°. Offshore is dus OZO (105°). Zuid (180°) staat ±75° van offshore en is dus zijwind, met hooguit een klein aflandig deel. De pier schermt die wind af en maakt hem zwakker, maar draait hem niet.
    - **Meting:** Rijkswaterstaat IJmuiden buitenhaven (4 km), 14 nov 07–09 u: 177–185°, 4,6–6,5 m/s (9–13 kn). De pier verklaart het schone water, niet "offshore".
    - **Aangepast:** de offshore-boog terug naar 105° ± 45°. Nieuw: `wind_cross` 190° ± 22,5° tot `cross_max_kn` 12 kn. Dat telt als "wind in orde", maar niet als offshore en niet in de strenge variant. Het label is "cross" (geel in de app). Punt 27 is hiermee deels teruggedraaid.
    - **Resultaat 14 nov:** goed (niet meer top), wind cross.
    - **Metingen:** `rws_wind` = `ijmuiden.buitenhaven`. `buoy.py` haalt WINDSHD en WINDRTG op (compartiment LT, ProcesType meting). De app toont de gemeten wind in het blok Gemeten en een rij "Wind gemeten" in de uurstrook van vandaag. De andere stations in de catalogus (Wijk aan Zee, Kennemerstrand e.d.) gaven geen data (204).
30. **Volledige controle van app en rekenmodel (15 nov).** Gevonden en hersteld:
    - **Tijdzones liepen uit de pas (grootste fout).** Met `timezone=auto` gaf Open-Meteo voor golfpunten op zee een scheepvaartzone (UTC of UTC−1), terwijl wind en zon in lokale tijd stonden. Golf en wind waren daardoor 1 uur verschoven bij Cap Ferret, Truc Vert, Beliche, Boilers en bij elk regiopunt van Vendée, Biarritz, Peniche, Sagres en Taghazout.
      - Marokko: de marine-server rekende nog met UTC+1, maar Marokko staat sinds 20 september 2026 vast op GMT. Getij en golven stonden daar 1 uur te laat ten opzichte van wind en zon.
      - Oplossing: `scripts/tzfix.py` en `tz` per regio; alles gaat naar de lokale kloktijd.
    - **GFS-periode.** De omrekening × 1,2 was fout: de `wave_period` van GFS is al de piekperiode. Verwijderd.
    - **Grootte-correctie** werd per golfonderdeel toegepast in plaats van één keer op het totaal. Hersteld.
    - **Golven die van de kust weglopen** telden nog voor 22 % mee. Ze lopen nu af naar 0.
    - **Getijvoorkeur** week bij 10 spots af van de spotgids die de app zelf toont (bijvoorbeeld Supertubos "laag tot half", gids "half tot hoog"). Gelijkgetrokken; nieuwe keuze `not-high`.
    - **Getij-rimpels:** twee labels op een uur afstand (dubbel hoogwater) worden weggefilterd.
    - **App:**
      - fout in de getijgrafiek op de laatste dag van de getijhorizon;
      - "vandaag" werd in UTC bepaald (tussen 00:00 en 01:00 de verkeerde dag);
      - het startscherm onthoudt nu de scrollpositie als je terugkomt van een spot;
      - Alerts opent bovenaan en kapt spotnamen niet meer af;
      - de graad heet overal "niets" (was soms "slecht").
    - **Gecontroleerd en in orde:** de formule van Komar & Gaughan, richtingen (overal "komt vandaan"), eenheden (knopen, meters), de modelkoppeling per uur, de reekslogica en de meldingen.
    - **Hoogtes na de herstellingen:** verschil met Surfline (11 nov, dag 0–6) 0,29 m, was 0,29 m. De fouten zaten in timing en periode, niet in de hoogte-afstelling.
    - **Niet gelukt:** een verse Surfline-vergelijking; Chrome reageerde niet.
    - **Rondleiding:** filmpje van alle functies gemaakt met Playwright (`video.js`, niet in de repo).
    - De volledige rekenketen staat in §4b.

31. **Vergelijking met een Nederlandse surfvoorspeller (Point Break, 16 nov).** Point Break meldde voor dinsdag 17 nov in Wijk aan Zee een surfalert: 07:45–09:00, heup- tot meterhoog, hol, stevige offshore OZO (4–5 bft). De app gaf "niets".
    - **Oorzaak 1, de grootste:** ECMWF levert alleen de totale golf. Een aflandige windzee uit het OZO (1,1–1,4 m, 4 s) en een swell uit het NNW (0,7 m, 7 s) middelden tot een richting "van het land". De nieuwe Flat-regel (punt 30, strandrichting) maakte daar 0,0 m van. De swell werd dus weggegooid.
      - Getest via GitHub: DWD EWAM, DWD GWAM en Météo-France leveren bij Open-Meteo wél swell en windzee apart; ECMWF (beide varianten) niet. Alle drie zagen dezelfde NNW-swell van 0,5–0,9 m, 7 s.
      - Oplossing: ECMWF krijgt de verdeling van DWD EWAM, geschaald op de ECMWF-energie. Alle 17 spots hebben nu EWAM-data.
    - **Oorzaak 2:** stoten van 28–31 kn bij aflandige wind werden afgekeurd (grens 28 kn). Aflandige stoten komen van het land en maken het water niet onrustig, dus de grens bij offshore is nu 35 kn.
    - **Oorzaak 3:** de app telde pas vanaf zonsopkomst (08:06); Point Break begint bij het eerste licht (07:45). Daglicht loopt nu van eerste tot laatste licht (±30 min).
    - **Resultaat dinsdag 17 nov:** GFS goed (08–14 u), ECMWF 's ochtends goed tot redelijk, dag "redelijk ?", alert bevestigd. Hoogte op de spot 0,3–0,45 m, dus knie tot dij.
    - **Bewust niet overgenomen:** "heup tot meterhoog". Alle modellen geven 0,5–0,9 m swell van 7 s op zee. Met de afstelling op de waarneming van 14 nov (heuphoog bij 1,1–1,45 m op de boei) komt dat uit op dij-hoog. Aflandige wind maakt golven wel holler en voelbaar groter. Na dinsdag vergelijken met de boei en een sessie- of kennisbericht.
    - **Woensdag 18 nov:** Point Break "kansrijk, afnemende wind"; de app geeft wind uit het W (7–8 kn bij ECMWF, 17–23 kn bij GFS) = aanlandig, dus "niets". Ook dat na afloop toetsen.
    - Verschil met Surfline (dag 0–6) blijft 0,29 m: de reisspots worden niet geraakt.

32. **Modelscore en derde model (Derek, 16 nov).** Vraag: "Kloppen de modellen, en moeten ECMWF en GFS niet samengevoegd worden?"
    - **Antwoord:** de invoer niet middelen. 8 kn aflandig en 20 kn aanlandig middelen tot een wind die geen model voorspelt, en richtingen middelen gaat helemaal mis. Wel elk model apart laten rekenen en de uitkomst wegen op gemeten trefzekerheid.
    - **Gebouwd:**
      - `verify.py` en `state/obs.json` (zie §4b stap 9).
      - DWD EWAM + ICON als derde keten voor dag 0–3.
      - Gewogen dagoordeel: telt bij ≥ 50 % van het gewicht.
      - De swell/windzee-verdeling voor ECMWF loopt nu ook na dag 3 door via Météo-France. Daarvóór viel ECMWF na dag 3 terug op alleen het totaal, met dezelfde fout als op 17 nov.
      - Spots worden tegelijk opgehaald: de run blijft ±9 min ondanks ±60 extra aanvragen.
    - **Eerste modelscore** (10 dagen boei, 8 runs, alleen één weertype):
      - Golf op zee: GFS dag 2–6 ±25–27 %, ECMWF ±31–34 %.
      - Windsoort goed: GFS 65–76 %, ECMWF 54–60 %. ECMWF zat vaker naast in aflandig tegenover aanlandig.
      - Gewichten nu 0,9–1,15; ze tellen pas volledig na ±14 dagen.
    - **Gevolg dinsdag 17 nov:** alle drie de modellen zien dezelfde ochtend: aflandig OZO 12–16 kn, swell 0,5–1,0 m 7 s NNW. Op de spot na het eerste licht:
      - ECMWF 0,27–0,42 m, EWAM 0,23–0,38 m: onder de ondergrens van 0,4 m.
      - GFS 0,40–0,48 m.
      - Dus 1 van 3 modellen goed, de dag telt niet meer en de melding is vervallen. Bewust niet aangepast om Point Break te volgen. De hoogte op de spot bij korte swell blijft de grote onzekerheid (punt 31); dinsdag toetsen met boei en waarneming.
    - De melding voor Crozon (20 nov) verviel door de nieuwe modelrun, niet door deze wijziging (EWAM reikt niet tot 20 nov).

33. **Zandvoort toegevoegd (Derek, 22 nov).**
    - **Waarneming van Derek, 22 nov rond 14:30–15:00 (foto's):** maximaal kniehoog, clean met lijnen, te klein om de moeite waard te zijn.
      - Gemeten: boei IJgeul 1 0,70–0,76 m bij 5,2–5,5 s uit het NNW; wind IJmuiden 8–10 kn uit het O (offshore).
      - De app gaf voor Wijk aan Zee 0,32–0,39 m op de spot (knie) en de graad "matig", omdat 0,4 m de ondergrens is. Dat klopt met de waarneming.
      - Dit is het eerste meetpunt dat de afstelling bij korte NNW-swell bevestigt (vergelijk punt 31: Point Break "heup tot meter" bij vergelijkbare swell, de app "knie tot dij").
    - **Instellingen Zandvoort:**
      - Strand kijkt naar ±280°. Swell NW–N (315° ± 45°). Offshore = O tot ZO (100° ± 45°).
      - Hoogte op de spot 0,4–2,0 m. Exposure 0,8, gelijk aan Wijk aan Zee: de waarneming past bij die factor.
      - Getij: alle, nog te leren uit sessies.
      - **Geen** toegestane zijwind uit het Z–ZZW: de pier die dat bij Wijk aan Zee mogelijk maakt, ligt 10 km noordelijker.
      - Zelfde boei en windmeter als Wijk aan Zee. De boeicorrectie geldt voor de hele regio. De modelscore blijft op Wijk aan Zee gebaseerd.
    - Regio heet nu "Wijk aan Zee & Zandvoort" (thuismodus: alerts per spot, 1 goede sessie is genoeg).
    - Open: Surfline-ID van Zandvoort (nu kaartlink), en welk getij het best werkt.

34. **Sessiebeoordeling uitgebreid (Derek, 22 nov).** Tijd van–tot in plaats van ochtend/middag/avond, en meerkeuze-condities (zie §5b). Doel: de sessie preciezer naast voorspelling en metingen leggen.
    - Getij Zandvoort blijft "alle"; het punt blijft het strand bij het centrum (keuze Derek).
    - **Sessie 17 nov, Wijk aan Zee (Derek):** clean, knie tot heup, te klein, graad matig, Lost 7'2. De app gaf matig, 0,3–0,6 m. Dat klopt; Point Break gaf heup tot meter (punt 31).
    - **Sessie 22 nov:** ingevuld onder Wijk aan Zee, maar was Zandvoort (stond nog niet in de app). Verplaatst naar Zandvoort, tijd 14:50–15:00 volgens de foto's.

35. **Tab Instellingen (Derek, 23 nov).** Vierde tab in de app met de parameters van de alerts, aanpasbaar.
    - **Per regio:** alerts aan/uit (nieuw: `alert.enabled`), dagen op rij, max. dagen vooruit (thuisspots), waarvan streng / krachtig / streng-of-krachtig, modellen eens.
    - **Per spot:** golfhoogte op de spot van–tot, min. periode, getij.
    - **Algemeen:** goede uren per dag, max. offshore wind, max. stoten (gewoon en offshore), windstil-grens, "strenger vanaf dag".
    - **Hoe opslaan werkt:** de app opent een ingevuld GitHub-issue "Instellingen: …" met de wijzigingen als JSON; Derek tikt "Submit new issue".
      - De workflow `settings.yml` verwerkt het binnen ±1 minuut met `scripts/settings.py`: alleen vaste sleutels en grenzen, anders wordt alles geweigerd.
      - Daarna commit, reactie met de wijzigingen, issue sluiten, en meteen een nieuwe voorspelling starten (±10 min).
    - **Beveiliging:** alleen issues van de eigenaar van de repository (`derekboerma-dev`) worden verwerkt. De repository is openbaar, dus zonder die controle zou iedereen de instellingen kunnen wijzigen. Geen token of wachtwoord in de app.
    - Bewust niet aanpasbaar in de app: swell- en windrichtingen, exposure, schaal en andere modelinstellingen. Die vragen om een onderbouwing (Surfline, metingen, sessies) en blijven via Claude lopen.

36. **Knop "Nieuwe data ophalen" (Derek, 24 nov).** ↻ in de kop, naast de bel.
    - Tik → venster met de tijd van de huidige data en "Update aanvragen". Dat opent een ingevuld GitHub-issue "Update …"; Derek tikt "Submit new issue".
    - Workflow `update.yml`: issue van de eigenaar → `forecast.yml` starten en het issue sluiten. Andere accounts worden genegeerd (repository is openbaar).
    - De app kijkt daarna elke minuut of `fetched_at` veranderd is (max. 25 min). Het pictogram draait zolang; bij nieuwe data verschijnt "Nieuwe data binnen".
    - "Alleen app verversen" haalt alleen de bestaande data opnieuw op, zonder nieuwe run.

37. **Kritische controle met 2 weken metingen (28 nov).**
    - **Bug hersteld:** Rijkswaterstaat geeft een ontbrekende meting als 99999 cm / 9999,9 s. Het filter liet die door (grens 9e8), en in het uurgemiddelde werd dat 167 m en 250 m golfhoogte (10 en 23 nov). Daardoor was de gemiddelde fout in de modelscore onzin. Filter nu ≥ 9999; 4 vervuilde uurwaarden uit `state/obs.json` verwijderd.
    - **Na herstel:**
      - Modellen en boei lopen gelijk op: correlatie 0,87–0,92 op hetzelfde uur, dus geen tijdverschuiving.
      - **Kleine golven op de boei (< 0,5 m):** de modellen geven 2–3× zoveel. Dat komt vooral door windzee bij aflandige wind, die 20–30 km uit de kust groter is dan op 6 km.
      - **Golven van 0,5–1 m:** boei ÷ model is 0,73 (ECMWF), 0,83 (GFS) en 0,99 (EWAM).
      - **Golven van 1–2 m:** 0,92 (ECMWF), 0,97 (GFS) en 1,15 (EWAM).
      - **Golven boven 2 m:** ±1,05.
    - **Windsoort goed (dag 2–3 / 4–6):** GFS 75 % / 69 %, ECMWF 63 % / 57 %, ICON 66 % / 71 %. Dag 0–1 (HARMONIE): 82–85 %.
    - **EWAM:** veranderde 40 van 652 dagoordelen op dag 0–3 (6 %), altijd strenger: één van ECMWF/GFS goed, EWAM niet. Voorbeeld 22 nov Wijk aan Zee: alleen ECMWF goed, Derek zag kniehoog en niet de moeite waard.
    - **Zwakke plekken** (voorstellen, nog niet gebouwd):
      - De boeicorrectie is één factor voor alle hoogtes (ECMWF nu 0,85, de ondergrens). Die is vooral bepaald door kleine golven en maakt grote dagen 10–15 % te klein.
      - De gewichten gebruiken de relatieve fout. Die wordt gedomineerd door kleine golven, die voor surfen niet tellen.
      - Dag 7+: boei ÷ model 0,55, dus de modellen geven op lange termijn veel te veel golf bij Wijk aan Zee.
      - Geen metingen voor de reisspots.
      - Pas 2 sessies, beide klein.
      - Surfline-vergelijking maar één keer gedaan (11 nov).

38. **Correcties alleen op surfbare golven, en een tijdslimiet bij het ophalen (28 nov, n.a.v. punt 37).**
    - **Welke uren tellen** (boeicorrectie `buoy_bias` én modelscore `verify.py`):
      - minstens 0,5 m op de boei (`BIAS_MIN_OBS`, `HS_MIN`);
      - golven die niet van het land komen: gemeten richting op de boei niet meer dan 90° van de strandrichting (285°).
      - Waarom: bij aflandige wind (25, 27 en 28 nov, golven uit 50–170°) zag het modelpunt op 20–30 km uit de kust 2–3× zoveel windzee als de boei op 6 km. Daardoor zakte de factor naar de ondergrens en werden surfbare dagen te klein.
    - **Boeicorrectie:** uurwaarden uit `state/obs.json`, minstens 3 uren per dag; de daghistorie is opnieuw berekend uit het archief.
      - Factor ECMWF 0,85 → 0,955, GFS 0,90 → 1,02, EWAM 0,96 → 1,045.
      - Surfbare dagen bij Wijk aan Zee en Zandvoort worden daardoor 5–12 % groter dan voorheen.
    - **Modelscore**, golffout op surfbare uren:
      - dag 0: 9–11 %; dag 1: 14–20 %; dag 2–3: 17–27 %; dag 4–6: 31–42 %; dag 7+: 74–93 %.
      - Gewichten dag 2–3: ECMWF 0,87, GFS 1,07, EWAM 1,06.
    - **Ophalen:** `timeout 780` (13 min) en daarna één tweede poging; job-limiet 40 min.

39. **Surfline automatisch ophalen: niet mogelijk (29 nov).** Getest via een GitHub-workflow met de openbare kbyg-API (`services.surfline.com/kbyg/spots/forecasts/wave`): alle 16 spots gaven HTTP 403. Surfline weigert verzoeken vanaf servers. Vanuit Claudes omgeving is de site ook niet bereikbaar. De vergelijking kan dus alleen via Chrome op Dereks computer, ingelogd bij Surfline (werkwijze punt 20 / §7a stap 4). Testscript en -workflow weer verwijderd.

Eerder afgewezen of vervangen: Surfline-achtige rijen met balkjes (vervangen door tegels); varianten C (beste kansen eerst), D (per dag) en E (bollen); een kalender zonder hoogtes; een rode kleur voor slecht; één kaart per regio (te algemeen); een native iOS-app (vereist een Mac/Xcode en €99 per jaar).

## 5b. Leren van sessies

- Het beoordelingsscherm vraagt ook het **tijdstip**: sinds 22 nov de tijd in het water, van–tot (bijv. 14:30–15:45). De analyse gebruikt dan precies die klokuren. Oude sessies met ochtend (07–11), middag (11–16) of avond (16–20) blijven werken.
- **Condities** (sinds 22 nov, meer keuzes mogelijk): Blown out, Bumpy, Textured, Glassy, Soft/Mushy, Consistent, Playful, Barreling, Close out, Fast, Peeling, Peaky. Staan in `docs/sessions.json` als `tags`.
- Bij spots met metingen (Wijk aan Zee, Zandvoort) zet de kalibratie ook de **gemeten** golf en wind van die uren bij de sessie (`state/obs.json`): boei-hoogte, periode, richting en wind van IJmuiden. Zichtbaar onder "Jouw sessies" en in `out/kalibratie.md`.
- **`scripts/calibrate.py`** draait elke run. Per sessie:
  - pakt het de voorspelling van die dag uit het archief (dag 0);
  - rekent de graad opnieuw uit met dezelfde regels als de app;
  - haalt golf, periode, richting, wind en getij op het sessietijdstip op.
- Per spot berekent het het gemiddelde verschil (jouw graad min de voorspelde graad) en geeft het hints, pas vanaf 3 sessies. Bijvoorbeeld:
  - de criteria zijn te streng of te ruim;
  - je scoort beter bij opkomend of afgaand tij;
  - je hebt goede sessies buiten het hoogtebereik gehad;
  - de gemiddelde score per plank.
- **Uitvoer:** `docs/calibration.json` (in de app onder "Jouw sessies") en `out/kalibratie.md` (leesbaar, voor de evaluatie met Claude).
- **Afspraak:** elke paar weken samen bijstellen ("kijk naar mijn sessies"). Claude stelt wijzigingen voor, Derek keurt goed, en ze worden hier vastgelegd. Automatisch bijsturen pas vanaf ±10–15 sessies per spot.
- **Idee voor later:** voorspellingen toetsen aan metingen (golfboeien) en aan het eigen archief (voorspelling van dag N tegenover dag 0) om afwijkingen per spot en per termijn te meten en te corrigeren.

## 6. Installatiestatus (9 november 2026)

- [x] Repository aangemaakt en Claude GitHub App geïnstalleerd (Claude kan pushen).
- [x] Workflow draait (eerste run: 0 problemen; ECMWF ±15 dagen, GFS 16 dagen, getij ±9 dagen).
- [x] GitHub Pages aan; app op het beginscherm.
- [x] Workflow "Test pushmelding" toegevoegd.
- [ ] **ntfy-push: on hold** op verzoek van Derek. Te doen: ntfy-app plus abonnement, secret `NTFY_TOPIC`, variabele `APP_URL`, daarna "Test pushmelding" draaien. Het voorgestelde onderwerp staat niet in deze openbare repository; zie het projectdocument.

- Geschrapt (9 nov, keuze Derek): de geplande Claude-taak met een HTML-verslag. De app en de ntfy-push dekken dit, en zo kost het dagelijkse systeem geen tokens. `TAAKOPDRACHT.md` is verwijderd.

## 7. Open punten

1. Push: ntfy werkt (10 nov); web push direct in de app gebouwd (punt 22).
2. Getijvoorkeuren en de criteria voor Wijk aan Zee toetsen aan Dereks ervaring.
3. Layout verder bijschaven met echte data.
4. Eventueel Nederland en Denemarken uitbreiden (idee uit Surf_Alert_Northsea).
5. Overwogen maar niet gebouwd: reistijd en globale kosten per groep in de app.
6. Afgerond op 9 nov: spotrichtingen naar de Surfline-gidsen (waar die bestaan) en Surfline-ID's voor alle spots behalve Lostmarc'h.

### 7a. Verbeterplan voorspelling (afgesproken 10 nov)

| # | Stap | Status | Wat |
|---|---|---|---|
| 1 | Swell en windzee apart | **gebouwd 10 nov**, daarna exposure opnieuw gefit (verschil met Surfline dag 1–6: 0,1–0,3 m) | Hoogte op de spot per component (swell, tweede swell, windzee) en samen via energie. Periode en richting van de grootste component. Mist een model de windzee, dan wordt de rest-energie als korte windzee gerekend. |
| 2 | Fijnmazige wind eerste 48 uur | **gebouwd 10 nov** | Per land het eerste model met data: NL KNMI HARMONIE · FR Météo-France AROME HD · PT/MA ICON-EU (DMI HARMONIE Europe gaf geen data). Vervangt ECMWF- en GFS-wind voor de eerste 48 uur (`hires_wind_hours`). |
| 3 | Golfpunt per spot | **gebouwd 10 nov** | Golfdata van de dichtstbijzijnde zeecel bij elke spot, met het regiopunt als reserve. |
| 4 | Vaker vergelijken met Surfline | 1e keer 11 nov (data/surfline/2026-11-11.json) | Als Chrome met Surfline openstaat: Surfline-dagwaarden opslaan (`data/surfline/<datum>.json`) en per spot een factor fitten die afhangt van periode en richting, niet één vaste factor. Na 3–4 keer stabiel. Werkwijze: zie punt 20 in de beslissingen (iframes op surfline.com, regel "LOTUS Model" gevolgd door 16 dagwaarden). |
| 5 | Sessiescores als meting | doorlopend | Derek vult na elke sessie graad en "hoe hoog was het" in. Vanaf 3 sessies per spot geeft de kalibratie hints; vanaf ±10 automatisch bijstellen. |
| 6 | Trefzekerheid meten | **deels gebouwd 16 nov** (modelscore tegen boei en wind, punt 32) | Nog open (±1 dec): hoe vaak *meldingen* uitkwamen op dag 1–3, 4–7 en 8+; daarna de drempels per termijn bijstellen. |
| 7 | Ensembles voor dag 4–10 | open | ECMWF- en GFS-ensembles via Open-Meteo: kans uit tientallen varianten in plaats van één run. |
| 8 | Getij in de graad | open | Voor spots waar het getij echt uitmaakt (Supertubos, Lafitenia, Bud Bud). |

## 8. Werkwijze met Claude

- **Wijzigen kan via chat.** Claude past de repository aan en pusht. Een push op `config/` of `scripts/` start direct een nieuwe run; app-wijzigingen staan na ±1 minuut live.
- **Getest wordt** met nepdata en schermafbeeldingen op iPhone-formaat, in licht en donker.
- **Antwoorden** kort en in het Nederlands.
