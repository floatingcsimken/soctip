# Magyarázatok vak összehasonlítása

Ugyanarra az elemzésre több nyelvi modell írt magyarázatot. A jelölések (A, B, C, …)
incidensenként véletlen sorrendben követik egymást. Szempontok: érthetőség, magyar nyelvi
minőség, szakmai pontosság, mennyire használja a megadott bizonyítékokat.

## 1. Kerberoasting-előkészítés Active Directoryban

Megfigyelt technikák: T1558.003 (90%), T1087.002 (70%); platform: Windows

### A

**Összefoglaló:** Egy kerberoasting (T1558.003) és domain account felfedezés (T1087.002) technikát észleltünk, ami 90% és 70% bizonyossággal történik. A helyzet komoly, mivel a támadók valószínűleg további lépéseket tesznek az infrastruktúrán belül.

**Mire figyelj:**
- T1105 Ingress Tool Transfer: A beillesztési eszköz átadása valószínű, 45%-os valószínűséggel, ami 0.8-szor gyakoribb, mint átlagosan.
- T1021.001 Remote Desktop Protocol: A távoli asztali protokoll használata 43%-os valószínűséggel, 1.7-szer gyakoribb, különösen az Indrik Spider és a Wizard Spider csoportok esetében.
- T1082 System Information Discovery: A rendszer információinak felfedezése 40%-os valószínűséggel, 0.9-szer gyakoribb, különösen az Operation Wocao és az Indrik Spider csoportok esetében.
- T1560.001 Archive via Utility: Archiválás eszközök használata 39%-os valószínűséggel, 1.5-szer gyakoribb, különösen az Operation Wocao és a Wizard Spider csoportok esetében.
- T1016 System Network Configuration Discovery: A rendszer hálózati konfigurációjának felfedezése 38%-os valószínűséggel, 1.1-szer gyakoribb, különösen az Operation Wocao és az Indrik Spider csoportok esetében.

**Teendők:**
- M1026 Privileged Account Management: Védd fel a privilegizált felhasználói fiókokat és korlátozd azokat a szükségtelen jogosultságokon túli hozzáférés elkerülése érdekében.
- M1018 User Account Management: Gondoskodj a felhasználói fiókok életciklusról való szigorú kezelésről, hogy csökkentsd az ellenőrizetlen hozzáférés kockázatát.
- M1047 Audit: Végezz rendszeres auditot a rendszeraktivitások és konfigurációk ellenőrzésére, hogy felismerd a rendszerben fellépő anomáliákat.

**Bizonytalanság:** Néhány valószínű következő lépés, mint a PowerShell (T1059.001) és a Windows Management Instrumentation (T1047) használata, valószínűleg már megtörtént, de nem észleltük.

### B

**Összefoglaló:** Az aktuális eseményben a kerberoasting és a domén fiók felfedezés technikái alapján látható, amelyeket 90%-91% valószínűséggel észlelünk. A szkennelési modellek alapján 45%-51% valószínűséggel a támadó további lépésekben ingress eszközöket átadhat, visszahozzálati módokat alkalmazhat, vagy rendszertudás és adatgyűjtési technikákat használhat.

**Mire figyelj:**
- T1105 Ingress Tool Transfer: A támadó ingress eszközöket át lehet átadni, ami segít a támadás további folyamatainak elvégzésében.
- T1021.001 Remote Desktop Protocol: A támadó a visszahozzálati módokat használhat, hogy a támadás során elérhető információkat biztonságosan tárolja és visszaállítja.
- T1082 System Information Discovery: A támadó további rendszertudásra szorulhat, hogy megértsen a rendszert és a biztonsági részeket.
- T1560.001 Archive via Utility: A támadó adatgyűjtési technikákat használhat, hogy a rendszert és a felhasználókat átfogó adatokat gyűjtsen.
- T1016 System Network Configuration Discovery: A támadó a rendszertudásra szorulhat, hogy megértsen a hálózati konfigurációt és a biztonsági részeket.

