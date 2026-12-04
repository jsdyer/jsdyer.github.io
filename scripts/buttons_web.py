"""Small web buttons. Each links to the whole collection."""
from math import cos, pi, sin
from PIL import Image, ImageDraw
import button_art as b

DESIGNS = {
    'send-curiosity': ("", 'Send a little curiosity', [1700] + [120]*11),
    'canadian-pixels': ("", 'Canadian pixels', []),
    'old-web': ("", 'I miss the old web', [1900, 350, 350, 350]),
    'open-web': ("", 'Love the open web', [180]*16),
    'dial-by-choice': ("", 'Dial-up by choice', [1600, 270, 270, 270]),
    'free-to-explore': ("", 'Free to explore', []),
    'night-owl': ("", 'Best viewed at 3 AM', [2000, 160, 180, 160]),
    'bookworms': ("", 'Data for bookworms', []),
    'bunny': ("", 'Hop into CoolCode.ca', [1600] + [160]*11),
    'handmade': ("", 'Handmade HTML', []),
    'coast-to-coast': ("", 'Coast to coast · CoolCode.ca', []),
    'stay-curious': ("", 'Stay curious', []),
}


def draw(slug, i=0):
    ink, cream, white = b.INK, '#fff5d7', b.WHITE
    gold, red, teal = '#ffcf55', '#c01e37', '#075951'
    im = Image.new('RGB', b.xy(88,31), ink)
    d = ImageDraw.Draw(im)
    t = 2*pi*i/max(1,len(DESIGNS[slug][2]))

    def box(c, *p):
        d.rectangle(b.xy(*p), c)

    def circle(c, x, y, r):
        d.ellipse(b.xy(x-r,y-r,x+r,y+r), c)

    def poly(c, *p):
        d.polygon(b.xy(*p), c)

    def line(c, w, *p):
        d.line(b.xy(*p), c, width=round(w*b.S), joint='curve')

    def word(s, x, y, w, h, c, face='Sans-Bold'):
        mask = b.glyphs(s,face,w,h)
        left, top = round(x*b.S-mask.width/2), round(y*b.S-mask.height/2)
        im.paste(c, (left,top,left+mask.width,top+mask.height), mask)

    if slug == 'send-curiosity':
        box('#792543',0,0,88,31)
        poly(gold,3,15,15,6,27,15,27,27,3,27)
        y = 3 + 5*(1-cos(t))
        box(cream,6,y,24,22)
        word('?',15,y+6,9,10,red,'Serif-Bold')
        poly('#f99174',3,15,15,22,27,15,27,27,3,27)
        poly(gold,3,27,15,19,27,27)
        word('Send a little',58,8,52,8,cream)
        word('curiosity',58,21,53,13,gold,'Serif-BoldItalic')
    elif slug == 'canadian-pixels':
        box(cream,0,0,88,31)
        for y,row in enumerate(('.....#.....','....###....','...#####...','.#..###..#.','###########',
                                '.#########.','...#####...','..#######..','.....#.....','.....#.....')):
            for x,pixel in enumerate(row):
                if pixel == '#':
                    box(red,4+2*x,5+2*y,5.85+2*x,6.85+2*y)
        word('CANADIAN',58,9,52,8,red)
        word('PIXELS',58,21,49,11,ink,'Mono-Bold')
    elif slug == 'old-web':
        box('#c1c1bc',0,0,88,31)
        line(white,1,1,29,1,1,87,1)
        line('#555555',1,87,1,87,30,1,30)
        for j in range(4-i):
            x,y = 10-2*j,4+3*j
            box(ink,x,y,x+17,y+14)
            box(white,x+1,y+1,x+16,y+13)
            box('#211279',x+1,y+1,x+16,y+5)
            box(white,x+13,y+2,x+15,y+4)
        word('I miss the',57,8,52,8,ink)
        word('old web',57,20,52,10,'#211279')
    elif slug == 'open-web':
        mint = '#95ffda'
        circle(mint,15,15,12)
        circle(ink,15,15,10.6)
        for j in range(4):
            a = pi*(j/4+i/64)
            points = [(15+11*sin((a % pi)-pi/2)*sin(k*pi/24),15+11*cos(k*pi/24)) for k in range(25)]
            line(mint,1,*[v for p in points for v in p])
        for y in (10,15,20):
            line(mint,1,5,y,25,y)
        word('LOVE THE',58,8,45,7,white)
        word('open web',58,21,54,12,mint)
    elif slug == 'dial-by-choice':
        box('#221942',0,0,88,31)
        box('#d9d1bb',4,12,28,24)
        box('#443b60',6,14,26,21)
        for j in range(4):
            circle('#86ff88' if j <= 3-i else '#716987',9+4*j,17,1.1)
        line('#d9d1bb',1.5,9,12,9,6,13,6,13,9,17,9,17,6,21,6,21,9,25,9)
        word('Dial-up',58,10,48,12,gold)
        word('BY CHOICE',58,23,51,7,white)
    elif slug == 'free-to-explore':
        box(teal,0,0,88,31)
        circle(gold,12,10,6)
        poly('#7eb8a0',0,26,9,14,13,19,21,7,34,26,34,31,0,31)
        poly(cream,16,14.5,21,7,26,14.5,21,12.7)
        poly('#06393c',0,20,11,24,22,17,36,24,36,31,0,31)
        poly(cream,11,31,21,23,17,22,22,20,20,22,24,23,17,31)
        word('FREE TO',60,8,43,7,cream)
        word('explore',60,21,50,13,gold,'Serif-BoldItalic')
    elif slug == 'night-owl':
        box('#221649',0,0,88,31)
        poly('#bca3f7',5,4,15,10,25,4,25,19,21,26,9,26,5,19)
        for x in (11,19):
            circle(cream,x,15,4.5)
            if i == 2:
                line(ink,1.5,x-3,15,x+3,15)
            else:
                circle(ink,x+(i==1)-(i==3),15,2.4)
        poly(gold,13,19,17,19,15,22)
        word('Best viewed at',57,8,54,7,cream)
        word('3 AM',57,21,40,12,gold,'Mono-Bold')
    elif slug == 'bookworms':
        box(cream,0,0,88,31)
        box('#254b72',5,5,26,26)
        box(white,8,21,26,24)
        poly(red,16,2,23,2,23,19,19.5,16,16,19)
        word('Data for',58,9,43,9,ink,'Serif-Bold')
        word('bookworms',58,21,54,9,red,'Serif-Bold')
    elif slug == 'bunny':
        box('#40245b',0,0,88,31)
        d.ellipse(b.xy(2,18,30,28),fill=ink,outline=gold,width=10)
        y = 13 + 4*(1-cos(t))
        for x in (12,20):
            d.ellipse(b.xy(x-2,y-10,x+2,y+2),fill=cream)
            line('#e69590',1,x,y-8,x,y-2)
        circle(cream,16,y+4,6.5)
        for x in (13,19):
            circle(ink,x,y+3,1)
        poly(red,14,y+5,18,y+5,16,y+7)
        box('#40245b',8,24,24,31)
        line(gold,1,5,26,11,27.8,21,27.8,27,26)
        word('Hop into',59,8,45,8,cream)
        word('CoolCode.ca',59,21,53,9,gold)
    elif slug == 'handmade':
        box('#ffb594',0,0,88,31)
        word('</>',17,15,26,15,ink,'Mono-Bold')
        word('Handmade',59,8,51,8,ink,'Serif-BoldItalic')
        word('HTML',59,21,46,12,ink,'Mono-Bold')
    elif slug == 'coast-to-coast':
        box('#124461',0,0,88,31)
        for y in (17,21,25,29):
            line('#67c6cf',1.2,*[v for x in range(32) for v in (x,y+sin(x*.6))])
        circle('#124461',15,14,12)
        im.paste(cream,b.xy(5,4,25,24),b.maple().resize(b.xy(20,20)))
        word('COAST TO COAST',59,8,52,6.5,cream)
        word('CoolCode.ca',59,20,52,9,white)
    elif slug == 'stay-curious':
        box(gold,0,0,88,31)
        for x,y,r in ((5,7,2),(24,24,3),(5,25,2),(27,6,2)):
            line(ink,1,x-r,y,x+r,y)
            line(ink,1,x,y-r,x,y+r)
        word('?',15,13,15,20,ink,'Serif-BoldItalic')
        word('STAY',57,8,36,7,ink)
        word('curious',57,20,53,13,ink,'Serif-BoldItalic')
    else:
        raise KeyError(slug)
    return im
