"""Build public Canadian locality facts from archived FidoNet distribution nodelists.

Python 3.10+. Run with the destination JSON path. Optionally provide --cache
pointing to a private folder OUTSIDE the repository, containing 1984, 1985, ...
named by year. Raw directories contain contact fields. Never redistribute them.
A local BBS Atlas config/edition.json can be supplied as --manifest.
"""
import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
import hashlib
import json
from pathlib import Path
import re
import time
import unicodedata
from urllib.request import urlopen

BASE = "https://nodelist.fidonet.cc/download/nodelist/fidonet/"
MANIFEST = ("https://raw.githubusercontent.com/jsdyer/bbsatlas/"
            "86c07bd61ad666ecc5294e6925a634b690b59fc2/config/edition.json")
MANIFEST_SHA = "dcf6717ce3e41c0172f3a9e98f0bef65a67ad64fcf593e67e387c72f49df59d2"

# Additional reviewed place labels, with spelling variants after a pipe.
# These include towns, suburbs and historical communities. Preserve period
# geography, e.g. Rankin Inlet was listed under the Northwest Territories.
EXTRA = {'AB': ['Acme', 'Airdrie', 'Athabasca', 'Balzac', 'Beiseker', 'Blackfalds', 'Blackie', 'Bragg Creek',
        'Breton', 'Brooks', 'CFB Suffield', 'Calahoo', 'Calmar', 'Camrose', 'Canmore', 'Coaldale',
        'Cochrane', 'Cold Lake', 'College Heights', 'Condor', 'Crossfield', 'Daysland', 'Devon', 'Didsbury',
        'Drumheller', 'Edson', 'Falher', 'Faust', 'Fort Saskatchewan|Fort Saskatchewan|Ft Saskatchewan',
        'Grand Centre|Grand Center', 'Hanna', 'High River', 'Lamont', 'Lancaster Park', 'Leduc', 'Linden',
        'Lloydminster', 'Madden', 'Magrath', 'Marwayne', 'Morinville', 'Morrin', 'Nanton', 'Okotoks',
        'Olds', 'Onoway', 'Penhold', 'Pincher Creek', 'Ponoka', 'Raymond', 'Redcliff', 'Spruce Grove',
        'St. Paul|St Paul', 'Stavely', 'Stony Plain', 'Strathmore', 'Suffield', 'Sylvan Lake', 'Thorsby',
        'Three Hills', 'Tilley', 'Vermilion', 'Wabasca', 'Wembley', 'Westlock', 'Whitecourt', 'Smoky Lake',
        'Wainwright|Wainright'],
 'BC': ['Agassiz', 'Aldergrove', 'Armstrong', 'Beaverdell', 'Black Creek', 'Bowser', 'Canoe', 'Castlegar',
        'Cedar', 'Celista', 'Chase River', 'Chemainus', 'Clearbrook', 'Cloverdale', 'Cobble Hill',
        'Colwood', 'Comox', 'Coombs', 'Courtenay', 'Cowichan Bay', 'Crofton', 'Cumberland', 'Dawson Creek',
        'Denman Island', 'Enderby', 'Falkland', 'Fort Langley|Fort Langley|Ft Langley',
        'Fort St. John|Fort St John|FtStJohn', 'Ganges', 'Genelle', 'Gibsons', 'Grand Forks', 'Granisle',
        'Hazelton', 'Heffley Creek', 'Hope', 'Kaleden', 'Kitimat', 'Ladner', 'Ladysmith', 'Lake Cowichan',
        'Lantzville', 'Lazo', 'Lower Nicola', 'Lumby', 'Madeira Park', 'Mara', 'Matsqui', 'Merville',
        'Metchosin', 'Nanoose Bay', 'Naramata', 'New Aiyansh', 'New Hazelton', 'North Delta',
        'North Saanich', 'Okanagan Falls|Ok Falls', 'Oliver', 'Osoyoos', 'Parksville', 'Pitt Meadows',
        'Port Alberni', 'Port Mellon', 'Port Moody', 'Powell River', 'Prince Rupert', 'Qualicum',
        'Qualicum Beach', 'Queen Charlotte City', 'Quesnel', 'Revelstoke', 'Roberts Creek', 'Robson',
        'Rossland', 'Royston', 'Ruskin', 'Rutland', 'Saanichton', 'Salmo', 'Salmon Arm',
        'Salt Spring Island|Saltspring Island', 'San Josef', 'Sardis', 'Sechelt', 'Shawnigan Lake',
        'Sidney', 'Smithers', 'Squamish', 'Steveston', 'Summerland', 'Taylor', 'Terrace', 'Tlell',
        'Tsawwassen', 'Two Mile', 'Ucluelet', 'Westbank', 'Whistler', 'Whonnock', 'Williams Lake',
        'Winfield', 'Yellow Point'],
 'MB': ['Churchill', 'Headingley', 'Lockport', 'Lorette', 'Portage la Prairie', 'Selkirk', 'Souris',
        'Starbuck', 'The Pas', 'Virden'],
 'NB': ['Chatham|Chatham|Chatman', 'Dalhousie', 'Doaktown', 'Edmundston', 'Hampton',
        'Oromocto|Oromocto|Ormocto', 'Petit-Rocher|Petit Rocher', 'Quispamsis', 'Sussex'],
 'NL': ['Carbonear', 'Clarenville', 'Grand Falls', 'Grand Falls-Windsor', 'Manuels', 'Musgravetown',
        'Paradise', 'Seal Cove (Conception Bay)|Seal Cove CB', "St. Philip’s|St Philip's"],
 'NS': ['Auburn', 'Barrington Passage', 'Coldbrook', 'Cole Harbour', 'Debert', 'East Bay', 'Elmsdale',
        'Glace Bay', 'Head of St. Margarets Bay|Head St Margarets Bay', 'Hubbards', 'Lake Fletcher',
        'Mount Uniacke|MtUniacke', 'Sackville', 'Shearwater', 'Tantallon', 'Tatamagouche', 'Wellington',
        'Westphal', 'Kingston', 'Windsor'],
 'NT': ['Hay River', 'Rankin Inlet'],
 'NU': [],
 'ON': ['Acton', 'Agincourt', 'Alexandria', 'Allanburg', 'Alliston', 'Almonte', 'Amherstburg',
        'Amherstview', 'Ancaster', 'Angus', 'Ariss', 'Arnprior', 'Astorville', 'Astra', 'Athens', 'Aurora',
        'Bancroft', 'Barrhaven', 'Bath', 'Baxter', 'Beamsville', 'Beaverton', 'Beeton', 'Belle River',
        'Belmont', 'Blenheim', 'Bluewater', 'Bonfield', 'Borden', 'Bowmanville', 'Bracebridge', 'Bradford',
        'Bramalea', 'Brechin', 'Breslau', 'Bridgenorth', 'Bright', "Bright's Grove", 'Brighton',
        'Brockville', "Buckham's Bay", 'Caledon', 'Caledonia', 'Campbellville|Campbellville|Campbelleville',
        'Campden', 'Carleton Place', 'Casselman', 'Chapleau', 'Chelmsford', 'Chesterville', 'Chippawa',
        'Churchill', 'Claremont', 'Cobourg', 'Coldwater', 'Collingwood', 'Comber', 'Concord',
        'Constance Bay', 'Cookstown', 'Corbeil', 'Corunna', 'Cottam', 'Courtice', 'Cumberland',
        'Deep River', 'Delhi', 'Desbarats', 'Don Mills', 'Dorchester', 'Downsview|Downsview|Donsview',
        'Dryden', 'Dunbar', 'Dundas', 'Dunrobin', 'East York', 'Echo Bay', 'Eganville', 'Elginburg',
        'Elliot Lake', 'Essex', 'Fenelon Falls', 'Fenwick', 'Fergus', 'Fonthill', 'Fort Erie', 'Foxboro',
        'Freelton', 'Gananoque', 'Georgetown', 'Gilford', 'Gloucester|Gloucester|Glocester',
        'Gravenhurst|Gravenhust|Gravenhurst', 'Greely', 'Green Valley', 'Grimsby', 'Hanmer', 'Hannon',
        'Havelock', 'Hawkestone', 'Hearst', 'Hespeler', 'Heyden', 'Hillsdale', 'Holland Landing', 'Hudson',
        'Huntsville', 'Ingleside', 'Inverary', 'Janetville', 'Jasper', 'Kapuskasing', 'Kemptville',
        'Kenora', 'Keswick', 'Kettleby', 'Kilworthy', 'King City', 'Kingsville', 'Kirkland Lake',
        'Kleinburg', 'LaSalle', 'Lakefield', 'Lanark', 'Leamington', 'Limoges', 'Lindsay', 'Lisle',
        'Listowel', 'Little Britain', 'Lynden', 'Maidstone', 'Malton', 'Manotick', 'Maple', 'Martintown',
        'Maxville', "McDonald's Corners", 'Merrickville', 'Metcalfe', 'Midland', 'Milton', 'Milverton',
        'Moonstone', 'Morton', 'Mount Albert', 'Mount Hope|Mt Hope|Mount Hope', 'Munster', 'Nakina',
        'Napanee', 'Navan', 'New Hamburg', 'New Liskeard', 'New Lowell|NewLowell', 'Newburgh', 'Newbury',
        'Newcastle', 'Niagara-on-the-Lake', 'Norwich', 'Nottawa', 'Odessa', 'Oil City', 'Oil Springs',
        'Omemee', 'Orangeville', 'Oro', 'Oro Station', 'Owen Sound', 'Oxford Mills', 'Pakenham',
        'Palmerston', 'Paris', 'Pembroke', 'Penetanguishene|Penetang|Penetanguishene', 'Perth', 'Petawawa',
        'Petrolia', 'Phelpston', 'Picton', 'Plantagenet', 'Pontypool', 'Port Colborne', 'Port Credit',
        'Port Dover', 'Port Hope', 'Port Robinson', 'Prescott', 'Princeton', 'Puslinch', 'Renfrew',
        'Rexdale', 'Richmond', 'Ridgeway', 'Rockland', 'Russell', 'Sauble Beach', 'Scarborough Bluffs',
        'Scotland', 'Sebringville', 'Simcoe', 'Smiths Falls|Smiths Falls|Smith Falls', 'Smithville',
        'South River', 'Spencerville', 'St. Clair Beach|St Clair Beach', 'St. Clements|St Clements',
        'St. George|St George', 'St. Marys|St Marys', 'St. Thomas|St Thomas', 'St.-Charles|St Charles',
        'Stayner', 'Stirling', 'Stittsville', 'Stoney Creek', 'Stouffville|Stouffville|Stouville',
        'Summer Beaver', 'Sundridge', 'Sydenham', 'Tecumseh', 'Thamesville', 'Thorndale', 'Thornhill',
        'Thornton', 'Thorold', 'Tillsonburg', 'Timmins', 'Trenton', 'Unionville', 'Uxbridge', 'Val Caron',
        'Vanessa', 'Vanier', 'Vars', 'Victoria Harbour', 'Virgil', 'Wallaceburg', 'Warren', 'Wasaga Beach',
        'Waterford|Waterford|Waterforde', 'Waubaushene|Waubashine|Waubaushene', 'Wellesley', 'West Hill',
        'Westbrook', 'Weston', 'Westover', 'Westport', 'Wheatley', 'Williamstown', 'Willowdale',
        'Winchester', 'Woodbridge|WoodBridge', 'Woodslee', 'Woodstock', 'Woodville', 'Wyebridge', 'Yarker',
        'York', 'Wingham', 'Temiskaming Shores', 'Campbellford', 'Hockley Valley', 'Chatham-Kent',
        'Binbrook', 'Trent Hills', 'Dutton'],
 'PE': ['Brackley Beach'],
 'QC': ['Amos', 'Anjou', 'Aylmer|Aylmer|Alymer', 'Baie-Comeau', "Baie-D’Urfé|Baie D'Urfe", 'Beaconsfield',
        'Beauharnois', 'Bellefeuille', 'Beloeil', 'Bernières|Bernieres', 'Blainville', 'Boucherville',
        'Breckenridge', 'Bromptonville', 'Buckingham', 'Cantley', 'Cap-Rouge', 'Chambly', 'Chapeau',
        'Charlemagne', 'Charlesbourg', 'Chelsea', 'Chicoutimi-Nord', 'Châteauguay|Chateauguay', 'Deauville',
        'Delson', 'Deux-Montagnes|Deux-Montagnes|Deux-Montage', 'Donnacona|Donnacona|Donnaconna', 'Dorval',
        'Dosquet', 'East Angus|East-Angus', 'Fabreville', 'Farnham', 'Fleurimont', 'Gaspé|Gaspe',
        'Grand-Mère|Grand-Mere', 'Greenfield Park', 'Grenville', 'Hampstead', 'Hudson', 'Huntingdon',
        'Island Brook', 'Joliette', 'Jonquière|Jonquiere', 'Kahnawake', 'Kirkland', "L'Acadie", 'La Plaine',
        'La Prairie|LaPrairie', 'Lachenaie', 'Lachute', 'Lafontaine', 'Lasalle', 'Laurier-Station',
        'Le Gardeur|Le-Gardeur', 'Lemoyne', 'Lennoxville', 'Loretteville', 'Lorraine',
        'L’Ancienne-Lorette|Ancienne-Lorette', "L’Épiphanie|L'Epiphanie", 'L’Île-Perrot|Ile Perrot',
        'Magog', 'Maniwaki', 'Maple Grove', 'Mascouche', 'Mercier', 'Mirabel', 'Mont-Laurier', 'Montmagny',
        'Montréal-Nord|Montreal-Nord|Mtl-Nord', 'Outremont', 'Piedmont', 'Pierrefonds', 'Pincourt',
        'Pointe-Claire|Pointe-Claire|Point Claire',
        'Pointe-aux-Trembles|Pte aux Trembles|Pointe Aux Trembles', 'Repentigny',
        'Rock Forest|Rock Forrest|Rock Forest', 'Rosemère|Rosemere', 'Rouyn-Noranda|Rouyn Noranda',
        'Roxboro', 'Roxton Pond', 'Scotstown|Scottstown|Scotstown', 'Sept-Îles|Sept-Iles', 'Sillery',
        'St-Amable', 'St-Antoine', 'St-Augustin', 'St-Basile-le-Grand|St-Basile le Grand',
        'St-Bruno|St Bruno', 'St-Constant', 'St-Eustache', 'St-Georges', 'St-Hubert', 'St-Hyacinthe',
        'St-Janvier', 'St-Jean', 'St-Jean-Chrysostome|St-Jean Chrysostome', 'St-Jean-sur-Richelieu',
        'St-Joseph-de-Beauce|St-Joseph Bce', 'St-Joseph-du-Lac', 'St-Jovite', 'St-Jérôme|St-Jerome',
        'St-Lambert|Saint-Lambert', 'St-Lazare', 'St-Luc', 'St-Léonard|St-Leonard', 'St-Michel',
        'St-Nicolas', 'St-Raymond', 'St-Romuald', 'St-Éphrem-de-Beauce|St-Ephrem de Beauce',
        'Ste-Adèle|Ste-Adele', 'Ste-Anne-des-Plaines|Ste-Anne-Des-Plaines', 'Ste-Catherine', 'Ste-Foy',
        'Ste-Julie', 'Ste-Julienne', 'Ste-Thérèse|St-Therese|Ste-Therese', 'Terrebonne', 'Tracy',
        'Val-Bélair|Val-Belair', "Val-d’Or|Val d'Or", 'Vaudreuil', 'Verchères|Vercheres', 'Verdun',
        'Victoriaville', 'Ville-Émard|Ville Emard', 'Wakefield', 'Westmount', 'Valcourt',
        'Ste-Anne-de-Bellevue|St Anne de Bellevue', 'Les Méchins|Les Mechins'],
 'SK': ['Asquith', 'Assiniboia', 'Candle Lake', 'Caronport', 'Estevan', 'Eston', 'Kerrobert', 'Kindersley',
        'Langham', 'Leask', 'Lemberg', 'Luseland', 'Martensville', 'Melfort', 'Melville', 'Meota', 'Midale',
        'North Battleford', 'Pense', 'Regina Beach', 'Salvador', 'Swift Current', 'Unity', 'Warman',
        'Weyburn', 'Wiseton', 'Yorkton'],
 'YT': ['Watson Lake']}