**Teendők:**
- M1026 Privileged Account Management: Implementáljon szabályozott jogosultságkezelést, hogy a rendszert és a felhasználókat biztonságosan kezelje.
- M1018 User Account Management: Implementáljon jogosultságkezelést a felhasználói fiókok kezelésére, hogy a rendszert biztonságosan kezelje.
- M1047 Audit: Implementáljon auditokat a rendszert és a hálózat konfigurációjának megfigyelésére, hogy a potenciális kockázatokat detectálja.

**Bizonytalanság:** A szkennelési modellek alapján a támadó valószínűségei és a lépései csak esetleges, a valós események alapján további értékelésre szükség lehet.

### C

**Összefoglaló:** Egy aktív támadás folyamatban van, amelyben a támadók a Kerberoasting és a Domain Account keresés technikákat használják. A támadás súlyos, mivel a támadók már valószínűleg hozzáfértek a rendszerhez, és a következő lépések közül több is komoly biztonsági fenyegetést jelenthet.

**Mire figyelj:**
- T1105 Ingress Tool Transfer: A támadók valószínűleg megpróbálják átvenni a rendszeres kommunikációt, hogy titkosan irányítsák a rendszert.
- T1021.001 Remote Desktop Protocol: A támadók a hálózaton keresztül próbálják eljutni a rendszer más részére, ami a laterális mozgás egyik fő módja.
- T1082 System Information Discovery: A támadók keresik az információkat a rendszeren belül, hogy meghatározzák a következő lépéseiket.
- T1560.001 Archive via Utility: A támadók valószínűleg gyűjtenek adatokat a rendszerből, amit később tovább tudnak hasznosítani.
- T1016 System Network Configuration Discovery: A támadók keresik a hálózati konfigurációt, hogy meghatározzák a hálózati hozzáférési lehetőségeiket.

**Teendők:**
- M1026 Privileged Account Management: Implementáljunk és ellenőrizzük a privilegizált fiókok kezelését, hogy megakadályozzuk a támadók hozzáférését.
- M1018 User Account Management: Helyesen kezeljük a felhasználói fiókokat, és korlátozzuk a hozzáférésüket, hogy csökkentsük a támadási teret.
- M1047 Audit: Rendszeresen ellenőrizzük a rendszer aktivitását, hogy meghatározzuk a potenciális fenyegetéseket.

**Bizonytalanság:** A támadás pontos természetét és a támadók motivációját még nem tudjuk teljesen meghatározni.

### D

**Összefoglaló:** A támadás kerberoasting és domain account kiderítés technikáival kezdődött, ami magas szintű hozzáférési kockázatot jelent. A következő lépések valószínűsége 40%-os vagy annál nagyobb, így a helyzet kritikus.

**Mire figyelj:**
- T1105 Ingress Tool Transfer: A támadás valószínűleg egy ingress eszköz átadását fogja követni, ami lehetővé teszi a támadó számára, hogy külső eszközöket használjon a rendszerben.
- T1021.001 Remote Desktop Protocol: A támadás valószínűleg egy távoli hozzáférési protokoll (RDP) használatát fogja követni, ami lehetővé teszi a támadó számára, hogy más gépeket is elérjen a hálózatban.
- T1082 System Information Discovery: A támadás valószínűleg a rendszer információinak kiderítését fogja követni, ami segít a támadóban a célok meghatározásában.
- T1560.001 Archive via Utility: A támadás valószínűleg egy használati eszköz által történő archiválását fogja követni, ami lehetővé teszi a támadó számára, hogy adatokat tároljon a rendszerben.
- T1016 System Network Configuration Discovery: A támadás valószínűleg a rendszer hálózati konfigurációjának kiderítését fogja követni, ami lehetővé teszi a támadó számára, hogy a hálózat struktúráját megérthesse.

**Teendők:**
- M1026 Privileged Account Management: A támadás kerberoasting és domain account kiderítés technikáival kezdődött, ami magas szintű hozzáférési kockázatot jelent. A 90%-os bizonytalanság és a 70%-os bizonytalanság alapján a támadás valószínűleg már hozzáférési szintet ér el, és a következő lépések valószínűsége 40%-os vagy annál nagyobb, így a helyzet kritikus.
- M1018 User Account Management: A támadás valószínűleg már PowerShell és WMI használatát is megvalósította, ezért a hozzáférési szintet és a rendszerkép alapján történő kiderítést is figyelembe kell venni.
- M1047 Audit: A rendszeres auditok elvégzése szükséges, mivel a támadás több lépését is érheti el, és a későbbi cselekményeket is lehet észlelni.

