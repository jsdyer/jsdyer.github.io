"""Create the five specialist sheets for the December 21 Field Notes.

By Jeffrey Dyer. Run only when revising a reviewed activity.
Point FIELD_FONTS to the directory of DM Sans and Lora static TTFs.
"""
import os
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab import rl_config
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as metrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.graphics import renderPDF

rl_config.useA85 = False  # Embed compressed image data directly.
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

start('london-stamp-packet-2','Staebler-Packet-2','Staebler’s three-cent puzzle',
      ('#823c25','#f8ebdf'),['Stamp Shelf × Collector Catalogue   /   London, Ontario. L. M. Staebler, winter 1891–92 price list,',
      'The Canadian Philatelist, January and March 1892, PDF p. 2. Club report reprinted by R. Molar in',
      'The Canadian Philatelist, May–June 1992, p. 199. The two publications shared a title.'])
top('LONDON, ONTARIO     /     1 OF 2','Staebler’s three-cent puzzle','Put a dollar on the table. Buy No. 2 and at least two other packets from this 1891–92 London price list. Use each packet once at most. Can you do better by keeping some change?')
txt(42,184,'The winter counter',17,'title')
txt(570,183,'Six selections from 22 offers',10.7,'bold',accent,'right')
table(199,[74,267,104,83],[['Packet','What the dealer offered','Varieties','Price'],
  ['No. 2','Canadian revenues, including Gas Inspection','20','25¢'],
  ['No. 4','United States revenues','25','25¢'],
  ['No. 13','Foreign stamps including Mexico and Chile','100','12¢'],
  ['No. 14','Foreign postage stamps','100','25¢'],
  ['No. 15','More common foreign stamps','150','25¢'],
  ['No. 16','Foreign stamps','200','35¢']],25)
para(42,395,'Score the sum of advertised varieties. Two packets could overlap. Ignore postage for this exercise. The dealer charged extra on orders under $2.',fs=10.7,lh=14.4,col=soft)
heading(449,1,'Two bids for the same dollar')
para(42,472,'Find the highest score for each rule. Include No. 2 both times.')
table(493,[148,179,100,101],[['Spending rule','Packet numbers','Subtotal','Score'],['Up to $1','2,','',''],['Exactly $1','2,','$1.00','']],30)
q(614,2,'A closer look at No. 2','The dealer lists 25¢ and 50¢ Gas Inspection stamps together in this 25¢ packet. Which amount would you enter in the purchase cost column of a packet inventory?')
foot()
top('PROGRAM NOTES     /     2 OF 2','What does the last 3¢ cost?','One team can buy 175 more advertised varieties by spending three cents less. Ask the two teams to set the packets they have in common to one side.')
table(170,[122,174,108,124],[['Rule','Packet numbers','Subtotal','Varieties'],
    ['Up to $1','2, 13, 15, 16','97¢','470'],
    ['Exactly $1','2, 4, 14, 15','$1.00','295']],27)
block(42,271,253,82,pale)
block(305,271,265,82,pale)
for left,label,detail in [(55,'Keep 13 and 16','300 varieties for 47¢'),(319,'Take 4 and 14 instead','125 varieties for 50¢')]:
    txt(left,297,label,11.9,'bold',accent)
    txt(left,330,detail,17,'title',ink,maxw=240)
answer(390,1,'Could an omitted packet win?','The full list of 22 yields 455 orders under the rules, including 15 that spend exactly $1. The same two orders still win. Only Nos. 12 and 13 cost 12¢. All other prices are multiples of 5¢. Taking one or both 12¢ packets leaves 88¢ or 76¢, so neither can appear in the exact-dollar order.')
answer(505,2,'Keep denominations and cost separate','Enter 25¢ for the entire packet. The two Gas Inspection denominations add to 75¢. The price list alone cannot establish the issue, condition or value of the actual stamps.')
box(594,'Date your order slip','Try the very same Nos. 2, 4, 14 and 15 in the March 1892 list. Now you get 85 for 70¢. No. 2 alone has changed from 20 Canadian revenues to ten unused stamps. Enter the month beside each packet number in your inventory.')
foot()
c.save()


start('comox-herring-three-beaches','Comox-Herring-Three-Transects','Comox herring at three transects',
      ('#00605f','#e2f4ef'),['Herring Shore × BC Place Names   /   Comox Valley Project Watershed Society, 2026 guide and report.',
       'DFO Pacific herring spawn index and Canadian Sailing Directions PAC 201. BC Geographical Names Office.',
       'Contains information licensed under the Open Government Licence – Canada.'])