# Field 3 is free text. Publish ONLY these exact reviewed system labels.
# No operator, address, identifier, unreviewed string or telephone is emitted.
SYSTEMS = ('A Difficult Point', 'AE Electronics', 'AGORA', 'AMUC Express', 'AQ Board', 'ARCANE', 'Aces High BBS',
 'Adventure Racing World', "Adventurer's Guild", 'Agape', 'Agape BBS', 'Alano Club', 'Algonquin Knights',
 'Alien Signals BBS', 'Alley Drive Software', 'AlleyCat BBS', 'Alpha City BBS', 'Alpha Colony II',
 'Alpha and Omega Communication', 'Alta Packet Info Net', 'Alternate Reality', 'Amiga ECS',
 "An Explorer's World", 'Arcane BBS', 'Astron BBS', 'Aurora Exploratoria', 'B.C. Research Corp.',
 'B.C.B.C.S.', 'BCH BBS', 'Babillard Radio Amateur', 'Bad Poetry Blues', 'BandMaster', 'BandMaster Too',
 "BandMaster Wits' End", 'BarnYard Fido', 'Bear Bear Cafe', 'Bear Garden', 'Beaver Keeper BBS',
 'Benden Weyr', 'Biblio Tech', 'Big Sky BBS', 'BitByters', 'Black Lightning BBS', 'Black box',
 'Blue Moon BBS', 'BoZoNet', 'Boogie Woogie', 'BoscoNet', 'Brainstormers Idea Exchange', 'Briter',
 'C.I.M.', 'CAGE', 'CARDZ BBS', 'CNC Remote Systems', 'COWS BBS', 'CYBER-Star BBS', 'CaNerDUH',
 'Call Line Inf Serv', 'Camelot BBS', 'Canadian Rebel', 'Castle Arrgh!', 'Catalyst', 'Catalyst BBS',
 'Central Connection', 'Central Ontario Remote', 'Central Ontario Remote BBS', 'Centre Micro',
 'Certa Cito', 'Cinfex', 'Circular Ruins 2 1', 'City Limits', 'Classic Computing BBS', 'Clipper Harbour',
 'Clockwork Orange BBS', 'Clone Systems', 'Clutch', 'Clutch BBS', 'Coast to Coast', 'Code Conjurers Opus',
 'Commodore Computer Club', 'CompuTECH', 'Computer Clinic', 'Computer Room', 'Contact Plus',
 'Cosmic Muffin', 'Courrier Le Cheminot', 'Crystal Palace', 'Cyber Board', 'Cyber-Babble Opus',
 'Cyberdome', 'Cybernetik', 'CzarLand', 'DATALINE', 'Danger Bay', 'Dark Side Of The Moon',
 'Dark Systems BBS', 'Data Warehouse', 'DataGate BBS Syst.', 'DataMAX EBBS', 'DataMotion', 'DataNet',
 'Datanet', 'Datawest', 'Dead Fish Cafe', 'DiSC', 'Dial a File', 'Dial-A-File', 'Digital Encounters',
 'Digital Legacy BBS', 'Doctor on Board', 'Dog Days', 'Doors of Perception', 'DragonOne', 'Dreamhouse',
 'Dueling Dragon BBS', 'Duffle Board', 'EEC-EnviroNET', 'ESTEVAN FIDO', 'Echo Beach BBS', 'Eclectic BBS',
 'Edge of Perception', 'Electro Blast', 'Electronic Chicken', 'Electronic Encounters', 'Electronic Zoot',
 'Electronic chicken', 'Encode Online', 'Energy City BBS', 'Enjoy The Silence', 'Entombed', 'EntreNet-Q',
 'Eternal Heaven BBS', 'Evening Shade', 'Expressions BBS', 'Extreme Impossibility', 'FCAU IBM NET HST',
 'FOXWOOD!', 'Fairview', 'Family Research BBS', 'Fichier Central BBS', 'Firefly BBS', 'First Source',
 'Five Guys', 'Flight Line Systems', 'Fortress BBS', 'FreeBoard', 'Frog Hollow', 'FrothHaven',
 'Fun Under The Moon', 'Future BBS', 'G.T. Express', 'Galiphrae', 'Gasoline Alley', 'Genesis BBS',
 'Ghostrider BBS', 'Global BBS', 'Go Express', 'Golden Edge System', 'Green Machine', 'Grey MaDDeR',
 'Grey MaDDer', 'HOT LINE DATA', 'HOT LINE DATA NETWORK', 'Halcyon BBS', 'Halifax Wildcat BBS',
 'Halton Fido', 'Handy Tandy', 'Heart of Gold II', 'Heaven II BBS', 'Heavy Metal', 'Hideaway BBS',
 'Hogans Alley BBS', 'Hold Fast!', 'HomeWard Bound', 'Horizon BBS', 'Hotline Data', 'House of Fire BBS',
 'Hyperion BBS', 'Hysteria', 'Hysteria BBS', 'ICP BBS', 'IDS Place BBS', 'IOCTALP', 'Idle Task',
 'Igloo Station', 'Immortal Visions BBS', 'Infinite Dreams', 'InfoSpec BBS', 'Interior Central',
 'Internal Dimension', 'Just Another BBS', 'Juxtaposition BBS', 'K-W Amateur Radio BBS', 'K.E.B.B.S.',
 'KARICO BS-BBS', 'KCC Remote System', 'KEA Board', 'Karaoke BBS', 'Kitsilano BBS', 'Le Relais',
 'Lethbridge Online', 'LiMBo BBS', 'London & Area Net', 'Lost City BBS', 'LutherNet', 'M.T.A.C. BBS',
 'MECCO', 'MICROMAX BBS', 'MIDICOM', 'MKB BBS', 'MOYA-STARR FANTASY BBS', 'Macintosh Way BBS',
 'Madmail System', 'Magrathea', 'Mansion North', 'Max MegaBits Data Port', 'Max Megabits Data Port',
 'McBBS', 'Media Spectrum', 'Megasoft Breton Exchange', 'Meridian Systems', 'Metal Shoppe',
 'Metchosin Central', 'Midnight Express', 'Midnight Oil', 'Milky Way', 'Millennium I', 'Millennium II',
 'Mind Meld', 'Mining Connexion', 'Miramax', 'Mirrored Shades Opus', 'Mists of Distortion',
 'Moonlight Cascade', 'Moose', 'Moote Pointe', 'Mount Olympus BBS', 'Multi Vision',
 'Multiboard Communications', 'Mystic Realms', 'NEWBED', 'Nanaimo PC Users Group BBS', 'Nanaimo Schools',
 'Near North Net', 'NeedFul Things', 'Negative Zone', 'Nemesis Fido RB', 'NerdRage BBS',
 'New Connections', 'New Horizon', 'Nightwing BBS', 'Nitefiler', 'No Carrier BBS', 'Nom de Guerre BBS',
 'Norlink', 'North Shore', 'North Village', 'NorthStar', 'Northern Lights', 'Northern Realms',
 'Nuts and Bolts', 'OnLine Now', 'Outlaw BBS', 'Oxford Mills Remote', 'PC Flagship', 'PC Flagship II',
 'PC Games', 'PCComp Laval-U.', 'PCPUB', 'PCS BBS', 'PComm MultiLine', 'PN Junction', 'PSG Vancouver',
 'Pacific Rim Librarian', 'Pacific Rim NEC', 'Pacific Rim PR', 'Paranor BBS', 'Paranormal Discussions',
 'Parley Systems Inc', 'Parnor BBS', 'Pause Cafe', 'Phoenix BBS', 'PitStop International Racing',
 'Platinum Communications', 'Point Of No Return', 'Polar Bear Heaven', 'Polestar Opus', "Pot O' Gold BBS",
 'Power Station', 'Prairie Storm Intl', 'Pretzel Logic', 'Procomm BBS', 'Prototype Generation',
 'Purple Fustration', 'Quantum Leap BBS', 'Questor Project', 'R12C BBS', 'RAFware', 'REGINA FIDO',
 'RF Station', 'Ram Chip BBS', 'Ready & Determined BBS', "Rebel's Reef BBS", 'Red Pencil', 'Red Point',
 'Regina FIDO', 'Remotely Interested', 'Reptile Ranch', 'Resonance', 'RetroDigital BBS',
 'Reverse Polarity', 'RoadRunner X', 'Rolling Hills', 'SBBS Orillia', 'SBE Le Nouveau Enr', 'SLC BBS',
 'SLC I The Dream Board', 'SSH Info System', 'Safe Harbour BBS', 'Sarcastic Cow', 'Sask ROS',
 'Shamrock BBS', 'Ship to Shore', 'Shuswap OPUS', 'Silicon Palace', 'SkipRidge CompuNet System',
 'Slipstream BBS', 'Slithy Toves', 'Softor Systems', 'Softstone Systems Corporation',
 'Software Canada Online', 'SoundingBoard', 'SpaceBase(tm) 2 - 28.8', 'SpaceSST BBS', 'StarBBS',
 'Stompin the yard', 'Storm Walkers', 'Stylus and Slates', 'Subcarrier BBS', 'Superbyte', 'Swills BBS',
 'T i G e R BBS', "T-Shirt 'N Genes", 'T.A.P.P.S. Music BBS', 'T.C.C.C. BBS', 'TAF ONLINE', 'TASH Online',
 'TBBS Scarborough', 'TERRA-FIRMA', 'TGR Communications', 'TIBM Wizard', 'Tangent BBS',
 'Tardis Control BBS', "Technician's Town", 'Techno Central', 'Technodrome BBS', 'TeeWunKay',
 'TeleSoft Systems', 'Temps Reel', 'Tequilla Sunrise', 'Terminal Entry BBS', 'Terminal Velocity',
 'Terra Firma BBS', 'The ASCII Exchange', 'The Adventurers Guild', 'The Alley!', 'The Amateur Radio BBS',
 'The Anachronism', 'The Attic', 'The BBS Enterprise', 'The Banana Plantation BBS', 'The BandMaster',
 'The Basement', 'The BatPower BBS', 'The Battle Zone', 'The Bayman BBS', 'The Big Electric Cat',
 'The Bindery', 'The Bit Bucket', 'The Bix Exchange', 'The Bottomless Abyss BBS', 'The CAGE',
 'The CONNECTION', 'The Cabaret', 'The Canadian Connection', 'The Castle Arrgh!', 'The Cellar BBS',
 'The Chrono Zone', 'The Clubhouse', 'The Continuum BBS', 'The Country Owl BBS', 'The Cube BBS',
 'The Dark Side Of The Moon', 'The Dark Zone', 'The DataCom System', 'The Diskshop', 'The Door Factory',
 'The DryWell', 'The Duffle Board', 'The Durham Board BBS', 'The Epoch', 'The Flying Dutchman BBS',
 'The Footnote', 'The Galaxy BBS', 'The Generation Gap', 'The Glad Club', 'The Grape-Vine',
 'The Great White North', 'The Green Zone', 'The Guest House', 'The Guild BBS', 'The Haunted Hilltop BBS',
 'The HeartBeat', 'The House Of Comments', 'The InfoWorld BBS', 'The Inkwell Genealogy BBS',
 'The Isomnia BBS', 'The Keyboard BBS', 'The Keyboard Express', 'The Labyrinth', 'The Land of ID',
 "The Lion's Den", 'The Lucubration Station', 'The Montreal Geek Times', 'The Montreal Greek Times',
 'The Mystical Palace', 'The Neutral Zone', 'The NiteLine', 'The North Village', 'The Oatbin',
 'The Observatory BBS', 'The Offspring BBS', 'The Old Mill', 'The Omega BBS', 'The Opportunity Network',
 'The Other Side', 'The Other Side BBS', 'The Outworld BBS', 'The PC-Workshop BBS', 'The Pembroke BBS',
 'The Phoenix BBS', 'The Program Xchange', 'The Red Point BBS', 'The Restaurant BBS', 'The Rusty MailBox',
 'The Rusty Mailbox', 'The Serial Port', 'The Shadow Lands', 'The Sound Stage', 'The Spaghetti Hut',
 'The Spotlight BBS', 'The Switchboard', 'The Undermine', 'The Urban Jungle', 'The Village BBS',
 'The Ville', 'The Vortex', 'The Welcome Mat', 'The Westport News', 'The World Beyond',
 'The Zeppelin Edge', 'Thunder Storm', 'ThunderBoard!', 'Timmins Area BBS', 'Transference', 'Tusk Net',
 'Twilight Zone', 'TypeCast BBS', 'Ultimate', 'Universel', 'Universel SBE', 'Up The Line', 'Valhalla BBS',
 'Value Link', 'Vancouver Utilities', 'Vermilion Lighthouse', 'Village Green', 'Vintage Pi BBS', 'Viper',
 'Vision Information Systems', 'WTCL', 'Waterloo CBCS', 'Weird Radio', 'Western Canada DATA LINK BBS',
 'Wholebit Computer News', 'Wild Blue BBS', 'Wildwood BBS', 'Windsor Download', 'WindsorDownld',
 'Winters Edge', "Wit's End", "Wolf's Den", 'Wolfland II', 'Wolfpac BBS', 'Woodstock BBS', 'Xanadu',
 'Xanadu BBS', 'Yorkshire Rose', 'Yorkton Fido', 'Yukon BBS', 'aNTICS BBS', 'iNSoMNia!', 'the FIX')