**Bizonytalanság:** A támadás kezdeti lépései (pl. kerberoasting) csak 90%-os bizonyosságúak, így a teljes támadási útvonalat nem lehet teljesen megbízhatóan feltételezni.

## 2. Adathalász csatolmány, makró, PowerShell

Megfigyelt technikák: T1566.001 (90%), T1204.002 (80%), T1059.001 (90%); platform: Windows

### A

**Összefoglaló:** Az esemény alapján látszik, hogy a támadó már bejelentkezett a rendszerbe a spearphishing támadásokon keresztül, és a PowerShell használatával futtatott kódot végrehajtott. A támadó mostanitásukban a hálózat felé való hozzáférés és a fájlok és mappa keresése valószínű. Ez a helyzet nagyon fontos, mivel a támadó további információk gyűjtésére és a rendszert manipulálására irányulhat.

**Mire figyelj:**
- T1105 Ingress Tool Transfer: A támadó valószínűleg beállítja a hálózat felé való kommunikációt, hogy irányítást kapjon a támadás során.

**Teendők:**
- M1018 User Account Management: Implementáljuk a felhasználói fiókok kezelését, hogy csökkentsük az attack surface-ot és korlátozzuk a potenciális károkat.

**Bizonytalanság:** A támadók specifikus technikáit és módjait még nem láttuk, ezért a következő lépések és a megoldások pontos értékelése függhet további információktól.

### B

**Összefoglaló:** Egy spearphishing csatornán keresztüli bejutás történt, amely valószínűleg egy káros fájl futtatásával történt, és a támadó már a rendszeren belépett. A támadás súlyos, mivel a támadó már a rendszeren belépett, és a következő lépések közül több is kompromittálhatja a rendszert.

**Mire figyelj:**
- T1105 Ingress Tool Transfer: A támadó valószínűleg megkezdte a titkos kommunikációt a külső szerverekkel, ami a támadó irányítása alá kerülheti a rendszert.
- T1082 System Information Discovery: A rendszer információinak kiszolgáltatása segíthet a támadónak a rendszer struktúrájának megismerésében, ami további káros tevékenységekhez vezethet.
- T1140 Deobfuscate/Decode Files or Information: A dekódolás vagy megfejtés technikája segíthet a támadónak a titkosított káros szkriptek megfejtésében, ami a titkosság csökkenéséhez vezethet.

**Teendők:**
- M1018 User Account Management: Implementáljuk a felhasználói fiókok kezelésének szabályait, beleértve a fiókok létrehozását, módosítását és leállítását, hogy csökkentsük a támadások kockázatát.
- M1031 Network Intrusion Prevention: Aktiváljuk a hálózati beavatkozás-mentesítő rendszert, hogy blokkoljuk a káros kommunikációt a hálózati peremeken.
- M1026 Privileged Account Management: Következetesen kezeljük a privilegizált fiókokat, korlátozzuk az hozzáférést, és biztosítsuk a rendszer biztonságát.

**Bizonytalanság:** A támadó pontos motivációja és célja még nem ismert, ezért a megfelelő védekezési lépéseket a jelenlegi adatok alapján kell meghatározni.

*(kiszűrt, a kontextusban nem szereplő tételek: 1)*

### C

**Összefoglaló:** A támadás első fázisa (spearphishing attachment és PowerShell használata) alacsony szintű bizonytalanságban van, de a következő lépések valószínűsége magas, különösen az eszközátadás (T1105), ami 62%-os valószínűséggel történik. A támadás valószínűleg a Nomadic Octopus csoport által használt módszereket követi, és a legvalószínűbb következő lépések a kontroll és a rendszerkutatás területeit érintik, ami jelentős kockázatot jelent.

