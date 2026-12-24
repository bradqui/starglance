-- Tool records as change 2 left them, made by that code (made-up names).
BEGIN TRANSACTION;
CREATE TABLE containers (
        id TEXT PRIMARY KEY,
        kind TEXT NOT NULL,
        name TEXT NOT NULL,
        type TEXT,
        capacity REAL,
        in_id TEXT REFERENCES containers(id),
        how TEXT,
        place TEXT,
        last_known INTEGER,
        created INTEGER NOT NULL,
        removed INTEGER,
        details TEXT NOT NULL DEFAULT '{}'
    );
INSERT INTO "containers" VALUES('000000000002aaaaaaaaaaaaaaaaaaaa','ship','Prospector','MISC Prospector',NULL,NULL,NULL,NULL,1797801772000,1797800000000,1797802571000,'{"role": "mining", "rack": 4, "updated": 1797802246000}');
INSERT INTO "containers" VALUES('000000000003aaaaaaaaaaaaaaaaaaaa','ship','Liberator','Anvil Liberator',NULL,NULL,NULL,NULL,NULL,1797800000000,1797800436000,'{"role": "carrier", "rack": 0}');
INSERT INTO "containers" VALUES('000000000015aaaaaaaaaaaaaaaaaaaa','ship','Ship 90','MISC Prospector',NULL,NULL,NULL,'Daymar',1797803517000,1797800562000,1797803966000,'{"role": "mining", "rack": 1, "updated": 1797803934000}');
INSERT INTO "containers" VALUES('00000000001caaaaaaaaaaaaaaaaaaaa','bag','Bag 1','000000000004',12.0,NULL,'transit','ARC-L1',1797801880000,1797800805000,NULL,'{"entered": 1797800869000}');
INSERT INTO "containers" VALUES('00000000001daaaaaaaaaaaaaaaaaaaa','bag','Bag 2','000000000004',12.0,NULL,'station','ARC-L1',1797800805000,1797800805000,NULL,'{"entered": 1797801567000}');
INSERT INTO "containers" VALUES('00000000001eaaaaaaaaaaaaaaaaaaaa','bag','Bag 3','000000000004',12.0,NULL,'station','ARC-L1',1797800805000,1797800805000,1797800963000,'{}');
INSERT INTO "containers" VALUES('000000000033aaaaaaaaaaaaaaaaaaaa','bag','Bag 4','00000000001b',12.0,NULL,'station','CRU-L1',1797802571000,1797801885000,NULL,'{"came_from": "Prospector", "entered": 1797802950000}');
INSERT INTO "containers" VALUES('000000000034aaaaaaaaaaaaaaaaaaaa','bag','Bag 5','00000000001b',12.0,NULL,'station','CRU-L1',1797802571000,1797801885000,NULL,'{"came_from": "Prospector"}');
INSERT INTO "containers" VALUES('000000000035aaaaaaaaaaaaaaaaaaaa','bag','Bag 6','00000000001b',12.0,NULL,'station','CRU-L1',1797802571000,1797801885000,NULL,'{"came_from": "Prospector", "entered": 1797803846000}');
INSERT INTO "containers" VALUES('000000000036aaaaaaaaaaaaaaaaaaaa','bag','Bag 7','000000000001',12.0,'000000000045aaaaaaaaaaaaaaaaaaaa','stowed',NULL,1797803433000,1797802149000,NULL,'{}');
INSERT INTO "containers" VALUES('000000000037aaaaaaaaaaaaaaaaaaaa','bag','Bag 8','000000000001',12.0,'000000000015aaaaaaaaaaaaaaaaaaaa','stowed',NULL,1797802149000,1797802149000,1797803966000,'{}');
INSERT INTO "containers" VALUES('000000000038aaaaaaaaaaaaaaaaaaaa','bag','Bag 9','000000000001',12.0,'000000000015aaaaaaaaaaaaaaaaaaaa','stowed',NULL,1797802149000,1797802149000,1797803966000,'{}');
INSERT INTO "containers" VALUES('000000000039aaaaaaaaaaaaaaaaaaaa','bag','Bag 10','000000000001',12.0,'000000000015aaaaaaaaaaaaaaaaaaaa','stowed',NULL,1797802149000,1797802149000,1797803966000,'{}');
INSERT INTO "containers" VALUES('00000000003aaaaaaaaaaaaaaaaaaaaa','bag','Bag 11','00000000001a',8.0,'000000000045aaaaaaaaaaaaaaaaaaaa','stowed',NULL,1797803433000,1797802163000,NULL,'{}');
INSERT INTO "containers" VALUES('00000000003baaaaaaaaaaaaaaaaaaaa','bag','Bag 12','00000000001a',8.0,NULL,'station','CRU-L1',1797802571000,1797802163000,NULL,'{"came_from": "Prospector"}');
INSERT INTO "containers" VALUES('00000000003caaaaaaaaaaaaaaaaaaaa','bag','Bag 13','00000000001a',8.0,'000000000045aaaaaaaaaaaaaaaaaaaa','attached',NULL,1797802950000,1797802163000,NULL,'{"mates": []}');
INSERT INTO "containers" VALUES('000000000043aaaaaaaaaaaaaaaaaaaa','bag','Bag 14','000000000001',12.0,NULL,'station','CRU-L1',1797802571000,1797802426000,NULL,'{"came_from": "Prospector"}');
INSERT INTO "containers" VALUES('000000000044aaaaaaaaaaaaaaaaaaaa','bag','Bag 15','000000000001',12.0,NULL,'station','CRU-L1',1797802571000,1797802426000,NULL,'{"came_from": "Prospector"}');
INSERT INTO "containers" VALUES('000000000045aaaaaaaaaaaaaaaaaaaa','ship','Ship 90','Anvil Liberator',NULL,NULL,NULL,'Lorville',1797804112000,1797802497000,NULL,'{"role": "mining", "rack": 3, "updated": 1797803872000}');
INSERT INTO "containers" VALUES('00000000004baaaaaaaaaaaaaaaaaaaa','bag','Bag 16','000000000001',12.0,'000000000015aaaaaaaaaaaaaaaaaaaa','stowed',NULL,1797802680000,1797802680000,1797803966000,'{}');
INSERT INTO "containers" VALUES('00000000004caaaaaaaaaaaaaaaaaaaa','bag','Bag 17','000000000001',12.0,'000000000015aaaaaaaaaaaaaaaaaaaa','stowed',NULL,1797802680000,1797802680000,1797803966000,'{}');
INSERT INTO "containers" VALUES('000000000057aaaaaaaaaaaaaaaaaaaa','ship','Ship 14','ARGO MOLE',NULL,NULL,NULL,'Daymar',1797804222000,1797803275000,NULL,'{"role": "mining", "rack": 3, "updated": 1797803972000}');
CREATE TABLE events (
        seq INTEGER PRIMARY KEY AUTOINCREMENT,
        t INTEGER NOT NULL,
        subject TEXT NOT NULL,
        subject_id TEXT NOT NULL,
        kind TEXT NOT NULL,
        source TEXT NOT NULL,
        data TEXT NOT NULL DEFAULT '{}'
    );
