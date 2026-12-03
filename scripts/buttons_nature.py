"""Nature and independent web illustrations for the CoolCode button wall."""
from math import cos, sin, pi, exp
from PIL import Image, ImageDraw

DESIGNS = {
    'salmonlines': ('salmonlines', 'Salmon Lines · Explore Pacific salmon returns', [160]*18),
    'parkvisits': ('parkvisits', 'Park Visits · Compare visitor counts', []),
    'lakeprofiles': ('lakeprofiles', 'Lake Profiles · Dive below the surface', [180]*16),
    'fossilneighbours': ('fossilneighbours', 'Fossil Neighbours · Find fossils near you', []),
    'quakeecho': ('quakeecho', 'Quake Echo · Explore earthquake history', [110]*22),
    'plantatlas': ('plantatlas', 'Plant Atlas · Explore Canadian plants', []),
    'rabbit-hole': ('', 'Down the rabbit hole', [1800, 140, 160, 900, 180, 160]),
    'bookmarks': ('', 'Worth a bookmark', []),
    'open-tabs': ('', 'Just one more tab', [1000, 450, 450, 1100]),
    'slow-surf': ('', 'Take the scenic route', []),
    'sources': ('', 'Check the source', [180]*16),
    'click-here': ('', 'Click here for CoolCode.ca', [1600, 170, 160, 170, 260]),
}