**Mire figyelj:**
- T1105 Ingress Tool Transfer: A legvalószínűbb következő lépés, 62%-os valószínűséggel, és 1,1x-szer valószínűbb, mint az átlag, ami azt jelenti, hogy a támadó valószínűleg egy eszközt fog átadni a kontrollra.
- T1082 System Information Discovery: 37%-os valószínűséggel, és 0,9x-szer valószínűbb, mint az átlag, ami azt jelenti, hogy a támadó valószínűleg rendszerinformációkat fog keresni a célnál.
- T1083 File and Directory Discovery: 34%-os valószínűséggel, és 0,8x-szer valószínűbb, mint az átlag, ami azt jelenti, hogy a támadó valószínűleg fájlok és könyvtárakat fog keresni a célnál.
- T1140 Deobfuscate/Decode Files or Information: 34%-os valószínűséggel, és 1,0x-szer valószínűbb, mint az átlag, ami azt jelenti, hogy a támadó valószínűleg deobfuszálás vagy dekódolás módszereit fog alkalmazni a szállításban.
- T1059.005 Visual Basic: 34%-os valószínűséggel, és 1,1x-szer valószínűbb, mint az átlag, ami azt jelenti, hogy a támadó valószínűleg Visual Basic eszközt fog használni az elvégzéshez.

**Teendők:**
- M1018 User Account Management: Implement és alkalmazza a felhasználói fiók-kezelési politikákat, beleértve a fiók létrehozását, módosítását és kikapcsolását, hogy csökkentsük az támadási felületet.
- M1031 Network Intrusion Prevention: Rendszerint a hálózati intrusi ellenőrzési szabványokat használja, hogy blokkolja a hálózati határon a különböző támadásokat.
- M1026 Privileged Account Management: Alkalmazza a privilegált fiók-kezelési politikákat, beleértve az elérés korlátozását és a privilegált fiókok korlátozott használatát.

**Bizonytalanság:** A támadás kezdeti fázisában (pl. T1566.002 vagy T1189) valószínűleg nem figyeltek meg, ezért az első hozzáférés lehet, hogy nem történt meg.

### D

**Összefoglaló:** Egy súlyos támadást figyelünk, amelyben a támadók valószínűleg már bejutottak a rendszerbe Spearphishing Attachment segítségével és használták a PowerShell-t és a Malicious File-eket az eszközök futtatására. A támadók valószínűleg folytatják a parancsfájlok átadását és a rendszer információinak felfedezését.

**Mire figyelj:**
- T1105 Ingress Tool Transfer: Valószínű, hogy a támadók további eszközöket küldenek a rendszerbe parancsfájlok átadásával.
- T1082 System Information Discovery: A rendszer információinak felfedezése elősegíti a következő lépések megtakarítását.
- T1083 File and Directory Discovery: A fájlok és könyvtárak felfedezése segíti a támadókat a környezetük jobb megértésében.
- T1140 Deobfuscate/Decode Files or Information: A titkosított/decodolt fájlok vagy információk deobfuscálása elősegítheti a további támadási lépéseket.
- T1059.005 Visual Basic: A Visual Basic használata egy potenciális új eszköz lehet a támadók számára.

**Teendők:**
- M1018 User Account Management: Védd fel a felhasználói fiókok életciklusát szigorú politikák és ellenőrzések révén.
- M1031 Network Intrusion Prevention: Használj hálózati betörési megelőzést a T1105, T1071.001, T1041 stb. technikák blokkolására.
- M1026 Privileged Account Management: Szabályozd a privilegizált fiókok hozzáférését és kezelését szigorú politikák és kontrollak kialakításával.

**Bizonytalanság:** Néhány valószínű következő lépés, mint a Drive-by Compromise vagy Exploit Public-Facing Application, nem figyelhetők meg, így azok valószínűsége csökkenthető, de nem zárható ki teljesen.

## 3. Webshell egy nyilvános Linux-szerveren

Megfigyelt technikák: T1190 (80%), T1505.003 (90%), T1059.004 (70%); platform: Linux

### A

**Összefoglaló:** Az esemény alapján látszik, hogy a támadó már hozzáférést és persistencia alapjait kialakította, valamint kódot telepített a kiszolgálókon. A támadás szintje közepes, mivel a támadó már néhány alapvető támadási technikát használ, de még nem teljesen elérte a céljait.