INSERT INTO "events" VALUES(1,1797800000000,'container','000000000002aaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "ship", "name": "Prospector", "source": "entered"}');
INSERT INTO "events" VALUES(2,1797800000000,'container','000000000003aaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "ship", "name": "Liberator", "source": "entered"}');
INSERT INTO "events" VALUES(3,1797800235000,'session','000000000005aaaaaaaaaaaaaaaaaaaa','started','entered','{"activity": "mining"}');
INSERT INTO "events" VALUES(4,1797800356000,'container','000000000002aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Bexalite", "ore", null, 5.09], ["Bexalite", "ore", 302, 6.52], ["Borase", "ore", 584, 7.78]], "shared": [], "session": "000000000005aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(5,1797800436000,'container','000000000003aaaaaaaaaaaaaaaaaaaa','removed','entered','{}');
INSERT INTO "events" VALUES(6,1797800473000,'container','000000000002aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Bexalite", "ore", null, 8.4], ["Gold", "ore", 640, 6.78], ["Gold", "ore", 310, 2.12], ["Odd rock", "ore", 500, 6.23]], "shared": [], "session": "000000000005aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(7,1797800562000,'container','000000000015aaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "ship", "name": "Ship 90", "source": "entered"}');
INSERT INTO "events" VALUES(8,1797800632000,'container','000000000002aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Gold", "ore", 310, 4.88]], "shared": [], "session": "000000000005aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(9,1797800805000,'container','00000000001caaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "bag", "in": null, "how": "station"}');
INSERT INTO "events" VALUES(10,1797800805000,'container','00000000001daaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "bag", "in": null, "how": "station"}');
INSERT INTO "events" VALUES(11,1797800805000,'container','00000000001eaaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "bag", "in": null, "how": "station"}');
INSERT INTO "events" VALUES(12,1797800865000,'session','000000000005aaaaaaaaaaaaaaaaaaaa','ended','entered','{"how": "player"}');
INSERT INTO "events" VALUES(13,1797800869000,'container','00000000001caaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Gold", "ore", 310, 3.07], ["Bexalite", "ore", null, 1.31], ["Odd rock", "ore", 500, 1.91]], "exact": true, "session": null}');
INSERT INTO "events" VALUES(14,1797800895000,'container','000000000015aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Gold", "ore", 640, 2.13], ["Bexalite", "ore", null, 3.06]], "shared": [], "session": null}');
INSERT INTO "events" VALUES(15,1797800963000,'container','00000000001eaaaaaaaaaaaaaaaaaaaa','removed','entered','{}');
INSERT INTO "events" VALUES(16,1797801061000,'container','00000000001daaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Gold", "ore", 310, 5.54], ["Gold", "ore", 640, 8.71], ["Bexalite", "ore", null, 4.67]], "exact": true, "session": null}');
INSERT INTO "events" VALUES(17,1797801300000,'container','00000000001daaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Bexalite", "ore", null, 7.58], ["Gold", "ore", 640, 8.83], ["Gold", "ore", 310, 1.82], ["Borase", "ore", 584, 4.79], ["Inert material", "inert", null, 3.2]], "exact": true, "session": null}');
INSERT INTO "events" VALUES(18,1797801375000,'container','000000000002aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Bexalite", "ore", 302, 7.13], ["Bexalite", "ore", null, 4.12], ["Gold", "ore", 310, 5.5], ["Borase", "ore", 584, 6.58], ["Inert material", "inert", null, 1.04]], "shared": [], "session": null}');
INSERT INTO "events" VALUES(19,1797801423000,'container','000000000015aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Bexalite", "ore", 302, 7.8], ["Gold", "ore", 640, 4.25], ["Borase", "ore", 584, 7.85], ["Odd rock", "ore", 500, 3.9], ["Inert material", "inert", null, 2.28]], "shared": [], "session": null}');
INSERT INTO "events" VALUES(20,1797801450000,'container','000000000002aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Borase", "ore", 584, 3.34], ["Bexalite", "ore", 302, 8.56], ["Gold", "ore", 640, 1.72], ["Odd rock", "ore", 500, 8.92], ["Inert material", "inert", null, 3.81]], "shared": [], "session": null}');
INSERT INTO "events" VALUES(21,1797801567000,'container','00000000001daaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Borase", "ore", 584, 6.67], ["Gold", "ore", 640, 3.88], ["Bexalite", "ore", null, 7.97]], "exact": true, "session": null}');
INSERT INTO "events" VALUES(22,1797801703000,'container','000000000015aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Inert material", "inert", null, 4.47]], "shared": [], "session": null}');
INSERT INTO "events" VALUES(23,1797801772000,'container','000000000002aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Gold", "ore", 640, 2.42]], "shared": [], "session": null}');
INSERT INTO "events" VALUES(24,1797801880000,'container','00000000001caaaaaaaaaaaaaaaaaaaa','moved','entered','{"from": null, "from_how": "station", "to": null, "how": "transit"}');
INSERT INTO "events" VALUES(25,1797801885000,'container','000000000033aaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "bag", "in": "000000000002aaaaaaaaaaaaaaaaaaaa", "how": "stowed"}');
INSERT INTO "events" VALUES(26,1797801885000,'container','000000000034aaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "bag", "in": "000000000002aaaaaaaaaaaaaaaaaaaa", "how": "stowed"}');
INSERT INTO "events" VALUES(27,1797801885000,'container','000000000035aaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "bag", "in": "000000000002aaaaaaaaaaaaaaaaaaaa", "how": "stowed"}');
INSERT INTO "events" VALUES(28,1797802083000,'container','000000000015aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Inert material", "inert", null, 0.25]], "shared": [], "session": null}');
INSERT INTO "events" VALUES(29,1797802149000,'container','000000000036aaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "bag", "in": "000000000015aaaaaaaaaaaaaaaaaaaa", "how": "stowed"}');
INSERT INTO "events" VALUES(30,1797802149000,'container','000000000037aaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "bag", "in": "000000000015aaaaaaaaaaaaaaaaaaaa", "how": "stowed"}');
INSERT INTO "events" VALUES(31,1797802149000,'container','000000000038aaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "bag", "in": "000000000015aaaaaaaaaaaaaaaaaaaa", "how": "stowed"}');
INSERT INTO "events" VALUES(32,1797802149000,'container','000000000039aaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "bag", "in": "000000000015aaaaaaaaaaaaaaaaaaaa", "how": "stowed"}');
INSERT INTO "events" VALUES(33,1797802163000,'container','00000000003aaaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "bag", "in": "000000000002aaaaaaaaaaaaaaaaaaaa", "how": "stowed"}');
INSERT INTO "events" VALUES(34,1797802163000,'container','00000000003baaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "bag", "in": "000000000002aaaaaaaaaaaaaaaaaaaa", "how": "stowed"}');
INSERT INTO "events" VALUES(35,1797802163000,'container','00000000003caaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "bag", "in": "000000000002aaaaaaaaaaaaaaaaaaaa", "how": "stowed"}');
INSERT INTO "events" VALUES(36,1797802246000,'container','000000000002aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Bexalite", "ore", null, 3.2], ["Gold", "ore", 640, 0.74], ["Bexalite", "ore", 302, 2.07], ["Odd rock", "ore", 500, 7.27]], "shared": [], "session": null}');
INSERT INTO "events" VALUES(37,1797802316000,'container','000000000015aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Gold", "ore", 640, 7.94], ["Borase", "ore", 584, 2.42]], "shared": [], "session": null}');
INSERT INTO "events" VALUES(38,1797802343000,'session','000000000042aaaaaaaaaaaaaaaaaaaa','started','entered','{"activity": "mining"}');
INSERT INTO "events" VALUES(39,1797802411000,'session','000000000042aaaaaaaaaaaaaaaaaaaa','ended','entered','{"how": "player"}');
INSERT INTO "events" VALUES(40,1797802426000,'container','000000000043aaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "bag", "in": "000000000002aaaaaaaaaaaaaaaaaaaa", "how": "stowed"}');
INSERT INTO "events" VALUES(41,1797802426000,'container','000000000044aaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "bag", "in": "000000000002aaaaaaaaaaaaaaaaaaaa", "how": "stowed"}');
INSERT INTO "events" VALUES(42,1797802497000,'container','000000000045aaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "ship", "name": "Ship 90", "source": "entered"}');
INSERT INTO "events" VALUES(43,1797802571000,'container','000000000033aaaaaaaaaaaaaaaaaaaa','moved','entered','{"from": "000000000002aaaaaaaaaaaaaaaaaaaa", "from_how": "stowed", "to": null, "how": "station"}');
INSERT INTO "events" VALUES(44,1797802571000,'container','000000000034aaaaaaaaaaaaaaaaaaaa','moved','entered','{"from": "000000000002aaaaaaaaaaaaaaaaaaaa", "from_how": "stowed", "to": null, "how": "station"}');
INSERT INTO "events" VALUES(45,1797802571000,'container','000000000035aaaaaaaaaaaaaaaaaaaa','moved','entered','{"from": "000000000002aaaaaaaaaaaaaaaaaaaa", "from_how": "stowed", "to": null, "how": "station"}');
INSERT INTO "events" VALUES(46,1797802571000,'container','00000000003aaaaaaaaaaaaaaaaaaaaa','moved','entered','{"from": "000000000002aaaaaaaaaaaaaaaaaaaa", "from_how": "stowed", "to": null, "how": "station"}');
INSERT INTO "events" VALUES(47,1797802571000,'container','00000000003baaaaaaaaaaaaaaaaaaaa','moved','entered','{"from": "000000000002aaaaaaaaaaaaaaaaaaaa", "from_how": "stowed", "to": null, "how": "station"}');
INSERT INTO "events" VALUES(48,1797802571000,'container','00000000003caaaaaaaaaaaaaaaaaaaa','moved','entered','{"from": "000000000002aaaaaaaaaaaaaaaaaaaa", "from_how": "stowed", "to": null, "how": "station"}');
INSERT INTO "events" VALUES(49,1797802571000,'container','000000000043aaaaaaaaaaaaaaaaaaaa','moved','entered','{"from": "000000000002aaaaaaaaaaaaaaaaaaaa", "from_how": "stowed", "to": null, "how": "station"}');
INSERT INTO "events" VALUES(50,1797802571000,'container','000000000044aaaaaaaaaaaaaaaaaaaa','moved','entered','{"from": "000000000002aaaaaaaaaaaaaaaaaaaa", "from_how": "stowed", "to": null, "how": "station"}');
INSERT INTO "events" VALUES(51,1797802571000,'container','000000000002aaaaaaaaaaaaaaaaaaaa','removed','entered','{"aboard": "station"}');
INSERT INTO "events" VALUES(52,1797802587000,'container','000000000015aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Bexalite", "ore", null, 3.81], ["Bexalite", "ore", 302, 7.04], ["Odd rock", "ore", 500, 8.29], ["Inert material", "inert", null, 1.4]], "shared": [], "session": null}');
INSERT INTO "events" VALUES(53,1797802622000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','started','entered','{"activity": "mining"}');
INSERT INTO "events" VALUES(54,1797802680000,'container','00000000004baaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "bag", "in": "000000000015aaaaaaaaaaaaaaaaaaaa", "how": "stowed"}');
INSERT INTO "events" VALUES(55,1797802680000,'container','00000000004caaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "bag", "in": "000000000015aaaaaaaaaaaaaaaaaaaa", "how": "stowed"}');
INSERT INTO "events" VALUES(56,1797802713000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','active_start','seen','{}');
INSERT INTO "events" VALUES(57,1797802713000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','ship_start','seen','{"value": "ARGO MOLE"}');
INSERT INTO "events" VALUES(58,1797802713000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','place_start','seen','{"value": "Daymar"}');
INSERT INTO "events" VALUES(59,1797802817000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','ship_end','seen','{"value": "ARGO MOLE"}');
INSERT INTO "events" VALUES(60,1797802817000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','ship_start','seen','{"value": "MISC Prospector"}');
INSERT INTO "events" VALUES(61,1797802817000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','place_end','seen','{"value": "Daymar"}');
INSERT INTO "events" VALUES(62,1797802817000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','place_start','seen','{"value": "Lorville"}');
INSERT INTO "events" VALUES(63,1797802950000,'container','000000000033aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Bexalite", "ore", 302, 4.56], ["Inert material", "inert", null, 2.94]], "exact": true, "session": "00000000004aaaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(64,1797802950000,'container','00000000003caaaaaaaaaaaaaaaaaaaa','moved','entered','{"from": null, "from_how": "station", "to": "000000000045aaaaaaaaaaaaaaaaaaaa", "how": "attached"}');
INSERT INTO "events" VALUES(65,1797803068000,'container','000000000015aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Bexalite", "ore", 302, 1.67], ["Bexalite", "ore", null, 0.95], ["Gold", "ore", 640, 3.86], ["Gold", "ore", 310, 3.18]], "shared": [], "session": "00000000004aaaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(66,1797803149000,'container','000000000015aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Gold", "ore", 310, 3.04], ["Gold", "ore", 640, 0.81], ["Inert material", "inert", null, 0.69]], "shared": [], "session": "00000000004aaaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(67,1797803216000,'session','000000000042aaaaaaaaaaaaaaaaaaaa','deleted','entered','{}');
INSERT INTO "events" VALUES(68,1797803275000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','ship_end','seen','{"value": "MISC Prospector"}');
INSERT INTO "events" VALUES(69,1797803275000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','ship_start','seen','{"value": "Anvil Liberator"}');
INSERT INTO "events" VALUES(70,1797803275000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','place_end','seen','{"value": "Lorville"}');
INSERT INTO "events" VALUES(71,1797803275000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','place_start','seen','{"value": "Daymar"}');
INSERT INTO "events" VALUES(72,1797803275000,'container','000000000057aaaaaaaaaaaaaaaaaaaa','added','entered','{"kind": "ship", "name": "Ship 14", "source": "entered"}');
INSERT INTO "events" VALUES(73,1797803374000,'container','000000000057aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Odd rock", "ore", 500, 3.1], ["Inert material", "inert", null, 1.21]], "shared": [], "session": "00000000004aaaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(74,1797803433000,'container','000000000036aaaaaaaaaaaaaaaaaaaa','moved','entered','{"from": "000000000015aaaaaaaaaaaaaaaaaaaa", "from_how": "stowed", "to": "000000000045aaaaaaaaaaaaaaaaaaaa", "how": "stowed"}');
INSERT INTO "events" VALUES(75,1797803433000,'container','00000000003aaaaaaaaaaaaaaaaaaaaa','moved','entered','{"from": null, "from_how": "station", "to": "000000000045aaaaaaaaaaaaaaaaaaaa", "how": "stowed"}');
INSERT INTO "events" VALUES(76,1797803517000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','ship_end','seen','{"value": "Anvil Liberator"}');
INSERT INTO "events" VALUES(77,1797803517000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','ship_start','seen','{"value": "MISC Prospector"}');
INSERT INTO "events" VALUES(78,1797803517000,'container','000000000045aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Bexalite", "ore", 302, 6.73], ["Bexalite", "ore", null, 7.97], ["Gold", "ore", 640, 8.95]], "shared": ["00000000003caaaaaaaaaaaaaaaaaaaa"], "session": "00000000004aaaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(79,1797803644000,'container','000000000045aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Inert material", "inert", null, 1.28]], "shared": ["00000000003caaaaaaaaaaaaaaaaaaaa"], "session": "00000000004aaaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(80,1797803722000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','ship_end','seen','{"value": "MISC Prospector"}');
INSERT INTO "events" VALUES(81,1797803722000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','ship_start','seen','{"value": "ARGO MOLE"}');
INSERT INTO "events" VALUES(82,1797803811000,'container','000000000045aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Bexalite", "ore", 302, 8.8], ["Borase", "ore", 584, 5.06], ["Inert material", "inert", null, 4.48]], "shared": ["00000000003caaaaaaaaaaaaaaaaaaaa"], "session": "00000000004aaaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(83,1797803846000,'container','000000000035aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Inert material", "inert", null, 2.18]], "exact": true, "session": "00000000004aaaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(84,1797803872000,'container','000000000045aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Odd rock", "ore", 500, 1.81], ["Gold", "ore", 640, 8.35], ["Gold", "ore", 310, 4.63]], "shared": ["00000000003caaaaaaaaaaaaaaaaaaaa"], "session": "00000000004aaaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(85,1797803934000,'container','000000000015aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Bexalite", "ore", 302, 3.57], ["Inert material", "inert", null, 2.45]], "shared": [], "session": "00000000004aaaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(86,1797803966000,'container','000000000037aaaaaaaaaaaaaaaaaaaa','removed','entered','{"why": "lost", "with": "000000000015aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(87,1797803966000,'container','000000000038aaaaaaaaaaaaaaaaaaaa','removed','entered','{"why": "lost", "with": "000000000015aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(88,1797803966000,'container','000000000039aaaaaaaaaaaaaaaaaaaa','removed','entered','{"why": "lost", "with": "000000000015aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(89,1797803966000,'container','00000000004baaaaaaaaaaaaaaaaaaaa','removed','entered','{"why": "lost", "with": "000000000015aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(90,1797803966000,'container','00000000004caaaaaaaaaaaaaaaaaaaa','removed','entered','{"why": "lost", "with": "000000000015aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(91,1797803966000,'container','000000000015aaaaaaaaaaaaaaaaaaaa','removed','entered','{"aboard": "lost"}');
INSERT INTO "events" VALUES(92,1797803972000,'container','000000000057aaaaaaaaaaaaaaaaaaaa','contents_updated','entered','{"lines": [["Inert material", "inert", null, 0.45]], "shared": [], "session": "00000000004aaaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "events" VALUES(93,1797804059000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','mode_start','seen','{"value": "mining"}');
INSERT INTO "events" VALUES(94,1797804112000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','ship_end','seen','{"value": "ARGO MOLE"}');
INSERT INTO "events" VALUES(95,1797804112000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','ship_start','seen','{"value": "Anvil Liberator"}');
INSERT INTO "events" VALUES(96,1797804112000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','place_end','seen','{"value": "Daymar"}');
INSERT INTO "events" VALUES(97,1797804112000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','place_start','seen','{"value": "Lorville"}');
INSERT INTO "events" VALUES(98,1797804112000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','mode_end','seen','{"value": "mining"}');
INSERT INTO "events" VALUES(99,1797804214000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','ship_end','seen','{"value": "Anvil Liberator"}');
INSERT INTO "events" VALUES(100,1797804214000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','ship_start','seen','{"value": "ARGO MOLE"}');
INSERT INTO "events" VALUES(101,1797804222000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','place_end','seen','{"value": "Lorville"}');
INSERT INTO "events" VALUES(102,1797804222000,'session','00000000004aaaaaaaaaaaaaaaaaaaaa','place_start','seen','{"value": "Daymar"}');
CREATE TABLE holdings (
        id TEXT PRIMARY KEY,
        what TEXT NOT NULL,
        kind TEXT NOT NULL,
        quality INTEGER,
        amount REAL NOT NULL,
        unit TEXT NOT NULL,
        container_id TEXT REFERENCES containers(id),
        place TEXT,
        state TEXT NOT NULL,
        phase TEXT NOT NULL,
        basis TEXT NOT NULL,
        last_known INTEGER NOT NULL,
        session_id TEXT,
        details TEXT NOT NULL DEFAULT '{}'
    );
INSERT INTO "holdings" VALUES('00000000001faaaaaaaaaaaaaaaaaaaa','Odd rock','ore',500,1.91,'SCU','00000000001caaaaaaaaaaaaaaaaaaaa',NULL,'aboard','moving','entered',1797800869000,NULL,'{}');
INSERT INTO "holdings" VALUES('000000000020aaaaaaaaaaaaaaaaaaaa','Gold','ore',310,3.07,'SCU','00000000001caaaaaaaaaaaaaaaaaaaa',NULL,'aboard','moving','entered',1797800869000,NULL,'{}');
INSERT INTO "holdings" VALUES('000000000021aaaaaaaaaaaaaaaaaaaa','Bexalite','ore',NULL,1.31,'SCU','00000000001caaaaaaaaaaaaaaaaaaaa',NULL,'aboard','moving','entered',1797800869000,NULL,'{}');
INSERT INTO "holdings" VALUES('000000000024aaaaaaaaaaaaaaaaaaaa','Gold','ore',640,3.88,'SCU','00000000001daaaaaaaaaaaaaaaaaaaa',NULL,'aboard','moving','entered',1797801567000,NULL,'{}');
INSERT INTO "holdings" VALUES('000000000026aaaaaaaaaaaaaaaaaaaa','Bexalite','ore',NULL,7.97,'SCU','00000000001daaaaaaaaaaaaaaaaaaaa',NULL,'aboard','moving','entered',1797801567000,NULL,'{}');
INSERT INTO "holdings" VALUES('000000000028aaaaaaaaaaaaaaaaaaaa','Borase','ore',584,6.67,'SCU','00000000001daaaaaaaaaaaaaaaaaaaa',NULL,'aboard','moving','entered',1797801567000,NULL,'{}');
INSERT INTO "holdings" VALUES('000000000031aaaaaaaaaaaaaaaaaaaa','Gold','ore',640,0.74,'SCU','000000000002aaaaaaaaaaaaaaaaaaaa',NULL,'lost','gone','assumed',1797802571000,NULL,'{}');
INSERT INTO "holdings" VALUES('00000000003daaaaaaaaaaaaaaaaaaaa','Bexalite','ore',NULL,3.2,'SCU','000000000002aaaaaaaaaaaaaaaaaaaa',NULL,'lost','gone','entered',1797802571000,NULL,'{}');
INSERT INTO "holdings" VALUES('00000000003eaaaaaaaaaaaaaaaaaaaa','Bexalite','ore',302,2.07,'SCU','000000000002aaaaaaaaaaaaaaaaaaaa',NULL,'lost','gone','entered',1797802571000,NULL,'{}');
INSERT INTO "holdings" VALUES('00000000003faaaaaaaaaaaaaaaaaaaa','Odd rock','ore',500,7.27,'SCU','000000000002aaaaaaaaaaaaaaaaaaaa',NULL,'lost','gone','entered',1797802571000,NULL,'{}');
INSERT INTO "holdings" VALUES('00000000004daaaaaaaaaaaaaaaaaaaa','Inert material','inert',NULL,2.94,'SCU','000000000033aaaaaaaaaaaaaaaaaaaa',NULL,'aboard','moving','entered',1797802950000,'00000000004aaaaaaaaaaaaaaaaaaaaa','{}');
INSERT INTO "holdings" VALUES('00000000004eaaaaaaaaaaaaaaaaaaaa','Bexalite','ore',302,4.56,'SCU','000000000033aaaaaaaaaaaaaaaaaaaa',NULL,'aboard','moving','entered',1797802950000,'00000000004aaaaaaaaaaaaaaaaaaaaa','{}');
INSERT INTO "holdings" VALUES('000000000055aaaaaaaaaaaaaaaaaaaa','Inert material','inert',NULL,2.45,'SCU','000000000015aaaaaaaaaaaaaaaaaaaa',NULL,'lost','gone','entered',1797803966000,'00000000004aaaaaaaaaaaaaaaaaaaaa','{}');
INSERT INTO "holdings" VALUES('00000000005aaaaaaaaaaaaaaaaaaaaa','Inert material','inert',NULL,0.45,'SCU','000000000057aaaaaaaaaaaaaaaaaaaa',NULL,'aboard','moving','assumed',1797803972000,'00000000004aaaaaaaaaaaaaaaaaaaaa','{}');
INSERT INTO "holdings" VALUES('00000000006eaaaaaaaaaaaaaaaaaaaa','Inert material','inert',NULL,2.18,'SCU','000000000035aaaaaaaaaaaaaaaaaaaa',NULL,'aboard','moving','entered',1797803846000,'00000000004aaaaaaaaaaaaaaaaaaaaa','{}');
INSERT INTO "holdings" VALUES('000000000071aaaaaaaaaaaaaaaaaaaa','Gold','ore',310,4.63,'SCU','00000000003caaaaaaaaaaaaaaaaaaaa',NULL,'aboard','moving','entered',1797803872000,'00000000004aaaaaaaaaaaaaaaaaaaaa','{}');
INSERT INTO "holdings" VALUES('000000000073aaaaaaaaaaaaaaaaaaaa','Gold','ore',640,8.35,'SCU','00000000003caaaaaaaaaaaaaaaaaaaa',NULL,'aboard','moving','entered',1797803872000,'00000000004aaaaaaaaaaaaaaaaaaaaa','{}');
INSERT INTO "holdings" VALUES('000000000075aaaaaaaaaaaaaaaaaaaa','Odd rock','ore',500,1.81,'SCU','00000000003caaaaaaaaaaaaaaaaaaaa',NULL,'aboard','moving','entered',1797803872000,'00000000004aaaaaaaaaaaaaaaaaaaaa','{}');
INSERT INTO "holdings" VALUES('000000000078aaaaaaaaaaaaaaaaaaaa','Bexalite','ore',302,3.57,'SCU','000000000015aaaaaaaaaaaaaaaaaaaa',NULL,'lost','gone','entered',1797803966000,'00000000004aaaaaaaaaaaaaaaaaaaaa','{}');
CREATE TABLE records (
        id TEXT PRIMARY KEY,
        session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
        t INTEGER NOT NULL,
        tool TEXT NOT NULL,
        type TEXT NOT NULL,
        role TEXT,
        direction TEXT NOT NULL,
        measure TEXT NOT NULL,
        what TEXT,
        kind TEXT,
        quality INTEGER,
        amount REAL,
        unit TEXT,
        source TEXT NOT NULL,
        value REAL,
        rate REAL,
        rate_source TEXT,
        rate_date INTEGER,
        basis TEXT,
        details TEXT NOT NULL DEFAULT '{}'
    );
INSERT INTO "records" VALUES('000000000007aaaaaaaaaaaaaaaaaaaa','000000000005aaaaaaaaaaaaaaaaaaaa',1797800356000,'mining','ore_collected','yield','in','material','Bexalite','ore',NULL,5.09,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000002aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('000000000009aaaaaaaaaaaaaaaaaaaa','000000000005aaaaaaaaaaaaaaaaaaaa',1797800356000,'mining','ore_collected','yield','in','material','Bexalite','ore',302,6.52,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000002aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('00000000000baaaaaaaaaaaaaaaaaaaa','000000000005aaaaaaaaaaaaaaaaaaaa',1797800356000,'mining','ore_collected','yield','in','material','Borase','ore',584,7.78,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000002aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('00000000000caaaaaaaaaaaaaaaaaaaa','000000000005aaaaaaaaaaaaaaaaaaaa',1797800473000,'mining','ore_collected','yield','in','material','Bexalite','ore',NULL,3.31,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000002aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('00000000000daaaaaaaaaaaaaaaaaaaa','000000000005aaaaaaaaaaaaaaaaaaaa',1797800473000,'mining','ore_collected','yield','in','material','Bexalite','ore',302,-6.52,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000002aaaaaaaaaaaaaaaaaaaa", "correction": true}');
INSERT INTO "records" VALUES('00000000000eaaaaaaaaaaaaaaaaaaaa','000000000005aaaaaaaaaaaaaaaaaaaa',1797800473000,'mining','ore_collected','yield','in','material','Borase','ore',584,-7.78,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000002aaaaaaaaaaaaaaaaaaaa", "correction": true}');
INSERT INTO "records" VALUES('000000000010aaaaaaaaaaaaaaaaaaaa','000000000005aaaaaaaaaaaaaaaaaaaa',1797800473000,'mining','ore_collected','yield','in','material','Gold','ore',310,2.12,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000002aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('000000000012aaaaaaaaaaaaaaaaaaaa','000000000005aaaaaaaaaaaaaaaaaaaa',1797800473000,'mining','ore_collected','yield','in','material','Gold','ore',640,6.78,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000002aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('000000000014aaaaaaaaaaaaaaaaaaaa','000000000005aaaaaaaaaaaaaaaaaaaa',1797800473000,'mining','ore_collected','yield','in','material','Odd rock','ore',500,6.23,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000002aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('000000000016aaaaaaaaaaaaaaaaaaaa','000000000005aaaaaaaaaaaaaaaaaaaa',1797800632000,'mining','ore_collected','yield','in','material','Bexalite','ore',NULL,-8.4,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000002aaaaaaaaaaaaaaaaaaaa", "correction": true}');
INSERT INTO "records" VALUES('000000000017aaaaaaaaaaaaaaaaaaaa','000000000005aaaaaaaaaaaaaaaaaaaa',1797800632000,'mining','ore_collected','yield','in','material','Gold','ore',310,2.76,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000002aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('000000000018aaaaaaaaaaaaaaaaaaaa','000000000005aaaaaaaaaaaaaaaaaaaa',1797800632000,'mining','ore_collected','yield','in','material','Gold','ore',640,-6.78,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000002aaaaaaaaaaaaaaaaaaaa", "correction": true}');
INSERT INTO "records" VALUES('000000000019aaaaaaaaaaaaaaaaaaaa','000000000005aaaaaaaaaaaaaaaaaaaa',1797800632000,'mining','ore_collected','yield','in','material','Odd rock','ore',500,-6.23,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000002aaaaaaaaaaaaaaaaaaaa", "correction": true}');
INSERT INTO "records" VALUES('000000000050aaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803068000,'mining','ore_collected','yield','in','material','Gold','ore',310,3.18,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000015aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('000000000052aaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803068000,'mining','ore_collected','yield','in','material','Gold','ore',640,3.86,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000015aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('000000000053aaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803149000,'mining','ore_collected','yield','in','material','Gold','ore',310,-0.14,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000015aaaaaaaaaaaaaaaaaaaa", "correction": true}');
INSERT INTO "records" VALUES('000000000054aaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803149000,'mining','ore_collected','yield','in','material','Gold','ore',640,-3.05,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000015aaaaaaaaaaaaaaaaaaaa", "correction": true}');
INSERT INTO "records" VALUES('000000000056aaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803149000,'mining','inert_collected',NULL,'in','inert','Inert material','inert',NULL,0.69,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000015aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('000000000059aaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803374000,'mining','ore_collected','yield','in','material','Odd rock','ore',500,3.1,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000057aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('00000000005baaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803374000,'mining','inert_collected',NULL,'in','inert','Inert material','inert',NULL,1.21,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000057aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('00000000005eaaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803517000,'mining','ore_collected','yield','in','material','Bexalite','ore',NULL,7.97,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000045aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('000000000060aaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803517000,'mining','ore_collected','yield','in','material','Bexalite','ore',302,6.73,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000045aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('000000000062aaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803517000,'mining','ore_collected','yield','in','material','Gold','ore',640,8.95,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000045aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('000000000064aaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803644000,'mining','ore_collected','yield','in','material','Bexalite','ore',NULL,-7.97,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000045aaaaaaaaaaaaaaaaaaaa", "correction": true}');
INSERT INTO "records" VALUES('000000000065aaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803644000,'mining','ore_collected','yield','in','material','Bexalite','ore',302,-6.73,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000045aaaaaaaaaaaaaaaaaaaa", "correction": true}');
INSERT INTO "records" VALUES('000000000066aaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803644000,'mining','ore_collected','yield','in','material','Gold','ore',640,-8.95,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000045aaaaaaaaaaaaaaaaaaaa", "correction": true}');
INSERT INTO "records" VALUES('000000000068aaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803644000,'mining','inert_collected',NULL,'in','inert','Inert material','inert',NULL,1.28,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000045aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('00000000006aaaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803811000,'mining','ore_collected','yield','in','material','Bexalite','ore',302,8.8,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000045aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('00000000006caaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803811000,'mining','ore_collected','yield','in','material','Borase','ore',584,5.06,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000045aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('00000000006daaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803811000,'mining','inert_collected',NULL,'in','inert','Inert material','inert',NULL,3.2,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000045aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('00000000006faaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803872000,'mining','ore_collected','yield','in','material','Bexalite','ore',302,-8.8,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000045aaaaaaaaaaaaaaaaaaaa", "correction": true}');
INSERT INTO "records" VALUES('000000000070aaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803872000,'mining','ore_collected','yield','in','material','Borase','ore',584,-5.06,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000045aaaaaaaaaaaaaaaaaaaa", "correction": true}');
INSERT INTO "records" VALUES('000000000072aaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803872000,'mining','ore_collected','yield','in','material','Gold','ore',310,4.63,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000045aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('000000000074aaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803872000,'mining','ore_collected','yield','in','material','Gold','ore',640,8.35,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000045aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('000000000076aaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803872000,'mining','ore_collected','yield','in','material','Odd rock','ore',500,1.81,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000045aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('000000000077aaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803872000,'mining','inert_collected',NULL,'in','inert','Inert material','inert',NULL,-4.48,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000045aaaaaaaaaaaaaaaaaaaa", "correction": true}');
INSERT INTO "records" VALUES('000000000079aaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803934000,'mining','ore_collected','yield','in','material','Bexalite','ore',302,3.57,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000015aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('00000000007aaaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803934000,'mining','ore_collected','yield','in','material','Gold','ore',310,-3.04,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000015aaaaaaaaaaaaaaaaaaaa", "correction": true}');
INSERT INTO "records" VALUES('00000000007baaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803934000,'mining','ore_collected','yield','in','material','Gold','ore',640,-0.81,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000015aaaaaaaaaaaaaaaaaaaa", "correction": true}');
INSERT INTO "records" VALUES('00000000007caaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803934000,'mining','inert_collected',NULL,'in','inert','Inert material','inert',NULL,1.76,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000015aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('00000000007daaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803966000,'mining','ore_lost','loss','out','material','Bexalite','ore',302,3.57,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000015aaaaaaaaaaaaaaaaaaaa"}');
INSERT INTO "records" VALUES('00000000007eaaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803972000,'mining','ore_collected','yield','in','material','Odd rock','ore',500,-3.1,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000057aaaaaaaaaaaaaaaaaaaa", "correction": true}');
INSERT INTO "records" VALUES('00000000007faaaaaaaaaaaaaaaaaaaa','00000000004aaaaaaaaaaaaaaaaaaaaa',1797803972000,'mining','inert_collected',NULL,'in','inert','Inert material','inert',NULL,-0.76,'SCU','entered',NULL,NULL,NULL,NULL,NULL,'{"ship": "000000000057aaaaaaaaaaaaaaaaaaaa", "correction": true}');
CREATE TABLE refs (
        scope TEXT NOT NULL,
        tool TEXT NOT NULL,
        name TEXT NOT NULL,
        key TEXT NOT NULL,
        value TEXT NOT NULL,
        updated INTEGER NOT NULL,
        PRIMARY KEY (scope, tool, name, key)
    );
INSERT INTO "refs" VALUES('mine','mining','bag_type','000000000001','{"name": "MOLE bag", "capacity": 12}',1797800000000);
INSERT INTO "refs" VALUES('mine','mining','bag_type','000000000004','{"name": "MOLE bag", "capacity": 12}',1797800101000);
INSERT INTO "refs" VALUES('mine','mining','bag_type','00000000001a','{"name": "MOLE bag", "capacity": 8}',1797800711000);
INSERT INTO "refs" VALUES('mine','mining','bag_type','00000000001b','{"name": "Prospector bag", "capacity": 12}',1797800770000);
INSERT INTO "refs" VALUES('mine','mining','bag_type','00000000005c','{"name": "MOLE bag", "capacity": 12}',1797803428000);
INSERT INTO "refs" VALUES('mine','mining','bag_type','000000000063','{"name": "Prospector bag", "capacity": 8}',1797803600000);
INSERT INTO "refs" VALUES('mine','mining','capture','C:\Games\StarCitizen\LIVE\screenshots\ScreenShot-1.jpg','{"size": 10, "t": 1797800000000, "session": null}',1797800000000);
INSERT INTO "refs" VALUES('mine','mining','setting','delete_captures','1',1797800000000);
CREATE TABLE session_spans (
        session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
        kind TEXT NOT NULL,
        value TEXT,
        start INTEGER NOT NULL,
        "end" INTEGER
    );
INSERT INTO "session_spans" VALUES('00000000004aaaaaaaaaaaaaaaaaaaaa','active',NULL,1797802713000,NULL);
INSERT INTO "session_spans" VALUES('00000000004aaaaaaaaaaaaaaaaaaaaa','ship','ARGO MOLE',1797802713000,1797802817000);
INSERT INTO "session_spans" VALUES('00000000004aaaaaaaaaaaaaaaaaaaaa','place','Daymar',1797802713000,1797802817000);
INSERT INTO "session_spans" VALUES('00000000004aaaaaaaaaaaaaaaaaaaaa','ship','MISC Prospector',1797802817000,1797803275000);
INSERT INTO "session_spans" VALUES('00000000004aaaaaaaaaaaaaaaaaaaaa','place','Lorville',1797802817000,1797803275000);
INSERT INTO "session_spans" VALUES('00000000004aaaaaaaaaaaaaaaaaaaaa','ship','Anvil Liberator',1797803275000,1797803517000);
INSERT INTO "session_spans" VALUES('00000000004aaaaaaaaaaaaaaaaaaaaa','place','Daymar',1797803275000,1797804112000);
INSERT INTO "session_spans" VALUES('00000000004aaaaaaaaaaaaaaaaaaaaa','ship','MISC Prospector',1797803517000,1797803722000);
INSERT INTO "session_spans" VALUES('00000000004aaaaaaaaaaaaaaaaaaaaa','ship','ARGO MOLE',1797803722000,1797804112000);
INSERT INTO "session_spans" VALUES('00000000004aaaaaaaaaaaaaaaaaaaaa','mode','mining',1797804059000,1797804112000);
INSERT INTO "session_spans" VALUES('00000000004aaaaaaaaaaaaaaaaaaaaa','ship','Anvil Liberator',1797804112000,1797804214000);
INSERT INTO "session_spans" VALUES('00000000004aaaaaaaaaaaaaaaaaaaaa','place','Lorville',1797804112000,1797804222000);
INSERT INTO "session_spans" VALUES('00000000004aaaaaaaaaaaaaaaaaaaaa','ship','ARGO MOLE',1797804214000,NULL);
INSERT INTO "session_spans" VALUES('00000000004aaaaaaaaaaaaaaaaaaaaa','place','Daymar',1797804222000,NULL);
CREATE TABLE sessions (
        id TEXT PRIMARY KEY,
        activity TEXT NOT NULL,
        whose TEXT,
        started INTEGER NOT NULL,
        ended INTEGER,
        ended_how TEXT,
        source TEXT NOT NULL,
        details TEXT NOT NULL DEFAULT '{}'
    );
INSERT INTO "sessions" VALUES('000000000005aaaaaaaaaaaaaaaaaaaa','mining','TestPilot',1797800235000,1797800865000,'player','live','{}');
INSERT INTO "sessions" VALUES('00000000004aaaaaaaaaaaaaaaaaaaaa','mining','TestPilot',1797802622000,NULL,NULL,'live','{}');
CREATE INDEX sessions_started ON sessions(started);
CREATE INDEX session_spans_session ON session_spans(session_id);
CREATE INDEX events_subject ON events(subject, subject_id);
CREATE INDEX containers_in ON containers(in_id);
CREATE INDEX holdings_container ON holdings(container_id);
CREATE INDEX records_session ON records(session_id);
COMMIT;
PRAGMA user_version = 2;