# FTS-0005.003, fields 7–8. Retain the largest of these recognized
# nominal analogue modem flags on a listing. Field 7 alone is unreliable
# above 2,400. Use the early low-speed fallback only with no recognized flag.
PROTOCOL = {"V21": 300, "V22": 1200, "V29": 9600, "V32": 9600,
            "V32B": 14400, "V34": 28800, "H96": 9600, "HST": 9600,
            "H14": 14400, "H16": 16800}
EARLY = [
    {"path": "1984/nodelist.363", "sha256": "e1dbaca72ba0a8a51fe0d6c65aa445124a3b2a49ce2e14f73faec53429ba50ca"},
    {"path": "1985/nodelist.136", "sha256": "fd9ae154e585c9961c054bf65304e6aec820c57aba9dfd52fc0db18f105b3a16"},
]
DIAL = re.compile(r"1-[2-9]\d{2}-\d{3}-\d{4}")


def norm(text):
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub("[^a-z0-9]", "", plain)


def index(cfg):
    accepted, places = {}, {}
    for region, extras in EXTRA.items():
        labels = [(label, True) for label in cfg["locations"].get(region, [])]
        for spec, atlas in labels + [(item, False) for item in extras]:
            city, *variants = spec.split("|")
            label = city + ", " + region
            key = "city" + norm(label)
            if key in places:
                raise ValueError("Duplicate label " + label)
            places[key] = dict(id=key, label=label, atlas=atlas, years={})
            suffixes = [region, *cfg["province_spellings"].get(region, [])]
            if not atlas:
                suffixes += {"AB": ["Alberta", "Alb"], "ON": ["Ontario"],
                             "QC": ["Québec", "QU"], "MB": ["Manitoba"],
                             "NS": ["Nova Scotia"], "NL": ["Newfoundland"],
                             "SK": ["Saskatchewan"]}.get(region, [])
            aliases = [v + s for v in [city, *variants] for s in suffixes]
            aliases += cfg["aliases"].get(label, [])
            for value in aliases:
                if accepted.setdefault(norm(value), key) != key:
                    raise ValueError("Ambiguous alias for " + label)
    return accepted, places