top('COMOX VALLEY     /     1 OF 2','Which date goes in the log?','Compare three March 2026 signs reported by Project Watershed with the earliest start dates at nearby Fisheries and Oceans Canada (DFO) locations. Keep both records on the page.')
txt(42,182,'Three transects, three nearest reference points',16,'title')
table(198,[122,145,144,70,47],[['Survey line','Sign and date','DFO location','Start','Gap¹'],
    ['Point Holmes','Wrack-line eggs, Mar 3','814   Cape Lazo','Mar 5',''],
    ['Kye Bay','Milt, Mar 3','815   Kye Bay','Mar 3',''],
    ['Little River Road','Eggs, Mar 7','1854   Little Rvr','Mar 5','']],28)
para(42,329,'¹ Subtract the DFO date from the sign date. Use a minus sign for an earlier sighting. What happens if you average the three gaps?',fs=10.7,lh=14.6,col=soft)
heading(387,1,'How close is nearby?')
para(42,412,'These are the shortest distances from each mapped line to the nearest DFO point. Does the closest point in space also give the closest date?')
for j,(label,val) in enumerate([('Point Holmes',510),('Kye Bay',528),('Little River Road',16)]):
    y=458+25*j
    txt(42,y,label,10.8,'bold')
    block(173,y-10,310,11,pale,2)
    block(173,y-10,310*val/528,11,accent,2)
    txt(565,y,f'~{val} m',11.3,'bold',accent,'right')
lines(543)
q(572,2,'Which Little River?','Which pin gives the exact survey line, Little River Bay, the community, the beach or the river mouth? What would you save instead?',2)
foot()
top('VOLUNTEER DEBRIEF     /     2 OF 2','The two days that cancel out','The average gap is zero. Only one pair of dates matches. The sites with the earliest and latest relative observations differ by four days on this scale.')
block(42,171,528,106,pale)
for i,(name,x,lab) in enumerate([('Point Holmes',129,'2 days earlier'),('Kye Bay',306,'same date'),('Little River Road',483,'2 days later')]):
    txt(x,198,name,12.2,'bold',accent,'centre')
    if i!=2:line(x,x+177,222,accent,1.2)
    fill(accent)
    c.circle(x,792-222,5,stroke=0,fill=1)
    txt(x,254,lab,12,'body',ink,'centre')
answer(317,1,'Keep a sign distinct from the start of spawn','The nearest pin, Little Rvr, is about 16 m from the survey line and has a two-day gap. The farthest, Kye Bay, matches to the day. Eggs can wash ashore. A location’s recorded start and a volunteer’s observation can describe different places or stages of the same season.')
answer(438,2,'Keep the line and its name together','The four Little River reference points are about 48 m (bay), 339 m (community), 655 m (beach) and 1,205 m (mouth) from DFO point 1854. Keep the project’s mapped line, site name, observation date and sign together. Use the code in a separate comparison field.')
box(573,'A trap for someone entering Point Holmes','The local name Point Holmes leads to Cape Lazo, DFO 814. Reversing the words gives Holmes Point at Nugent Sound, about 241 km away. Check the chart name and location before joining records.')
foot()
c.save()


start('fredericton-wilmot-polaris','Wilmot-Object-D','Object D and the North Star',
      ('#34478b','#e9eefc'),['Observatory Atlas × Sky Geometry   /   W. Brydone Jack’s October 1874 report, p. 2, UNB Archives.',
       'Wilmot United Church, Canadian Register of Historic Places. Astronomy Engine by Don Cross.',
       'Polaris data adapted from IAU Working Group on Star Names (CC BY). Directions rounded for this exercise.'])
top('FREDERICTON     /     1 OF 2','What was Object D?','In October 1874, William Brydone Jack sighted six landmarks from a stone survey pillar. His fourth target was a wooden finger on the spire of today’s Wilmot United Church.')
block(42,169,528,92,pale)
txt(56,191,'From the pillar   /   Target D',11.4,'bold',accent)
txt(56,228,'N  2°  57′  08″  W',21,'title')
txt(285,213,'2 degrees, 57 arcminutes, 8 arcseconds',11.6,'bold')
txt(285,235,'About 2.952° west of true north',11.6,'body')
heading(300,1,'Would Polaris ever appear directly above the finger?')
para(42,325,'Face north on paper, with west to your left. Mark D at 2.952°. Now use the table to plot how far west the North Star reached on each model day. Could any of the three reach D?')
line(67,547,415,ink,1.1)
for k in range(31):
    x=67+16*k
    line(x,x,415,ink,.75,415-(12 if k%5==0 else 6))
    if k%5==0:txt(x,435,'N' if k==30 else f'{3-k/10:g}° W',10.7,'bold',accent,'centre')
