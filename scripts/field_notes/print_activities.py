"""Create the duplex activities from the December 21 Field Notes.

By Jeffrey Dyer. Run only when revising a reviewed activity.
Point FIELD_FONTS to the directory of DM Sans and Lora static TTFs.
"""
import os
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as metrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.graphics import renderPDF

os.environ.setdefault("SOURCE_DATE_EPOCH", "1797811200")  # 2026-12-21 UTC
notes = Path(__file__).resolve().parents[2] / 'field-notes'
fonts = Path(os.environ.get('FIELD_FONTS', '/usr/share/fonts/truetype/artifacts'))
for key,font in [('body','dm-sans/DMSans_400Regular'),('bold','dm-sans/DMSans_700Bold'),('title','lora/Lora_400Regular')]:
    metrics.registerFont(TTFont(key,str(fonts/(font+'.ttf'))))
ink='#16253a'
soft='#414d61'
light='#a4b1c2'
def start(slug,file,title,colours,credits):
    global c,site,accent,pale,source
    folder=notes/slug
    folder.mkdir(exist_ok=True)
    c=canvas.Canvas(str(folder/(file+'.pdf')),pagesize=(612,792),invariant=1)
    c.setTitle(title)
    c.setAuthor('Jeffrey Dyer')
    site='https://coolcode.ca/field-notes/'+slug+'/'
    accent,pale=colours
    source=credits
def fill(col): c.setFillColor(HexColor(col))
def txt(x,y,t,fs=11,f='body',col=ink,align='left',maxw=533):
    c.setFont(f,fs)
    fill(col)
    width=metrics.stringWidth(t,f,fs)
    assert width<=maxw,(width,t)
    {'left':c.drawString,'centre':c.drawCentredString,'right':c.drawRightString}[align](x,792-y,t)
def para(x,y,t,w=526,fs=11.5,lh=16.3,col=ink,f='body',limit=3):
    lines=simpleSplit(t,f,fs,w)
    assert len(lines)<=limit,(len(lines),lines)
    for j,line in enumerate(lines):txt(x,y+j*lh,line,fs,f,col,maxw=w+1)
    return y+(len(lines)-1)*lh
def line(x,x2,y,col=light,weight=.65,y2=None):
    c.setStrokeColor(HexColor(col));c.setLineWidth(weight);c.line(x,792-y,x2,792-(y2 or y))
def block(x,y,w,h,col='#ffffff',r=7):
    fill(col);c.roundRect(x,792-y-h,w,h,r,fill=1,stroke=0)
def link(x,y,label,url):
    txt(x,y,label,9,'bold',accent)
    w=metrics.stringWidth(label,'bold',9)
    line(x,x+w,y+1.8,accent,.5)
    c.linkURL(url,(x,792-y-3,x+w,792-y+10),relative=0)
def top(tag,title,body):
    block(42,31,17,17,accent,3)
    txt(50.5,43,'>_',8.5,'bold','#ffffff','centre')
    txt(67,44,'CoolCode.ca    /    Field Notes',11.4,'bold',accent)
    txt(570,44,tag,10.7,'bold',soft,'right')
    line(42,570,61,accent,1.6)
    txt(42,104,title,27,'title')
    para(42,130,body,fs=12,lh=17,limit=2)
def foot(fr=False):
    line(42,570,692,accent,1.1)
    txt(42,711,"Par Jeffrey Dyer    /    CoolCode.ca    /    Décembre 2026" if fr else "By Jeffrey Dyer    /    CoolCode.ca    /    December 2026",9.4,"bold",ink)
    for j,s in enumerate(source):txt(42,725+11*j,s,8.5,'body',soft,maxw=449)
    link(42,763,site[8:],site)
    q=QrCodeWidget(site,barLevel='M')
    x,y,w,h=q.getBounds()
    d=Drawing(68,68,transform=[68/(w-x),0,0,68/(h-y),0,0])
    d.add(q)
    renderPDF.draw(d,c,507,792-764)
    c.linkURL(site,(507,28,575,96))
    c.showPage()
def heading(y,n,name):
    block(42,y-15,23,22,accent,4)
    txt(53.5,y,str(n),11,'bold','#ffffff','centre')
    txt(75,y,name,14.1,'bold',ink,maxw=484)
def lines(y,n=1):
    for i in range(n):line(42,570,y+i*24,light,.65)