def draw(slug, i=0):
    import button_art as b
    xy, ink, white = b.xy, b.INK, b.WHITE
    im = Image.new('RGB', xy(88, 31), white)
    d = ImageDraw.Draw(im)
    t = 2*pi*i/max(1, len(DESIGNS[slug][2]))

    def words(label, x, y, w, h, colour=white, face='Sans-Bold'):
        mask = b.glyphs(label, face, w, h)
        x, y = round(x*b.S-mask.width/2), round(y*b.S-mask.height/2)
        im.paste(colour, (x, y, x+mask.width, y+mask.height), mask)

    def box(c, *p):
        d.rectangle(xy(*p), c)

    def dot(c, x, y, rx, ry=None):
        ry = rx if ry is None else ry
        d.ellipse(xy(x-rx, y-ry, x+rx, y+ry), c)

    def poly(c, *p):
        d.polygon(xy(*p), c)

    def line(c, width, *p):
        d.line(xy(*p), c, width=round(width*b.S), joint='curve')

    def gradient(a, z):
        for j in range(im.height):
            d.line((0, j, im.width, j), b.mix(a, z, j/im.height))

    def wave(c, y, a, f, phase):
        poly(c, 0, 31, *(v for j in range(177) for v in (j/2, y+a*sin(j*f+phase))), 88, 31)

    if slug == 'salmonlines':
        gradient('#104856', '#002d3c')
        for n in range(3):
            y = 23+n*2.6
            line('#318690', .7, *(v for j in range(65) for v in (j/2, y+1.4*sin(j*.17-t+n))))
        y = 14+sin(t)
        # Sockeye in spawning colours, with a hooked green head and forked tail.
        tail = y+2*sin(2*t)
        poly('#ffa58c', 9, y, 2, tail-5, 3.2, tail, 2, tail+5)
        poly('#ff8066', 13, y-3, 13, y-8, 19, y-4)
        dot('#ff8066', 17, y, 10.5, 5)
        poly('#ff8066', 5, tail, 14, y-4.5, 14, y+4.5)
        poly('#ffbe8d', 14, y+3, 11, y+7, 18, y+4)
        dot('#b5d9a1', 25, y, 4.6, 3.75)
        poly('#b5d9a1', 25, y-3.6, 31, y+.2, 25, y+3.5)
        dot(ink, 26, y-1, .9)
        line(ink, .65, 27.5, y+1.3, 30, y+.8)
        for x in (13, 16, 19):
            dot('#763e45', x, y-2+sin(x), .55)
        words('Salmon', 59, 9, 51, 11, white, 'Serif-BoldItalic')
        words('L I N E S', 59, 22, 47, 8, '#ffb395')
    elif slug == 'parkvisits':
        gradient('#ffca82', '#fff6c8')
        dot('#fff7c8', 66, 9, 6.5)
        poly('#bc6344', 0, 19, 24, 7, 34, 13, 47, 3, 69, 18, 88, 8, 88, 31, 0, 31)
        poly('#fff6d2', 38, 10, 47, 3, 57, 10, 48, 7, 47, 9, 45, 7)
        poly('#477669', 0, 7, 38, 16, 57, 11, 88, 17, 88, 31, 0, 31)
        pine = '#103c32'
        box(pine, 0, 16, 88, 31)
        for x, h in ((1, 14), (6, 11), (10, 6), (16, 4), (72, 4), (78, 9), (84, 15), (88, 13)):
            for j in range(3):
                y = 17-h+j*h/4
                r = (j+2)*h/14
                poly(pine, x-r, y+h*.5, x, y, x+r, y+h*.5)
        words('Park Visits', 44, 22, 65, 11, '#fff3cc', 'Serif-Bold')
    elif slug == 'lakeprofiles':
        gradient('#0a8faa', '#031c48')
        wave('#b4f7ed', 3, 1, .18, t)
        # The pale strip above the moving waterline reflects the sky.
        wave('#08758e', 4.6, 1, .18, t)
        for j in range(6*b.S, im.height):
            d.line((0, j, im.width, j), b.mix('#08758e', '#031c48', (j-6*b.S)/(25*b.S)))
        line('#caefee', 1, 5, 5, 5, 28)
        for j in range(9):
            line('#caefee', .8, 5, 6+2.6*j, 10 if j%4 == 0 else 7.5, 6+2.6*j)
        for j in range(7):
            y = 30-((i*1.5+j*3.4)%24)
            x = 20+4*sin(j*3+t)
            r = .75+(j%3)*.65
            d.ellipse(xy(x-r, y-r, x+r, y+r), outline='#86f1ed', width=7)
        words('Lake', 57, 11, 48, 9)
        words('Profiles', 57, 22.5, 53, 10, '#b4f7ed', 'Serif-BoldItalic')
    elif slug == 'fossilneighbours':
        gradient('#fff1cd', '#dfb97c')
        brown = '#4b301b'
        # A ribbed ammonite, with chambers widening along the outer whorl.
        def point(a, dr=0):
            r = 1.25*exp(.18*a)+dr
            return 13+r*cos(a), 13+r*sin(a)
        for j in range(241):
            a = 13.65*j/240
            x, y = point(a)
            dot(brown, x, y, .47+.28*1.25*exp(.18*a))
        for j in range(66):
            a = 13.6*j/65
            r = .27*1.25*exp(.18*a)
            line('#f7d39a', .46, *point(a, -r), *point(a-.05), *point(a, r))
        words('Fossil', 58, 9, 49, 12, brown, 'Serif-BoldItalic')
        words('Neighbours', 59, 22, 53, 10, brown)
    elif slug == 'quakeecho':
        box('#121e2c', 0, 0, 88, 31)
        for x in range(4, 88, 6):
            line('#27445a', .5, x, 17, x, 31)
        for y in (19, 23, 27):
            line('#27445a', .5, 0, y, 88, y)
        points = []
        for j in range(441):
            x = j/5
            u = (x-35+4*i+44)%88-44
            y = 23+6.2*exp(-abs(u)/9)*(sin(2.1*u)+.32*sin(4.5*u))
            points.extend((x, y))
        line('#6bf1c7', 1, *points)
        words('QUAKE', 24, 9, 40, 10)
        words('Echo', 66, 9, 35, 12, '#ffae72', 'Serif-BoldItalic')
    elif slug == 'plantatlas':
        box('#faf1d7', 0, 0, 88, 31)
        green = '#16472f'
        line(green, 1.4, 13, 31, 15, 16, 14, 10)
        for side, y in ((-1, 24), (1, 28)):
            poly('#438255', 14, y, 14+side*7, y-1, 14+side*12, y-9, 14+side*4, y-7)
            line(green, .65, 14, y, 14+side*9, y-6)
        for j in range(8):
            a = j*pi/4
            dot('#bb2852' if j%2 else '#e34e68', 14+5*cos(a), 10+5*sin(a), 3.6)
        dot('#f9b82c', 14, 10, 3.7)
        dot('#754325', 14, 10, 1.5)
        words('Plant', 57, 9, 50, 12, green, 'Serif-BoldItalic')
        words('A T L A S', 57, 22, 49, 8, green)
    elif slug == 'rabbit-hole':
        gradient('#482a73', '#21143d')
        y = [14, 18, 23, 26, 22, 18][i]
        dot('#bc96db', 17, 24, 14, 4)
        dot('#140b26', 17, 24, 12, 3)
        for x in (13, 21):
            dot(white, x, y-4, 2.9, 8)
            dot('#e8a4b8', x, y-4, 1.2, 5.8)
        dot(white, 17, y+4, 8, 7.5)
        for x in (14, 20):
            dot(ink, x, y+3, .94)
        poly('#ce5476', 15.4, y+5, 18.6, y+5, 17, y+6.7)
        box('#251640', 6, 26, 28, 31)
        d.arc(xy(3, 20, 31, 28), 0, 180, fill='#bc96db', width=10)
        words('Down the', 59, 8, 47, 9)
        words('rabbit hole', 59, 21, 53, 12, '#ffdb82', 'Serif-BoldItalic')
    elif slug == 'bookmarks':
        box('#f5e5c0', 0, 0, 88, 31)
        for y in (3, 28):
            line('#956538', .7, 2, y, 86, y)
        poly('#82203f', 6, 0, 22, 0, 22, 27, 14, 21, 6, 27)
        poly('#ffd577', *(v for j in range(10) for v in
             (14+(6 if j%2 == 0 else 2.6)*sin(j*pi/5), 11-(6 if j%2 == 0 else 2.6)*cos(j*pi/5))))
        words('Worth a', 54, 9, 51, 8, ink, 'Serif-Italic')
        words('bookmark', 54, 20, 59, 10, '#711831', 'Serif-Bold')
    elif slug == 'open-tabs':
        box('#d0e6ff', 0, 0, 88, 31)
        for j in range(i+1):
            x, y = 2+j*3, 3+j*3
            d.rounded_rectangle(xy(x, y, x+19, y+15), radius=16, fill=white, outline=ink, width=10)
            box(['#2559b8', '#047f85', '#a83364', '#5443af'][j], x+1, y+1, x+18, y+5)
            line(ink, 1.5, x+6, y+10, x+13, y+10)
            line(ink, 1.5, x+9.5, y+7, x+9.5, y+13)
        words('Just one', 59, 8, 48, 9, ink)
        words('more tab', 59, 21, 51, 11, '#194495', 'Sans-BoldItalic')
    elif slug == 'slow-surf':
        box('#fcdf74', 0, 0, 88, 31)
        line('#725226', .9, 3, 26, 32, 26)
        poly('#155744', 2, 25, 22, 19, 24, 13, 29, 13, 28, 23, 24, 25)
        dot('#155744', 26.5, 14, 3.4)
        for x in (24, 29):
            line('#155744', 1.2, 26, 14, x, 8)
            dot('#155744', x, 8, 1.6)
            dot(white, x+.3, 7.8, .65)
        dot('#903923', 14, 16, 8.7)
        line('#ffbd62', 1.5, *(v for j in range(90) for v in
             (14+j*.075*cos(j*.12), 16+j*.075*sin(j*.12))))
        words('Take the', 59, 8, 50, 9, ink)
        words('scenic route', 59, 21, 52, 11, '#154633', 'Serif-BoldItalic')
    elif slug == 'sources':
        box('#132d45', 0, 0, 88, 31)
        box('#f9eed4', 5, 3, 23, 27)
        for j in range(6):
            line('#536270', 1, 8, 7+3*j, 20-(j%3)*2, 7+3*j)
        x, y = 16+3*cos(t), 14+3*sin(t)
        line('#ffb73b', 3.5, x+4, y+4, x+11, y+11)
        dot(ink, x, y, 8)
        dot('#9af1eb', x, y, 6.5)
        line('#144b54', 2, x-4, y, x-1, y+3, x+4, y-3)
        words('Check the', 59, 8, 51, 9)
        words('source', 58, 21, 51, 11, '#ffce69', 'Serif-BoldItalic')
    elif slug == 'click-here':
        gradient('#dc4c4c', '#a30f44')
        x, y = [(65, 7), (62, 5), (61, 6), (62, 5), (65, 8)][i]
        for a, c in ((1.4, '#551135'), (0, white)):
            poly(c, x+a, y+a, x+17+a, y+9+a, x+10+a, y+10+a,
                 x+15+a, y+18+a, x+11+a, y+20+a, x+6+a, y+12+a, x+1+a, y+17+a)
        if i == 2:
            for p in ((59, 4, 56, 2), (59, 7, 55, 8), (64, 4, 65, 1)):
                line('#ffe876', 1.4, *p)
        words('Click here', 29, 9, 49, 11, '#fff895', 'Sans-BoldItalic')
        words('CoolCode.ca', 30, 22, 52, 8)
    else:
        raise KeyError(slug)
    return im
