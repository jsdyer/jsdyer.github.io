"""Rebuild Toronto's Game 7 midnight comparison. Python 3.11+ standard library.
Run in an empty folder with python3 game7.py. Source cache ~230 MB.
Contains information licensed under the Open Government Licence – Toronto.
The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at "www.retrosheet.org".
"""
import csv, hashlib, io, json, statistics, zipfile
from collections import Counter
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
from urllib.request import urlretrieve

def source(name, url):
    file = Path(name)
    if not file.exists():
        urlretrieve(url, file)
    return file

def read(name, url):
    return json.loads(source(name, url).read_text())

github = 'https://raw.githubusercontent.com/jsdyer/'
trips = read('share.json', github+'bikecounts/ceee6ec1e1dc670fed2854e3204e35f5508874ff/web/data/bike-share.json')['annual']['tor']['2025']
games = read('games.json', github+'ballparkdiary/4c3fd93aa850e7c4b0ef0de7bf728f760b05b717/web/games.json')
zones = read('zones.json', github+'clockchanges/3f417fd32d35bf49177c859930b86ac44993ad1f/web/zones.json')
game = next(g for g in games['games'] if g[0]=='TOR202511010')
assert game[2]=='TOR02-R' and game[11]==247 and game[-2:]==['WS',7]
play = read('game7.mlb.json','https://statsapi.mlb.com/api/v1.1/game/813024/feed/live')['liveData']['plays']['allPlays'][-1]
end = datetime.fromisoformat(play['about']['endTime'])
rules = zones['zones'][zones['aliases'].get('America/Toronto','America/Toronto')]
before = max(r for r in rules if r[0] <= end.timestamp())
after = min(r for r in rules if r[0] > end.timestamp())
assert before[1]==-14400 and after[:2]==[1762063200,-18000]
print('Final play ends',end.astimezone(timezone(timedelta(seconds=before[1]))))
print('Fall back',datetime.fromtimestamp(after[0],timezone.utc))
days = trips['days']
target = '2025-11-02'
assert len(days)==365 and all(len(h)==24 for h in days.values())
sundays = [d for d in sorted(days) if date.fromisoformat(d).weekday()==6 and d!=target]
nearby = [d for d in sundays if '2025-10-05'<=d<='2025-11-30']
assert len(sundays)==51 and len(nearby)==8
ranked = sorted(((v[0],d) for d,v in days.items()),key=lambda item:(-item[0],item[1]))
assert ranked[:2] == [(2520,'2025-11-02'),(1353,'2025-10-05')]
with open('midnights.csv','w',newline='') as out:
    writer = csv.writer(out,lineterminator='\n')
    writer.writerow(['Toronto_date','weekday','citywide_starts_00_to_0059','rank_descending'])
    for count,day in ranked:
        rank = 1 + sum(other > count for other,_ in ranked)
        writer.writerow([day,date.fromisoformat(day).strftime('%A'),count,rank])
print('Busiest midnight hours', sorted(((h[0],d) for d,h in days.items()), reverse=True)[:3])
print('Other Sundays, 8 nearby Sundays, medians',*[statistics.median(days[d][0] for d in subset) for subset in (sundays,nearby)])
archive = source('toronto.zip',trips['url'])
with archive.open('rb') as f:
    assert hashlib.file_digest(f,'sha256').hexdigest()=='516b1ade12f1551d8b75a42a495885e85130b6c48c85c39d132b907a398e1c62'
selected = sorted([*nearby,target,'2025-11-01'])
five = {d:[0]*12 for d in selected}
station = {d:[0]*12 for d in selected}
hourly = {d:[0]*24 for d in days if d[5:7] in ('10','11')}
names, counted, served = Counter(), set(), set()
late = Counter()
local_end = end.astimezone(timezone(timedelta(seconds=before[1]))).replace(tzinfo=None)
with zipfile.ZipFile(archive) as z:
    for month in (11,10):
        with io.TextIOWrapper(z.open(f'bikeshare_2025_{month}.csv'), encoding='cp1252') as f:
            rows = csv.reader(f)
            assert next(rows)[:5]==['Trip_Id','Trip_Duration','Start_Station_Id','Start_Time','Start_Station_Name']
            for row in rows:
                stamp = row[3]
                d, hour = stamp[:10], int(stamp[11:13])
                hourly[d][hour] += 1
                assert (row[2]=='7018')==(row[4]=='Bremner Blvd / Rees St')
                if row[2]=='7018': served.add(d)
                if hour or d not in five: continue
                assert row[0] not in counted
                counted.add(row[0])
                i = int(stamp[14:16])//5
                five[d][i]+=1
                if d==target: names[row[4]]+=1
                if d==target and datetime.fromisoformat(stamp)>local_end: late[row[2]]+=1
                if row[2]=='7018':
                    station[d][i]+=1
assert all(hourly[d]==days[d] for d in hourly)
assert served==set(hourly)
print('Most frequent start labels',names.most_common(4))
print('Starts stamped after final play to 00:59:59, city and station 7018',sum(late.values()),late['7018'])
print('Bremner / Rees, median for eight nearby Sundays',statistics.median(sum(station[d]) for d in nearby))
with open('game7.csv','w',newline='') as f:
    out = csv.writer(f, lineterminator='\n')
    out.writerow(['Toronto_date','local_start_inclusive','local_end_exclusive','citywide_trip_starts','Bremner_Rees_trip_starts'])
    for d in selected:
        print(d, sum(five[d]), five[d], sum(station[d]), station[d])
        for i in range(12):
            out.writerow([d, f'00:{5*i:02}', '01:00' if i==11 else f'00:{5*i+5:02}', five[d][i], station[d][i]])