def modal(counts):
    return min(counts, key=lambda value: (-counts[value], value), default=None)


def early(raw, stamp, places):
    # Two earlier formats, neither a modern comma-separated nodelist.
    lines = raw.decode("cp437").splitlines()
    if stamp.year == 1984:
        # In the Dec 28 text list, exclude the two Ontario rows marked RE
        # (restricted). The header says 300 / 1200 baud unless noted.
        if not ("Updated 28 Dec 84" in lines[1]
                and any("300/1200 baud" in line for line in lines)
                and "CANADA_1 Willowdale, ONT" in lines[132] and "RE" not in lines[132]):
            raise ValueError("Unexpected 1984 listing")
        places["citywillowdaleon"]["years"]["1984"] = [1, 1200, "CANADA 1"]
        return
    # Verify the reviewed entries against the May 16 fixed-width list.
    for key, suffix, names in [
        ("citytorontoon", "Toronto.......ONT",
         ["CANADA_1", "CanadaRemote4", "CanadaRemote6", "CanadaRemote9", "XEROID"]),
        ("citycobourgon", "Cobourg.......ONT", ["AQ_Board"]),
        ("citycalgaryab", "Calgary.......ALB", ["Calgary_Fido"]),
    ]:
        found = [row for row in lines if row[62:] == suffix]
        if [row[14:33].strip() for row in found] != names or any(row[9:13] != "1200" for row in found):
            raise ValueError("Unexpected 1985 listing")
        places[key]["years"]["1985"] = [len(names), 1200, names[0].replace("_", " ")]


