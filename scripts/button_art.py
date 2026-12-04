"""Rebuild the original CoolCode 88×31 buttons with python3 scripts/button_art.py.

Only artists need Pillow, Inkscape and the Liberation Sans, Serif and Mono fonts
(Debian packages python3-pil, inkscape and fonts-liberation). The site serves the
checked-in exports. Add a design and timings to a collection module. Running this script also
updates the wall, download links and destinations in v2/link/index.html. Preserve old filenames for sites embedding the buttons.
Run python3 -m unittest discover -s tests -p test_button_art.py before publishing.
"""
from functools import cache
from html import escape
import json
from itertools import zip_longest
from io import BytesIO
from math import cos, pi, sin
from pathlib import Path
import subprocess

from PIL import Image, ImageColor, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / 'v2/link/buttons'
LEAF = OUT.parents[1] / 'assets/maple-leaf.svg'
# Milliseconds per frame. Hold the artwork steady while a single detail moves.
TIMINGS = {
    'canada': [], 'curiosity': [1600, 140, 140, 140, 140, 140, 140],
    'no-ads': [], 'terminal': [850, 550], 'dialup': [1800] + [220]*7,
    'floppy': [2000, 350, 350, 350], 'eyes': [2500, 400, 850, 100, 110, 100],
    'facts': [], 'work': [140]*12, 'harbour': [140]*20, 'orbit': [160]*24,
    'aurora': [200]*16, 'news': [], 'atlas': [], 'wave': [180]*16,
    'coffee': [], 'maple': [], 'radar': [140]*24,
}
S = 10
WHITE = '#ffffff'
INK = '#121d2a'


def xy(*coords):
    return tuple(round(S*n) for n in coords)


@cache
def maple():
    data = subprocess.check_output(['inkscape', str(LEAF), '--export-type=png',
                                    '--export-width=480', '--export-filename=-'])
    return Image.open(BytesIO(data)).convert('RGBA').getchannel('A')


def mix(a, b, amount):
    return tuple(round(x + (y-x)*max(0, min(1, amount)))
                 for x, y in zip(ImageColor.getrgb(a), ImageColor.getrgb(b)))


@cache
def glyphs(text, face, width, height):
    family, style = face.split('-')
    font = ImageFont.truetype('Liberation' + family + '-' + style + '.ttf', 190)
    x, y, r, b = font.getbbox(text)
    mask = Image.new('L', (r-x, b-y))
    ImageDraw.Draw(mask).text((-x, -y), text, font=font, fill=255)
    mask = mask.crop(mask.getbbox())
    # Use the ink bounds, allowing a little optical compression on narrow labels.
    w = min(round(width*S), round(height*S*mask.width/mask.height))
    return mask.resize((w, round(height*S)), Image.Resampling.LANCZOS)