def table(y,widths,rows,h=29):
    assert sum(widths)==528
    for i,row in enumerate(rows):
        dy=y+h*i
        if i==0:block(42,dy,528,h,accent,3)
        elif i%2==1:block(42,dy,528,h,pale,2)
        left=42
        for j,(width,s) in enumerate(zip(widths,row)):
            txt(left+9,dy+h/2+4,s,10.8,'bold' if not i or not j else 'body', '#ffffff' if not i else ink, maxw=width-13)
            left+=width
def box(y,t,s):
    block(42,y,528,76,pale)
    txt(55,y+21,t,12.4,'bold',accent)
    para(55,y+40,s,w=497,fs=11.25,lh=14.4,limit=3)
def q(y,n,t,p,nlines=1):
    heading(y,n,t)
    last=para(42,y+24,p,limit=3)
    lines(last+25,nlines)
def answer(y,n,t,p):
    heading(y,n,t)
    para(42,y+25,p,fs=11.7,lh=16.8,limit=4)

def band(y,label,values,scale,suffix=''):
    txt(42,y,label,10.7,'bold',ink,maxw=145)
    for j,v in enumerate(values):
        x=189+190*j
        block(x,y-10,121,11,pale,2)
        block(x,y-10,121*v/scale,11,accent,2)
        txt(x+174,y,str(v)+suffix,10.7,'bold',ink,'right')

start('halifax-fungi-and-rain','Halifax-Fungi-Field-Lab','A rainy month or a busy field day?',
      ('#146056','#dff1e9'),['iNaturalist contributors via Mushroom Calendar and Dal Biodiversity Day, 2024–25. Rain Barrel.',
      'Data Source: Environment and Climate Change Canada. Contains information licenced under the',
      'Data Server End-use Licence of Environment and Climate Change Canada.'])
top('FIELD NATURALISTS     /     1 OF 2','A rainy month or a busy field day?', 'You’re editing a nature newsletter. Someone suggests “Rain doubles Halifax fungi sightings.” Test it against two Septembers of observations and airport rainfall.')
table(171,[131,185,212],[['Month','Rain at Halifax Stanfield','Dated fungi observations'],['Sept 2024','91.4 mm','81'],['Sept 2025','37.6 mm','40']],28)
para(42,275,'Counts use research-grade records with a calendar day in the Halifax study area. One September 2024 record has only a month, so the monthly tool shows 82. Counts include lichens.',fs=10.3,lh=14,col=soft)
q(324,1,'Start with a prediction','Which September has more records? If you were planning a field trip, what else would you want to know before picking a date?')
heading(421,2,'Take away just one day in each year')
para(42,445,'September 27 contributed 62 observations in 2024. The busiest day in 2025 contributed five. September 13 and 16 tied, so remove just one of them. Do the two months change places?')
table(483,[141,115,124,148],[['September','Original','Take away','Remaining'],['2024','81','62','_____________'],['2025','40','5','_____________']],24)
q(593,3,'Write a more careful headline','Dalhousie invited observers to a campus BioBlitz on September 27, 2024. What can these numbers tell us about reporting? What would we need to know about the fungi themselves?')
foot()
top('DISCUSSION GUIDE     /     2 OF 2','Count the observers, too','The 2024 peak includes reports from 54 accounts. A check against the Dalhousie Biodiversity Day project found 57 matching observation IDs among that day’s 62 records.')
answer(186,1,'More reports can mean more people looking','The wetter September had 81 dated observations, just over twice the 40 recorded a year later. Airport rainfall is a regional comparison. It cannot measure the soil moisture at every observation site.')
txt(42,283,'Three ways to read the same Septembers',16.2,'title')
txt(189,307,'2024',10.8,'bold',accent)
txt(379,307,'2025',10.8,'bold',accent)
band(331,'All dated records',[81,40],81)
band(356,'Without one peak day',[19,35],81)
band(381,'Without project IDs',[24,39],81)
answer(418,2,'The ranking flips under either check','Removing one peak day from each month leaves 19 and 35 observations. A different test drops only the records that match each year’s project, 57 in 2024 and one in 2025. That leaves 24 and 39. Both checks keep the original records intact in the data file.')
answer(520,3,'Try this headline','“One Friday accounted for 62 of 81 dated Halifax fungi observations.” The results describe where and when people reported fungi. Counting records alone cannot tell us whether more fungi grew.')
box(601,'Next time your group goes out','Record how many people looked, how long they searched and where they walked, including visits with no finds. Try the same route for the same length of time on several dates. What would you compare next?')
foot()
c.save()

start('rail-crossings-one-map-pin','Ontario-Rail-Map-Puzzle','The case of the matching map totals',
      ('#1c4881','#e5f0fa'),['Occurrence Atlas × Rail Crossings   /   Transport Canada occurrence layer and 2023 crossing inventory',
      'Contains information licensed under the Open Government Licence – Canada.'])
