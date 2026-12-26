"""Optional offline renderer for the original demo track Aurora Loop (NumPy + FFmpeg)."""
import subprocess
import sys
import numpy as np

rate = 44100
beat = 0.5
seconds = 128
signal = np.zeros((rate * seconds, 2))
random = np.random.default_rng(99)
chords = [[57,60,64,71], [53,60,64,69], [48,55,62,64], [55,59,62,69]]
motifs = [[7,12,14,15,14,12,7,3], [7,10,15,16,15,12,10,7],
          [12,14,16,19,21,19,16,14], [12,7,4,7,14,12,7,4]]


def put(start, wave, pan=0):
    a = int(start * rate)
    s = signal[a:a+len(wave)]
    if len(s):
        s += wave[:len(s), None] * np.sqrt([1-pan, 1+pan])


def key(start, midi, duration, gain, pan, instrument):
    t = np.arange(int(rate*duration)) / rate
    f = 440 * 2 ** ((midi-69)/12)
    a = 2 * np.pi * f * t
    if instrument == "pad":
        v = (np.sin(a*.997)+np.sin(a*1.003)+.21*np.sin(2*a))*.5
        env = np.minimum(1, t*6)*np.minimum(1, (duration-t)*2)
    elif instrument == "bass":
        v = np.sin(a)+.22*np.sin(2*a)+.14*np.sin(3*a)
        env = np.exp(-3*t)*np.minimum(1,t*120)
    else:
        v = np.sin(a+.8*np.exp(-7*t)*np.sin(2*a))+.18*np.sin(3*a)
        env = np.exp(-4.2*t)*np.minimum(1,t*150)
    sample = v*env*gain*np.minimum(1,(duration-t)*60)
    put(start,sample,pan)
    if instrument == "key":
        for i in [1,2,3]:
            put(start+.375*i,sample*(.32**i),pan*(-1)**i)


for bar in range(64):
    base = 4*bar*beat
    chord = chords[bar%4]
    for i, n in enumerate(chord):
        key(base,n,2.38,.085,(i-1.5)/2,"pad")
    for i in range(8):
        key(base+i*.25, chord[[0,2,1,3,2,1,3,1][i]]+12, .71, .073 if i%2 else .058,
            .55 if i%2 else -.55, "key")
    if bar in range(8,56) and bar//4 not in (7,8,12):
        for i, pos in enumerate([0,1.5,2.5,4,6,7,8.5,11]):
            key(base+pos*.125, chord[0]+motifs[bar%4][i]+(12 if bar%16>=12 else 0),
                .94,.145, .18, "key")
    if 3 < bar < 60:
        for pos in [0,1.5,2,3.5]:
            key(base+beat*pos,chord[0]-12,.39,.24,0,"bass")
    if 7 < bar < 56 and bar//4!=8:
        for i in range(4):
            t = np.arange(int(rate*.36))/rate
            put(base+i*beat,.33*np.sin(2*np.pi*(49*t+2.3*(1-np.exp(-60*t))))*np.exp(-14*t))
            if i in (1,3):
                put(base+i*beat, .073*np.exp(-19*t)*random.normal(size=len(t)))
            put(base+i*beat+.25,.025*np.exp(-45*t)*np.diff(random.normal(size=len(t)+1)),-.31)
signal[:rate] *= np.linspace(0,1,rate)[:,None]
signal[-rate*5:] *= np.linspace(1,0,rate*5)[:,None]
pcm=(np.tanh(signal*1.65)*29500).astype('<i2').tobytes()
subprocess.run(["ffmpeg","-loglevel","error","-y","-f","s16le","-ar","44100","-ac","2","-i","-",
                "-map_metadata","-1","-metadata","title=Aurora Loop","-metadata","artist=CoolCode",
                "-c:a","libmp3lame","-b:a","128k",sys.argv[1]],input=pcm,check=True)