table(459,[154,206,168],[['Replay date (UTC)','Farthest west of north','Gap to D'],
    ['15 October 1874','1.954°',''],['15 October 1974','1.223°',''],['15 October 2026','0.896°','']],27)
q(602,2,'A century of change','Between the 1874 and 1974 replays, did the closest approach move toward the old sight line or away from it? By about how much?')
foot()
top('GUIDE’S KEY     /     2 OF 2','The closest pass still misses','The wooden hand stayed on the spire until 1974. It is now inside Wilmot. Hold its old direction fixed on this scale to compare the sky across the years.')
block(42,171,528,153,pale)
for k,year,west in [(0,1874,1.954),(1,1974,1.223),(2,2026,.896)]:
    x=547-160*west
    y=205+k*35
    line(75,547,y,light,.7)
    line(75,x,y,accent,2)
    fill(accent)
    c.circle(x,792-y,4.7,fill=1,stroke=0)
    txt(x+12,y+4,str(year),11,'bold',ink)
    txt(85,y-7,f'{2.952-west:.3f}°',10.6,'bold',ink)
line(75,75,200,accent,1.5,292)
txt(75,310,'D',11.1,'bold',accent,'centre')
txt(544,310,'True north',11.1,'bold',accent,'right')
answer(361,1,'About one degree short in 1874','Use the rounded figures on page 1. Even at its western limit, Polaris was about 0.998° east of the finger’s direction. The gap on the 1974 scale is 1.729°. That is about 0.73° farther away. The modern comparison gives 2.056°.')
answer(472,2,'Why the gap changes','Earth’s rotation makes Polaris trace a small daily circle. Over the centuries, the direction of Earth’s axis also changes. During these years Polaris moved closer to the north celestial pole, narrowing its daily path.')
box(585,'An indoor question for visitors','The model replays October 15 at a rounded observatory location, including daylight. Jack recorded a landmark bearing. The idea of lining up Polaris with the hand is our question. What else could a surveyor use a known direction for?')
foot()
c.save()


start('healey-falls-lock-map','Healey-Falls-Map-Table','The Healey Falls map table',
      ('#235b3e','#e5f2e9'),['Map Editions × Lock Profile   /   Map detail from Canada, Department of National Defence, Campbellford,',
       'Ontario, 031C05, 1:63,360, surveyed 1931, published 1933. Via OCUL Historical Topographic Map',
       'Digitization Project. Parks Canada, Trent–Severn Waterway Data Chart and station pages.'])
top('CAMPBELLFORD     /     1 OF 2','Three locks, two faded numbers','Follow the dashed canal route upstream from Dorrie Pt. at lower right. Look for two faint red numbers printed on the water. How high would a boat climb between them?')
image_path=notes/'healey-falls-lock-map'/'healey-1933.jpg'
c.drawImage(str(image_path),42,792-422,528,259)
para(42,442,'1933 sheet detail, enlarged. Read 527 beside Dorrie Pt. and 603 near McCann. Heights are in feet.',fs=10.6,col=soft)
q(483,1,'Mark the flight','Circle Lock 15. Put a box around Locks 16 and 17. Subtract the two water heights to find the rise between the ends of this stretch.')
q(578,2,'Check the units on the station page','The Lock 16/17 station page displays “8.2 m (54 ft)”. Could those be two units for the same rise? Use 1 metre = 3.28084 feet. Estimate what remains after Lock 15 adds about 22 feet.')
txt(42,679,'A map-reading exercise only. Water levels vary. Use current official sources for navigation.',10,'bold',accent)
foot()
top('WALK LEADER’S KEY     /     2 OF 2','Count the whole flight','From 527 to 603 feet, the map gives a 76-foot difference. Add the chart lifts for Lock 15 and the flight above it. How close can you get?')
block(42,167,528,116,pale)
for a,b,y in [(63,203,254),(203,353,230),(353,548,189)]:
    line(a,b,y,accent,2.8)