top('GEOGRAPHY LAB     /     1 OF 2','Can you trust a perfect count?', 'The Ontario sample has 76 reports, 76 different crossing numbers and 76 different map pins. Does each crossing have its own pin? Test these eight rows before you decide.')
table(169,[106,87,123,112,100],[['Report ID','Crossing','Latitude','Longitude','Mile'],
    ['R25T0076','8180','43.6464','−79.3702','263.45'],
    ['R26T0009','8335','43.6464','−79.3702','321.97'],
    ['R25T0017','15319','42.9848','−81.2334','77.4'],
    ['R26T0087','15343','42.9848','−81.2334','77.4'],
    ['R25T0190','20542','46.4895','−80.9622','77.25'],
    ['R25T0190','20542','50.6871','−67.5201','77.25'],
    ['R26T0022','6324','43.5342','−80.1770','27.31'],
    ['R26T0022','6324','43.5682','−81.4405','27.31']],22)
para(42,386,'One pin means one distinct latitude and longitude pair in the report layer. Mile is a railway reference.',fs=10.4,col=soft)
q(419,1,'Count three ways', 'Count distinct report IDs, crossing numbers and pins in the eight rows. Circle each coordinate pair that appears beside two different crossing numbers.')
q(513,2,'Look in the other direction', 'Underline any crossing number with two different pins. How can the totals in question 1 agree when the matches are wrong?')
q(607,3,'Choose a way to join the tables','Which column would you try first to find each road in a separate inventory? Give one example where even the pin and mile together could mislead you.')
foot()
top('ANSWER KEY     /     2 OF 2','Two pairs vanish. Two reappear.', 'Treat the location in a report layer as a clue. Transport Canada describes how some points are estimated. The crossing inventory has its own coordinates for the same numbered sites.')
answer(183,1,'Six report IDs, six crossing numbers, six pins','The first two rows share a pin. Look up 8180 and 8335 in the inventory and you get D’Arcy Street in Cobourg and Golf Club Road in Toronto. Their inventory points are about 87.8 km apart in a straight line. The next two roads are in London, about 12.1 km apart.')
answer(290,2,'Count the merges and the splits','The two shared pins leave two fewer points than crossing numbers. But 20542 and 6324 each have two reported positions for one crossing. That adds two points back. Across the full Ontario sample the same effect hides behind three counts of 76.')
txt(42,386,'Use the crossing number to look up the roads',16,'title')
table(401,[105,136,138,149],[['Crossing','Road in London','Railway mile','Talbot spur mile'],['15319','Hamilton Road','77.4','0.48'],['15343','Manning Drive','77.4','8.47']],26)
answer(514,3,'The same mile can serve different spur locations','The two London crossings share both the reported pin and the main railway mile. Their spur mile markers differ. Start with the crossing number and check the province, road and mileage in the source tables.')
box(609,'Try the Canada-wide file','Group the CSV once by coordinate pair and once by crossing number. Both counts are 278. Find the four shared pins and four split numbers. The table is a matched sample of reports and cannot measure crossing risk.')
foot()
c.save()

start('newfoundland-radio-shack-model-100','Radio-Shack-Budget-Challenge','The portable computer challenge',
      ('#763519','#f8ecdb'),['Retro Computer Store × Inflation Basket   /   The Pilot, May 1983 and The Beacon, Nov 1985',
      'Canadian dollars before tax. Statistics Canada, table 18-10-0004-01, all items, monthly CPI.'])
top('VINTAGE COMPUTING     /     1 OF 2','How many computers for $1,099?','Your budget is the price of an 8K Model 100 in a Newfoundland newspaper ad in May 1983. Shop again in November 1985. Pick each model once. Ignore tax and extras.')
table(170,[244,130,154],[['Radio Shack computer','May 1983','November 1985'],
    ['Model 100 portable, 8K','$1,099.00','$399.00'],['Model 100 portable, 24K','$1,399.00','$699.00'],
    ['Colour Computer 2, 16K','—','$89.95'],['16K with Extended BASIC','—','$99.95']],26)
