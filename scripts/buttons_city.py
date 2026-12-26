"""Original neighbourhood, travel, food and archive illustrations for the button wall."""
from math import cos, pi, sin

from PIL import Image, ImageDraw
import button_art as b

DESIGNS = {
    'halifaxtimelens': ('halifaxtimelens', 'Halifax Time Lens', [160] * 20),
    'donairafterdark': ('donairafterdark', 'Donair After Dark', [2200, 130, 130, 130, 130, 130, 130]),
    'oldnews-oddities': ('headlinevault/oldnews-oddities', 'Old News Oddities', [190] * 16),
    'postmarkplaces': ('postmarkplaces', 'Postmark Places', []),
    'railcrossings': ('railcrossings', 'Rail Crossings', [700, 700]),
    'bikecounts': ('bikecounts', 'Bike Counts', [140] * 10),
    'shopfrontdiary': ('shopfrontdiary', 'Shopfront Diary', [1900, 430, 1400, 430]),
    'publicartatlas': ('publicartatlas', 'Public Art Atlas', []),
    'pantryprices': ('pantryprices', 'Pantry Prices', []),
    'museumatlas': ('museumatlas', 'Museum Atlas', []),
    'screenplaces': ('screenplaces', 'Screen Places', [1900, 120, 110, 370, 110, 120]),
    'streetnamesakes': ('streetnamesakes', 'Street Namesakes', []),
}