def extract(raw, stamp, accepted, places):
    if stamp.year < 1986:
        return early(raw, stamp, places)
    lines = raw.decode("cp437").replace("\x1a", "").splitlines()
    header = stamp.strftime("%B") + " " + str(stamp.day) + ", " + str(stamp.year)
    if not lines or not lines[0].startswith(";A ") or header not in lines[0].replace(" 0", " "):
        raise ValueError("Wrong nodelist date")
    totals, rates, examples = Counter(), defaultdict(Counter), defaultdict(Counter)
    zone = None
    for line in lines:
        if line.lower().startswith("zone,"):
            zone = line.split(",", 2)[1]
        if not line.startswith(","):
            continue
        fields = line.split(",")
        if len(fields) < 7 or not fields[1].isdigit():
            raise ValueError("Unexpected ordinary record")
        key = accepted.get(norm(fields[3]))
        if not key or (not places[key]["atlas"] and zone not in {None, "1"}):
            continue
        totals[key] += 1
        flags = {f.upper() for f in fields[7:]}
        if flags & {"MO", "LO"}:
            continue  # mail-only and listed-node-only entries still contribute to counts
        title = fields[2].replace("_", " ").strip()
        if title in SYSTEMS:
            examples[key][title] += 1
        if DIAL.fullmatch(fields[5]):
            rate = max((PROTOCOL[f] for f in flags if f in PROTOCOL), default=None)
            if rate is None and fields[6] in {"300", "1200", "2400"}:
                rate = int(fields[6])
            if rate is not None:
                rates[key][rate] += 1
    for key, count in totals.items():
        places[key]["years"][str(stamp.year)] = [count, modal(rates[key]), modal(examples[key])]


