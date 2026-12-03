"""Draw original CoolCode web buttons on an 88 by 31 pixel grid.

Install Pillow 13, then run python3 scripts/button_art.py from the hub.
Add artwork in draw(), register its label and animation timings in BUTTONS
and rerun. Add a matching download link to v2/link/index.html. Flag animated
choices with data-gif and add their download to the noscript list. Keep file
URLs stable for sites using hosted buttons. Run the checks with
python3 -m unittest discover -s tests -p test_button_art.py
and publish the gallery, images and generator together. The normal Pages
build serves the checked-in results and has no image dependencies.
"""
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[1] / 'v2/link'
BUTTONS = [
    ('canada', 'Made in Canada', []),
    ('curiosity', 'Best viewed with curiosity', [1500, 450, 550, 500]),
    ('no-ads', 'No ads', []),
    ('terminal', 'CoolCode terminal', [1100, 650]),
    ('dialup', '56K and a dream', [1300, 450, 450, 400, 400]),
    ('floppy', 'Save the web', [1700, 650, 650, 650]),
    ('eyes', 'Best viewed with eyes', [3400, 90, 130, 90]),
    ('facts', 'Facts inside', []),
    ('work', 'Under construction', [450] * 8),
]

# Each pair is a row of up to five pixels. Proportional spacing keeps narrow
# letters crisp without relying on the host operating system's fonts.
FONT = dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ', '''
0e11111f111111 1e11111e11111e 0f10101010100f 1e11111111111e
1f10101e10101f 1f10101e101010 0f10101711110f 1111111f111111
07020202020207 07020202020a04 11121418141211 1010101010101f
111b1515111111 11191513111111 0e11111111110e 1e11111e101010
0e11111115120d 1e11111e141211 0f10100e01011e 1f040404040404
1111111111110e 11111111110a04 11111115151b11 11110a040a1111
11110a04040404 1f01020408101f'''.split()))
FONT.update({'.':'00000000000303',' ':'00000000000000','!':'01010101010001',
             '-':'0000000f000000','?':'0e110102040004','5':'1f10101e01011e',
             '6':'0e10101e11110e','0':'0e11131519110e'})
FONT = {key: bytes.fromhex(value) for key,value in FONT.items()}


def width(c):
    return max(2, max(FONT[c]).bit_length())


def text(d, x, y, s, color, *, bold=False, centre=False, gap=1):
    length = sum(width(c) + gap + int(bold) for c in s) - gap
    if centre:
        x -= length // 2
    if x < 1 or x + length > 87:
        raise ValueError((s, x, length))
    for c in s:
        w = width(c)
        for j, row in enumerate(FONT[c]):
            for i in range(w):
                if (row >> (w-1-i)) & 1:
                    d.line((x+i, y+j, x+i+int(bold), y+j), color)
        x += w + gap + int(bold)


def bevel(d, box, face, light, shadow):
    x,y,r,b = box
    d.rectangle(box, face)
    d.line([(x,b-1),(x,y),(r-1,y)], light)
    d.line([(x,b),(r,b),(r,y)], shadow)


def sprite(d, x, y, rows, palette):
    for j,row in enumerate(rows):
        for i,c in enumerate(row):
            if c in palette:
                d.point((x+i,y+j), palette[c])


def star(d,x,y,r,c):
    d.line((x-r,y,x+r,y),c)
    d.line((x,y-r,x,y+r),c)
    if r > 2:
        for i in [-1,1]:
            for j in [-1,1]:
                d.point((x+i,y+j),c)


def draw(name, frame=0):
    img = Image.new('RGB',(88,31),'#101b23')
    d = ImageDraw.Draw(img)
    white, ink, lime = '#fffdf1','#121d2e','#d4ff78'
    if name == 'canada':
        bevel(d,(1,1,86,29),'#fff9ed',white,'#ab7c71')
        d.rectangle((2,17,85,28),'#b41b2a')
        d.rectangle((2,2,8,28),'#dc2635')
        d.rectangle((27,2,32,28),'#dc2635')
        d.rectangle((9,2,26,28),'#fff9ed')
        sprite(d,9,6,[
            '........x........','.......xxx.......','......xxxxx......',
            '....x.xxxxx.x....','....xxxxxxxxx....','.....xxxxxxx.....',
            '..x..xxxxxxx..x..','..xxx.xxxxx.xxx..','xxxxxx.xxx.xxxxxx',
            '.xxxxxxxxxxxxxxx.','..xxxxxxxxxxxxx..','.xxxxxxxxxxxxxxx.',
            '...xxxxxxxxxxx...','.....xxxxxxx.....','....xxxxxxxxx....',
            '........x........','........x........','........x........',
        ],{'x':'#d42133'})
        text(d,59,6,'MADE IN',ink,bold=True,centre=True)
        text(d,59,19,'CANADA',white,bold=True,centre=True)
    elif name == 'curiosity':
        bevel(d,(1,1,86,29),'#15163d','#8887c8','#343159')
        for x,y in [(3,7),(14,4),(24,20),(6,26),(18,25),(4,17),(22,4),(25,14)]:
            d.point((x,y),'#9dc2ff')
        star(d,6,6,[2,3,1,1][frame],white)
        star(d,20,23,[1,1,2,3][frame],'#ffe872')
        d.ellipse((6,10,21,17),outline='#7877ba')
        d.ellipse((7,7,20,20),'#985588')
        d.pieslice((7,7,20,20),160,330,'#ffac63')
        d.line((9,10,17,8),'#ffeb91')
        d.line((9,13,18,10),'#ed785c')
        for y,c in [(16,'#9c75b9'),(15,'#ffeaa0'),(14,'#eb9d6d')]:
            d.line((3,y+3,24,y-4),c)
        d.point((4,18),white);d.point((23,10),white)
        text(d,56,3,'BEST',white,centre=True)
        text(d,56,12,'VIEWED WITH',white,centre=True)
        text(d,56,21,'CURIOSITY','#ffdc71',bold=True,centre=True)
        d.line((30,6,40,6),'#7877ba')
        d.line((72,6,82,6),'#7877ba')
    elif name == 'no-ads':
        bevel(d,(1,1,86,29),'#f8d744',white,'#aa680f')
        bevel(d,(5,6,26,23),'#c6c6c6',white,'#292929')
        d.rectangle((7,8,24,11),'#173cbd')
        d.rectangle((21,8,23,10),white)
        d.rectangle((8,14,23,20),white,ink)
        text(d,10,14,'AD',ink)
        for n in (0,1,2):
            d.ellipse((3+n,3+n,28-n,27-n),outline='#d32424')
            d.line((6,6+n,25,23+n),'#d32424')
        text(d,57,5,'NO ADS',ink,bold=True,centre=True)
        d.rectangle((31,16,85,28),ink)
        text(d,58,19,'COOLCODE',white,centre=True)
    elif name == 'terminal':
        bevel(d,(1,1,86,29),'#113a30','#739e85','#051e1d')
        for y in range(5,26,3):
            d.line((3,y,84,y),'#174636')
        d.line([(5,11),(10,15),(5,19)],lime,width=2)
        if not frame:
            d.rectangle((12,19,18,20),lime)
        text(d,53,5,'COOLCODE',lime,bold=True,centre=True)
        text(d,53,18,'WEB TOOLS',white,centre=True)
    elif name == 'dialup':
        bevel(d,(1,1,86,29),'#ceced2',white,'#585863')
        d.rectangle((3,3,84,13),'#142c72')
        text(d,44,5,'56K AND A DREAM',white,centre=True)
        bevel(d,(5,17,31,25),'#434451','#151730',white)
        for i in range(5):
            d.rectangle((8+4*i,20,9+4*i,22),'#a0ff54' if i==0 or (i+frame)%5 in (1,3) else '#30472c')
        text(d,60,18,'COOLCODE',ink,centre=True)
    elif name == 'floppy':
        bevel(d,(1,1,86,29),'#133348','#76b1c3','#07151e')
        d.polygon([(5,4),(23,4),(27,8),(27,26),(5,26)],'#719bec',white)
        d.rectangle((8,4,21,12),'#d2d9e0')
        d.rectangle((16,5,19,11),'#324676')
        d.rectangle((8,15,24,25),white)
        d.rectangle((8,15,24,17),'#fa7456')
        for y in (20,22):
            d.line((10,y,22,y),'#607e99')
        d.point((6,24),ink)
        text(d,57,5,'SAVE THE',white,centre=True)
        text(d,57,17,'WEB','#8df9e1',bold=True,centre=True)
        for i in range(3):
            d.rectangle((32+5*i,20,34+5*i,22),'#84f8c5' if i < [3,0,1,2][frame] else '#456374')
    elif name == 'eyes':
        bevel(d,(1,1,86,29),'#663576','#fbc8ff','#321343')
        text(d,44,4,'BEST VIEWED',white,centre=True)
        text(d,4,18,'WITH',white)
        text(d,58,18,'EYES','#ffe874')
        for x in (34,47):
            h=[6,3,0,3][frame]
            if not h:
                d.line((x-5,20,x+5,20),white)
                continue
            d.ellipse((x-6,20-h,x+6,20+h),white,ink)
            d.ellipse((x-2,20-min(h-1,4),x+3,20+min(h-1,4)),'#4486bf',ink)
            d.rectangle((x,19,x+1,22),ink);d.point((x+1,19),white)
    elif name == 'facts':
        bevel(d,(1,1,86,29),'#17428c','#76cbff','#081d44')
        d.polygon([(4,15),(15,3),(27,15),(15,27)],'#ffe850',white)
        text(d,15,11,'?',ink,bold=True,centre=True)
        text(d,57,5,'FACTS',white,bold=True,centre=True)
        d.rectangle((30,16,85,28),'#dceef5')
        text(d,57,19,'INSIDE','#163c75',bold=True,centre=True)
    elif name == 'work':
        bevel(d,(1,1,86,29),'#24241d','#ac9973','#0b0c0a')
        for y0 in (2,25):
            for x in range(2,86):
                for y in range(4):
                    if (x+y-frame)%8 < 4:
                        d.point((x,y+y0),'#ffcd38')
        text(d,44,7,'UNDER','#ffcd38',centre=True)
        text(d,44,16,'CONSTRUCTION',white,centre=True)
    return img


def main():
    (OUT / 'buttons').mkdir(parents=True,exist_ok=True)
    for name,_,durations in BUTTONS:
        draw(name).save(OUT / 'buttons' / (name+'.png'))
        if durations:
            frames=[draw(name,n) for n in range(len(durations))]
            frames[0].save(OUT / 'buttons' / (name+'.gif'), save_all=True,
                           append_images=frames[1:], duration=durations, loop=0, disposal=2)


if __name__ == '__main__':
    main()
