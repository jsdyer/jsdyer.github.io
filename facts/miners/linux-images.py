"""Calculate ideal transfer times from published ISO sizes at two connection speeds."""
import json
from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    d = json.loads(raw)
    rows = {i['title']:i for i in d['items'] if i['kind']=='Linux'}
    deb = rows['debian-13.8.0-amd64-netinst.iso']
    ubuntu = rows['ubuntu-26.04.1-desktop-amd64.iso']
    assert deb['size_bytes'] == 794820608 and ubuntu['size_bytes'] == 6482409472
    hours = deb['size_bytes']*8/56000/3600
    seconds = ubuntu['size_bytes']*8/3e9
    assert round(hours,1) == 31.5 and round(seconds,1) == 17.3
    cards, add = collection('linux-images','Linux download times','Debian',deb['source_url'],
                            'Open Seed installer sizes · December 4, 2026')
    method = ('Multiply the file size in bytes by eight and divide by bits per second. This assumes a constant full-speed transfer. '
              'Overhead, the source and further installation downloads can add time. The live comparison can move to newer releases.')
    add('dialup','distropilot/records/install-images/?pair=debian&speed=0.056','Debian over dial-up',
        'Even at a steady 56 kbps, the Debian 13.8 amd64 network installer alone would take about 31½ hours to download.',
        method,'At a steady 56 kbps, how long would the Debian 13.8 amd64 network installer take to transfer?',
        'About 31½ hours',['About 31 minutes','About 4 hours','About 8 days'],
        [('Image','794,820,608 bytes'),('Rate','56,000 bits/s'),('Ideal time',f'{hours:.1f} hours')])
    add('fibre','distropilot/records/install-images/?pair=ubuntu&speed=3000','Ubuntu over fibre',
        'The Ubuntu 26.04.1 amd64 desktop image is 6.48 GB. At a sustained 3 Gbps, its ideal download time is about 17 seconds.',
        method,'At a steady 3 Gbps, how quickly could the Ubuntu 26.04.1 amd64 desktop image transfer?',
        'About 17 seconds',['About 2 seconds','About 3 minutes','About 17 minutes'],
        [('Image','6,482,409,472 bytes'),('Rate','3 billion bits/s'),('Ideal time',f'{seconds:.1f} seconds')])
    cards[-1].update(publisher='Ubuntu',source=ubuntu['source_url'])
    return cards


if __name__ == "__main__":
    generate("linux-images", "openseed", "a1dbe0037a8f0e9d6a73689cb76c2b26d56a9a0b",
             "web/data/catalogue.json", "d2c5572961266605e065e85b027019ccad3ff17430bceaf7234c9c2245e75dde", mine)