def get(url, local, sha):
    if local and local.is_file():
        raw = local.read_bytes()
    else:
        with urlopen(url, timeout=90) as response:
            raw = response.read()
        time.sleep(1)
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError("Unexpected digest for " + url)
    return raw


def build(cache=None, manifest=None):
    cfg = json.loads(get(MANIFEST, manifest, MANIFEST_SHA))
    accepted, places = index(cfg)
    records, dates = [], []
    for rec in EARLY + cfg["records"]:
        path = rec["path"]
        year = int(path[:4])
        stamp = date(year, 1, 1) + timedelta(days=int(path[-3:]) - 1)
        if year != stamp.year or year != 1984 + len(records):
            raise ValueError("Invalid snapshot year")
        raw = get(BASE + path, cache / str(year) if cache else None, rec["sha256"])
        extract(raw, stamp, accepted, places)
        records.append(path)
        dates.append(stamp.isoformat())
    result = sorted((p for p in places.values() if p["years"]), key=lambda v: v["id"])
    return dict(source=BASE, dates=dates, records=records, places=result)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path)
    ap.add_argument("--cache", type=Path)
    ap.add_argument("--manifest", type=Path)
    args = ap.parse_args()
    data = build(args.cache, args.manifest)
    args.output.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
                           encoding="utf-8")
    print(len(data["places"]), "places,", sum(len(p["years"]) for p in data["places"]), "place-years")