def draw(name, frame=0, scale=1):
    if name not in TIMINGS:
        register()
    if name in ART:
        im = ART[name].draw(name, frame).convert('RGB')
        assert im.size == xy(88,31)
        ImageDraw.Draw(im).rectangle((0,0,im.width-1,im.height-1),outline=INK,width=6)
        return im.resize((88*scale,31*scale), Image.Resampling.LANCZOS)
    im = Image.new('RGB', xy(88,31), WHITE)
    d = ImageDraw.Draw(im)
    t = 2*pi*frame/max(1, len(TIMINGS[name]))

    def box(x, y, r, b, c):
        d.rectangle(xy(x,y,r,b), c)

    def dot(x, y, rx, ry, c):
        d.ellipse(xy(x-rx,y-ry,x+rx,y+ry), c)

    def poly(c, *points):
        d.polygon(xy(*points), c)

    def line(c, weight, *points):
        d.line(xy(*points), c, width=round(weight*S), joint='curve')

    def sky(top, bottom):
        for j in range(31*S):
            d.line((0,j,88*S,j), mix(top,bottom,j/(31*S-1)))

    def words(text, x, y, width, height, colour=WHITE, face='Sans-Bold'):
        mask = glyphs(text, face, width, height)
        pos = (round(x*S-mask.width/2), round(y*S-mask.height/2))
        im.paste(colour, (*pos, pos[0]+mask.width, pos[1]+mask.height), mask)

    def leaf(x, y, size, colour):
        mask = maple().resize(xy(size,size), Image.Resampling.LANCZOS)
        im.paste(colour, xy(x,y,x+size,y+size), mask)

    def stars():
        for i in range(39):
            r = .55 if i%5 == 0 else .28
            dot((i*47)%88, (i*i*3+i*7)%29, r,r, '#aeceff')

    if name == 'canada':
        box(0,0,29,31,'#d61022')
        leaf(2.5,3.5,24,WHITE)
        words('MADE IN',58,7.5,48,7,INK)
        words('Canada',58,20.5,52,13,INK,'Serif-Bold')
    elif name == 'maple':
        box(0,0,88,31,'#fffefa')
        box(0,0,4,31,'#cf1126')
        box(84,0,88,31,'#cf1126')
        leaf(7,5,21,'#d20c23')
        words('CoolCode',55,12,51,10,INK)
        words('.ca',55,23,28,7,'#c1071c','Serif-BoldItalic')
    elif name == 'curiosity':
        sky('#240f54','#055892')
        stars()
        dot(14,13,9.7,9.7,'#ffcd52')
        dot(14,13,7.8,7.8,'#121a43')
        line('#ffcd52',4,20,19,27,27)
        words('?',14,13,9,12,WHITE,'Serif-Bold')
        r = [.8,1.5,3,4,3,2,1][frame]
        poly(WHITE,21,6-r,21+.23*r,6-.23*r,21+r,6,21+.23*r,6+.23*r,
             21,6+r,21-.23*r,6+.23*r,21-r,6,21-.23*r,6-.23*r)
        words('Best viewed with',57,8,56,7)
        words('curiosity',56,20,55,13,'#ffda72','Serif-BoldItalic')
    elif name == 'no-ads':
        box(0,0,88,31,'#ffeb56')
        poly(INK,0,0,32,0,24,31,0,31)
        dot(14,15,10,10,'#ffeb56')
        line(INK,2.8,8,15,12,19,20,10)
        words('NO ADS',58,10.5,51,13,INK,'Sans-BoldItalic')
        words('CoolCode.ca',57,23.5,49,8,INK)
    elif name == 'terminal':
        sky('#172934','#020a13')
        words('>',8,15,9,11,'#62ffc7','Mono-Bold')
        words('coolcode',43,14.5,57,12,WHITE,'Mono-Bold')
        if not frame:
            box(74,9,81,22,'#62ffc7')
    elif name == 'dialup':
        sky('#15255b','#56348e')
        words('56K',19,12,33,16,'#ffdb65','Sans-BoldItalic')
        words('and a dream',62,12,46,9,WHITE,'Serif-BoldItalic')
        box(4,23,84,27,'#130e39')
        n = (frame-1)%8 + 1
        for j in range(n):
            box(5+j*10,24,13+j*10,26,'#75ffcf')
    elif name == 'floppy':
        sky('#7147af','#352055')
        poly('#eee7ff',4,4,22,4,26,8,26,27,4,27)
        box(9,4,21,13,'#8d9bb6')
        box(16,5,19,12,'#293149')
        box(7,16,23,27,WHITE)
        box(7,16,23,19,'#e85780')
        for y in (21,24):
            line('#878daa',.7,9,y,21,y)
        words('SAVE',56,9.5,50,11,'#fff291','Sans-BoldItalic')
        words('the web',56,22,50,10)
        dot(29,25,1.5,1.5, '#7cffbb' if frame in (1,3) else '#291e44')
    elif name == 'eyes':
        box(0,0,88,31,'#f6afc3')
        for x in (10,24):
            h = [10,10,10,5,.7,5][frame]
            dot(x,15,7.4,h+1,INK)
            if h>1:
                dot(x,15,6.3,h,WHITE)
                u = x + [0,-2,2,1,0,0][frame]
                dot(u,15,3.6,min(4.5,h),INK)
                dot(u-1,13.5,1,1,WHITE)
        words('Best viewed',59,8,50,8,INK)
        words('with eyes',59,20,50,12,INK,'Serif-BoldItalic')
    elif name == 'facts':
        sky('#0368b1','#00255b')
        d.ellipse(xy(3,4,85,27),outline='#8cdeff',width=S)
        box(21,2,67,28,'#043b7a')
        for x in (13,75):
            poly('#ffdb5d',x,10,x+1,14,x+4,15,x+1,16,x,20,x-1,16,x-4,15,x-1,14)
        words('facts',44,9,46,13,WHITE,'Serif-BoldItalic')
        words('INSIDE',44,22,47,9,'#94efff')
    elif name == 'work':
        box(0,0,88,31,'#ffbc23')
        for i in range(-2,9):
            x = i*12 + frame
            for y in (0,27):
                poly(INK,x,y,x+6,y,x+2,y+4,x-4,y+4)
        words('UNDER',44,10,45,7,INK)
        words('CONSTRUCTION',44,20,80,9,INK)
    elif name == 'harbour':
        box(0,0,88,31,'#102746')
        stars()
        end = 12 + 19*cos(t)
        poly('#f8d27e',14,8,end,4,end,13,14,10)
        poly(WHITE,11,11,17,11,20,26,8,26)
        poly('#d82533',10,16,18,16,19,20,9,20)
        box(11,7,17,11,'#ffdc79')
        poly('#f85949',9,7,14,3,19,7)
        box(9,11,19,12,INK)
        poly('#040f24',0,25,9,23,19,24,29,28,29,31,0,31)
        line('#4fc4da',1,0,28,10,28)
        line('#4fc4da',1,14,29,25,29)
        box(31,1,87,30,'#102746')
        words('Harbour',58,8.5,53,11,WHITE,'Serif-Bold')
        words('LIGHTS',58,22,50,9,'#ffda76')
    elif name == 'orbit':
        sky('#080e2a','#381955')
        stars()
        points = [(16+15*cos(a),15-6*cos(a)+3*sin(a)) for a in (i*pi/32 for i in range(65))]
        line('#cf946e',1.2,*(v for point in points[32:] for v in point))
        dot(16,15,10,10,'#ffad66')
        poly('#d66854',6.3,13,25.7,13,26,16,6,16)
        line('#ffe7a1',1.5,*(v for point in points[:33] for v in point))
        dot(16+14*cos(t),15-12*sin(t),1.8,1.8,WHITE)
        words('Explore the',59,8,50,9)
        words('PLANETS',59,21,52,11,'#ffcd82')
    elif name == 'aurora':
        sky('#08122e','#196367')
        for j in range(88*S):
            x = j/S
            y = 10+4*sin(.13*x+t)+2*sin(.29*x-.5*sin(t))
            for k in range(14):
                c = mix('#091c3a','#50ffc4', (k/13)**2*(.8+.2*sin(.5*x+t)))
                d.line((j,round((y-13+k)*S),j,round((y-12+k)*S)),c)
        poly('#06172b',0,19,11,10,21,18,32,14,41,20,61,12,70,17,79,11,88,16,88,31,0,31)
        words('CoolCode.ca',44,23,77,11,WHITE,'Serif-BoldItalic')
    elif name == 'news':
        box(0,0,88,31,'#f6f1dc')
        for y in (3,27):
            line(INK,.8,3,y,85,y)
        words('The CoolCode',44,10,79,10,INK,'Serif-Bold')
        words('G A Z E T T E',44,21,74,7,INK,'Serif-Bold')
    elif name == 'atlas':
        sky('#ffdd92','#f79466')
        dot(65,10,8,8,'#fff3b8')
        poly('#478b8c',0,16,15,6,23,11,35,3,58,17,69,13,83,5,88,10,88,31,0,31)
        poly('#fff2cd',28,8,35,3,44,9,37,7,36,9,34,6)
        poly('#114851',0,11,20,17,40,12,55,16,72,10,88,16,88,31,0,31)
        words('Explore Canada',44,23,79,10,WHITE,'Serif-Bold')
    elif name == 'wave':
        sky('#f8f6db','#f8d897')
        for n,c in enumerate(['#48cad8','#0580af','#013654']):
            points = [v for j in range(177) for v in (j/2,21+n*3+2*sin(j*.19+t+n))]
            poly(c,0,31,*points,88,31)
        words('Surf the data',44,10,80,14,'#083756','Serif-BoldItalic')
    elif name == 'coffee':
        box(0,0,88,31,'#552820')
        dot(23,17,5,5,'#ffe7c4')
        dot(23,17,3,3,'#552820')
        dot(13,16,9,9,'#ffe7c4')
        box(4,7,22,16,'#552820')
        box(4,12,22,16,'#ffe7c4')
        dot(13,26,12,1,'#ffe7c4')
        for x in (10,16):
            line('#ffdc9b',1,x,9,x-1,7,x+1,5,x,3)
        words('Best viewed with',58,8,55,7)
        words('coffee',57,20,49,14,'#ffda8c','Serif-BoldItalic')
    elif name == 'radar':
        box(0,0,88,31,'#062726')
        for r in (12,8,4):
            d.ellipse(xy(16-r,15-r,16+r,15+r),outline='#328f6c',width=7)
        for j in range(40):
            a = t-j*.03
            line(mix('#83ffc6','#094534',j/40),.8,16,15,16+11*cos(a),15+11*sin(a))
        for x,y in ((10,12),(22,19),(18,7)):
            dot(x,y,1.2,1.2,'#b1ff81')
        words('ON THE',58,8,50,7)
        words('RADAR',58,21,49,12,'#7cffbe')
    else:
        raise KeyError(name)

    d.rectangle((0,0,im.width-1,im.height-1),outline=INK,width=6)
    return im.resize((88*scale,31*scale), Image.Resampling.LANCZOS)