para(42,319,'A dash means the price is outside this exercise. The last two rows are alternatives. Pick only one.',fs=10.4,col=soft)
q(357,1,'Fill the bag', 'In 1985, can you buy both portables with the original $1,099? Calculate your change. What did the extra 16K cost in 1983? What did it cost in 1985?')
q(456,2,'Give your budget the same buying power', 'Multiply $1,099 by 62.975 and divide by 58.075. These are the 1985 and 1983 Canadian averages of the monthly Consumer Price Index. Round to cents. Can you add the basic 16K computer?',2)
q(580,3,'Try the dates printed on the papers','Now use the November 1985 and May 1983 indices, 63.8 and 57.5. Does this change which third machine you can afford? Write the date rule you would use for an exhibit label.')
foot()
top('ANSWER KEY     /     2 OF 2','One dollar left in your pocket','A museum label can tell two different stories. Compare the price gap between different memory sizes, then compare the cost of a whole shopping bag.')
answer(185,1,'Both portables fit','The two prices add to $1,098, leaving $1. Both models fell by exactly $700. The price of extra memory held steady at $300, even as the sticker price of the 8K model fell by nearly two thirds.')
answer(278,2,'Three computers, with $3.78 left','The national annual comparison gives $1,191.73. Adding the $89.95 model brings the total to $1,187.95. Choosing Extended BASIC raises it to $1,197.95, which is $6.22 over budget.')
answer(372,3,'The ad months change the answer','The national month-to-month comparison gives $1,219.41. You can buy the two portables and the $99.95 model, with $21.46 left. The annual comparison smooths out changes within the year. The monthly comparison follows the dates on the papers.')
txt(42,473,'Change the price index, keep the $1,187.95 basket',15.8,'title')
table(491,[220,142,166],[['Annual CPI series','1985 budget','Money left'],['Canada','$1,191.73','$3.78'],['Newfoundland and Labrador','$1,195.78','$7.83'],['Manitoba','$1,187.51','$0.44 short']],25)
box(604,'A question for the exhibit floor','Which parts would you check before comparing a computer with one from your own collection? The catalogue number helps establish the model. These are advertised prices in Newfoundland. The Manitoba calculation changes only the index.')
foot()
c.save()

start('anne-murray-two-voices','Anne-Murray-Record-Detective','Which Anne Murray recording is it?',
      ('#51368a','#efeaf9'),['Chart Time Machine × CanCon Atlas   /   RPM scans at Library and Archives Canada. Deezer credits.',
      'CRTC, Canadian Music Database, 22 October 2026. Contains information licensed under the',
      'Open Government Licence – Canada.'])
top('MUSIC ARCHIVES     /     1 OF 2','One song, how many recordings?', 'Follow Anne Murray’s “I Just Fall in Love Again” across three Canadian RPM charts. Each row shows a number-one entry. Which detail connects the three?')
table(173,[134,236,158],[['RPM issue','Chart','Label and number'],['24 Feb 1979','Adult Oriented Playlist','Capitol 4675-F'],['31 Mar 1979','Country 75 Singles','Capitol 4675-F'],['21 Apr 1979','100 Singles','Capitol 4675-F']],26)
q(310,1,'Find the common clue','Circle the record number. How many weeks separate the February and April issues? Does this prove the song spent that entire time at number one on a single chart?')
heading(407,2,'Now consult the broadcast catalogue')
para(42,430,'The Canadian Music Database lists the same title and artist in both rows. The International Standard Recording Code (ISRC) is a way to look up a particular recording.')
table(465,[67,127,154,86,94],[['Row','Listed date','ISRC','Length','CanCon'],['7428','10 Sept 1982','CAE157900003','02:51','Yes'],['7424','10 Sept 1982','CAE150700120','03:14','No']],25)
q(576,3,'Write a question for the archivist','Subtract the two listed times. A colleague says the entries must be duplicates because the artist, title and date agree. Which field would you take to another catalogue? What would you ask?',2)
foot()
top('ANSWER KEY     /     2 OF 2','The other voice in the catalogue','The two ISRCs lead to different credits. One names Anne Murray. The other leads to a duet with Dusty Springfield on a 2007 album.')
answer(186,1,'Three charts across eight weeks','The label and catalogue number, Capitol 4675-F, agree. February 24 to April 21 is 56 days. These are different charts with different audiences. The three dates cannot establish an uninterrupted run at the top of one chart.')
answer(295,2,'What the date cannot tell you','All 19 rows with this title and artist carry September 10, 1982. The song had already topped each of the three RPM charts in 1979. The same 1982 field appears even on the row linked to the much later duet.')
txt(42,395,'Look up each code separately',17,'title')
table(413,[146,265,117],[['ISRC','Catalogue credit','Deezer time'],['CAE157900003','Anne Murray','02:47'],['CAE150700120','Anne Murray and Dusty Springfield','03:12']],25)
answer(524,3,'A 23-second clue','The broadcast entries differ by 23 seconds. The catalogue timings also differ from those in the CRTC table. Use the codes to check the credits. The chart scans carry no ISRC, so they cannot identify the exact digital recording of the 1979 single.')
box(610,'Try a library or radio-club discussion','How would you label the two entries in a listening guide? Include title, performers and a recording identifier. The database flags alone cannot explain why a recording was classified a particular way.')
foot()
c.save()

