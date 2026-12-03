"""Original miniature illustrations for the sky, coastal and weather tools."""
from math import cos, pi, sin

from PIL import Image, ImageDraw

import button_art as b


DESIGNS = {
    'planetpapers': ('planetpapers', 'Planet Papers', [150] * 24),
    'lightkeeper': ('lightkeeper', 'Lightkeeper', [180] * 20),
    'stormtracks': ('stormtracks', 'Storm Tracks', [150] * 20),
    'fireballledger': ('fireballledger', 'Fireball Ledger', [1300] + [110] * 9),
    'orbitalcensus': ('orbitalcensus', 'Orbital Census', []),
    'skygeometry': ('skygeometry', 'Sky Geometry', []),
    'buoybench': ('buoybench', 'Buoy Bench', [160] * 16),
    'harbournow': ('harbournow', 'Harbour Now', []),
    'weatherarchive': ('weatherarchive', 'Weather Archive', [160] * 12),
    'flightweather': ('flightweather', 'Flight Weather', []),
    'tide-and-dark': ('tide-and-dark', 'Tide & Dark', [180] * 16),
    'missionmedia': ('missionmedia', 'Mission Media', []),
}


def draw(slug, i=0):
    s, xy, white = b.S, b.xy, b.WHITE
    im = Image.new('RGB', xy(88, 31))
    d = ImageDraw.Draw(im)
    phase = 2*pi*i / max(1, len(DESIGNS[slug][2]))

    def rect(c, *p):
        d.rectangle(xy(*p), c)

    def oval(c, x, y, rx, ry=None):
        ry = rx if ry is None else ry
        d.ellipse(xy(x-rx, y-ry, x+rx, y+ry), c)

    def poly(c, *p):
        d.polygon(xy(*p), c)

    def line(c, width, *p):
        d.line(xy(*p), c, width=round(width*s), joint='curve')

    def grad(top, bottom):
        for y in range(im.height):
            d.line((0, y, im.width, y), b.mix(top, bottom, y/im.height))

    def text(label, x, y, w, h, c=white, face='Sans-Bold'):
        mask = b.glyphs(label, face, w, h)
        left, top = round(x*s-mask.width/2), round(y*s-mask.height/2)
        im.paste(c, (left, top, left+mask.width, top+mask.height), mask)

    def stars(x, w):
        for n in range(25):
            oval('#dedff7', x+n*37%w, (n*17+3)%31, .47 if n%4 == 0 else .24)

    if slug == 'planetpapers':
        grad('#090b28', '#312153')
        stars(50, 38)
        # A variable star remains visible while the moon passes behind the limb.
        oval(white, 53, 4, .45+1.5*(1-abs(phase/pi-1)))
        # A tilted, striped gas giant with a curved night side and a little moon.
        globe = Image.new('RGBA', xy(34, 34))
        g = ImageDraw.Draw(globe)
        for y in range(340):
            shade = .52+.27*sin(y*.11)+.15*cos(y*.31)+.06*cos(y*.5)
            g.line((0, y, 340, y), b.mix('#ca534e', '#ffdf90', shade))
        g.ellipse(xy(10, 20, 17, 23), '#b73740', '#ffe6a6', width=5)
        g.ellipse(xy(17, -6, 50, 41), '#66294b')
        mask = Image.new('L', globe.size)
        ImageDraw.Draw(mask).ellipse((0, 0, 339, 339), 255)
        globe.putalpha(mask)
        globe = globe.rotate(-19, resample=Image.Resampling.BICUBIC)
        x, y = 72-17*cos(phase), 15+8*sin(phase)
        if sin(phase) < 0:
            oval('#ebebfe', x, y, 2)
        im.paste(globe, xy(59, -2), globe)
        if sin(phase) >= 0:
            oval('#472845', x+.4, y+.4, 2.3)
            oval('#ebebfe', x, y, 2)
        text('Planet', 26, 8.5, 46, 11, white, 'Serif-BoldItalic')
        text('Papers', 26, 22, 45, 12, '#ffdf93', 'Serif-Bold')
    elif slug == 'lightkeeper':
        grad('#404479', '#ffb981')
        end = 26+72*cos(phase)
        poly('#ffe3a4', 26, 6, end, 2, end, 12, 26, 8)
        oval('#ffcc8b', 65, 12, 6)
        rect('#204969', 0, 14, 88, 31)
        for n in range(9):
            x = 64+4*sin(n*3)
            line('#ffcb76', .65, x-n%3-1, 14.7+n*.6, x+n%3+1, 14.7+n*.6)
        poly('#102643', 0, 12, 18, 12, 38, 16, 48, 20, 88, 20, 88, 31, 0, 31)
        poly('#fff3d8', 23, 9, 29, 9, 31, 16, 21, 16)
        poly('#ce3341', 22, 11, 30, 11, 30.5, 13.5, 21.6, 13.5)
        rect('#fffbcb', 24, 5, 28, 8)
        rect('#221d37', 21.8, 8, 30.2, 9)
        poly('#a82837', 22, 5.7, 26, 2, 30, 5.7)
        text('Lightkeeper', 44, 24, 75, 11, '#fff6df', 'Serif-BoldItalic')
    elif slug == 'stormtracks':
        grad('#0d4557', '#002941')
        for r in (8, 15, 22):
            d.ellipse(xy(16-r, 15-r*.9, 16+r, 15+r*.9), outline='#237083', width=5)
        for arm in range(3):
            for n in reversed(range(110)):
                f = n/110
                angle = -phase/3 + arm*2*pi/3 - 3.5*f
                radius = 3+10*f
                oval(b.mix('#fbffff', '#5ac4d8', f), 16+radius*cos(angle),
                     15.5+radius*sin(angle), (2.4+.55*sin(n*2.7))*(1-f)**.6)
        oval('#072d45', 16, 15.5, 1.7)
        text('STORM', 59, 9, 49, 10, white, 'Sans-BoldItalic')
        text('TRACKS', 59, 22, 51, 10, '#99eff9', 'Sans-BoldItalic')
    elif slug == 'fireballledger':
        grad('#24101a', '#100e17')
        stars(0, 32)
        # Re-enter from beyond the top edge after a short hold on the bright head.
        x = [11, 8, 5, 2, -2, -6, 32, 26, 21, 16][i]
        y = 30-.73*x
        for width, colour in [(6, '#aa2a28'), (4, '#ff6b27'), (2, '#ffdb55'), (.8, white)]:
            poly(colour, x-width*.5, y-width*.6, x+24, y-18, x+width*.5, y+width*.6)
            oval(colour, x, y, width*.8)
        oval(white, x, y, 2.1)
        for j in range(8):
            oval('#ffa54d', x+4+j*2, y-3-j*1.5+(-1)**j*4, .5)
        rect('#1a0e16', 34, 0, 88, 31)
        text('Fireball', 60, 9, 49, 12, '#ffbe44', 'Sans-BoldItalic')
        text('LEDGER', 60, 23, 46, 8)
    elif slug == 'orbitalcensus':
        grad('#09254c', '#23577b')
        stars(0, 34)
        oval('#85e4f9', 8, 63, 43)
        oval('#1e89bb', 8, 65, 44)
        line('#ffbf56', 1.3, 5, 13, 27, 13)
        for x in (3, 21):
            rect('#c6f3ff', x, 8, x+8, 18)
            rect('#273878', x+.7, 8.7, x+7.3, 17.3)
            for y in (11.3, 14.7):
                line('#8daef0', .6, x, y, x+8, y)
            line('#8daef0', .6, x+4, 8, x+4, 18)
        rect('#fda53e', 12.7, 9, 19.3, 17)
        rect('#ffe296', 13, 9, 15.5, 17)
        line(white, 1, 16, 17, 16, 20)
        d.pieslice(xy(11, 19, 21, 26), 180, 360, white)
        text('Orbital', 59, 9, 50, 11)
        text('Census', 59, 22, 50, 10, '#ffdf83')
    elif slug == 'skygeometry':
        rect('#f7f1de', 0, 0, 88, 31)
        navy = '#163754'
        oval(navy, 16, 15.5, 12.8)
        for r in (4, 9):
            d.ellipse(xy(16-r, 15.5-r, 16+r, 15.5+r), outline='#7898b3', width=5)
        line('#9db6be', .6, 3, 15.5, 29, 15.5)
        line('#9db6be', .6, 16, 3, 16, 28)
        line('#ffc959', 1.2, 16, 15.5, 22, 9)
        poly(white, 22, 5, 23, 8, 26, 9, 23, 10, 22, 13, 21, 10, 18, 9, 21, 8)
        text('Sky', 58, 9, 43, 13, navy, 'Serif-BoldItalic')
        text('Geometry', 58, 23, 52, 11, navy, 'Serif-Bold')
    elif slug == 'buoybench':
        rect('#fff0a5', 0, 0, 88, 31)
        y = 1.3*sin(phase)
        line('#17293a', 1, 16, 4+y, 16, 9+y)
        oval('#db442a', 16, 4+y, 1.4)
        poly('#e35121', 12, 8+y, 20, 8+y, 22, 20+y, 10, 20+y)
        rect(white, 12, 12+y, 20, 15+y)
        rect('#192a34', 6, 19+y, 26, 23+y)
        for j, colour in enumerate(['#168ca5', '#005875']):
            points = [v for x in range(35) for v in (x, 22+4*j+1.5*sin(.43*x+phase+j))]
            poly(colour, 0, 31, *points, 34, 31)
        text('BUOY', 60, 9, 45, 11, '#102c43')
        text('BENCH', 60, 22, 46, 10, '#005875')
    elif slug == 'harbournow':
        rect('#b3e8ec', 0, 0, 88, 31)
        rect('#1f798d', 0, 25, 88, 31)
        rect('#fffefa', 5, 10, 12, 19)
        rect('#182e41', 4, 11.5, 13, 13.5)
        rect('#182e41', 7, 6, 9, 10)
        for n, c in enumerate(['#d63d2c', '#e99a19', '#3a6c80', '#db5525']):
            x = 13+n*4.6
            rect(c, x, 14, x+4, 18)
            if n < 3:
                rect('#176982' if n == 0 else '#cf432a', x, 10, x+4, 13.5)
        poly('#112a3e', 2, 18, 28, 18, 30, 16, 36, 16, 29, 25, 5, 25)
        line('#ff6c32', 1.5, 5, 24, 29, 24)
        for x in (6, 18, 28):
            line('#c8ffff', .7, x, 27, x+5, 27)
        text('Harbour', 61, 8, 48, 9, '#142c45', 'Serif-Bold')
        text('NOW', 61, 19, 44, 10, '#142c45', 'Sans-BoldItalic')
    elif slug == 'weatherarchive':
        grad('#236aa0', '#0f466d')
        oval('#ffcd42', 12, 10, 6)
        for x, y, r in ((9, 16, 4), (17, 13, 7), (24, 16, 4)):
            oval(white, x, y, r)
        rect(white, 9, 15, 24, 20)
        for n in range(4):
            f = (i+3*n)%12/12
            x, y = 10+n*5-2*f, 21+6*f
            line(b.mix('#9ceafe', '#0f466d', f*f), 1.4, x, y, x-1, y+2)
        text('Weather', 58, 9, 52, 10)
        text('Archive', 58, 22, 50, 11, '#ffe39b', 'Serif-BoldItalic')
    elif slug == 'flightweather':
        grad('#ffbd7a', '#ff6848')
        for y in (6, 10, 14):
            line('#fff0d7', 1, 0, y+16, 17, y+5)
        poly('#122743', 4, 17, 8, 16, 12, 17, 18, 12, 8, 7, 12, 5, 24, 8,
             29, 4, 33, 4, 32, 7, 26, 12, 25, 24, 22, 26, 21, 15, 14, 20,
             14, 24, 11, 26, 10, 21)
        text('FLIGHT', 60, 9, 48, 11, '#122743', 'Sans-BoldItalic')
        text('Weather', 60, 22, 50, 10, '#122743')
    elif slug == 'tide-and-dark':
        grad('#141431', '#465583')
        stars(0, 33)
        oval('#ffdf91', 16, 10, 6)
        rect('#101d39', 0, 17, 33, 31)
        for j in range(9):
            x = 16+2*sin(phase+j*2.2)
            r = 2+2*cos(phase+j*1.8)+j*.25
            line('#f4c982', .85, x-r, 18+j*1.4, x+r, 18+j*1.4)
        text('Tide &', 59, 9, 47, 11, '#ffe29b', 'Serif-BoldItalic')
        text('Dark', 59, 22, 44, 12, white, 'Serif-Bold')
    elif slug == 'missionmedia':
        rect('#15151d', 0, 0, 88, 31)
        for x in range(2, 87, 6):
            for y in (1.5, 27.5):
                rect('#e2d6bf', x, y, x+3, y+2)
        rect('#b5222b', 2, 5.5, 28, 25.5)
        oval('#e2d6bf', 15, 16, 8)
        for x, y, r in ((11, 12, 1.5), (19, 18, 2), (12, 20, 1), (16, 10, .8)):
            oval('#b7a896', x, y, r)
        poly('#14141b', 13, 11, 13, 21, 21, 16)
        text('MISSION', 58, 10.5, 51, 8)
        text('MEDIA', 58, 21, 42, 8, '#ffc468')
    else:
        raise KeyError(slug)
    return im