# Tool links come from the catalogue. A few older designs illustrate a
# particular game or collection and have a more precise destination.
LABELS = {'canada': 'Made in Canada',
 'harbour': 'Harbour Lights',
 'orbit': 'Explore the planets',
 'curiosity': 'Best viewed with curiosity',
 'no-ads': 'No ads',
 'aurora': 'Northern lights',
 'news': 'The CoolCode Gazette',
 'coffee': 'Best viewed with coffee',
 'wave': 'Surf the data',
 'terminal': 'CoolCode terminal',
 'atlas': 'Explore Canada',
 'floppy': 'Save the web',
 'maple': 'CoolCode.ca',
 'radar': 'On the radar',
 'eyes': 'Best viewed with eyes',
 'facts': 'Facts inside',
 'dialup': '56K and a dream',
 'work': 'Under construction'}
SPECIAL = {'harbour':'/lightkeeper/play/', 'orbit':'/planetpapers/', 'facts':'/facts/'}


def collections():
    import buttons_sky, buttons_city, buttons_nature, buttons_web
    return [('Sky & sea', buttons_sky), ('Places & history', buttons_city),
            ('Nature', buttons_nature), ('Small web', buttons_web)]


def wall():
    register()
    catalogue = json.loads((OUT.parents[2] / 'data/tools.json').read_text())
    urls = {t['id']: t['url'] for t in catalogue if t['access'] == 'browser'}
    groups = [[(k, label, SPECIAL.get(k, '/'), 'CoolCode') for k, label in LABELS.items()]]
    for group, module in collections():
        groups.append([(k, label, urls[tool] if tool else '/', group if tool or group == 'Small web' else 'CoolCode')
                       for k, (tool, label, _) in module.DESIGNS.items()])
    # Mix subjects so the first row also works as a sampler on a phone.
    entries = [item for row in zip_longest(*groups) for item in row if item]
    assert len(entries) == len(TIMINGS) and {e[0] for e in entries} == set(TIMINGS)
    links, large, animated = [], [], []
    for slug, label, url, group in entries:
        assert url.startswith('/') and not url.startswith('//') and not url.startswith('/v2/')
        label = escape(label)
        gif = ' data-gif' if TIMINGS[slug] else ''
        base = 'buttons/' + slug
        links.append(f'<a href="{base}.png" download{gif} data-target="https://coolcode.ca{escape(url)}" '
                     f'data-group="{escape(group)}"><img src="{base}.png" srcset="{base}@2x.png 2x" '
                     f'alt="" width="88" height="31"><span>{label}</span></a>')
        large.append(f'<a download href="{base}@2x.png">{label}</a>')
        if gif:
            animated.append(f'<a download href="{base}.gif">{label}</a>')
    destinations = [f'<a href="{escape(url)}">{escape(label)}</a>' for _, label, url, _ in entries]
    downloads = ['<h3>Where each button links</h3>', '<p>' + ' · '.join(destinations) + '</p>',
                 '<h3>Download high-resolution PNGs</h3>', '<p>' + ' · '.join(large) + '</p>',
                 '<h3>Download animated GIFs</h3>', '<p>' + ' · '.join(animated) + '</p>']
    page = OUT.parent / 'index.html'
    html = page.read_text()
    for marker, rows in [('WALL', links), ('DOWNLOADS', downloads)]:
        start, end = f'<!-- {marker} -->', f'<!-- /{marker} -->'
        assert html.count(start) == html.count(end) == 1
        html = html.split(start)[0] + start + '\n          ' + '\n          '.join(rows) + '\n          ' + end + html.split(end)[1]
    page.write_text(html)


ART = {}


@cache
def register():
    for _, module in collections():
        for slug, (_, _, durations) in module.DESIGNS.items():
            if slug in TIMINGS:
                raise ValueError('Duplicate button ' + slug)
            ART[slug] = module
            TIMINGS[slug] = durations


def main():
    wall()
    OUT.mkdir(parents=True,exist_ok=True)
    for name, durations in TIMINGS.items():
        draw(name).save(OUT / (name+'.png'), optimize=True)
        draw(name,scale=2).save(OUT / (name+'@2x.png'), optimize=True)
        if durations:
            frames = [draw(name,n) for n in range(len(durations))]
            # Shared palette keeps stationary lettering steady between frames.
            sheet = Image.new('RGB', (88,31*len(frames)))
            for n, frame in enumerate(frames):
                sheet.paste(frame,(0,31*n))
            palette = sheet.quantize(192)
            frames = [f.quantize(palette=palette,dither=Image.Dither.NONE) for f in frames]
            frames[0].save(OUT / (name+'.gif'), save_all=True, append_images=frames[1:],
                           duration=durations, loop=0, optimize=True)


if __name__ == '__main__':
    main()