def draw(slug, i=0):
    im = Image.new('RGB', b.xy(88, 31), b.WHITE)
    d = ImageDraw.Draw(im)
    angle = 2*pi*i/max(1, len(DESIGNS[slug][2]))
    white, ink = b.WHITE, b.INK
    serif, italic = 'Serif-Bold', 'Serif-BoldItalic'

    def rect(x,y,r,h,c):
        d.rectangle(b.xy(x,y,r,h), fill=c)

    def circle(x,y,r,c):
        d.ellipse(b.xy(x-r,y-r,x+r,y+r), fill=c)

    def poly(c,*points):
        d.polygon(b.xy(*points), fill=c)

    def line(c,w,*points):
        d.line(b.xy(*points), fill=c, width=round(w*b.S), joint='curve')

    def words(s,x,y,w,h,c,face='Sans-Bold'):
        mask = b.glyphs(s,face,w,h)
        im.paste(c, (round(x*b.S-mask.width/2), round(y*b.S-mask.height/2),
                     round(x*b.S-mask.width/2)+mask.width, round(y*b.S-mask.height/2)+mask.height), mask)

    if slug == 'halifaxtimelens':
        # The round lens reveals the colour layer of the same schematic street grid.
        def streets(land,water,road):
            rect(0,0,34,31,land)
            poly(water,0,24,11,19,10,16,13,14,15,17,20,14,18,11,22,9,23,12,35,5,35,31,0,31)
            for y in (6,12,18):
                line(road,1,0,y,32,y-16)
            for x in (-5,2,9,16,23):
                line(road,.9,x,0,x+(20-.47*x)*.5,20-.47*x)
        streets('#bca783','#716a60','#f6eed7')
        sepia = im.copy()
        streets('#6bae87','#007484','#fff3c4')
        x,y = 14+4*sin(angle),13-2*sin(angle)
        mask = Image.new('L',im.size)
        ImageDraw.Draw(mask).ellipse(b.xy(x-9,y-9,x+9,y+9),fill=255)
        im.paste(sepia,(0,0),Image.eval(mask,lambda z:255-z))
        line(ink,4,x+6,y+6,x+14,y+14)
        d.ellipse(b.xy(x-9,y-9,x+9,y+9),outline=ink,width=2*b.S)
        rect(34,0,88,31,'#10323a')
        words('Halifax',60.5,10,48,13,'#fff6d4',serif)
        words('TIME LENS',61,23,46,7.5,'#9de6d2')

    elif slug == 'donairafterdark':
        rect(0,0,88,31,'#211034')
        # Toasted pita, sliced meat, diced tomatoes, onions and sauce.
        poly('#eda844',4,12,9,6,21,5,28,11,19,28,10,29)
        poly('#fff0bc',5,12,9,7,20,6,26,11,18,23,10,23)
        for x,y in ((9,12),(15,9),(20,10),(23,13),(12,16),(17,14)):
            circle(x,y,3.1,'#843421')
            line('#db7d42',1,x-2,y+1,x+2,y-1)
        for x,y in ((10,10),(18,7),(21,14),(13,15)):
            rect(x-1.6,y-1.5,x+1.6,y+1.5,'#ff4030')
        line('#fffbe0',1.7,7,14,13,10,13,13,19,9,18,13,24,11)
        poly('#e29743',4,12,20,22,18,28,10,29)
        poly('#ffd781',27,12,10,21,11,29,18,28)
        poly('#b5c6dc',8,19,16,23,23,19,18,29,11,30)
        poly('#f0f8ff',8,19,18,26,11,30)
        words('DONAIR',57,10,49,11,'#ff6699','Sans-BoldItalic')
        words('After Dark',57,22,49,11,'#ffde77',italic)
        r = [1.3,2.4,3.5,4,3.5,2.4,1.8][i]
        poly('#fff8b7',5,5-r,5.6,4.4,5+r,5,5.6,5.6,5,5+r,4.4,5.6,5-r,5,4.4,4.4)

    elif slug == 'oldnews-oddities':
        rect(0,0,88,31,'#fff6dc')
        rect(3,3,29,28,'#dfcfab')
        rect(4,4,28,27,'#fdf9e9')
        for y in range(7,26,3):
            for x in (6,17):
                line('#726451',1,x,y,x+8,y)
        x,y = 14+3*sin(angle),13+1.3*cos(angle)
        line(ink,4,x+5,y+6,x+12,y+13)
        circle(x,y,9,ink)
        circle(x,y,7.3,'#fffdf4')
        words('?',x,y,9,11,'#992519',serif)
        words('Old News',58,9,52,10,ink,serif)
        line('#b49d77',.6,32,15.5,84,15.5)
        words('Oddities',57,22.5,51,11,'#992519',italic)

    elif slug == 'postmarkplaces':
        rect(0,0,88,31,'#f9f4d8')
        for x in range(-6,95,12):
            for y in (0,28):
                for j,c in ((0,'#bb302d'),(6,'#235780')):
                    poly(c,x+j,y,x+j+3,y,x+j+1,y+3,x+j-2,y+3)
        for y in (11,15,19):
            line('#235780',.8,16,y,21,y-1,26,y+1,31,y)
        for r in (10.5,8.6):
            d.ellipse(b.xy(14-r,15.5-r,14+r,15.5+r),outline='#af2b29',width=8)
        rect(4,11,23,20,'#f9f4d8')
        words('1874',14,15.5,18,7,'#af2b29',serif)
        words('Postmark',59,10,50,9,'#173b60',serif)
        words('Places',58,21,48,9,'#a62d30',italic)

    elif slug == 'railcrossings':
        rect(0,0,88,31,'#ffe154')
        rect(14,6,17,31,'#575959')
        for a,h in ((4,14),(14,4)):
            line(ink,5,6,a,25,h)
            line(white,3,6,a,25,h)
        line(ink,3,5,21,26,21)
        for j,x in enumerate((9,22)):
            circle(x,21,5.8,ink)
            circle(x,21,3.8,'#ff3330' if j==i else '#64242a')
            if j==i:
                circle(x-.8,20,1.2,'#ffe6a9')
        words('RAIL',59,9.5,45,12,ink,'Sans-BoldItalic')
        words('CROSSINGS',59,22.5,51,8,ink)

    elif slug == 'bikecounts':
        rect(0,0,88,31,'#053b4f')
        poly('#00696b',0,0,42,0,33,31,0,31)
        lime = '#dafe65'
        for x in (10,29):
            circle(x,20,7.6,white)
            circle(x,20,6.2,'#053143')
            for j in range(6):
                a = angle/6+j*pi/3
                line('#7dabb2',.65,x,20,x+6*cos(a),20+6*sin(a))
        line(lime,1.6,10,20,18,20,25,11,15,11,10,20)
        line(lime,1.6,18,20,14,7)
        line(lime,1.6,29,20,23,5,28,5)
        line(white,2,11,7,17,7)
        words('Bike',62,9,38,12,lime,'Sans-BoldItalic')
        words('Counts',62,22,43,10,white,'Sans-BoldItalic')

    elif slug == 'shopfrontdiary':
        rect(0,0,88,31,'#133c36')
        for x in range(0,89,8):
            c = '#e65f51' if x%16 else '#fff0c2'
            rect(x,0,x+8,3,c)
            d.pieslice(b.xy(x,-1,x+8,7),0,180,fill=c)
        for j,x in enumerate((4,71)):
            rect(x,11,x+13,28,'#d9b878')
            lit = j < [2,1,0,1][i]
            rect(x+1,12,x+12,27,'#ffdd7b' if lit else '#18554f')
            line('#d9b878',1,x+6.5,12,x+6.5,27)
            line('#d9b878',1,x,17,x+13,17)
        words('Shopfront',44,13.5,48,10,white,serif)
        words('Diary',44,24,37,10,'#ffde8b',italic)

    elif slug == 'publicartatlas':
        rect(0,0,88,31,'#fff5dd')
        circle(15,12,13,'#ff563c')
        poly('#20215c',1,31,25,5,25,31)
        circle(26,21,8,'#258ec1')
        poly('#ffcb26',5,23,16,8,19,25)
        rect(4,14,7,29,ink)
        words('PUBLIC',60,9.5,47,10,ink)
        words('Art Atlas',60,22,48,11,'#252266',italic)

    elif slug == 'pantryprices':
        rect(0,0,88,31,'#ffe7b9')
        for x in range(0,90,6):
            rect(x,26,x+3,31,'#ed9f83')
            rect(x,27,x+3,29,'#c55553')
        rect(5,8,18,25,'#922a43')
        rect(6,13,17,21,'#fff3cd')
        circle(11.5,17,2.6,'#df3047')
        line('#166645',1,11,15,13,13)
        rect(4,5,19,9,'#26837c')
        circle(22,19,7.5,'#be6629')
        circle(27,20,6.5,'#e1923b')
        for x in (18,22,26):
            line('#fff0ae',1.7,x,18,x+2,14.5)
        words('Pantry',60,10,47,13,'#692131',serif)
        words('PRICES',60,22,42,8,'#145448')

    elif slug == 'museumatlas':
        rect(0,0,88,31,'#142846')
        gold = '#edc686'
        poly(gold,3,10,17,2,31,10)
        poly('#142846',10,8.4,17,4.5,24,8.4)
        for x in (7,13,19,25):
            rect(x,12,x+2.4,24,gold)
            rect(x-.7,11,x+3,13,gold)
        rect(5,24,29,25,gold)
        rect(3,26,31,27.5,gold)
        words('Museum',59,10,50,11,white,serif)
        words('A T L A S',59,22,46,8,gold,serif)

    elif slug == 'screenplaces':
        rect(0,0,88,31,'#ef7063')
        rect(4,14,32,28,ink)
        line(white,.75,7,21,29,21)
        line(white,.75,7,24,21,24)
        # Hinge the striping and the clapper together.
        a = -[.34,.23,.12,0,.12,.23][i]
        def hinge(*coords):
            return [v for x,y in zip(coords[::2],coords[1::2])
                    for v in (4+x*cos(a)-y*sin(a),14+x*sin(a)+y*cos(a))]
        poly(ink,*hinge(0,-3,28,-3,28,0,0,0))
        for x in (4,11,18,25):
            poly(white,*hinge(x,-3,x+3,-3,x+1,0,x-2,0))
            poly(white,x,15,x+3,15,x+5,18,x+2,18)
        circle(5.5,14,1,'#ef7063')
        words('Screen',59,10,48,11,ink,'Sans-BoldItalic')
        words('PLACES',59,22,46,9,ink)

    elif slug == 'streetnamesakes':
        rect(0,0,88,31,'#174784')
        d.rounded_rectangle(b.xy(2.4,2.4,85.6,28.6),radius=3*b.S,outline=white,width=9)
        words('RUE',16,11,18,7,white)
        line(white,1.6,7,20,25,20)
        poly(white,19,16,26,20,19,24)
        words('Street',55,10,49,10,white)
        words('Namesakes',55,21.5,52,9,white)

    else:
        raise KeyError(slug)
    return im