start('montreal-cinema-beaubien-parks','Cinema-Beaubien-Quiz-FR-EN','Où est la projection? • Find the outdoor screen',
      ('#84314d','#fae9ed'),['Cinema Trail × Street Namesakes   /   Moïse Marcoux-Chabot, 21 août 2014. Cinéma Beaubien.',
      'Adapté du Répertoire historique des toponymes, Ville de Montréal, CC BY 4.0.',
      'Distances calculées entre les repères. CC BY 4.0   /   https://creativecommons.org/licenses/by/4.0/'])
top('MONTRÉAL     /     FRANÇAIS     /     1 SUR 2','Où est la projection en plein air?', 'Août 2014. On vous donne rendez-vous au parc en face du Cinéma Beaubien, au 2396, rue Beaubien Est. Vous repérez deux parcs Beaubien. Lequel choisiriez-vous?')
table(172,[144,266,118],[['Parc','Adresse','Distance¹'],['A   Beaubien','461, chemin de la Côte-Sainte-Catherine','3 796 m'],['B   Beaubien','6633, 6e Avenue','592 m'],['C   Molson','2473, rue Beaubien Est','104 m']],27)
para(42,300,'¹ À vol d’oiseau entre les repères du cinéma et des parcs. La distance à pied peut varier.',fs=10.4,col=soft)
q(334,1,'Quelle adresse donneriez-vous?', 'Choisissez un parc puis rédigez une invitation qui évitera à vos amis de se tromper de lieu.')
q(419,2,'Quelle différence fait un nom?', 'Les deux parcs Beaubien sont à 4 366 mètres l’un de l’autre. Convertissez cette distance en kilomètres et arrondissez au centième. Quel détail permet de les distinguer?')
q(519,3,'Le cinéma ou le parc?', 'Le parc a reçu son nom en 1914. Le cinéma a ouvert en 1937. Quel lieu portait déjà son nom à l’ouverture de l’autre? Combien d’années séparent les deux dates?')
line(42,570,593,accent)
box(604,'Réponses à cacher avant de jouer','C. Parc Molson, 2473, rue Beaubien Est. Environ 4,37 km séparent les parcs Beaubien. Indiquez l’arrondissement, Outremont (A) ou Rosemont–La Petite-Patrie (B). Le nom du parc Molson précède l’ouverture du cinéma de 23 ans.')
foot(fr=True)
source=['Cinema Trail × Street Namesakes   /   Moïse Marcoux-Chabot, 21 August 2014. Cinéma Beaubien.',
        'Adapted from Ville de Montréal, Répertoire historique des toponymes. Map distances calculated.',
        'CC BY 4.0   /   https://creativecommons.org/licenses/by/4.0/']
top('MONTRÉAL     /     ENGLISH     /     2 OF 2','Where’s the outdoor screening?', 'August 2014. A friend says to meet in the park opposite Cinéma Beaubien at 2396, rue Beaubien Est. You find two parks called Beaubien. Which one would you choose?')
table(172,[144,266,118],[['Park','Address','Distance¹'],['A   Beaubien','461, chemin de la Côte-Sainte-Catherine','3,796 m'],['B   Beaubien','6633, 6e Avenue','592 m'],['C   Molson','2473, rue Beaubien Est','104 m']],27)
para(42,300,'¹ Straight-line distances between cinema and park map pins. Walking distances can vary.',fs=10.4,col=soft)
q(334,1,'Where should your friends meet?', 'Choose a park and write a one-line invitation that would get a new visitor to the right place.')
q(419,2,'How far can a name take you?', 'The two parks called Beaubien are 4,366 metres apart. Convert this distance to kilometres, rounding to two decimal places. What other detail would distinguish the parks?')
q(519,3,'Cinema or park?', 'The park’s naming record dates to 1914. The cinema opened in 1937. Which already had its name when the other opened? How many years separate the two dates?')
line(42,570,593,accent)
box(604,'Cover these answers before playing','C. The film notice named parc Molson, 2473, rue Beaubien Est. The two Beaubien parks are about 4.37 km apart. Add the borough, Outremont for A or Rosemont–La Petite-Patrie for B. The Molson name predates opening night at the cinema by 23 years.')
foot()
c.save()