line(203,203,254,accent,2.8,230)
line(353,353,230,accent,2.8,189)
txt(64,244,'Lower reach',11,'bold',ink)
txt(218,218,'15    /    +6.6 m',12,'bold',accent)
txt(373,212,'16 + 17    /    +16.5 m',12,'bold',accent)
txt(373,246,'Two chambers together',10.6,'body',soft)
txt(42,305,'Schematic of the chart lifts, grouped by station. Distances along the canal are compressed.',10.6,'body',soft)
answer(344,1,'Where the 54 feet belong','The waterway chart gives 6.6 + 16.5 = 23.1 m, or about 75.8 ft. The difference on the old sheet agrees to the nearest foot. The station page’s 8.2 m converts to about 27 ft. Its 54 ft fits the whole flight. The chart alone cannot tell us how the lift was divided on a particular trip.')
answer(458,2,'A second date is easy to misread','The 1941 sheet repeats 527 and 603. Look in the map margin for the survey year. Both sheets use the 1931 survey, so this comparison cannot establish eight years of stable levels.')
box(582,'A second puzzle for a walk near Ranney Gorge','Ranney Falls (11/12) rises 14.6 m. Can the next two single locks match it? Campbellford (13) adds 7.0 m and Crowe Bay (14) adds 7.6 m. Together they do, right down to the chart’s 48 feet.')
foot()
c.save()


start('fredericton-flippins-trackball','Flippins-Trackball-Challenge','The Flippins trackball challenge',
      ('#753576','#f4e9f6'),['Arcade Chronicle × Pinball Years   /   Flippins Bar Arcade, Fredericton. Games list checked 21 Dec 2026.',
       'MAME 0.278. Atari manuals TM-182, sixth printing, p. 33, and TM-217, first printing, p. 3-10.',
       'Independent activity. Years are catalogue labels. The floor lineup and fitted parts can change.'])
top('FREDERICTON     /     1 OF 2','Find the missing year at Flippins','A two-team game for the wait between turns. Six pinball titles from the games list leave one year blank. One of the two Atari games below can fill it. No coins or cabinet access needed.')
table(172,[81,447],[['Year','Pinball titles on the list'],
    ['1980','Black Knight   /   Hotdoggin’'],
    ['1981','Black Hole   /   Eight Ball Deluxe   /   Flash Gordon'],
    ['1982',''],
    ['1983','Centaur II']],26)
heading(337,1,'Centipede or Millipede?')
para(42,362,'Choose the Atari title that belongs in 1982. Give your team one point for the year and another if you can name the game with the DDT targets.')
lines(405)
heading(448,2,'Three labels fell out of the parts book')
para(42,473,'For each loose label, mark the Centipede Mini, the Millipede Midi or both. One point per row. Compare answers with the manual entries on the reverse.')
table(513,[193,101,109,125],[['Label','Mini only','Midi only','Both'],
    ['Bearing   035937-01','','',''],['Ball   038043-01','','',''],['Roller shaft   035931-01','','','']],28)
txt(42,658,'Tie-breaker',11.7,'bold',accent)
txt(132,658,'How many different years appear among all eight games?',11.5)
line(468,570,660)
foot()
top('HOST CARD     /     2 OF 2','One number in both manuals','Millipede fills 1982 and has the DDT targets. Centipede carries the 1980 label. Adding the two video games to the six pinball titles gives four years, 1980 through 1983.')
table(176,[187,166,175],[['Manual entry','Centipede   /   Mini','Millipede   /   Midi'],
    ['Bearing (six each)','035937-01','035937-01'],['Ball','035936-01','038043-01'],
    ['Roller shaft','035931-01','038041-01'],['Encoder wheel','035938-01','035938-01'],
    ['Coupler board assembly','A035220-02','A035220-02'],['Optical coupler','030369-01','139002-001']],26)
answer(397,1,'Score the parts round','Both, Midi only, Mini only. The two lists share nine of their 15 distinct part numbers apiece. Even the coupler board assembly number agrees, while the listed optical coupler differs. The manuals describe original configurations. Leave the machines closed.')
answer(515,2,'Play a second round with all eight titles','Call out two titles and ask which is older. Skip ties. There are 28 possible pairs, three tied pairs from 1980 and three from 1981. That leaves 22 questions with a single winner.')
box(600,'A ready-made quiz deck','The linked article includes an eight-game CSV for Pinball Years. Choose “Use my CSV” to load it and play “Which came first?” Ten of the 22 playable pairs put video against pinball.')
foot()
c.save()