**Mire figyelj:**
- T1105 Ingress Tool Transfer: A támadó valószínűleg további kódot telepíthet a kiszolgálókon, hogy komandó- és kótlási célokra használható legyen.
- T1078 Valid Accounts: A támadó valószínűleg további hiteles fiókokat használhat, hogy a hozzáférést növelje, a persistenciát és a jogosultságokat növelje.
- T1083 File and Directory Discovery: A támadó valószínűleg további fájlokat és mappákat keresi, hogy további információkat gyűjthet.
- T1005 Data from Local System: A támadó valószínűleg további adatokat gyűjt, hogy a támadás során használható legyen.
- T1041 Exfiltration Over C2 Channel: A támadó valószínűleg adatokat kivonhat a kiszolgálókból, hogy a támadás során használható legyen.

**Teendők:**
- M1031 Network Intrusion Prevention: Implementáljuk az intrusionszintaxiszereket a hálózati határkonfigurációkban, hogy a T1105, T1041, T1046, T1071.001, T1570, T1090 technikákat blokkoljuk.
- M1018 User Account Management: Implementáljuk a felhasználói fiókok kezelését, hogy a T1078, T1685, T1021.004, T1110, T1078.003, T1078.002 technikákat blokkoljuk.
- M1026 Privileged Account Management: Implementáljuk a privilegált felhasználói fiókok kezelését, hogy a T1078, T1059.001, T1210, T1555, T1078.003, T1078.002 technikákat blokkoljuk.

**Bizonytalanság:** A támadó már néhány alapvető technikát használ, de a részletesebb információk hiányában a részletesebb távlat a támadás során valószínűségei és a támadó céljai nem teljesen megtisztítottak.

### B

**Összefoglaló:** Egy támadó csoport sikeresen betört egy nyilvánosan elérhető alkalmazáson keresztül (T1190, 80% bizonyosság) és webshellel érte el a rendszerhez való folyamatos hozzáférést (T1505.003, 90% bizonyosság). A következő lépések valószínűsége magas az adatgyűjtés és az adatok kimenetelének lehetőségén (T1105, 54%; T1005, 36%).

**Mire figyelj:**
- T1105 Ingress Tool Transfer: A Volatile Cedar, BackdoorDiplomacy és Moses Staff csoportok használják ezt a technikát.
- T1078 Valid Accounts: A Sea Turtle, GALLIUM és Operation MidnightEclipse csoportok gyakran használják a jogosulatlan felhasználói fiókokat.
- T1083 File and Directory Discovery: A Volatile Cedar, BackdoorDiplomacy és Moses Staff csoportok felfedezésre használják ezt a technikát.
- T1005 Data from Local System: Ez a technikát a Volatile Cedar, BackdoorDiplomacy és Moses Staff csoportok használják adatgyűjtésre.
- T1041 Exfiltration Over C2 Channel: A Volatile Cedar, Moses Staff és Agrius csoportok használják az adatok kimenetelét C2 csatornán keresztül.

**Teendők:**
- M1031 Network Intrusion Prevention: Használjon hálózati betörési megelőzési eszközöket a T1105, T1041, T1046, T1071.001 és T1570 blokkolására.
- M1018 User Account Management: Végezzen felügyelt életciklust a felhasználói fiókoknak, hogy csökkentsük a T1078, T1685, T1021.004 és T1110 kockázatát.
- M1026 Privileged Account Management: Gyakorolja a privilegizált felhasználói fiókok kezelését, hogy csökkentsük a T1078, T1059.001, T1210 és T1555 kockázatát.

**Bizonytalanság:** Nem tudjuk biztosan, hogy a valószínűleg már megtörtént, de nem megfigyelt technikák (T1059.001, T1059.006, T1203) valóban megtörténtek-e.

### C

**Összefoglaló:** Egy támadás folyamatban van, amely az alkalmazásokat használva jutott be a rendszerbe, és a web shell segítségével maradt meg. A támadás komolyan veszélyezteti a rendszer biztonságát, mivel a támadók már a rendszer belső részére is hozzáférhetnek.

