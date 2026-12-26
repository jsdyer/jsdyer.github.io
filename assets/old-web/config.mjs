// A collection owns its own row type and date basis. "All" is the union of these keys.
export const groups = [
  ['Life online',['brandtrail','internetgraveyard','firstonline','streaminghistory','mailhistory','dotcomledger']],
  ['Software & games',['sharewareshelf','skinparade','pluginera','stillplayable','browserwars']],
  ['Web & communities',['directorydays','bbsatlas','usenetatlas','tldtimeline']],
  ['From the archives',['neighbourhoods','ansi','modules','emoji','bytes']]
]
export const extraTitles={neighbourhoods:'GeoCities map',ansi:'ANSI art packs',modules:'Tracker music',emoji:'Emoji origins',bytes:'Code pages'}
export const keys=groups.flatMap(([,items])=>items)
export const examples=[
  ['GeoCities','q=GeoCities'],['Winamp','q=Winamp'],['Team Fortress','q=Team+Fortress'],
  ['Langley','q=Langley'],['In 1999','year=1999'],['ICQ','q=ICQ'],['Netscape','q=Netscape'],
  ['AOL','q=AOL'],['EverQuest','q=EverQuest'],['2004','year=2004'],['Halifax','q=Halifax'],
  ['Quake','q=Quake'],['Hotmail','q=Hotmail'],['Flash','q=Flash&year=2007'],['Shaw','q=Shaw']
]
export const settings={limit:120, page:12, timeout:24000, parallel:5, maxText:90}
export const reference={
  ansi:['16colo.rs', 'https://16colo.rs/api.php'],
  neighbourhoods:['OoCities', 'https://www.oocities.org/'],
  modules:['Modland', 'https://modland.com/'],
  emoji:['Unicode 17', 'https://www.unicode.org/Public/17.0.0/ucd/EmojiSources.txt'],
  bytes:['WHATWG', 'https://encoding.spec.whatwg.org/']
}
