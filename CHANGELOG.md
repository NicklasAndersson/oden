# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed

- **Statusen i sidhuvudet.** Utan Signal visas "Utan Signal" med gul prick i stället för "Lyssnar" med grön (#308).

## [4.3.0] - 2026-11-23

### Security

- **XSS i webbgränssnittet.** `escapeHtml()` escapade inte citattecken, så ett gruppnamn från Signal kunde bryta sig ut ur ett HTML-attribut och köra JavaScript i det oautentiserade admin-gränssnittet. Nu escapas `& < > " '` (#305).
- **Elak markdown i valvet.** Meddelandetext, citat och TAK-text avväpnas innan pipelines ser dem: rå HTML (`<img>`, `<iframe>` …) och bildinbäddningar `![](url)` laddas inte längre när anteckningen öppnas i Obsidian, vilket annars kunde läcka läsarens IP-adress. Grupp- och avsändarnamn skrivs på en rad utan `[ ] |`, så de inte kan bryta sig ut ur rubrik eller `[[länk]]`. `![[anteckning]]` och vanliga länkar fungerar som förut; rådata i `raw_messages` är orörd. Egna mallar som räknar med HTML i meddelandet visar det nu som text (#305).

### Added

- **Linux x64-binär** byggs och publiceras med varje release (#303).
- **Linux onedir (valfritt).** `ODEN_ONEDIR=1 pyinstaller s7_watcher.spec` bygger `dist/oden/` (binären `oden` plus `_internal/`) i stället för en enda fil. Då packas inget upp vid start; onefile-bygget packar upp ca 200 MB i `/tmp` vid varje start, vilket tar RAM och tid på stickor och små maskiner. Standardbygget och releasen är oförändrade (#304).

## [4.2.2] - 2026-11-19

### Fixed

- **Kvittens även från strukturerade steg.** ✅-reaktionen och läskvittot (när auto-reaktion är påslagen) skickades bara från reservsteget, så en rätt tolkad 7S, FORS, PEDARS, SCRIM eller rapportformat fick ingen bekräftelse medan en felaktig som föll vidare till reservsteget fick en. Nu skickas samma kvittens när ett strukturerat steg har sparat rapporten (#301).

### Changed

- Borttagen död kod och det legacy-gruppfilter som routing ersatt (#298).

## [4.2.1] - 2026-11-02

### Fixed

- **TAK: tappa inte inkommande CoT vid skov.** Höjt inbound-tak till 200 meddelanden per minut (#289).
- **Tester för MGRS-koordinater** tolererar variation i sista decimalen mellan biblioteksversioner (#293).

### Changed

- Uppdaterade beroenden: aiohttp, tzdata, setuptools, Ruff och Playwright.

## [4.2.0] - 2026-10-01

### Added

- **Välj fil… för TAK-certifikaten.** Klientcertifikat (`.p12`/`.pfx`/PEM), separat nyckelfil och server-CA har nu en filväljare, som data package-fältet redan hade. Filen laddas upp till `ODEN_HOME/tak/` (`0600`), kontrolleras så att t.ex. ett certifikat inte läggs i nyckelfältet, och fältet fylls i med sökvägen. Nytt anrop `POST /api/tak/upload-cert?kind=client_cert|client_key|ca_cert`
- **Certlösenord i TAK-fliken.** Lösenordet till en lösenordsskyddad `.p12` kan nu skrivas direkt i TAK-fliken, som enrollment-lösenordet redan kunde, i stället för att bara läsas ur en miljövariabel. Det sparas som `tls_client_password`, skickas aldrig tillbaka av API:t (fliken visar bara att ett är sparat), tomt fält behåller det och **Rensa** tar bort det. En satt miljövariabel har fortfarande företräde
- **Grenar i stället för en enda pipelinekedja.** Första steget är ett *vägval*: varje källa — en Signal-grupp, direktmeddelanden eller TAK — går till exakt en gren, och i grenen körs stegen som förut (första som tar meddelandet vinner). En *ignorera-gren* har inga steg: meddelandet sparas och syns i Flöde men skrivs aldrig. Allt som inte tilldelats går till standardgrenen. Samma pipeline kan ha olika inställningar per gren, till att börja med egen undermapp (7S från Spaning i `Spaning/7S`, från Övning någon annanstans). Pipelines-fliken visar vägvalet med antal meddelanden per källa och gren, markerar grupper med trafik som saknar gren, och visar grenarna som kolumner (*Ignorera* har inga steg och är ett val i rullistorna, inte en kolumn; vilka källor som ignoreras står under vägvalet) med stegen i körordning och hur många varje steg hanterat senaste 24 h. Klick på en gren eller ett steg öppnar en detaljpanel (namn, standardgren, på/av, ordning, undermapp med Spara/Ångra) med länk till just de meddelandena i Flöde. Flöde kan filtreras på gren och på ett stegs utfall. Flöde visar vägvalet som första steg med skäl (”Gruppen ”Kaffe & logistik” är tilldelad grenen ”Ignorera””). Nytt: `oden/routing.py`, config-nyckeln `routing`, `GET/PUT /api/routing`
- **Avancerat → Lagring: bestäm hur mycket data som sparas.** Utöver antal dagar (`raw_message_retention_days`) finns nu en storleksgräns i MB (`raw_message_max_mb`, 0 = ingen gräns): blir de råa meddelandena större tas de äldsta bort först. Sektionen visar vad som ligger i databasen (antal meddelanden, varav TAK, storlek, databasfilens storlek, senaste rensningen) och har knappen *Rensa nu*. Nya anrop `GET /api/storage` och `POST /api/storage/cleanup`
- **TAK: anslut med QR-koden för ATAK eller iTAK.** TAK-fliken har en ny ruta där man klistrar in texten från serverns QR-kod (eller läser in en skärmbild i Chrome/Edge). Enrollment-länken `tak://com.atakmap.app/enroll?host=…&username=…&token=…` fyller i CoT-URL, enrollment-användarnamn och token som enrollment-lösenord; iTAK:s `namn,server,port,protokoll` fyller i serveradressen. Inget sparas förrän man klickar Spara. Nytt API: `POST /api/tak/qr`
- **TAK: enrollment verifierar servern mot CA:n den skickade.** Servern levererar sin CA-kedja tillsammans med klientcertet; när inget `tls_ca_cert` är satt sparar Oden den som `enrolled-*-ca.pem` och verifierar servern mot den i stället för mot systemets rotcert, som en självsignerad TAK-server aldrig klarar
- **Ny flik Flöde: se allt som kommer in, vart det tog vägen och varför.** Med flera källor (flera Signal-konton och TAK) var det svårt att följa ett meddelande: fliken Meddelandehantering visade råa pipeline-händelser men aldrig *varför* en pipeline hoppade över. Nu visar Flöde varje inkommet meddelande i ankomstordning med källa, avsändare, kanal, en rå förhandsvisning och en rad markörer — en per pipeline i den ordning de kördes (hanterade, hoppade över, ignorerade, fel, sidoeffekt, kördes inte). Klickar man på en rad ser man spåret med en förklaring per steg ("”Kaffe & logistik” är ignorerad i gruppfiltret", "Kom från TAK – skickas inte tillbaka (ekoskydd)"), det råa kuvertet exakt som det lagrades och filen som skrevs i valvet. Flödet filtreras på källa och status, uppdateras var tredje sekund och kan pausas. Nytt API: `GET /api/flow` och `GET /api/flow/{id}`; filen läses bara om den ligger inuti valvet
- **Pipelines förklarar sig.** En pipeline kan sätta `last_reason`, `last_side_effect` och `last_output_file`; orkestreraren nollställer dem före varje körning och sparar dem i `pipeline_events` (ny händelse `pipeline_side_effect`) och `pipeline_runs.output_file`, som tidigare aldrig fylldes i. Gruppfiltret, TAK-publiceringen, rapportpipelines (7S, FORS, PEDARS, SCRIM) och reservflödet anger alla sina skäl

### Changed

- **Nödlarm från ATAK läses.** `<emergency>` hoppades tidigare över som ett standardelement, så ett larm blev en observation utan larmtyp och beskrivning. Nu blir det formuläret *Nödlarm* med Larmtyp (t.ex. 911), Beskrivning, Avbrutet och Larmat av, och larm släpps igenom av `inbound_reports_only`
- **Startpunkterna har en mall för hela anteckningen.** *Utgå från 7S/FORS/PEDARS/SCRIM* ger nu även en mall med frontmatter och markdown som skriver samma anteckning som det inbyggda formatet (7S, FORS och SCRIM tecken för tecken, plåtlänkar inkluderade). En mall som börjar med `---` skriver hela filen; nya mallvariabler (`id`, `report_type`, `report_time_iso`, `signal_time_iso`, `sender_id`, `lat`/`lon`) och filter (`yaml`, `plate`, `link_plates`)
- **Andra ATAK-formulär kan få en egen anteckningstyp utan kod.** Ny inställning i TAK → text: *Formulärets namn som rubrik* gör ett formulär som Oden inte har en egen tolkning för till text vars första rad är formulärets namn (t.ex. `8-Line Spot Report`), med fälten som `namn: värde` och position i MGRS. Ett rapportformat med den rubriken tar det. Rapportformatets testruta tar en inklistrad CoT, visar texten den blir och kan fylla i rubrik och fält från formuläret. I Testrutan sätts källan till TAK när texten är en CoT. *Gruppnamn för inkommande* är borttaget från TAK-fliken: TAK styrs med källan TAK, och namnet avgör bara mappen i valvet (ett tidigare sparat namn gäller fortfarande)
- **TAK → text är ett synligt steg.** TAK skickar XML (CoT); tidigare gjordes den om till text osynligt innan meddelandet sparades. Nu sparas den råa CoT:en med meddelandet och första steget i grenen, *TAK → text*, gör omvandlingen: det syns i Flöde som *Omvandlad* med vad det blev (”8S omgjord till 7S RAPPORT”) och har egna inställningar per gren (8S → 7S, SCRIM, övriga markörer som observation eller hoppa över, `%%`-blocket). Med standardinställningarna blir texten densamma som förut. Vid uppgradering läggs steget in en gång i grenen som TAK går till. I Testrutan kan en CoT klistras in med källan TAK. TAK-lyssnarens grupp *TAK Inkommande* visas inte längre som en Signal-grupp (under Vägval och Signal → Grupper) och märks inte *ingen gren* i Flöde — TAK styrs med källan TAK. CoT tolkas nu med `defusedxml` (nytt beroende) så att entitetsdeklarationer (billion laughs, externa entiteter) avvisas — XML:en kommer från en TAK-server eller klistras in i Testrutan
- **Rapportformat som inställningar.** Rapportformat kan definieras i Pipelines-fliken i stället för i kod: rubrikrader, fält (med andra namn, typ text eller MGRS-position, obligatoriskt), avsnitt, TNR-fält, filprefix, slutrad och en valfri mall för anteckningen. En testruta i editorn visar direkt vilka fält som hittades, vad som saknas och hur anteckningen blir. Ett sparat format blir ett steg (`format:<id>`) som grenarna kan använda precis som 7S, FORS, PEDARS och SCRIM, med samma filnamn, frontmatter, bilagor, undermapp per gren och Testruta. De inbyggda formaten finns kvar och kan användas som startpunkt för ett eget. Ett format som används i en gren kan inte tas bort. Nytt: `oden/report_formats.py`, config-nyckeln `report_formats`, `GET/PUT /api/report-formats`, `POST /api/report-formats/test`
- **Reserven kan ställas in per gren.** Klick på *Reserv* i en gren ger en egen mapp för allt annat (t.ex. `Övrigt` under gruppens mapp), eller *Stäng av reserven* så att det inget steg tog bara sparas i Flöde (status ignorerad). En grupp kan alltså ha en gren med bara PEDARS
- **Testruta i Pipelines-fliken.** Klistra in ett meddelande och välj källa för att se vilken gren det tar, vad varje steg säger (t.ex. att en 7S saknar fälten Från och Till och därför går till reserven), vilken fil som skulle skrivas och hur den skulle se ut. Inget skrivs till valvet, skickas till Signal eller TAK, eller sparas i databasen. Rapportpipelines delar nu upp körningen i förbered/skriv så att testet går samma väg som skarpa meddelanden. Nytt: `oden/dry_run.py`, `POST /api/pipelines/test`
- **Signal → Grupper väljer gren per grupp.** Varje grupp har en rullista med grenarna (samma val som Vägval i Pipelines-fliken, en enda sanning i `routing`); grupper utan egen gren märks *ej tilldelad*, och i Flöde märks meddelanden från sådana grupper *ingen gren* med en länk för att ge gruppen en. Startmeddelandet till alla grupper hoppar över grupper i en ignorera-gren i stället för att läsa den gamla `ignored_groups`, och loggen över grupper vid start visar grenen. `GET /api/groups` ger `branch`/`branchAssigned` per grupp och `branches`, `defaultBranch`; `whitelistGroups` är borttaget och `ignoredGroups` räknas fram ur grenarna
- **Gruppfiltret är ersatt av vägvalet, och befintliga inställningar migreras.** Vid första start efter uppgradering blir den gamla kedjan och gruppfiltret grenar med samma utfall: en svartlista blir en *Ignorera*-gren för de listade grupperna, en vitlista blir en gren för de listade grupperna (och direktmeddelanden) med *Ignorera* som standard. `enabled_pipelines` och gruppfiltrets inställningar lämnas orörda men styr inte längre något; `PATCH /api/pipelines/{name}/enabled` och `POST /api/pipelines/reorder` ändrar bara den gamla listan. Att stänga av en pipeline gäller nu också efter omstart — tidigare lade migreringen av nya pipelines tillbaka FORS, PEDARS och SCRIM i kedjan vid varje start
- **Setup-guiden är borttagen.** Första start skapar hemkatalog (`ODEN_HOME` eller `~/.oden`) och `config.db` med standardvärden och öppnar dashboarden direkt; Signal är av tills ett konto kopplas. Signal kopplas under **Signal → Konton** — länka med QR-kod, registrera ett nummer eller använd ett konto som redan finns i signal-cli — och stängs av under **Signal → Inställningar**. Är Signal påslaget men kontot saknas startar Oden ändå, utan Signal, och visar orsaken i Signal-fliken, i stället för att hamna i guiden. En korrupt `config.db` ersätts aldrig tyst: Oden säger vilken fil som ska flyttas undan. Hemkatalogen väljs under **Avancerat → Oden-hemkatalog**: en tom katalog får en kopia av allt (inställningar via SQLite:s backup, Signal-data, TAK-certifikat, loggar), en katalog med `config.db` används som den är; den gamla ligger kvar och bytet gäller efter omstart. Med `ODEN_HOME` satt (Docker) styr miljövariabeln och fältet är låst. `/setup` och `/api/setup/*` finns inte längre; nya anrop `/api/signal/connect/*`, `/api/obsidian/*` och `/api/oden-home` (se `docs/FIRST_START.md`, som ersätter `SETUP_FLOW.md`)
- **Ny flik Obsidian** med valvets sökväg och katalogstruktur (förut Grundläggande) och installationen av Odens `.obsidian`-inställningar (förut ett steg i setup-guiden). Docker-imagen sätter `ODEN_VAULT=/vault`, så första start skriver i vault-volymen utan att något behöver fyllas i
- **Ny flikindelning: Flöde, Grundläggande, Signal, TAK, Pipelines, Avancerat.** Fliken *Meddelandehantering* är borttagen — allt den gjorde finns i Flöde, som också fått statusfiltret *Väntar* (mottaget/köat/bearbetas), *Visa dem också* för kvitton och skrivindikatorer utan innehåll, och en flik *Händelser* med alla pipeline-körningar och deras händelser, även tidigare försök. All Signal-funktionalitet ligger nu under **Signal**, i underflikarna Konton, Grupper, Kontakter, Kommandosvar och Inställningar; den sista samlar telefonnummer, visningsnamn och startup-meddelande (förut Grundläggande), signal-cli, diagnostikloggning och Signal-protokoll (förut Avancerat), *Starta om signal-cli* (förut i sidhuvudet) och *Kör setup för Signal*. TAK var redan samlat under **TAK**. `GET /api/flow` tar nu flera statusar kommaseparerade
- **TAK: Oden skriver inte längre till TAK om man inte ber om det.** Tidigare publicerades varje 7S med position från Signal automatiskt som markör i TAK så fort TAK-bryggan var ansluten. Oden är en insamlare — den läser från TAK och skriver filer för analys — så publiceringen (`tak_publish`) är nu ett eget val i TAK-fliken, *Publicera 7S-rapporter från Signal som markörer i TAK* (`publish_reports`), avstängt som standard. **Den som vill behålla markörerna i ATAK/iTAK måste slå på det efter uppgraderingen.** Testmarkören och Odens egen position (`pli_enabled`) är oförändrade: båda skickas bara när man själv begär det

### Fixed

- **TAK: `.p12` utan lösenord.** Var klientcertifikatet en `.p12` och inget certlösenord satt kraschade anslutningen i pytak med `TypeError: descriptor 'encode' for 'str' objects doesn't apply to a 'NoneType' object`. Nu öppnar Oden en `.p12` utan lösenord själv och ger pytak cert och nyckel som PEM (i `ODEN_HOME/tak/`, `0600`); är den lösenordsskyddad och inget lösenord satt blir felet i klartext och pekar på fältet Certlösenord
- **TAK: fält med samma namn tappas inte längre.** Ett formulär med flera värden under samma namn behöll bara det första; nu numreras de (`vehicle`, `vehicle 2`, …). Ett upprepat identiskt värde tas bara med en gång
- **TAK: rutter (`b-m-r`) blir formuläret *Rutt* med alla punkter.** Waypointerna samlas i ordning som `Punkter: START POINT → CP 1 → OBJ BRAVO`, oavsett om de ligger i `<route>` eller direkt under `<detail>`. Tidigare fick rutten namnet ”Strokeweight” (linjetjockleken togs för rapporten), bara den första punkten kom med, och en waypoint kunde tas för ruttens skapare. Visningstaggar (`strokeWeight`, `strokeStyle` m.fl.) kan inte längre bli ett formulärs namn. Rutter släpps inte igenom av standardfiltret — lägg till `b-m-r` i `inbound_types` för att ta emot dem
- **Råmeddelanden rensades bara när det kom Signal-meddelanden.** Rensningen av `raw_messages` (och pipeline-körningar/händelser) låg i Signal-läsloopen och kördes först efter ett Signal-meddelande, högst en gång i timmen. En installation som bara kör TAK rensades därför aldrig, och TAK-meddelanden med inbäddade bilagor kunde få `config.db` att växa obegränsat. Nu körs rensningen som en egen uppgift direkt vid start och sedan varje timme, oavsett Signal, och databasfilen komprimeras (`VACUUM`) när mycket blivit ledigt
- **Ett meddelande som inte kunde skrivas till valvet markerades som `processed`.** Reservflödet loggade skrivfelet men rapporterade framgång, så meddelandet gick inte att hitta bland felen och kördes aldrig om. Nu blir körningen `failed` med felet som orsak, och meddelandet kan köras om från Flöde

## [4.1.0] - 2026-09-24

### Added

- **SCRIM-fordonsbeskrivningar blir egna noter, och fordonet blir en nod.** Observatörerna fyller i ett SCRIM-formulär i ATAK vid sidan av 8S — Storlek, Colour, Registrering, Identifierande kännetecken, Märke — men eftersom rapportblocket heter `SCRIM` och inte `8S` föll det igenom till en ostrukturerad `TAK-OBSERVATION` med råa enbokstavsnycklar och fel TNR. Nu blir det en `TNR<DDHHMM>.md` med `typ: SCRIM-rapport`, position, sägesman och registreringsnummer i frontmatter. Registreringen normaliseras (`PHS 331` → `PHS331`) och skrivs som `[[PHS331]]` i exakt samma kanoniska form som 7S-pipelinen använder, så samma plåt sedd via en 8S och via en SCRIM blir *en* nod i valvet — klickar man på fordonet når man båda rapporterna. Utländska plåtar länkas också, till skillnad från 7S-vägen: `R` är ett deklarerat registreringsfält och behöver inte matcha svenskt plåtformat. Oden skriver bara länken; entitetsnoten byggs som förut av analyssteget (FORMAT_SPEC §6.6)
- **TNR tas ur observationstiden, inte ur ankomsttiden.** Rapporterna vidarebefordras manuellt genom ledningskedjan, så den tid de når Oden är vidarebefordringstiden — i en skarp fångst tre månader efter observationen. SCRIM härleder tiden ur `STUND` med `Skapad` och CoT-händelsetiden som reserver, och skriver i det dolda `%%`-blocket vilken källa som användes
- **`docs/SCRIM_frontmatter.schema.json`**, plus ett nytt §0 i FORMAT_SPEC som säger att `typ` är diskriminatorn: 7S, FORS, PEDARS och SCRIM delar filnamnsprefixet `TNR`, så filnamnet identifierar inte rapporttypen

### Fixed

- **TAK: varje omstart av Oden gjorde nya noter av gamla markörer.** En TAK Server återutsänder allt som är levande, och ATAK kan göra det var tionde sekund, men dedup-skyddet fanns bara i minnet. En omstart läste därför serverns lägesbild som ny: en extra not per levande markör, med kollisionssuffix i filnamnet, och dubbelräkning i analysen. Tillståndet sparas nu i tabellen `tak_inbound_seen` i `config.db` (schema 7), så en omstart känner igen det som redan blivit en not. Poster som inte setts på trettio dygn glöms, och ett databasfel kostar en återimport i stället för en lyssnare som vägrar starta
- **Strukturerade rapporter skrevs utan att säga var.** En 7S-fil (och därmed en inkommande 8S-rapport från TAK) landade tyst: loggen sa att en not skapats, men aldrig vilken fil eller vilken mapp, medan den ostrukturerade vägen har loggat `WROTE: <sökväg>` hela tiden. Skillnaden räckte för att en rapport som faktiskt hade skrivits inte gick att hitta. Båda vägarna loggar nu samma sak, så en `grep WROTE` i loggen hittar varje skriven rapport
- **TAK: nytt diagnosskript `scripts/tak_channels.py`** som frågar TAK-servern vilka kanaler Odens konto tillhör, och vilka klienter servern ser. Kanaltillhörighet sitter på servern knuten till certifikatet och skickas aldrig till klienten, så Oden kan inte visa den — men får man inga noter fast kontot är eget och typen borde matcha är det ofta just kanalerna. Skriptet använder Odens cachade klientcert och rör varken config.db, valvet eller Signal
- **TAK: loggen säger nu vilka inkommande CoT-typer som kastas.** En vitlista som aldrig träffar såg i loggen exakt ut som en tyst server — allt man fick var "22 mottagna, 22 filtrerade, 0 noter skapade", utan ett ord om vad de 22 var. Sammanfattningsraden räknar nu upp de vanligaste bortfiltrerade typerna för de senaste trettio sekunderna, och på DEBUG namnges typen för varje kastad händelse — även en som saknar användbar position och därför aldrig blev en tolkad CoT. Det är skillnaden mellan att veta att `inbound_types` ska vidgas och att leta vidare någon annanstans
- **TAK: fläkten gick igång fast nästan all inkommande CoT kastades.** Två fel i bryggans livscykel, inte i filtret. `pytak` sväljer felet som betyder "motparten stängde" och dess läsloop försöker direkt igen istället för att avsluta, så ett tappat fall blev tiotusentals läsförsök i sekunden medan TAK-fliken fortsatte visa grönt och återanslutningen aldrig startade. Dessutom överlevde pytaks arbetstrådar varje stopp — `asyncio.wait` avbryter inte det den väntar på — och eftersom TAK-fliken stoppar och startar bryggan vid varje Spara lades en snurrande tråd till per sparning. Oden vakar nu på anslutningen själv, går till 🔴 och återansluter när motparten försvinner, och städar bort pytaks trådar vid både stopp och återanslutning
- **TAK: inkommande CoT som ska kastas parsas inte längre i onödan.** En TAK-server trycker ut hela lägesbilden, så nästan varje händelse är en positionsrapport som typ-vitlistan kastar — i skarp drift 4763 av 4769. Hela XML-trädet tolkades ändå först, med genomgång av `<detail>`, datum och textsanering, innan typen lästes. Typen läses nu direkt ur råbytena och händelsen kastas före parsningen, vilket är ungefär sexton gånger billigare. Förfiltret avgör bara det som säkert kan avgöras: allt annat, till exempel en typ som är entitetskodad eller en nyttolast som inte är XML, går vidare till den fulla tolkningen precis som förut. Nytt skript `scripts/tak_bench_inbound.py` mäter skillnaden
- **TAK: data-paket som kräver enrollment kunde inte användas alls.** Ett paket som bara innehåller serverns CA (`caLocation0` + `enrollForCertificateWithTrust0`, utan `certificateLocation`) — det ATAK-paket en TAK-admin delar ut när klienten ska hämta sitt eget cert — fick anslutningen att falla med `TypeError('stat: path should be string, bytes, os.PathLike or integer, not NoneType')`. `pytak.read_pref_package` hanterar bara paket med inbakat klientcert, och pytaks enrollment-stöd är en separat funktion som inte läser paket. Oden läser nu `.pref`-filen själv, förstår båda sorternas paket, konverterar serverns CA-truststore (`.p12`) till den PEM som TLS-lagret kräver, och kopplar ihop paketet med enrollment-flödet. Saknas uppgifter sägs det på svenska istället för som ett biblioteksfel, och TAK-fliken talar om vilken sort paketet är redan vid uppladdningen
- **TAK: enrollment gjordes om vid varje anslutning och lämnade privata nycklar i `/tmp`.** pytak enrollar inuti sitt anslutningsanrop, utan cache för vår konfigväg — ny RSA-4096-nyckel och ny CSR mot servern varje gång, och det färdiga `.p12`:t skrevs med `delete=False` till `$TMPDIR` och städades aldrig. Oden äger nu enrollment: certet hämtas en gång, sparas som `ODEN_HOME/tak/enrolled-*.p12` (`0600`), återanvänds vid varje anslutning och förnyas automatiskt när mindre än 7 dygn återstår. pytak får bara ett vanligt klientcert och ser aldrig lösenordet. Misslyckas enrollment rapporteras pytaks egen orsak (t.ex. `401 Unauthorized`) i klartext istället för ett förvirrande certfel längre ner — pytak sväljer annars felet; bara ERROR-rader tas med, så pytaks rutinvarning om avstängd TLS-verifiering blandas inte in. pytaks `UserWarning` om avstängd hostname-kontroll tystas när det är Odens avsiktliga default. Certutgången visas nu i TAK-fliken även för enrollment-användare
- **TAK: enrollment-lösenord kan skrivas i TAK-fliken.** Tidigare gick det bara via miljövariabel, vilket en Oden.app startad från Finder inte ser. Lösenordet returneras aldrig av API:t — formuläret får bara veta att ett finns sparat. Miljövariabeln har fortfarande företräde när den faktiskt är satt
- **TAK: lösenord med `%` gick inte att använda.** Inställningarna passerar två `ConfigParser`-instanser — Odens egen och den `pytak` bygger internt — och båda läste `%` som interpolationssyntax. Ett lösenord som innehåller t.ex. `%s` fick anslutningen att falla med `invalid interpolation syntax` respektive `'%' must be followed by '%' or '('`. Gällde både cert- och enrollment-lösenord
- **TAK: lösenord kunde läcka till logg och GUI.** Felmeddelanden från biblioteken citerar värdet som orsakade felet, och det hamnade oavkortat i loggen, i `Senaste fel` i TAK-fliken och i svaret från "Spara". Konfigurerade lösenord maskeras nu i allt som skrivs ut
- **TAK: nytt diagnosskript `scripts/tak_check_package.py`** som säger vad ett data-paket innehåller och kan testa anslutningen (inklusive enrollment) utan att läsa eller skriva config-db:n — går att köra medan Oden är igång
- **TAK: sparat cert-lösenord ignorerades.** `tls_client_password` kunde aldrig användas eftersom `tls_client_password_env` alltid har ett defaultnamn; miljövariabeln gäller nu bara när den verkligen är satt i miljön

## [4.0.1] - 2026-09-02

### Added

- **TAK-integration**: 7S-rapporter med position skickas till en TAK Server som CoT-markörer, och inkommande CoT kan landa i valvet som `TAK-OBSERVATION`-noter. Ny **TAK**-flik i web-GUI med status, certutgångsvarning, filter för inkommande, testmarkör-knapp och live-återanslutning när inställningar sparas. Anslutning via data package, enrollment (användarnamn/lösenord) eller lösa cert-filer. Verifierad mot TAK Server 5.7. Se [docs/TAK_SETUP.md](docs/TAK_SETUP.md).
- **Strukturerade rapportplugin-fält i inkommande CoT**: inkommande händelser vars ATAK-rapportmall (t.ex. en 8-Line spot report) lägger fält i `<detail>` visas nu i `TAK-OBSERVATION`-noten istället för att tappas bort tyst. Tolkningen är schemaoberoende — den antar varken en specifik wrapper-tagg, fältnamn eller om värdet ligger i elementtext eller ett attribut, eftersom mallarna är redigerbara och varierar.
- **8S-rapporter blir 7S-filer**: en inkommande 8S-rapport från ATAK:s Reports-plugin mappas till en vanlig `7S RAPPORT` och skrivs som en 7S-fil (samma frontmatter och kropp), så Obsidian-valvet hanterar den utan ändring. De oförändrade 8S-fälten och exakta koordinater bevaras i ett dolt `%%`-block sist i filen.
- **MGRS i `Ställe` tål vilken mellanslagsstil som helst** (`34V CM 79349 26095`, `34vcm 79349 26095`, tabbar) och behöver inget platsnamn efter kommat för att ge koordinater. Inkommande TAK-noter får operatörens enhet som avsändare (`tak:ANDROID-…`) när CoT:en anger den, så noter från samma operatör hör ihop.
- **TAK-bryggan återansluter själv**: tappas anslutningen till TAK-servern försöker Oden igen med ökande intervall (5 s → 5 min) tills den är tillbaka. Köade markörer skickas när länken är uppe igen och inkommande CoT fortsätter fungera utan omstart. Anslutningsförsök har en timeout (20 s) så ett "Spara" i TAK-fliken inte kan hänga. Statusraden visar 🔴 under återanslutning.

## [4.0.0] - 2026-08-31

### ⚠️ Breaking

- **Intel-Mac-stödet för den nativa appen är borttaget**: Intel-Mackar kör Oden via Docker-imagen (`linux/amd64`), precis som Linux; installationsskripten upptäcker arkitekturen och visar rätt alternativ

### Changed

- **macOS-appen byggs nu nativt för Apple Silicon (arm64)**: DMG:n heter `Oden-<version>-macOS-arm64.dmg`, kräver inte längre Rosetta 2 på M-serie-Mackar och startar direkt på Mackar utan Rosetta installerat ([#261](https://github.com/NicklasAndersson/oden/issues/261))

## [3.2.1] - 2026-08-28

### Fixed

- **Gruppfilter i Pipelines-fliken**: Whitelist/Blacklist-dropdownen och grupp-rutan nollställdes av den automatiska uppdateringen var 3:e sekund medan man redigerade; ändringar behålls nu tills de sparas

## [3.2.0] - 2026-08-26

### Added

- **Bilder i strukturerade pipelines**: Stöd för bildhantering i 7S/FORS/PEDARS-flödena

### Changed

- **Regex auto-linking borttaget**: Konfigurerbar auto-länkning (tel, regnr, personnummer) tas bort till förmån för Obsidians egen länkning; 7S hårdkodade skyltlänkning påverkas inte

### Fixed

- **Live-uppdatering av pipeline-inställningar**: Auto-reaktion och läskvitto i Pipelines-fliken slår igenom direkt istället för att kräva omstart
- **7S MGRS-koordinater**: Mellanslag i Ställe-fältet stripades inte bort före MGRS-till-latlon-konvertering, vilket gav felaktiga koordinater

## [3.1.2] - 2026-06-26

### Added

- **Signal-cli status i GUI**: Dashboard visar tydligare signal-cli-status och övervakning för snabbare felsökning
- **Alternativt 7S-format**: Stöd för variant med fältet `Handelse`
- **Pre-push-kontroller**: Återanvändbart skript och git-hook för lokala kvalitetskontroller innan push

### Changed

- **Pipeline-resiliens**: Förbättrad robusthet i pipeline-körningar för att minska avbrott vid fel
- **Grupp-split routing**: Stabilare routing när gruppuppdelning är aktiverad
- **Python-version**: Lokal utvecklingsversion linjerad med CI via `.python-version`

### Fixed

- **Python-kompatibilitet**: Korrigerad UTC-import för bättre versionskompatibilitet
- **Repository hygiene**: `coverage.xml` ignoreras nu i git

## [3.1.1] - 2026-06-25

### Fixed

- **Windows MGRS-fallback**: Förhindrar krasch på Windows när native MGRS-bibliotek saknas genom att använda säker fallback-path i 7S-flödet

### Changed

- **Beroenden**: Uppdaterade flera beroenden och dev-beroenden (`mgrs`, `aiohttp`, `pytest`, `ruff`, `playwright`) samt GitHub Actions (`actions/cache`, `actions/checkout`)

## [3.1.0] - 2026-06-24

### Added

- **FORS-pipeline**: Ny specialpipeline (`pipelines/fors.py`) för FORS-format
- **PEDARS-pipeline**: Ny specialpipeline (`pipelines/pedars.py`) för PEDARS-format
- **Vault-subdirectory per pipeline**: Ny `vault_subdir`-inställning per strukturerad pipeline för att styra utdata till vald undermapp i vaulten
- **Toggle för subdir per pipeline**: Av/på-stöd i GUI för att snabbt aktivera eller inaktivera pipeline-specifik undermapp
- **Egen grupper-flik i dashboard**: Grupphantering har flyttats till en separat flik för tydligare navigation

### Changed

- **Kodförenkling i pipelines**: Gemensam app-state-hämtning centraliserad via `StructuredReportPipeline`-basen för mindre duplicering

### Removed

- **`++` append-läge**: Legacy append-läge borttaget från meddelandeflödet
- **Föråldrade GUI-inställningar**: Relaterade äldre inställningar städade bort i samband med append-borttagning

## [3.0.0] - 2026-06-24

### 🚀 Oden 3.0 — DB-first multipipeline med 7S-stöd

Oden 3.0 är en genomgripande ombyggnad av ingest-arkitekturen. Alla inkommande
Signal-meddelanden sparas nu rått i SQLite *innan* de processas — vilket möjliggör
full meddelandehistorik, pipeline-spårning och reprocessning utan att förlora data.
En ny PipelineOrchestrator styr vilken pipeline som hanterar varje meddelande.
Första specialpipelinen är **7S RAPPORT**, utformad för HvSS-underrättelseformat.

### Added

- **DB-first ingest (schema v5)**: Tre nya tabeller — `raw_messages` (rå envelope per meddelande), `pipeline_runs` (en rad per pipeline-körning) och `pipeline_events` (detaljlogg per körning). Alla inkommande meddelanden persisteras i SQLite innan de når någon pipeline
- **PipelineOrchestrator**: Ny central orkestrare (`pipeline_orchestrator.py`) som laddar aktiva pipelines, kör dem i prioritetsordning per meddelande, och skriver status och händelser till databasen
- **7S-pipeline**: Specialpipeline (`pipelines/seven_s.py`) för 7S RAPPORT-format. Extraherar strukturerad frontmatter — TNR, stund, ställe (inklusive MGRS → koordinatkonvertering), styrka, slag, sysselsättning, symbol, sagesman och valfritt sedan-fält. Allt valideras mot ett strikt schema
- **MGRS-koordinatkonvertering**: Orten i 7S-meddelanden konverteras automatiskt från MGRS-format (t.ex. `33VXF 56007 96107`) till WGS84-koordinater för Obsidian Maps-kompatibilitet
- **Pipeline-administration (GUI)**: Ny "Pipelines"-flik i dashboard — lista, aktivera/inaktivera, prioritetsordning, redigera Jinja2-mall per pipeline och konfigurera gruppfilter direkt i pipeline-dialogen
- **Meddelandehantering (GUI)**: Ny "Meddelandehantering"-flik — fullständig historik över mottagna meddelanden med pipeline-status, detaljvy (rå envelope, pipeline-spår, utdatafil) och reprocess-knapp
- **Pipeline-API**: Nya REST-endpoints: `GET/POST/PATCH/DELETE /api/pipelines`, `GET /api/pipelines/{id}`, `POST /api/messages/{id}/reprocess`
- **Meddelande-API**: `GET /api/messages`, `GET /api/messages/{id}` med filtrering på status, pipeline och tidsintervall
- **Gruppfiltrering per pipeline**: Varje pipeline har nu sitt eget gruppfilter (whitelist/ignore). Globala gruppfilter-inställningar och tillhörande endpoints (`/api/groups/filter`) är borttagna
- **DB-lagringspolicy**: Konfigurerbar retentionspolicy för `raw_messages` — antal dagar och/eller max antal poster. Inställningsbar i GUI
- **Diagnostikläge**: `db_first_enabled`-flagga och tvingad signal-cli filloggning aktiveras i diagnostikläge för förbättrad felsökning
- **Pipeline-inställningar**: Ny `pipeline_settings.py` med typade inställningsdefinitioner per pipeline — gruppfilter, mallkonfiguration och pipeline-specifika fält
- **Gruppnamnförslag**: Pipeline-grupfiltret föreslår befintliga gruppnamn från databasen vid inmatning
- **Snapshot-versionsval**: `install_snapshot_mac.sh` stöder nu att välja specifik snapshot-version från menyn, inklusive tidsstämplar i listningen
- **Snapshot-felhantering**: Förbättrad och mer robust parsning av snapshot-releaser med tydliga felmeddelanden

### Fixed

- **Pipeline-aktivering**: Normalisering av `enabled_pipelines`-värden för stabil rendering i GUI
- **Template-redigerare**: Standardmallinnehåll laddas korrekt i pipeline-dialogens malleditor vid nyöppning
- **Template-editor position**: Malleditorn har flyttats in i pipeline-dialogen istället för att ligga som separat flik
- **Regex-input mörkt läge**: Förbättrad kontrast för regex-inmatningsfält i dark mode
- **Retentionsrensning**: Fristående `event_age`-rensning i `retention_db` återställd och korrekt formatterad
- **ARM64 Docker libsignal**: Injektionsskript för ARM64-byggen återställt till kompatibelt format
- **Setup-validering**: Ogiltigt signal-nummer avvisas nu korrekt när signal-cli-konton inte kan bekräftas
- **Snapshot-installer Bash-kompatibilitet**: Ersatt `osascript -l JavaScript` (JXA) med ren bash (`jq`/`grep`) i installationsskriptet — fungerar på alla macOS utan beroende av Node.js APIs i JXA

### Changed

- **signal-cli 0.14.5**: Uppdaterat till senaste signal-cli (0.14.5) med libsignal-client 0.94.4. Docker ARM64-fixet uppdaterat till ny källrepository (`bbernhard/libsignal-client-builds`)
- **CSS-variabler**: Alla hårdkodade hex-färger i dashboard ersatta med CSS-variabler för bättre dark mode-konsistens och underhållbarhet
- **Kodförenkling**: Ponytail-audit genomförd — dödkod raderad, heta kodstigar förenklats, onödiga abstraktioner borttagna
- **Beroenden**: pytest ≥ 9.0.3, Pillow ≥ 12.2.0, tzdata ≥ 2026.2, codecov/codecov-action v7

## [2.2.0] - 2026-04-22

### Added

- **Native Windows-installer (preview)**: Byggpipen kan nu paketera och bifoga `Oden-Setup-<version>-x64.exe` till snapshot- och versionsreleaser när Windows-jobbet lyckas
- **Windows-dokumentation**: README och Windows-guiderna har uppdaterats för både Docker-baserad och native installation

### Fixed

- **Kontoradering**: Vanlig radering och tvångsradering tar nu bort kontot från alla kända `accounts.json`-filer och städar lokala kontomappar
- **Kontolista i GUI**: Konton läses nu från disk i stället för signal-cli-daemonens cache, så borttagna konton försvinner direkt ur webb-GUI:t
- **QR-länkning**: Oden återhämtar nu länkat nummer från signal-cli-kontona när `signal-cli link` inte skriver ut telefonnumret efter lyckad länkning
- **Windows-byggen**: Rätt signal-cli-asset, körbar fil och deterministisk installer-sökväg används nu i native Windows-pipelinen

### Changed

- **Releaseflöde**: Versionerade releaser visar nu installationsinstruktioner för macOS, Windows och Docker direkt i release-noterna

## [2.1.1] - 2026-04-06

### Added

- **Grupper per konto**: Grupper sparas nu per Signal-konto i databasen (ny `account`-kolumn, schema v4) — GUI visar bara aktiva kontots grupper
- **Logotyp i projektet**: Oden-logotyp tillagd som bildfil
- **macOS avinstallationsskript**: Nytt `uninstall_mac.sh` med säkra sökvägsvalideringar

### Fixed

- **Signal-data sökväg**: Oden hittar nu signal-cli-konton i standardsökvägen (`~/.local/share/signal-cli/`) när Odens egen `signal-data`-katalog är tom — löser förlorade konton efter versionsuppgradering
- **Kontoval i setup-wizard**: Valideringssteg vid uppstart kontrollerar att `signal_number` matchar ett faktiskt signal-cli-konto, med automatisk omdirigering till setup vid ogiltigt konto
- **Konto-knappar i setup**: Befintliga Signal-konton renderas nu korrekt som klickbara knappar vid auto-skip till steg 2
- **Docker setup**: Korrekt parsning av inbäddade signal-cli URIs och stderr-fallback vid länkning
- **Docker ARM64**: Injicerar `libsignal_jni.so` för ARM64-byggen
- **Docker signal-data**: Skapar `signal-data`-katalog innan länkning i Docker-setup
- **CONFIG_DB-import**: Använder `cfg.CONFIG_DB` istället för import-by-value som kunde peka på fel sökväg

### Changed

- **codecov/codecov-action**: Uppgraderad från v5 till v6

## [2.1.0] - 2026-03-31

### 🔧 Oden 2.1 — Gruppadministration, kontakthantering och modulär kodbas

Full kontroll över Signal-grupper och kontakter direkt från webb-GUI. Ny central
JSON-RPC-dispatcher, modulär kodstruktur och slopad config.ini till förmån för
enbart SQLite-baserad konfiguration.

### Added

- **Gruppadministration**: Redigera grupper direkt från webb-GUI — byt namn, hantera medlemmar (lägg till/ta bort), ändra behörigheter och grupplänk via signal-cli:s `updateGroup` RPC. Ny endpoint: `POST /api/groups/update`
- **Kontakthantering**: Redigera kontakter från webb-GUI — förnamn, efternamn, smeknamn, anteckning och försvinnande-timer via signal-cli:s `updateContact` RPC. Ny endpoint: `PUT /api/contacts/{number}`
- **Kontakter, enheter och signal-config**: Nya flikar i GUI för att hantera kontakter, enheter och signal-konfiguration (features #3, #4, #5)
- **Multi-account-stöd**: signal-cli körs i multi-account daemon-läge (utan `-u`-flagga). Alla JSON-RPC-anrop inkluderar `account`-parameter
- **Signal-konton-flik**: Ny flik i Web GUI för kontohantering — lista, länka via QR, aktivera, radera och tvångsradera signal-cli-konton
- **Konto-API**: Nya endpoints: `GET /api/accounts`, `POST /api/accounts/link`, `POST /api/accounts/link-cancel`, `GET /api/accounts/link-status`, `POST /api/accounts/activate`, `DELETE /api/accounts/{number}`, `DELETE /api/accounts/{number}/force`
- **Central JSON-RPC-dispatcher**: `app_state.send_jsonrpc()` registrerar Futures, `dispatch_line()` dirigerar RPC-svar och notifikationer. Bakgrunds-reader-loop (`_reader_loop`) körs som asyncio-task
- **Auto-reaktion och läskvitton**: Automatisk emoji-reaktion och läskvitto på sparade meddelanden, med konsoliderad inställning i GUI
- **Grupper i SQLite**: Grupper sparas nu i SQLite-databas för tillförlitlig population istället för enbart signal-cli-anrop
- **Pointer file auto-recovery**: Automatisk återställning av pointer-fil vid recovery
- **Oden-logotyp i GUI**: Ny logotyp i dashboard och tray, centraliserad som data-URI
- **ODEN_VERSION-stöd**: Install-skriptet (`install_mac.sh`) stöder nu specifik version eller snapshot-installation
- **Fler tester**: 13 nya tester för kontoendpoints + 2 tester för `/api/config/reset`

### Fixed

- **TCP reader race condition**: Alla JSON-RPC-svar dirigeras genom central dispatcher istället för direkt `StreamReader.readline()` (gäller `attachment_handler`, `log_groups`, m.fl.)
- **Startup-deadlock**: Reader-loopen startas som bakgrundstask *innan* `log_groups()` anropas, så att RPC-svar konsumeras utan timeout
- **Path traversal i force-delete**: `resolve()` + `is_relative_to()` validering på kontosökvägar
- **XSS i kontofliken**: DOM-baserad rendering (createElement + addEventListener) istället för innerHTML med inline onclick
- **Informationsläcka**: `path`-fält borttaget från `/api/accounts`-svaret (exponerade filsystemlayout)
- **Död kod**: Borttagen `QueueFull`-hantering i `dispatch_line()` (kön är obegränsad)
- **Gruppcache**: Rensas vid kontobyte så att rätt konto-grupper visas
- **Telefonnummer i loggar**: Telefonnummer redigeras nu bort från loggutskrifter
- **Config-formulär vid kontobyte**: Formuläret uppdateras automatiskt efter kontoaktivering
- **Logg-scroll**: Scroll-position bevaras vid uppdatering av loggvyn
- **Config.db vid recovery**: Databasen bevaras nu korrekt under recovery-flödet
- **Stale CONFIG_DB-bindningar**: Import-time-bindningar i web handlers ersatta med live-anrop
- **Race condition vid uppstart**: Visar anslutningsstatus medan signal-cli startar
- **Setup-formulär vid återställning**: Formulärfält populeras korrekt vid config-restore
- **Loggspam**: Setup-väntanledning loggas en gång istället för vid varje poll

### Changed

- **config.ini borttagen**: All konfiguration sker nu via SQLite (`config_db`). INI-stöd helt borttaget
- **Auto-save config**: Konfigurationsändringar sparas automatiskt — dirty tracking och spara-knappar borttagna
- **signal-cli daemon-läge**: Startas utan `-u`-flagga för multi-account-stöd
- **`attachment_handler`**: Refaktorerad till `app_state.send_jsonrpc()` istället för direkt TCP-läsning
- **Meddelandefiltrering**: Receive-loopen filtrerar meddelanden per aktivt konto
- **Modulär kodbas**: Stora filer uppdelade — `signal_manager` → `signal_linker` + `signal_registrar`, `config_db` → `responses_db` + `groups_db`, `s7_watcher` → `signal_listener` + `log_utils`, `test_web_gui` → `test_web_api`/`crud`/`config`/`screenshots`
- **GUI-refaktorering**: Handler-dekoratorer, CSS-variabler och Jinja2 template-includes för bättre underhåll
- **Token-auth borttagen**: HTTP-API:t är nu oautentiserat; skydda instansen genom att bara binda till `localhost` eller använda extern autentisering/reverse proxy. Pointer file auto-recovery är en ren setup-/config-förenkling, inte ett autentiseringsskydd
- **Dokumentation**: Uppdaterad för att matcha aktuell kodimplementation, varning om API-exponering vid `WEB_HOST=0.0.0.0`
- **Beroenden**: Uppgraderade GitHub Actions (docker/build-push-action v6 → v7 m.fl.)

## [2.0.0] - 2026-03-23

### 🚀 Oden 2.0

Uppgraderad signal-cli, buggfixar och förbättrad kodbas sedan 1.0.0.

### Changed

- **Uppgraderad signal-cli**: Från 0.13.23 till 0.14.1, fixar "Invalid ACI"-felet
- **Förbättrad kodkvalitet**: Använder `get_running_loop()`, extraherad timeout-konstant, förbättrad läsbarhet

### Fixed

- **macOS JRE-sökväg**: Korrigerad sökvägsstruktur för bundlad Java (`Contents/Home/bin/java`)
- **Signal-länkning**: `start_link()` skannar nu flera stdout-rader för `sgnl://`-URI
- **++ append fallback**: Append-läge faller igenom till ny fil vid misslyckande istället för att tyst tappa meddelandet
- **Dokumentation**: Korrigerade 5 API-endpointvägar och 3 auth-markeringar i WEB_GUI.md, filnamnsformat i FEATURES.md

### Added

- **Fler API-tester**: 40 nya endpointtester för svar, mallar och INI import/export (178 → 218 tester)

## [1.0.0] - 2026-02-10

### 🎉 Oden 1.0 — Production-ready release

Oden har gått från prototyp till fullt funktionell produktionsversion. Sedan v0.15.0
har fokus legat på stabilitet, korrekthet och en bättre utvecklarupplevelse.

### Added

- **Regex-mönsterredigerare i GUI**: Redigera och testa regex-mönster direkt i webbgränssnittet (#120)
- **Indikator för osparade ändringar**: Amber-banner och prickar på flikar visar om config-ändringar inte sparats (#111)
- **Config-återställning vid uppdatering**: Automatisk detektering och återställning av befintlig config.db när pointer-filen saknas efter .app-uppdatering (#113)
- **Snapshot-installationsskript**: Nytt `install_snapshot_mac.sh` för att installera senaste snapshot-DMG på macOS
- **Hjälptexter i config-GUI**: Beskrivande hjälptext under varje konfigurationsfält
- **Autosvar i databas**: `#help`, `#ok` m.fl. svar migrerade från filer till SQLite med CRUD-API och ny "Svar"-flik i GUI (#97)
- **System tray-ikon**: pystray-baserad menyrad med Start/Stopp, öppna GUI och Avsluta (#95)
- **Docker-distribution**: Multi-arch Docker-image (amd64/arm64) som alternativ till macOS DMG

### Fixed

- **Whitelist/ignore-toggle fungerar nu**: Knappar skrev till legacy config.ini men läste från SQLite — omskrivet till config_db
- **Setup bevarar config.db**: "Kör om setup" raderade hela databasen — nu görs en soft reset som bara rensar pointer-filen
- **Inga fler självsvar**: Utgående syncMessages filtreras bort så Oden inte skriver sina egna svar till markdown
- **Config skrivs inte över vid sparande**: Sparning av enskilda fält överskrev inte längre hela konfigurationen
- **Tray-krasch vid Stopp**: Tog bort osäkert `update_menu()`-anrop som kraschade appen (#112)
- **Tray Stoppa vs Avsluta**: Stoppa pausar nu bara signal-cli, medan Avsluta stänger allt (#110)
- **DB-migrationer körs alltid**: Befintliga databaser fastnade på schema v1 — init_db() körs nu alltid (#109)
- **Auth-tokens på alla endpoints**: Fixade saknade auth-headers på 8 skyddade API-endpoints med 34 regressionstester
- **Installationsskript**: Fixade tysta fel vid DMG-montering och pipe-exekvering (#116)

### Changed

- **Modulär dashboard.js**: Bröt ut 911-raders monolitisk JS till 11 fokuserade filer under `js/dashboard/`
- **Jinja2-baserade webbmallar**: Ersatte inline HTML i Python med filbaserade Jinja2-templates
- **Förbättrad livscykelhantering**: Async event-baserad signalering istället för `os.kill(SIGINT)`

## [0.15.0] - 2026-02-07

### Added

- **GUI-testning med Playwright**: Automatiska GUI-tester med screenshots som byggsteg i CI
- **Screenshots i release-noter**: Dashboard- och setup-screenshots visas i GitHub release-noter
- **Robust URL-parsing för platser**: Stöd för Google Maps, Apple Maps och OpenStreetMap-länkar
- **Platsdata i append-läge**: Koordinater extraheras även vid append till befintlig rapport

### Fixed

- **Snapshot-releaser**: Unika taggar per commit (`snapshot-<sha>`) istället för att återanvända immutable `snapshot`-tagg
- **Borttagen oanvänd frontmatter**: `locations: ""` som aldrig fylldes i har tagits bort från rapportmallen

### Changed

- **Uppdaterade README-screenshots**: Nya `dashboard.png` och `setup.png` ersätter gamla GUI-bilder
- **Automatisk rensning av mergade branches**: Aktiverat via GitHub repository-inställningar

## [0.14.5] - 2026-02-06

### Fixed

- **Setup sparar inte konfiguration**: Setup wizard skapade inte pointer-filen som markerar att setup är klar, vilket gjorde att Oden gick tillbaka till setup efter omstart

## [0.14.4] - 2026-02-06

### Fixed

- **Setup wizard avslutas för tidigt**: Fixade bugg där `is_configured()` tuple-retur gjorde att setup-servern stängdes direkt istället för att vänta på att användaren konfigurerar

## [0.14.3] - 2026-02-06

### Fixed

- **Hitta befintlig config.ini**: Setup wizard söker nu även efter config.ini bredvid app-bundlen, inte bara i ~/.oden/
- **Förbättrad diagnostik**: Lade till debug-loggning för att spåra var Signal-konton söks

## [0.14.2] - 2026-02-06

### Fixed

- **Setup wizard startar korrekt**: Fixade bugg där `is_configured()` returnerar tuple men anropades som bool, vilket gjorde att setup wizard aldrig startade

## [0.14.1] - 2026-02-06

### Added

- **Standardloggning till fil**: Loggar nu automatiskt till fil för enklare felsökning av krascher
  - macOS: `~/Library/Logs/Oden/oden.log`
  - Linux: `~/.local/state/oden/oden.log`
  - Windows: `%LOCALAPPDATA%\Oden\Logs\oden.log`
  - Roterande loggar (5MB max, 3 backupfiler behålls)
  - Konfigurerbar via `log_file` i inställningar

## [0.14.0] - 2026-02-06

### Added

- **Mallredigerare i webb-GUI**: Ny "Mallar"-flik med split-screen editor/preview
  - Redigera rapport- och append-mallar direkt i webbgränssnittet
  - Jinja2-syntaxvalidering med varningar (sparar även vid syntaxfel)
  - Växla mellan minimal och full exempeldata för förhandsgranskning
  - Variabelreferens som visar tillgängliga mallvariabler
  - Export av mallar (individuella .j2-filer och ZIP med alla mallar)
  - Återställ till standardmall-funktion
- **Migrering från INI**: Setup-wizarden erbjuder nu att migrera från befintlig `config.ini`
- **INI-export**: Ny "Ladda ner INI"-knapp i GUI för att exportera konfiguration
- **Valideringsendpoints**: Nya API-endpoints för att validera och återställa konfiguration
  - `POST /api/setup/oden-home` - sätt upp config-katalog
  - `POST /api/setup/validate-path` - validera path
  - `GET /api/config/export` - ladda ner INI-fil
  - `DELETE /api/config/reset` - återställ konfiguration
- **Korrupt DB-hantering**: Varning visas om databasen är korrupt med möjlighet att radera och börja om

### Changed

- **SQLite-baserad konfiguration**: Migrerat från INI-fil till SQLite-databas
  - Ny modul `config_db.py` med key-value-tabell och JSON-stöd för regex patterns
  - Konfiguration sparas nu i `~/.oden/config.db` istället för `config.ini`
  - Pointer-fil i app support-katalog (`~/Library/Application Support/Oden/oden_home.txt` på macOS) pekar på config-katalog
  - Stöd för att välja annan config-katalog via setup-wizarden
- **Förenklad dashboard**: Tog bort Signal- och Vault-informationsrutorna från dashboard (info finns under Inställningar)

### Fixed

- **`is_configured()` returnerar nu tuple**: Returnerar `(bool, error_reason)` för bättre felhantering i GUI

### Security

- **Path traversal-skydd**: Sanerar bifogade filnamn med `os.path.basename()` och validerar kommandonamn
- **Webb-API-autentisering**: Token-baserad autentisering för känsliga endpoints
- **SSTI-skydd**: Skyddar mallredigeraren mot Server Side Template Injection

## [0.13.0] - 2026-02-05

### Added

- **Jinja2 report templates**: Rapporter formateras nu med anpassningsbara Jinja2-mallar
  - `templates/report.md.j2` för nya rapporter
  - `templates/append.md.j2` för append-läge (++ och svar)
  - Stöd för villkorliga block (`{% if %}`) för valfritt innehåll (position, citat, bilagor)
  - Ny modul `template_loader.py` för att ladda och rendera mallar
  - Dokumentation i `docs/REPORT_TEMPLATE.md` med alla placeholders

## [0.12.4] - 2026-01-28

### Fixed

- **Komplett live reload**: Utökade live reload till att även inkludera `formatting.py` och `link_formatter.py` så att "Spara och applicera"-knappen fungerar för alla inställningar

## [0.12.3] - 2026-01-28

### Fixed

- **Live reload av config**: Ändrade modulimporter så att config-ändringar via GUI (Ignorera/Whitelist-knappar) appliceras direkt utan omstart
- **macOS JRE-sökväg**: Fixade så att bundled Java alltid hittas på macOS (använder jre-x64 via Rosetta på Apple Silicon)
- **CONFIG_FILE-sökväg**: Korrigerade sökvägen till config.ini i web handlers (från relativ till ~/.oden/config.ini)

## [0.12.0] - 2026-01-28

### Added

- **Whitelist-knapp i GUI**: Ny knapp bredvid "Ignorera" för att enkelt lägga till/ta bort grupper från whitelist direkt i grupplistan
- **Filnamnsformat i inställningar**: Dropdown i GUI för att välja filnamnsformat (Classic/TNR/TNR-namn)

### Fixed

- **Bevarar kommentarer i config.ini**: När man klickar på Ignorera/Whitelist-knapparna bevaras nu alla kommentarer i konfigurationsfilen (tidigare försvann de)
- **Windows-build**: Lagt till `tzdata` som dependency och robust fallback för tidszonshantering under PyInstaller-build

## [0.11.1] - 2026-01-28

### Changed

- **Code refactoring**: Stora filer uppdelade i mindre, mer hanterbara moduler
  - `web_server.py` reducerad från 2556 → 187 rader (93% minskning)
  - Ny modul `web_templates.py` för HTML-mallar
  - Nytt paket `web_handlers/` med `config_handlers.py`, `group_handlers.py`, `setup_handlers.py`
  - Ny modul `bundle_utils.py` för gemensamma PyInstaller bundle-funktioner
  - Eliminerad kodduplikation av `get_bundle_path()` mellan config.py och signal_manager.py

## [0.11.0] - 2026-01-28

### Added

- **Whitelist Groups**: Ny konfiguration för att endast tillåta specifika grupper
  - Om whitelist är satt ignoreras alla andra grupper (har prioritet över ignore-listan)
  - Konfigurerbar via `config.ini` (`whitelist_groups`) eller webbgränssnittet
  - Grön toggle-knapp i grupplistan för att lägga till/ta bort grupper från whitelist

- **Flexibla filnamnsformat**: Stöd för olika filnamnsformat via `filename_format` i config
  - `classic` (default): `DDHHMM-telefon-namn.md` (t.ex. `261427-46762320406-Nicklas.md`)
  - `tnr`: `TNR.md` (t.ex. `261427.md`, `261427-1.md` vid duplikat)
  - `tnr-name`: `TNR-namn.md` (t.ex. `261427-Nicklas.md`)
  - Automatisk duplikathantering med `-1`, `-2` suffix
  - Fileid i frontmatter för konsekvent identifiering oavsett format

## [0.10.0] - 2026-01-28

### Added

- **Shutdown button**: Stäng av Oden direkt från webbgränssnittet

## [0.9.3] - 2026-01-28

### Fixed

- **Lint fixes**: Code formatting cleanup

## [0.9.2] - 2026-01-28

### Changed

- **New App Icon**: Updated to official Oden logo (raven with compass)
- **macOS Build**: Now builds x86_64 via Rosetta on Apple Silicon runners
  - Works natively on Intel Macs
  - Works via Rosetta 2 on Apple Silicon Macs

## [0.9.1] - 2026-01-28

### Fixed

- **Intel Mac Support**: App now builds as universal binary (arm64 + x86_64)
  - Previously only worked on Apple Silicon Macs
  - Intel Mac users saw "app is not supported on this mac" error

### Changed

- **Windows/Linux Release Packages**: Now include complete bundles with:
  - Pre-bundled signal-cli (no manual download needed)
  - Simplified run scripts that launch setup wizard
  - `responses/` directory for help commands
  
- **Simplified Run Scripts**: Rewrote `run_linux.sh` and `run_windows.ps1`
  - Scripts now only handle dependency checks (Java) and signal-cli setup
  - All configuration moved to web-based setup wizard
  - No more interactive prompts for Signal linking in terminal
  
- **Signal-cli Path Detection**: App now reads signal-cli path from:
  1. Environment variable `SIGNAL_CLI_PATH`
  2. File `~/.oden/.signal_cli_path` (written by run scripts)
  3. Config file `signal_cli_path` setting

## [0.9.0] - 2026-01-28

### ✨ Highlights

This is a major release focused on **simplified installation** and a **completely redesigned configuration experience**. New users can now get started in minutes with the setup wizard, and experienced users get a powerful web-based config editor with live reload.

### Added

- **🧙 First-run Setup Wizard**: New web-based setup wizard guides you through initial configuration
  - Automatically detects existing Signal accounts from signal-cli
  - QR code linking for new devices (generated server-side, no external dependencies)
  - Choose your vault path with sensible defaults (`~/oden-vault`)
  - Opens automatically in your browser on first launch

- **⚙️ Redesigned Config Editor**: Complete overhaul of the settings interface
  - **Grundläggande tab**: Signal number, display name, vault path, timezone, append window, startup message
  - **Avancerat tab**: signal-cli host/port, custom path, external signal-cli mode, web server settings, log level
  - **Rå config tab**: Traditional textarea for power users who prefer editing INI directly
  - Form-based editing with proper input types (dropdowns, checkboxes, number fields)

- **🔄 Live Configuration Reload**: Changes take effect immediately without restart
  - Click "Spara och applicera" to save and reload config in one step
  - No more "restart required" warnings for most settings
  - Config is read fresh from disk on each API request

- **📁 New Config Location**: Configuration now lives in `~/.oden/`
  - `~/.oden/config.ini` - Main configuration file
  - `~/.oden/signal-data/` - Signal-cli data directory (for bundled builds)
  - Automatic migration from project-local config.ini

- **🔍 Faster Account Detection**: Existing Signal accounts are detected instantly
  - Reads directly from `accounts.json` instead of running `signal-cli listAccounts`
  - No more 30+ second timeouts waiting for JVM startup
  - Checks both standard (`~/.local/share/signal-cli/`) and bundled paths

### Changed

- **Config API**: `/api/config` now reads live from disk instead of cached values
- **Signal number display**: Fixed issue where phone number showed as `+46XXXXXXXXX` after setup
- **Dynamic config imports**: Functions that need config values now read them dynamically to support live reload

### Technical

- New `reload_config()` function updates all module-level config variables
- New `/api/config-save` endpoint for form-based config saving
- `save_config()` now supports all configuration options including advanced settings
- Server-side QR code generation using `qrcode` library (SVG output)

## [0.8.7] - 2026-01-25

### Added
- **Obsidian template**: Release includes pre-configured Obsidian settings with Map View plugin. Run scripts offer to copy these to your vault on first run.

## [0.8.6] - 2026-01-25

### Changed
- **Web GUI**: Config panel now displays all available configuration parameters.
- **Recommended software**: Added Obsidian Map View plugin to README.

## [0.8.5] - 2026-01-25

### Changed
- **Complete config.ini template**: Release now includes a fully documented `config.ini.template` with all available options and descriptions. Run scripts use this template instead of generating config from scratch.
- **Recommended software**: Added section to README with links to Signal Desktop, Obsidian, and Syncthing.

## [0.8.4] - 2026-01-25

### Changed
- **Append messages**: When appending to existing files (via reply or `++`), now includes TNR timestamp and sender info for the appended message. This preserves attribution when different users reply to the same thread.

## [0.8.3] - 2026-01-22

### Added
- **`plus_plus_enabled` config option**: New setting to enable/disable the `++` append feature (disabled by default). Reply-to-append still works regardless of this setting.

## [0.8.2] - 2026-01-21

### Fixed
- **Multiple accounts**: Run scripts now handle multiple signal-cli accounts, letting user choose which to use
- **Account switching**: Config.ini is now correctly updated when switching to a different account
- **sed error**: Fixed "unescaped newline" error by trimming whitespace from phone numbers

## [0.8.1] - 2026-01-21

### Fixed
- **QR code linking**: Fixed blocking issue where QR code wasn't displayed until Ctrl+C was pressed. Now runs signal-cli link in background and polls for URI.

### Changed
- Updated README with Signal account recommendations (use dedicated number, not personal)

## [0.8.0] - 2026-01-21

### Added
- **OS detection in run scripts**: Warns if running macOS script on Linux or vice versa
- **Signal state warning**: Alerts user if existing signal-cli data is found in `~/.local/share/signal-cli/`

### Fixed
- **Link device URI**: Updated to use new `sgnl://linkdevice` format instead of deprecated `tsdevice:`

## [0.7.1] - 2026-01-21

### Changed
- Improved chat help responses

## [0.7.0] - 2026-01-16

### Added
- **Groups panel in Web GUI**: View all groups the account is a member of
- **Ignore groups from GUI**: Toggle ignore status for groups directly from the web interface
- **Config editor in Web GUI**: Edit config.ini directly in the browser with syntax validation
- **Restart warning**: Shows warning banner when config changes require restart

### Changed
- Run scripts now update `signal_cli_path` in existing config.ini when user specifies a custom path

## [0.6.1] - 2026-01-16

### Fixed
- **Regex patterns**: Use RawConfigParser to avoid interpolation issues with regex patterns in config.ini
- **macOS Gatekeeper**: Automatically remove quarantine attribute from binary before execution
- **Run scripts**: Read `signal_cli_path` from existing config.ini before prompting for installation

### Changed
- **Default display_name**: Run scripts now set `display_name = oden` by default

## [0.6.0] - 2026-01-16

### Added
- **Web GUI**: Built-in web interface at `http://127.0.0.1:8080`
  - View current configuration
  - Live log viewer (polls every 3 seconds)
  - Join groups via invitation link
  - View and accept/decline pending group invitations
- **Web configuration options** in `config.ini`:
  - `enabled`: Enable/disable web GUI (default: true)
  - `port`: Port to listen on (default: 8080)
  - `access_log`: File for HTTP request logging (separates from main log)

### Changed
- Logging refactored to support both console and in-memory buffer for web GUI
- Connection errors now re-raise instead of calling sys.exit()

## [0.5.1] - 2026-01-16

### Added
- **Configurable startup message**: New `startup_message` setting with options:
  - `self` (default): Send startup message to yourself only
  - `all`: Send startup message to all non-ignored groups
  - `off`: Disable startup message entirely

## [0.5.0] - 2026-01-16

### Added
- **Startup notifications**: Sends a message to yourself when Oden starts, including version and timestamp
- **Group logging**: Logs all groups the account is member of at startup, indicating which are ignored
- **Complete default config**: Run scripts now generate config.ini with all options (commented where optional)
- **Dynamic versioning**: Version is now injected from git tag during CI build

## [0.4.1] - 2026-01-16

### Added / Fixed
- Add Python fallback for incompatible binaries and fix CI artifact overwrite
- Update README and HOW_TO_RUN for new run scripts
- Use echo -e for ANSI escape codes in captcha instructions

See full commit history for more details.

## [0.4.0] - 2026-01-15

### Changed
- **Unified run scripts**: Renamed `install_*` to `run_*` scripts that handle everything:
  - Dependency installation (Java 21+, qrencode)
  - signal-cli download and setup
  - Signal account linking/registration
  - Automatic config.ini generation based on user input
  - Application startup
- **Simplified documentation**: HOW_TO_RUN.md now just says "run the script"

### Removed
- Old install_mac.sh, install_linux.sh, install_windows.ps1 (replaced by run_* scripts)

## [0.3.2] - 2026-01-15

### Fixed
- **Captcha handling**: Fixed detection of captcha requirement during Signal registration
- Clearer instructions with correct URL for solving captcha

## [0.3.1] - 2026-01-15

### Fixed
- **Java 21 requirement**: signal-cli 0.13.x requires Java 21, not 17. Updated all installers.
- **Windows installer**: Added auto-download of signal-cli (same as macOS/Linux)

## [0.3.0] - 2026-01-15

### Added
- **Auto-download signal-cli**: Installation scripts now automatically download signal-cli if not found
  - Asks user if they have an existing installation
  - If no, downloads signal-cli 0.13.22 from GitHub automatically
  - Works on both macOS and Linux

### Fixed
- Linux installer now executable by default
- Simplified installation flow for new users

## [0.2.0] - 2026-01-15

### Added
- **Linux/Ubuntu support**: New `install_linux.sh` installation script for Debian-based distributions
  - Uses `apt` for dependency installation (openjdk-17-jdk, qrencode)
  - Same Signal linking workflow as macOS/Windows scripts
- **CI/CD**: Added `ubuntu-latest` to GitHub Actions release build matrix

### Changed
- **Documentation**: Updated HOW_TO_RUN.md with Linux installation instructions

## [0.1.0] - 2026-01-11

### Added
- **Windows support**: New `install_windows.ps1` installation script for PowerShell
- **Code quality tooling**: Ruff linting/formatting, pre-commit hooks, pytest with coverage
- **Type checking**: mypy configuration and `py.typed` marker (PEP 561)
- **Security**: Dependabot for automated dependency updates
- **License**: MIT LICENSE file

### Changed
- **Project structure**: Reorganized to follow Python packaging standards
  - Source code moved to `oden/` package
  - Tests moved to `tests/` directory
  - Installation scripts moved to `scripts/` directory
- **CI/CD**: Updated GitHub Actions to v4/v5, replaced deprecated `create-release` action
- **Documentation**: Updated README with development instructions, pytest/ruff commands

### Fixed
- Logger names in tests to match new package structure
- Various lint errors and code formatting inconsistencies

## [0.0.4] - 2025-12-XX

### Added
- Initial release with Signal-to-Obsidian message processing
- macOS installation script
- Message append functionality (reply and `++` commands)
- Attachment handling
- Regex-based link formatting