**Mire figyelj:**
- T1105 Ingress Tool Transfer: A támadók valószínűleg a hálózati kommunikáció segítségével irányítják a rendszert, ami a támadás további kibővítéséhez vezethet.
- T1078 Valid Accounts: A támadók éppen most próbálják megszerezni a hitelesített fiókokat, amelyek segítségével további hozzáférést és károsodást tudnak elérni.
- T1083 File and Directory Discovery: A támadók felfedezik a rendszer fájlstruktúráját, amely segíthet nekik a rendszer további részeire történő hozzáféréshez.
- T1005 Data from Local System: A támadók valószínűleg gyűjtenek adatokat a rendszerből, amelyek a támadás céljához tartozhatnak.
- T1041 Exfiltration Over C2 Channel: A támadók valószínűleg adatokat szivárogtatnak ki a rendszerből a támadók által használt kommunikációs csatornán keresztül.

**Teendők:**
- M1031 Network Intrusion Prevention: Aktiváljuk a hálózati beavatkozást, hogy megakadályozzuk a támadók kommunikációját a rendszerrel.
- M1018 User Account Management: Implementáljuk a felhasználói fiókok kezelését, hogy korlátozzuk a támadók hozzáférését a rendszerhez.
- M1026 Privileged Account Management: Implementáljuk a privilegizált fiókok kezelését, hogy csökkentsük a támadók hozzáférését a rendszer kritikus részeihez.

**Bizonytalanság:** A támadás pontos technikája és a támadó identitása még nem teljesen tisztázott, ezért további figyelés szükséges.

*(kiszűrt, a kontextusban nem szereplő tételek: 1)*

### D

**Összefoglaló:** Egy támadás kezdete a közösségi alkalmazásokat használva (T1190) történt, és fennálló web shell (T1505.003) és Unix shell (T1059.004) használatával, ami a támadás fennállását és kiterjedését jelzi. A 54%-os valószínűségű T1105 és a többi valószínű következmény, mint például a fájl keresés (T1083) és adatgyűjtés (T1005), valamint az exfiltráció (T1041), a támadás aktív és kritikus jellegét mutatja.

**Mire figyelj:**
- T1105 Ingress Tool Transfer: A 54%-os valószínűség és a 0,9x valószínűségi növekedés alapján az ingress tool transfer valószínű, ami C2 kommunikációt jelent, és a Volatile Cedar, BackdoorDiplomacy, Moses Staff esetében is megfigyelhető.
- T1078 Valid Accounts: A 37%-os valószínűség és a 1,4x növekedés alapján a hatékony fiókok használata valószínű, ami az első hozzáférést, fennállást és jogosultság-erőszakolást támogathatja, és a Sea Turtle, GALLIUM, Operation MidnightEclipse esetében is megfigyelhető.
- T1083 File and Directory Discovery: A 37%-os valószínűség és a 0,9x növekedés alapján a fájl és könyvtár keresése valószínű, ami a későbbi támadások előkészítéséhez szükséges információkat gyűjthet.
- T1005 Data from Local System: A 36%-os valószínűség és a 1,0x növekedés alapján a helyi rendszer adatgyűjtése valószínű, ami a támadás általános ismereteket adhat.
- T1041 Exfiltration Over C2 Channel: A 32%-os valószínűség és a 1,2x növekedés alapján az adat exfiltrációja a C2 csatornán való történhet, ami kritikus szintű kockázatot jelent, és a Volatile Cedar, Moses Staff, Agrius esetében is megfigyelhető.

**Teendők:**
- M1031 Network Intrusion Prevention: A hálózati intruszió elleni védelem (M1031) alkalmazásával, az intrusziódetekciós szignatúrák használatával blokkoljuk a hálózati határon a T1105, T1041 és más C2- és exfiltrációs csatornákat.
- M1018 User Account Management: A felhasználói fiók kezelésének (M1018) megvalósításával és az érvényesítésével, a felhasználói fiókok életciklusát (létrehozás, módosítás, deaktiválás) szabályozzuk.
- M1026 Privileged Account Management: A privilegált fiók kezelésének (M1026) megvalósításával, korlátozzuk a privilegált fiókok (pl. SYSTEM, root) hozzáférését és használatát.

**Bizonytalanság:** A T1059.001 és T1059.006 technikák valószínűleg már előbb történtek, de nem voltak megfigyelve, így az ügyfél oldalán való futtatás lehet, hogy korábban történt.
