"""Build the browsable gallery, structured list and sitemap from one reviewed collection."""
from datetime import date
from hashlib import sha256
from html import escape as h
import connections
from measurement import with_sections
from interactive_canada import OBSERVATION_CREDITS
import json
import re
from urllib.parse import urlsplit

ORIGIN = 'https://coolcode.ca'
ROUTE = '/topics/visual-data-tools/'
ASSETS = '/assets/visual-data-tools/'
KINDS = {'time':'Changes over time', 'map':'Maps and places', 'compare':'Side-by-side comparisons', 'model':'Interactive models'}
OGL_CANADA = ('Contains information licensed under the '
              '<a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>.')
OGL_BC = ('Contains information licensed under the '
          '<a href="https://pub.data.gov.bc.ca/license/OGL-vbc2.0.pdf">Open Government Licence – British Columbia</a>.')
OGL_ALBERTA = ('Contains information licensed under the '
               '<a href="https://open.alberta.ca/licence">Open Government Licence – Alberta</a>.')
FULL_NOTICES = {
    'saturday-flip': ('TransLink, <a href="https://www.translink.ca/plans-and-projects/strategies-plans-and-guidelines/managing-the-transit-network">2025 Transit Service Performance Review and CSV licence</a>. '
                      '<a href="https://www.translink.ca/-/media/translink/documents/plans-and-projects/managing-the-transit-network/tspr/csv-data/2025/tspr2025_bus_peakload_yearlinedaytypeseasontimerangedirection.csv">Average peak load factors</a>, '
                      'Route 7, fall 2025 weekdays and Saturdays, time bands 06 and 15.'),
    'same-decisions': ('Employment and Social Development Canada, <a href="https://open.canada.ca/data/dataset/90fed587-1364-4f33-a9ee-208181dc0b97/resource/2b94f80d-fa27-4d2e-9b90-6f67fe69bf50/download/tfwp_2026q2_pos_en.xlsx">positive LMIA employer list</a>, '
                       'April–June 2026, Canada. Positive assessments and approved positions for occupations 72602 and 94142. ' + OGL_CANADA),
    'kobo-photos': ('US Federal Communications Commission equipment authorization exhibit dates, indexed by '
                    '<a href="https://fccid.io/NOIKBN613">FCC ID · NOIKBN613</a> and <a href="https://fccid.io/NOIKBN367">FCC ID · NOIKBN367</a>, '
                    'reviewed December 4, 2026. Test reports 1792299 and 7136144, internal photos 1792295 and 7136146.'),
    'alberta-rate': ('Adapted from Statistics Canada, <a href="https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3510018301">Table 35-10-0183-01</a>, July 22, 2026. '
                     'Alberta property crime, actual incidents and rates per 100,000 in 2000 and 2025, vectors v71825520 and v71825521. '
                     '<a href="https://www.statcan.gc.ca/en/reference/licence">Statistics Canada Open Licence</a>.'),
    'peel-ports': ('The CAIDA UCSD <a href="https://www.caida.org/catalog/datasets/peeringdb/">PeeringDB Dataset</a>, TorIX (exchange 24), AS35998. '
                   'Listed interface speed on November 1, 2018, November 1, 2020, May 1, 2023 and December 21, 2026.'),
    'blaine-switch': ('Canada Border Services Agency, <a href="https://www.cbsa-asfc.gc.ca/bwt-taf/bwt-eng.csv">border wait times</a>, '
                      'Canada-bound travellers at Peace Arch and Pacific Highway, December 18, 2026. '
                      '<a href="/borderpulse/data/observations.json">Saved reports</a>. ' + OGL_CANADA),
    'city-domains': ('Sales statistics courtesy of <a href="https://namebio.com/">NameBio</a>. Reported retail sales of US$100 or more '
                     'in the <a href="/domainalmanac/domainsales/">December 6, 2026 edition</a>. Keywords at the start of a name across extensions.'),
    'overnight-care': ('Contains information licensed under the <a href="https://www.ontario.ca/page/open-government-licence-ontario">Open Government Licence – Ontario</a>. '
                       'Government of Ontario, <a href="https://data.ontario.ca/dataset/licensed-child-care-facilities-in-ontario">Licensed Child Care Facilities in Ontario</a>, '
                       'October 31, 2026. Active licences listing overnight care by provider type.'),
    'second-beach': ('Vancouver Mobi via <a href="https://citybik.es/">CityBikes</a>, '
                     '<a href="/dockdiary/days/second-beach.json">saved station readings</a> at Second Beach North and South, December 25, 2026. '
                     'Availability at two checks, in local time.'),
    'restaurant-tie': ('Adapted from Statistics Canada, Canadian Business Counts, with employees, '
                       '<a href="https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310117601">Table 33-10-1176-01</a>, June 2026. '
                       'NAICS 7225, subdivisions 2410043 and 3519070, one to four employees and total with employees. '
                       '<a href="https://www.statcan.gc.ca/en/reference/licence">Statistics Canada Open Licence</a>.'),
    'eatons-parcel': ('Declared lengths from Internet Archive torrent metadata for the <a href="https://archive.org/details/eatons190700eatouoft">1907 Eaton’s catalogue</a> '
                      '(Toronto Public Library, Toronto Reference Library) and <a href="https://archive.org/details/anneofgreengable00mont_11">Anne of Green Gables</a> '
                      '(Fisher, University of Toronto). The percentages describe the packing list.'),
    'toronto-twice': ('DigitalOcean, TOR1 storage network maintenance <a href="https://status.digitalocean.com/incidents/xbc94j0kdrng">first notice</a> and '
                      '<a href="https://status.digitalocean.com/incidents/rc8fz6zchslb">continuation</a>, saved December 26, 2026. The clock measures time between posts.'),
    'same-dial': ('Innovation, Science and Economic Development Canada, '
                  '<a href="https://www.ic.gc.ca/engineering/SMS_TAFL_Files/TAFL_Broadcast-LTAF_RadioDiff.zip">broadcasting authorizations</a>, '
                  'November 30, 2026. Mapped FM transmit records across all filing statuses. ' + OGL_CANADA),
    'mounties': ('CoolCode illustrations based on Public Services and Procurement Canada, '
                 '<a href="https://open.canada.ca/data/en/dataset/6abd20d4-7a1c-4b38-baa2-9525d0bb2fd2">CanadaBuys open tender notices</a>, December 26, 2026. '
                 'WS5967400952, WS5791878547 and WS5732602543. ' + OGL_CANADA),
    'valentine-counter': ('CoolCode illustrations based on Library and Archives Canada, Postal history record cards, RG3-D-3, '
                          '<a href="https://recherche-collection-search.bac-lac.gc.ca/eng/Home/Record?app=posoffposmas&amp;IdNumber=2440">record 2440</a>, '
                          '28640 and 27836, December 18, 2026 extract. The premises notes are undated.'),
    'ferrywindow': ('CoolCode illustration. Route and scheduled crossing time from Halifax Regional Municipality '
                    'under the <a href="https://data-hrm.hub.arcgis.com/pages/open-data-licence">Halifax Open Data Licence</a>. '
                    'Warehouse history from <a href="https://www.historicproperties.ca/history">Historic Properties</a>.'),
    'rosie-century': ('Government of Ontario, <a href="https://data.ontario.ca/dataset/ontario-top-baby-names-female">Ontario top baby names, female</a>, 1924 and 2024. '
                      'Contains information licensed under the <a href="https://www.ontario.ca/page/open-government-licence-ontario">Open Government Licence – Ontario</a>.'),
    'frozen-berries': ('Statistics Canada, customs imports by country of origin, <a href="https://open.canada.ca/data/en/dataset/b1126a07-fd85-4d56-8395-143aba1747a4">2022</a> and '
                       '<a href="https://open.canada.ca/data/en/dataset/2909a648-5753-4924-878a-b069392d9cde">2023 through 2025</a>. HS 081010 and 081110. ' + OGL_CANADA),
    'gate-gap': ('Adapted from Statistics Canada, <a href="https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=2310031201">Table 23-10-0312-01</a>, April 2019. '
                 '<a href="https://www.statcan.gc.ca/en/reference/licence">Statistics Canada Open Licence</a>.'),
    'alberta-names': ('Alberta iGaming Corporation, <a href="https://www.abigaming.ca/operators/registered-igaming-sites">registered iGaming sites</a>, observed December 25, 2026. '
                      'CoolCode grouped the listings by the operator name shown.'),
    'music-publishers': ('Innovation, Science and Economic Development Canada, <a href="https://open.canada.ca/data/en/dataset/3f9e1080-4a08-4c0f-ace7-1b94a1afd61d">Financial Performance Data</a>, '
                         '2024, NAICS 51223, $30,000 to $5 million in annual revenue. ' + OGL_CANADA),
    'toronto-midnight': ('Toronto Parking Authority, <a href="https://open.toronto.ca/dataset/bike-share-toronto-ridership-data/">Bike Share Toronto Ridership Data</a>, 2025. '
                         'Contains information licensed under the <a href="https://open.toronto.ca/open-data-licence/">Open Government Licence – Toronto</a>. '
                         'System-wide trip starts. The records do not identify event attendance.'),
    'same-votes': ('Elections Canada, official 2025 general election results for districts 59016 and 47014. '
                   '<a href="https://www.elections.ca/res/rep/off/ovrGE45/62/data_donnees/table_tableau11.csv">Table 11</a> and '
                   '<a href="https://www.elections.ca/res/rep/off/ovrGE45/62/data_donnees/table_tableau12.csv">Table 12</a>.'),
    'squid-lobster': ('Fisheries and Oceans Canada, <a href="https://open.canada.ca/data/en/dataset/1366e1f1-e2c8-4905-89ae-e10f1be0a164">Maritimes summer research survey</a>. '
                      'Tow NED2020025-67, July 20, 2020, species codes 4511 and 2550. ' + OGL_CANADA),
    'anthem-labels': ('CoolCode illustrations from <a href="https://www.canada.ca/en/library-archives/collection/research-help/arts-culture/gramophone-phonograph.html">Library and Archives Canada catalogue records</a> '
                      '<a href="https://bac-lac.on.worldcat.org/oclc/1007622412?lang=en">1007622412</a> and <a href="https://bac-lac.on.worldcat.org/oclc/1056967251?lang=en">1056967251</a>. '
                      'The archive holds the audio and scans.'),
    'sunflower-switch': ('Canadian Grain Commission, <a href="https://grainscanada.gc.ca/en/grain-research/statistics/grain-deliveries/2024-25/gdpp-2024-25-en.csv">Grain Deliveries at Prairie Points, 2024–25</a>. '
                         'Reported deliveries to primary elevators in Manitoba. Dark seeds show rounded percentages.'),
    'nicomekl-days': 'Environment and Climate Change Canada, <a href="https://api.weather.gc.ca/collections/hydrometric-daily-mean/items?STATION_NUMBER=08MH155&amp;datetime=2024-01-01%2F2024-12-31&amp;limit=366&amp;sortby=DATE&amp;f=json">daily mean discharge at 203 Street</a>, 2024. ' + OGL_CANADA,
    'simba-tags': 'City of Toronto, <a href="https://open.toronto.ca/dataset/licensed-dog-and-cat-names/">Licensed Dog and Cat Names</a>, December 1, 2026. Contains information licensed under the <a href="https://open.toronto.ca/open-data-licence/">Open Government Licence – Toronto</a>.',
    'spawn-width': 'Fisheries and Oceans Canada, Pacific herring spawn index, 2026 edition. ' + OGL_CANADA,
    'maple-street': 'City of Vancouver, <a href="https://opendata.vancouver.ca/explore/dataset/public-trees/">Public Trees</a>. Contains information licensed under the <a href="https://opendata.vancouver.ca/pages/licence/">Open Government Licence – Vancouver</a>.',
    'gilford-sign': ('Adapted from Ville de Montréal, <a href="https://www.donneesquebec.ca/recherche/dataset/vmtl-toponymes">Répertoire historique des toponymes</a>, '
                     '<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. H. W. Hopkins, 1879, BAnQ. '
                     'Resized <a href="https://commons.wikimedia.org/wiki/File:Montr%C3%A9al_1879._Le_Plateau_Mont_Royal._(5242596027).jpg">atlas detail by Philippe Du Berger</a>, '
                     '<a href="https://creativecommons.org/licenses/by/2.0/">CC BY 2.0</a>.'),

    'snow-melt': 'Province of British Columbia, <a href="https://catalogue.data.gov.bc.ca/dataset/705df46f-e9d6-4124-bc4a-66f54c07b228">manual snow surveys</a>. ' + OGL_BC,
    'coast-fog': 'Canadian airport weather reports archived from the <a href="https://aviationweather.gov/data/api/">NOAA Aviation Weather Center</a>. The views are illustrations.',
    'woodside-ferry': 'Halifax Regional Municipality, Halifax Transit Ferry Passenger Counts. <a href="https://data-hrm.hub.arcgis.com/pages/open-data-licence">HRM Open Data Licence</a>.',
    'sockeye-cycle': 'Fisheries and Oceans Canada, <a href="https://open.canada.ca/data/en/dataset/c48669a3-045b-400d-b730-48aafe8c5ee6">NuSEDS</a>, Adams River late sockeye, natural adult spawner estimates. ' + OGL_CANADA,
    'chocolate-lake': 'Halifax Regional Municipality, LakeWatchers. <a href="https://data-hrm.hub.arcgis.com/pages/open-data-licence">HRM Open Data Licence</a>.',
    'drive-days': 'Data provided by Backblaze, <a href="https://www.backblaze.com/blog/backblaze-drive-stats-for-q1-2025/">Drive Stats for Q1 2025</a>. Rates calculated from failures and drive-days.',
    'ontario-rewind': 'Data provided by the <a href="https://www.ieso.ca/en/power-data/data-directory">Independent Electricity System Operator</a>. The replay uses the first demand report saved for that hour.',
    'twin-flashes': 'US Government sensor data via <a href="https://cneos.jpl.nasa.gov/fireballs/">NASA/JPL CNEOS</a>. The illustration marks reported heights at peak brightness.',
    'pigeon-post': 'RFC Editor, <a href="https://www.rfc-editor.org/rfc-index.xml">RFC index</a>. Counts include only direct updates in the selected edition.',
    'two-norths': 'NOAA and British Geological Survey, <a href="https://www.ncei.noaa.gov/products/world-magnetic-model">World Magnetic Model 2025</a>. Flat drawing for November 28, 2026.',
    'shop-search': 'Fictional shop with uniform orders. The bars count modelled row checks. They do not measure time.',
    'request-deadlines': 'Treasury Board of Canada Secretariat, Access to Information and Privacy Statistics. ' + OGL_CANADA,
    'muon-pairs': 'McCauley, Thomas (2014). <a href="https://doi.org/10.7483/OPENDATA.CMS.4M97.3SQ9">Events with two muons from 2010</a>. CERN Open Data Portal, CC0.',
    'rink-waves': 'ISED, Canadian Table of Frequency Allocations (2026). CRTC 2011-369. Rink length from NHL Rule 1.2. ' + OGL_CANADA,
    'phone-bills': ('<a href="https://www.ccts-cprst.ca/report/annual-report-2024-2025/#:~:text=CCTS%20Data%20Licence">'
                    'Contains information licensed by CCTS under its data license.</a>'),
    'ix-pair': ('The CAIDA UCSD <a href="https://www.caida.org/catalog/datasets/peeringdb/">PeeringDB Dataset</a>, December 21, 2026.'),
    'algorithmwatch': 'Treasury Board of Canada Secretariat, Government of Canada AI Register. ' + OGL_CANADA,
    'gc-subdomain-watch': 'Government of Canada departments and agencies directory, including Internet Archive captures.',
    'peyto-summers': ('WGMS (2026): <a href="https://doi.org/10.5904/wgms-fog-2026-02-10">Fluctuations '
                      'of Glaciers (FoG) Database</a>. World Glacier Monitoring Service (WGMS), Zurich, Switzerland.'),
    'steelquota': 'Global Affairs Canada, steel tariff rate quota utilization reports.',
    'premiumshift': 'Alberta Automobile Insurance Rate Board, September 2026 profile estimates.',
    'sameflight': 'Canadian Transportation Agency, decisions on air travel complaints. Seats represent distinct decision numbers.',
    'stayregister': 'City of Toronto ward boundaries, registrations and profiles based on the 2021 Census. Contains information licensed under the <a href="https://open.toronto.ca/open-data-license/">Open Government Licence – Toronto</a>.',
    'forcescount': 'National Defence, Canadian Armed Forces personnel statistics. ' + OGL_CANADA,
    'remandwatch': 'Adapted from Statistics Canada, table 35-10-0154-01, under the <a href="https://www.statcan.gc.ca/en/reference/licence">Statistics Canada Open Licence</a>.',
    'removalrecord': 'Canada Border Services Agency, monthly reports to Parliament and removal statistics.',
    'tenancyclock': 'Tribunals Ontario, Average Days to First Hearing. © King’s Printer for Ontario.',
    'whalegrid': 'Fisheries and Oceans Canada, right whale notices and fishing boundaries. Shoreline adapted from <a href="https://www.naturalearthdata.com/">Natural Earth</a>.',
    'millshift': 'Adapted from Statistics Canada, Monthly Sawmills Survey, table 16-10-0017-01, under the <a href="https://www.statcan.gc.ca/en/reference/licence">Statistics Canada Open Licence</a>.',
    'maidoutcomes': 'Health Canada, 2025 annual report on medical assistance in dying in Canada, table 2.1a.',
    'paymentrail': 'Payments Canada participant directory and KOHO product notice.',
    'claimqueue': 'Immigration and Refugee Board of Canada, Refugee Protection Division monthly volumes.',
    'droughtclock': 'Agriculture and Agri-Food Canada, Canadian Drought Monitor. Place names from GeoNames, CC BY 4.0.',
    'campusshift': 'Adapted from Statistics Canada table 37-10-0232-01.',
    'megawattqueue': 'Alberta Electric System Operator, Connection Project Lists.',
    'erhours': 'Nova Scotia Department of Health and Wellness, Open Government Licence – Nova Scotia.',
    'toxicitytrends': 'Public Health Agency of Canada and partners, Health Infobase.',
    'populationledger': 'Adapted from Statistics Canada quarterly population estimates.',
    'dentalreach': 'Health Canada, Canadian Dental Care Plan statistics.',
    'shelternights': 'City of Toronto, Open Government Licence – Toronto. Weather from Environment and Climate Change Canada.',
    'courtclock': 'Adapted from Statistics Canada tables 35-10-0028-01 and 35-10-0029-01.',
    'flockwatch': 'Canadian Food Inspection Agency, published investigations and orders.',
    'defencebench': 'Scenario calculated with Statistics Canada table 36-10-0699-01.',
    'overflowatlas': 'City of Winnipeg, annual combined sewer overflow estimates.',
    'vancouver-crawl': ('Chart by CoolCode using aggregate counts from the City of Vancouver Archives, '
                        '<a href="https://archive-it.org/collections/8849">Archive-It collection 8849</a>.'),
    'skilloverlap': ('Adapted by Jeffrey Dyer from the <a href="https://www.onetcenter.org/database.html">O*NET 31.1 Database</a>, '
                     'U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), under '
                     '<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. CoolCode selected tasks, '
                     'converted ratings and calculated comparisons independently. USDOL/ETA has not reviewed or endorsed '
                     'this work. O*NET® is a trademark of USDOL/ETA.'),
    'mealreceipt': ('Adapted from Statistics Canada, <a href="https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810024501">'
                    'Table 18-10-0245-01</a>, October 2026. This does not constitute an endorsement by Statistics Canada of this product. '
                    'Rice bowl example from <a href="https://lumomeals.com/resources/meal-cost-calculator/">Lumo Meals</a>.'),
    'cardchronicle': ('Set information from <a href="https://mtgjson.com/downloads/all-files/#setlist">MTGJSON SetList</a>, '
                      'December 18, 2026. Unofficial fan project.'),
    'bricktimeline': ('Selected LEGO building instructions · <a href="https://www.lego.com/en-ca/service/buildinginstructions/10182">'
                      'Café Corner</a> and <a href="https://www.lego.com/en-ca/service/buildinginstructions/10255">'
                      'Assembly Square</a>. Independent comparison.'),
    'namewaves': ('Nova Scotia Vital Statistics, Top Twenty Baby Names. Contains information licensed under the '
                  '<a href="https://novascotia.ca/opendata/licence.asp">Open Government Licence – Nova Scotia</a>.'),
    'bikecounts': ('Bicycle counts from Halifax Regional Municipality, used under the '
                   '<a href="https://www.halifax.ca/home/open-data/open-data-licence">Open Data Licence</a>.'),
    'seabusclock': ('Route and arrival data used in this product or service is provided by permission of TransLink. '
                    'TransLink assumes no responsibility for the accuracy or currency of the Data used in this product '
                    'or service. <a href="https://www.translink.ca/about-us/doing-business-with-translink/'
                    'app-developer-resources/gtfs/gtfs-data">Schedule and terms</a>.'),
    'oldnews-oddities': ('Historic newspaper citations from the Library of Congress, '
                         '<a href="https://www.loc.gov/collections/chronicling-america/">Chronicling America</a>.'),
    'bankrates': ('Bank of Canada, Valet series. Chart by CoolCode. '
                  '<a href="https://www.bankofcanada.ca/terms/">Bank of Canada terms of use</a>.'),
    'fxreceipt': ('Bank of Canada exchange rate observations. Calculation by CoolCode. '
                  '<a href="https://www.bankofcanada.ca/terms/">Bank of Canada terms of use</a>.'),
    'benefitcalendar': ('Source · Government of Canada '
                        '<a href="https://www.canada.ca/en/services/benefits/calendar.html">benefit payment dates</a>.'),
    'iqaluit-eggs': ('Nunavut Food Price Survey. <a href="https://www.gov.nu.ca/en/copyright">'
                     'Copyright © Government of Nunavut</a>. Independent, non-commercial comparison by CoolCode.'),
    'welllayers': 'Alberta Water Well Information Database. ' + OGL_ALBERTA,
    'lightkeeper-history': ('Contains information published by the Canadian Coast Guard and Department of Fisheries '
                            'and Oceans licensed under the <a href="https://www.canada.ca/en/canadian-coast-guard/'
                            'corporate/publications/open-information-licence.html">Canadian Coast Guard Open '
                            'Information Licence</a>. This Information is available in its original format for free '
                            'download on the Canadian Coast Guard website and the Monthly Edition of the Notices to '
                            'Mariners (NOTMAR) website.'),
    'highway3-november': 'Historical DriveBC events. ' + OGL_BC,
    'bc-wineries': ('Licensed Establishments in B.C. and BC Gazetteer. Outline from '
                    '<a href="https://www.naturalearthdata.com/">Natural Earth</a>. ') + OGL_BC,
    'federal-it-incidents': 'Shared Services Canada, Critical Incidents. ' + OGL_CANADA,
    'border-standards': 'Canada Border Services Agency, monthly service standards. ' + OGL_CANADA,
    'canopycensus': ('Township Tree Inventory. Contains information licensed under the '
                     '<a href="https://www.tol.ca/connect/freedom-of-information-and-data-use/open-data-licence">'
                     'Open Government License – Township of Langley</a>.'),
    'carecompass-overlap': 'Alberta Child Care Information, quarterly releases. ' + OGL_ALBERTA,
    'mobile-overlap': 'Adapted from ISED ISP Roads. ' + OGL_CANADA,
    'coutts-february': 'Canada Border Services Agency, historical border wait times. ' + OGL_CANADA,
    'opc-receipts': 'Office of the Privacy Commissioner of Canada · Access to Information release A-2026-00044, December 18, 2026. Counts by CoolCode.',
    'insolvencyatlas': ('Office of the Superintendent of Bankruptcy, Innovation, Science and Economic '
                        'Development Canada. Contains information licensed under the '
                        '<a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>.'),
    'harvestcompare': ('Source · FAO, <a href="https://www.fao.org/faostat/en/#data/QCL">FAOSTAT</a>, '
                       'Crops and livestock products. Chart by CoolCode.'),
    'licencestreets': ('Business licence records from the City of Vancouver. Contains information licensed under the '
                        '<a href="https://opendata.vancouver.ca/pages/licence/">Open Government Licence – Vancouver</a>.'),
    'langleychanges': ('Active building permits, Township of Langley. Contains information licensed under the '
                       '<a href="https://www.tol.ca/connect/freedom-of-information-and-data-use/open-data-licence">'
                       'Open Government Licence – Township of Langley</a>.'),
    'aidatlas': 'Global Affairs Canada · <a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>. Country outlines from <a href="https://www.naturalearthdata.com/">Natural Earth</a>.',
    'aircheckdiary': 'Broadcaster logs filed with the CRTC.',
    'auroratrace': 'Five-minute averages by Aurora Trace using <a href="https://intermagnet.org/data_conditions.html">Natural Resources Canada via INTERMAGNET</a> · <a href="https://creativecommons.org/licenses/by-nc/4.0/">CC BY-NC 4.0</a>.',
    'ballothistory': 'Official results from Elections Canada, Elections Ontario and <a href="https://elections.bc.ca/resources/results/provincial-election-results/">Elections BC</a>.',
    'bankfamily': 'Adapted from OSFI’s Who we regulate under the <a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>.',
    'broadbandatlas': 'ISED broadband data · <a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>.',
    'buoybench': 'Data from Environment and Climate Change Canada. Contains information licenced under the <a href="https://eccc-msc.github.io/open-data/licence/readme_en/">Data Server End-use Licence of ECCC</a>.',
    'canadaboard': 'Adapted from Statistics Canada tables 18-10-0004 and 14-10-0287 and the Bank of Canada policy rate.',
    'carbench': 'Natural Resources Canada fuel consumption ratings · <a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>.',
    'cityglow': 'Maps adapted from NASA Earth Observatory composites by Joshua Stevens, using Suomi NPP VIIRS data from Miguel Román, NASA GSFC. Regional statistics adapted from <a href="https://datacatalog.worldbank.org/search/dataset/0066940/space2stats-monthly-annual-black-marble-nighttime-lights">World Bank Space2Stats</a>, NASA Black Marble · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.',
    'coalbelow': 'Nova Scotia Geological Survey. Contains information licensed under the Open Government Licence – Nova Scotia.',
    'collisionledger': 'Transport Canada road collision statistics.',
    'datadrawer': 'UK Department for Transport and DVLA, licensed vehicles in Great Britain. Contains public sector information licensed under the <a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/">Open Government Licence v3.0</a>.',
    'eclipseatlas': 'Predictions by Fred Espenak, NASA’s Goddard Space Flight Center. Map outlines from <a href="https://www.naturalearthdata.com/">Natural Earth</a>.',
    'edge-map': 'Country outlines from <a href="https://www.naturalearthdata.com/">Natural Earth</a> at 1:110 million.',
    'mapeditions': 'Public domain maps by Canadian government departments, digitized by the <a href="https://ocul.on.ca/topomaps/faq/">Ontario Council of University Libraries Geo Community</a>.',
    'meetbytime': 'Halifax Transit schedule data from Halifax Regional Municipality.',
    'mergerdiary': 'Competition Bureau merger reports. Contains information licensed under the Open Government Licence – Canada.',
    'mintmarks': 'Source · Royal Canadian Mint circulation figures.',
    'mushroomcalendar': 'Aggregated observations by iNaturalist contributors. Individual observation credits and licences appear in Mushroom Calendar.',
    'namesforget': 'Canadian Geographical Names Database. Contains information licensed under the Open Government Licence – Canada.',
    'noticegarage': 'Transport Canada vehicle recalls. Contains information licensed under the Open Government Licence – Canada.',
    'offshorerecords': 'Source · International Consortium of Investigative Journalists, Offshore Leaks Database.',
    'onionpulse': 'Data by The Tor Project, published under CC0.',
    'orbitalcensus': 'Orbit periods from CelesTrak SATCAT.',
    'parkingledger': 'Contains information licensed under the <a href="https://open.toronto.ca/open-data-licence/">Open Government Licence – Toronto</a>.',
    'petitionpulse': 'House of Commons of Canada. Independent summary of dates, topics and aggregate counts.',
    'phishintel': 'Data from the Canadian Centre for Cyber Security study, Figure 7.',
    'plantatlas': 'Plant names and distribution data from Canadensys VASCAN (CC0).',
    'platesolvelab': 'Source · Astrometry.net, Leo Triplet example.',
    'plumediary': 'Terra/MODIS imagery from NASA’s Global Imagery Browse Services (GIBS). Daily discharge data from the Water Survey of Canada.',
    'powerreturn': 'Source · Hydro-Québec, sampled historical outage estimates.',
    'prizepaths': 'Source · Nobel Prize Outreach, Nobel Prize data.',
    'publicartatlas': 'City of Victoria Open Data. Hands of Time by Crystal Przybille.',
    'publicservicepulse': 'Treasury Board of Canada Secretariat. Contains information licensed under the <a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>.',
    'rackexpiry': 'Support dates from <a href="https://endoflife.date/php">endoflife.date</a>.',
    'radarscenes': 'Medians calculated by CoolCode from the <a href="https://registry.opendata.aws/deafrica-waterbodies/">Digital Earth Africa Waterbodies Monitoring Service</a>, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.',
    'radarscope': 'Hourly traffic chart by CoolCode using <a href="https://radar.cloudflare.com/">Cloudflare Radar</a> data, <a href="https://creativecommons.org/licenses/by-nc/4.0/">CC BY-NC 4.0</a>.',
    'railcrossings': 'Transport Canada. Contains information licensed under the <a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>.',
    'recipemath': 'Health Canada, Canadian Nutrient File. Contains information licensed under the <a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>.',
    'recreationatlas': 'Statistics Canada and local source providers. Contains information licensed under the <a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>.',
    'registrarwatch': 'Quarterly reports from the <a href="https://cybercrimeinfocenter.org/">Cybercrime Information Center</a> at Interisle Consulting Group.',
    'riverpulse': 'Environment and Climate Change Canada. Contains information licensed under the <a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>.',
    'sanctionsledger': 'Global Affairs Canada. Contains information licensed under the <a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>.',
    'satpasses': 'Pass calculated by CoolCode from dated <a href="https://celestrak.org/">CelesTrak</a> orbital elements.',
    'sciencearcade': 'Kepler observations from NASA. CoolCode displays part of the light curve as a prediction exercise.',
    'servicepromise': 'Treasury Board of Canada Secretariat. Contains information licensed under the <a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>.',
    'setlistatlas': 'Concert records from the <a href="https://archive.org/details/etree">Live Music Archive</a>.',
    'shieldcheck': 'CoolCode measurements on a <a href="https://urlhaus.abuse.ch/">URLhaus</a> sample.',
    'signalrelics': 'Collection data from the <a href="https://collection.sciencemuseumgroup.org.uk/">Science Museum Group</a>.',
    'skyarchive': 'Source · <a href="https://mast.stsci.edu/">Mikulski Archive for Space Telescopes</a>.',
    'snowcourses': 'Contains information licensed under the <a href="https://pub.data.gov.bc.ca/license/OGL-vbc2.0.pdf">Open Government License – British Columbia</a>.',
    'springclock': 'Source · NatureWatch PlantWatch archive, August 2026.',
    'streamatlas': 'Station directory · <a href="https://www.radio-browser.info/">Radio Browser</a>.',
    'streetworkdiary': 'Halifax Regional Municipality · Cityworks requests under the <a href="https://data-hrm.hub.arcgis.com/pages/open-data-licence">HRM Open Data Licence</a>.',
    'sunledger': 'Source · <a href="https://power.larc.nasa.gov/">NASA POWER</a>.',
    'townheritage': 'Adapted from the <a href="https://data.unesco.org/explore/dataset/whc001/">UNESCO World Heritage List, WHC001</a>. Selected fields and grouping by CoolCode under <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>.',
    'trailglass': 'Contains information licensed under the <a href="https://www.tol.ca/connect/freedom-of-information-and-data-use/open-data-licence">Open Government License – Township of Langley</a>.',
    'translink': 'Route and arrival data used in this product or service is provided by permission of TransLink. TransLink assumes no responsibility for the accuracy or currency of the Data used in this product or service.',
    'warningreplay': 'Contains modified information from Environment and Climate Change Canada, distributed under the <a href="https://eccc-msc.github.io/open-data/licence/readme_en/">ECCC data licence</a>. Map context from <a href="https://www.naturalearthdata.com/">Natural Earth</a>.',
    'watershedjourney': 'Adapted from the BC Freshwater Atlas. Contains information licensed under the <a href="https://www2.gov.bc.ca/gov/content/data/open-data/open-government-licence-bc">Open Government Licence – British Columbia</a>.',
    'webhistory': 'Source · <a href="https://httparchive.org/">HTTP Archive</a>.',
    'wordtimeline': 'Source · <a href="https://books.google.com/ngrams/">Google Books Ngram Viewer</a>, July 2024 release.',
    'workplacesafety': 'Contains information licensed under the <a href="https://www.ontario.ca/page/open-government-licence-ontario">Open Government Licence – Ontario</a>.',
    'wrongdoings': 'Source · Treasury Board of Canada Secretariat. Contains information licensed under the <a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>.',
    'postmark-openings': ('Source · Library and Archives Canada, <a href="https://www.canada.ca/en/library-archives/'
                          'collection/research-help/postal-heritage/post-offices-postmasters.html">Post offices and '
                          'postmasters, 1851 to 1981</a> (RG3-D-3), December 18, 2026 extract. Map from '
                          '<a href="https://www.naturalearthdata.com/">Natural Earth</a>.'),
    'glacierledger': ('WGMS (2026): <a href="https://doi.org/10.5904/wgms-fog-2026-02-10">Fluctuations '
                      'of Glaciers (FoG) Database</a>. World Glacier Monitoring Service (WGMS), Zurich, Switzerland.'),
    'benchmarkwalk': ('Contains information licensed under the <a href="https://pub.data.gov.bc.ca/license/OGL-vbc2.0.pdf">'
                      'Open Government License – British Columbia</a>.'),
    'tidedial': ('<a href="https://tides.gc.ca/en/licence-agreement">Canadian Hydrographic Service licence notice '
                 '(clause 10)</a> · This product is not to be used '
                 'for navigation. This product was made by or for the User Jeffrey Dyer and contains '
                 'intellectual property (Data) of the Canadian Hydrographic Service of the Department of '
                 'Fisheries and Oceans. The copyrights in the Data are and remain the property of His Majesty '
                 'the King in Right of Canada and shall not be sold, licensed, leased, assigned or given to a '
                 'third party. The incorporation of the Data in this product does not constitute an '
                 'endorsement or an approval of this product by the Canadian Hydrographic Service, the '
                 'Department of Fisheries and Oceans or His Majesty the King in Right of Canada. '
                 '<a href="https://tides.gc.ca/en/web-services-offered-canadian-hydrographic-service">Source and limits</a>'),
    'ballparkdiary': 'The information used here was obtained free of charge from and is copyrighted by '
                     'Retrosheet. Interested parties may contact Retrosheet at '
                     '"<a href="https://www.retrosheet.org/">www.retrosheet.org</a>".',
}
# These subpages reuse the same 1995 scores, RPM listings and Toronto observations.
DECADE_NOTICE = (
    FULL_NOTICES['ballparkdiary'] + ' RPM chart credits adapted from '
    '<a href="https://en.wikipedia.org/wiki/List_of_number-one_singles_of_1995_(Canada)">Wikipedia contributors</a>, '
    '<a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>. '
    'Environment and Climate Change Canada daily highs. ' + OGL_CANADA)
HALIFAX_TIMES = (
    'Halifax Transit, November 2026 schedule under the '
    '<a href="https://data-hrm.hub.arcgis.com/pages/open-data-licence">Halifax Open Data Licence</a>.')
FULL_NOTICES.update({
    'quebec-ring': ('Terra MODIS true colour, January 20 and August 16, 2022. '
                    '<a href="https://science.nasa.gov/earth/earth-observatory/a-modern-lake-in-an-ancient-crater-149414/">NASA Earth Observatory on Manicouagan</a>. '
                    'We acknowledge the use of imagery provided by services from '
                    '<a href="https://nasa-gibs.github.io/gibs-api-docs/">NASA’s Global Imagery Browse Services (GIBS)</a>, '
                    'part of NASA’s Earth Science Data and Information System (ESDIS).'),
    'warmer-below': ('NOAA National Centers for Environmental Information, '
                     '<a href="https://www.ncei.noaa.gov/products/world-ocean-atlas">World Ocean Atlas 2023</a>. '
                     'March and August 2015–2022 mean temperatures for the 1° cell centred at 42.5°N, 63.5°W.'),
    'mint-metals': ('Environment and Climate Change Canada, '
                    '<a href="https://open.canada.ca/data/en/dataset/40e01423-7728-429c-ac9d-2954385ccdfb">National Pollutant Release Inventory</a>, '
                    'facility 4820, 2000–2025, checked December 8, 2026. Copper and its compounds and nickel and its compounds, '
                    'releases to air converted from tonnes to kilograms. ' + OGL_CANADA),
    'falling-tide': ('<a href="https://github.com/jsdyer/tide-and-dark/blob/094a48eea0539cff58db610d512bdc63845d0ed5/web/daylight.json">December 28, 2026 predictions</a>. '
                     + FULL_NOTICES['tidedial']),
    'same-wait': ('Immigration, Refugees and Citizenship Canada, '
                  '<a href="https://www.canada.ca/content/dam/ircc/documents/json/data-ptime-en.json">processing time estimates</a>. '
                  '<a href="/processinghistory/series/supervisa/PH.csv">Philippines super visa series and capture dates</a>, '
                  'September 9, November 4 and December 2, 2026.'),
    'onemoreminute': HALIFAX_TIMES,
    'pocketfreenet': (HALIFAX_TIMES + ' Environment and Climate Change Canada, Halifax Stanfield 8202251. '
                      + OGL_CANADA + ' RPM chart adapted from '
                      '<a href="https://en.wikipedia.org/wiki/List_of_number-one_singles_of_1995_(Canada)">Wikipedia contributors</a>, '
                      '<a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>.'),
    'awaywatts': ('Simulated meter readings. Environment and Climate Change Canada, Toronto Pearson 6158731, '
                  '<a href="https://api.weather.gc.ca/collections/climate-daily?lang=en">daily lows</a> for November 2026. ' + OGL_CANADA),
    'stamptray': ('Six original illustrations with fictional postmarks. Compare the '
                  '<a href="/postmarkplaces/records/names/langley-prairie/">Langley Prairie records</a> for May 1911.'),
    'routefold': ('<a href="https://data-tol.opendata.arcgis.com/datasets/db1c6b25041447f19b0bc7a0fa4e4f82_0">Township of Langley Trails</a>, '
                  'record 305, December 22, 2026, and <a href="/canopycensus/langley/">Canopy Census</a>, December 18, 2026. '
                  'Contains information licensed under the '
                  '<a href="https://www.tol.ca/connect/freedom-of-information-and-data-use/open-data-licence">Open Government License – Township of Langley</a>.'),
    'datethetape': DECADE_NOTICE,
    'dialaday': DECADE_NOTICE,
    'samesky': (FULL_NOTICES['satpasses'] + ' City coordinates adapted from '
                '<a href="https://www.geonames.org/">GeoNames</a> under '
                '<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.'),
    'yarnweather': ('Environment and Climate Change Canada, Toronto station 6158350, '
                    '<a href="https://api.weather.gc.ca/collections/climate-daily?lang=en">daily highs</a> for 1995. ' + OGL_CANADA),
})
PREVIEW_CREDITS = {
    'rushhour': 'Toronto Parking Authority · Bike Share Toronto ridership, 2025 · Contains information licensed under the Open Government Licence – Toronto.',
    'regentdash': 'Canadian Automotive Museum · 1957 Dodge Regent · original dashboard illustration.',
    'sevenschools': 'British Columbia · Twenty-fourth annual report of the public schools, 1894–95 · printed pages 260 and 274.',
    'hotelturn': 'Public Services and Procurement Canada · 2026 city rate limits · Open Government Licence – Canada.',
    'rainbowtrout': 'Ontario Ministry of Natural Resources · Fish stocking · Open Government Licence – Ontario.',
    'supplierpair': 'City of Surrey · 2025 Statement of Financial Information, p. 132 · City of Burnaby · 2024 Statement of Financial Information, p. 77.',
    'clamcases': 'Dominion Bureau of Statistics · Fisheries Statistics of Canada, 1931 · Table I, p. 84.',
    'buffaloelk': 'Parks Canada · Wildlife Crossing Structures – Banff · records 24 and 25 · Open Government Licence – Canada.',
    'driveprice': 'Radio Shack Canada · The Pilot, May 18, 1983 · Memorial University of Newfoundland Digital Archives Initiative.',
    'shuttertrip': 'NASA/JPL Center for Near Earth Object Studies · U.S. Government sensor data · January 30, 2026 at 10:25:37 UTC.',
    'bookrace': 'Project Gutenberg · L. M. Montgomery, Anne of Green Gables (45) and Sara Jeannette Duncan, The Imperialist (5301) · CoolCode word estimates.',
    'postalpair': 'Library and Archives Canada · Post offices and postmasters · RG3-D-3 · Halifax Sub Office no. 21, IdNumber 26239.',
    'wreckcalendar': 'Maritime Museum of the Atlantic · Marine Heritage Shipwrecks Database · Open Government Licence – Nova Scotia.',
    'cartflip': 'Adapted from Statistics Canada · Table 18-10-0245-01 · Monthly average retail prices for selected products.',
    'marsrings': 'IAU · USGS Gazetteer of Planetary Nomenclature · Mars, crater diameters.',
    'namerace': 'Statistics Canada · Table 17-10-0147-01 and Statistics Iceland · MAN11103 (CC BY 4.0) · Boys born in 2021.',
    'boatsplit': 'Halifax Transit · Transit Ferry Passenger Counts · Halifax Regional Municipality, <a href="https://data-hrm.hub.arcgis.com/pages/open-data-licence">HRM Open Data Licence</a>.',
    'noterace': 'Bank of Canada · Table B4 · Counterfeits passed into circulation, annual series.',
    'rackpins': 'City of Ottawa · Historical Cultural Spaces Inventory · Public Art · <a href="https://ottawa.ca/en/city-hall/get-know-your-city/open-data#open-data-licence-version-2-0">City of Ottawa Open Data Licence 2.0</a>.',
    'pulsarrace': 'Max Planck Institute for Gravitational Physics · Einstein@Home discoveries J1913+1102 and J2039−5617 · Rounded spin rates.',
    'parkfinish': 'Parks Canada, attendance at national historic sites. Contains information licensed under the Open Government Licence – Canada.',
    'jaysseries': 'The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at "www.retrosheet.org".',
    'glowrace': 'World Bank Space2Stats, annual NASA Black Marble radiance by reporting area (CC BY 4.0). Maps adapted from Joshua Stevens, NASA Earth Observatory, using Suomi NPP VIIRS data from Miguel Román, NASA GSFC, via NASA GIBS.',
    'oilshelf': 'Canadian Food Inspection Agency, Food fraud report 2024–25. Targeted sampling. Original bottle illustration by CoolCode.',
    'eclipserace': 'Eclipse Predictions by Fred Espenak, NASA GSFC. Place points adapted from GeoNames cities500 (CC BY 4.0). Discs show local eclipse geometry.',
    'chequepiles': 'Receiver General for Canada, domestic paper cheques, July 2026. Contains information licensed under the Open Government Licence – Canada. Stack heights are illustrative.',
    'breadtill': 'Dominion Bureau of Statistics, Urban Retail Food Prices, 1914–59. Urban Canada series, scan page 52. Original illustration by CoolCode.',
    'chartcomeback': 'Library and Archives Canada, RPM, items 2376 and 768. Original record sleeves and calendar by CoolCode.',
    'slowweb-pool': 'CoolCode simulation using <a href="https://www.chebucto.ns.ca/Chebucto/FundRaising/fr_modemphone.html">Chebucto Community Net’s historical modem and line sponsorship figures</a>.',
    'stampduel': 'Packet offers from L. M. Staebler, The Canadian Philatelist, January 1892, scan page 2. Royal Philatelic Society of Canada. Original illustrated envelopes by CoolCode.',
    'dianacodes': 'CRTC, Canadian Music Selections Database, October 22, 2026. Contains information licensed under the Open Government Licence – Canada.',
    'firstscreen': 'Public Service Commission of Canada, GC Jobs, 2026–27 partial file. Contains information licensed under the Open Government Licence – Canada.',
    'planetbirthdays': 'K2-137 b orbital period from Adams et al. (2021) via the NASA Exoplanet Archive. The orbit and cake are illustrations.',
    'humhunt': 'Simulated ceiling hum. Repetition alone cannot identify a sound source.',
    'blinklog': 'Simulated outage. The light timings alone cannot establish a cause.',
    'sunletter': ('CoolCode shadow model using <a href="https://aa.usno.navy.mil/faq/sun_approx">US Naval Observatory equations</a> '
                  'and <a href="https://gml.noaa.gov/grad/solcalc/calcdetails.html">NOAA’s refraction correction</a>.'),
    'printproof': 'CoolCode test chart. The amount trimmed depends on the printer and order settings.',
    'thatone': 'Illustrated practice shelf with fictional products and prices.',
    'tansley': 'Adapted from Ville de Montréal, <a href="https://www.donneesquebec.ca/recherche/dataset/vmtl-toponymes">Répertoire historique des toponymes</a>, entry 2138, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. Illustrated sign and English summary by CoolCode.',
    'eightprints': 'Original illustrations based on the Sun 660 and Polaroid’s explanation of eight-sheet film packs. Prices are editable examples.',
    'liftgap': 'Ontario Technical Standards and Safety Authority, elevator outage records. Two reports from 45 Railroad St in Brampton.',
    'earthrace': 'Daily length-of-day estimates from the International Earth Rotation and Reference Systems Service, EOP 20u24 C04. The replay magnifies the finish gap 200 times.',
    'mangotags': 'Contains information licensed under the Open Government Licence – Toronto. City of Toronto, Licensed Dog and Cat Names.',
    'firegap': 'Adapted from Statistics Canada, <a href="https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3510019301">Table 35-10-0193-01</a>. Counts of reported residential fires.',
    'guestbook': 'MDN Browser Compatibility Data, CC0. The guestbook is a simulation in your browser.',
    'missingyear': 'Annual frequencies from Google Books Ngram Viewer, July 2024 edition. The illustrated front page is fictional.',
    'fridgegame': 'ENERGY STAR, certified residential refrigerators available in Canada. Annual costs use an example rate.',
    'camprace': 'Adapted from Nova Scotia Open Data, <a href="https://data.novascotia.ca/datasets/4zt7-x443">Natural Resources Camping Parks Reservation Data</a>.',
    'techdates': 'Object dates from the <a href="https://collection.sciencemuseumgroup.org.uk/">Science Museum Group</a>. Illustrations by CoolCode.',
    'ghostgame': 'West Point Lighthouse Museum and Tourism PEI. The story is local folklore.',
    'observatory': 'CoolCode’s <a href="/observatory/data/case.json">19 monitoring runs on December 25, 2026</a>. The replay simulates reusing recent results.',
    'robotwatch': 'CoolCode, Robot Watch archive. Aggregate pageview counts for Data Drawer, December 24, 2026.',
    'junkdrawer': 'Adapted from Statistics Canada, Table 38-10-0154-01. Each percentage refers to households with that type of item to dispose of.',
    'daybudget': 'Adapted from Statistics Canada, Table 45-10-0104-01. Population averages in hours multiplied by 60.',
    'dialback': 'Adapted from Statistics Canada, Table 22-10-0099-01. Shares of radio listening time for people aged 12 and over.',
    'bbsatlas': 'Annual FidoNet nodelists via <a href="https://nodelist.fidonet.cc/nodelists">NodelistDB</a>. Counts cover ordinary entries with matching prefixes.',
    'boxing-day-bbs': 'Annual FidoNet nodelists via <a href="https://nodelist.fidonet.cc/nodelists">NodelistDB</a>. Counts cover ordinary entries with matching prefixes.',
    'directorydays': 'Adapted from the <a href="https://archive.org/details/dmoz-rdf-20150327">DMOZ contributors’ RDF</a> under <a href="https://creativecommons.org/licenses/by/3.0/">CC BY 3.0</a>. Branch counts and matches with <a href="https://tranco-list.eu/list/N4ZGW">Tranco N4ZGW</a>, Le Pochat et al., NDSS 2019.',
    'skinparade': 'Internet Archive <a href="https://archive.org/details/winampskins">Winamp Skins collection</a>. The chart groups archive publication dates. The swatches summarize an archive thumbnail.',
    'winamp-day': 'Internet Archive <a href="https://archive.org/details/winampskins">Winamp Skins collection</a>. The chart groups archive publication dates. The swatches summarize an archive thumbnail.',
    'pluginera': 'Derived from <a href="https://download.flashpointarchive.org/archive/databases/14.0.3/">Flashpoint Archive</a> database records. Counts describe preserved titles with known release years.',
    'tldtimeline': '<a href="https://www.iana.org/domains/root/db">IANA Root Zone Database</a> and WHOIS, with ICANN 2012 round delegation dates.',
    'usenetatlas': 'Big Eight group directories archived by ISC. Counts refer to names listed on each date.',
    'sharewareshelf': 'Internet Archive, Tucows software collection. Timing assumes a sustained line speed.',
    'last-floppy': 'Internet Archive, Tucows software collection. Timing assumes a sustained line speed.',
    'browserwars': 'MDN Browser Compatibility Data (CC0). These illustrations use a modern browser.',
    'firstonline': 'Adapted from Statistics Canada, Adult Literacy and Life Skills Survey, 2003, Table 5. ' + OGL_CANADA,
    'dotcomledger': 'Amazon and eBay consolidated income statements in annual filings with the US Securities and Exchange Commission.',
    'shipcheck': ('U.S. CDC Vessel Sanitation Program reports saved December 22, 2026. '
                  'Cruise Line Agencies of Alaska schedules for the 2027 season. Calls can change.'),
    'starlisten': ('Breakthrough Listen, <a href="https://seti.berkeley.edu/listen2019/opendata.html">'
                   '2019 data release</a>. The round trip assumes an immediate reply.'),
    'faxmap': 'Adapted from Statistics Canada, Adult Literacy and Life Skills Survey, 2003, Table 6. ' + OGL_CANADA,
    'cointray': 'Source · Royal Canadian Mint circulation figures for six denominations, 1997.',
    'birthdayradio': ('Breakthrough Listen, <a href="https://seti.berkeley.edu/listen2019/opendata.html">'
                      '2019 data release</a>. Simulated return time using the distance in Table 2.'),
    'potholerace': 'City of Edmonton, monthly pothole claims, 2010–2014.',
    'debtgame': 'Public Accounts of Canada, 2025–26 debt decisions, all three approval columns. ' + OGL_CANADA,
    'evreceipts': 'Transport Canada, November 2026 EVAP requests, by recipient region. ' + OGL_CANADA,
    'drifttracks': 'Fisheries and Oceans Canada, University of Kiel deep drifters, 1990. Lines join observations three hours apart.',
    'testedshelf': 'Health Canada, 2023–24 USB charger compliance verification project. The samples were targeted.',
    'arrivalclock': 'Statistics Canada, 2021 Census table 98-10-0504-01. Bars use each mode’s own peak.',
    'brandtrail': 'Selected company announcements. The two transactions closed on April 3, 2023.',
    'stillplayable': 'Epic Games service notice. Availability depends on the edition and platform.',
    'internetgraveyard': 'Xbox announcement about Mixer’s closure. The chart counts selected services only.',
    'streaminghistory': 'Spotify launch announcements. Dates refer to the market shown.',
    'sparecycles': 'Einstein@Home research results. The dials show published rates on a slower clock.',
    'libraryperks': 'Selected Canadian library pages checked December 23, 2026. Ticket costs vary by title.',
    'mailhistory': 'Microsoft and Google announcements from 2004. The message count assumes an empty inbox.',
    'card-monthly': 'Fictional card terms and spending in Canadian dollars.',
    'price-review': 'Fictional receipt and offer. Check the seller’s conditions before applying.',
    'customs-invoice': 'Fictional courier charges in Canadian dollars.',
    'ontario-hydro': ('Simulated household. <a href="https://www.oeb.ca/rates-and-your-bill/electricity-rates">'
                      'Ontario Energy Board prices</a> effective November 1, 2026.'),
    'tfsa-check': 'Fictional statements and CRA entries.',
    'nanaimo-ferries': ('Example times and vehicle bookings. Check <a href="https://www.bcferries.com/current-conditions">'
                         'BC Ferries current conditions</a> before leaving.'),
    'federalcompetitions': 'Public Service Commission of Canada, GC Jobs advertisements. ' + OGL_CANADA,
    'jobadcompare': 'Employment and Social Development Canada, direct Job Bank postings. ' + OGL_CANADA,
    'whichbin': ('City of Toronto, Waste Wizard. Contains information licensed under the '
                 '<a href="https://open.toronto.ca/open-data-licence/">Open Government Licence – Toronto</a>.'),
    'schoolorbus': ('School listings and 2026–27 school calendar from the '
                    '<a href="https://www.hrce.ca/">Halifax Regional Centre for Education</a>.'),
    'afterthevote': ('Contains information licensed under the '
                     '<a href="https://opendata.vancouver.ca/pages/licence/">Open Government Licence – Vancouver</a>. '
                     'Follow-up reviewed by CoolCode.'),
    'parkingtimeline': ('Adapted from Ville de Montréal, '
                        '<a href="https://donnees.montreal.ca/dataset/stationnement-sur-rue-signalisation-courant">Signalisation</a> '
                        'and <a href="https://donnees.montreal.ca/dataset/geobase">Géobase</a>, '
                        '<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.'),
    'sliptoline': ('Independent illustration based on the Canada Revenue Agency’s '
                   '<a href="https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/5000-r/5000-r-25e.pdf">2025 federal return</a>.'),
    'tickercheck': ('Selected <a href="https://www.openfigi.com/api/documentation">OpenFIGI</a> ticker mappings, '
                    'December 19, 2026.'),
    'achievementatlas': ('Selected base sets from <a href="https://retroachievements.org/game/508">RetroAchievements '
                         'for Game Boy</a> and <a href="https://retroachievements.org/game/2022">NES</a>, '
                         'reviewed December 19, 2026.'),
    'gateclock-halifax': 'Illustrative times. Check your line at <a href="https://www.catsa-acsta.gc.ca/en/current-wait-times">CATSA</a>.',
    'mortgage-switching': 'Fictional loan offers and early repayment charges.',
    'toronto-rental-orders': ('City of Toronto, Municipal Licensing and Standards. Contains information licensed under the '
                              '<a href="https://open.toronto.ca/open-data-licence/">Open Government Licence – Toronto</a>.'),
    'gateclock': 'Illustrative times entered in the CoolCode calculator.',
    'ns-ferries': 'Crown copyright © Government of Nova Scotia. Independent comparison by CoolCode.',
    **OBSERVATION_CREDITS, **FULL_NOTICES,
    'bird-reversal': ('Environment and Climate Change Canada, Smith et al. (2026), '
                      '<a href="https://doi.org/10.18164/2422905c-2d82-4035-8217-252f62823a6e">Canadian Breeding Bird Survey trends</a>, '
                      'version 2024. ' + OGL_CANADA),
    'one-visit': ('Parks Canada, <a href="https://open.canada.ca/data/en/dataset/eaa1ff9c-a07c-4292-911c-612f39d81afb">'
                  'attendance from 2001–02 to 2018–19</a>. ' + OGL_CANADA),
    'three-sinkings': ('Maritime Museum of the Atlantic, <a href="https://news.novascotia.ca/en/2003/11/13/new-shipwreck-display-opens-maritime-museum">'
                        'the story of Erg</a>. Contains information licensed under the '
                        '<a href="https://support.novascotia.ca/services/open-data-portal-licence">Open Government Licence – Nova Scotia</a>.'),
    'rink-twins': ('Adapted from Ville de Montréal, <a href="https://www.donneesquebec.ca/recherche/dataset/vmtl-patinoires-historique">'
                   'Patinoires</a>, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. ' + FULL_NOTICES['buoybench']),
    'three-titles': ('RPM chart positions from <a href="https://archive.org/details/rpm_dataset">RPMD scans</a>, Library and Archives Canada. '
                     'Adapted <a href="https://en.wikipedia.org/wiki/List_of_number-one_singles_in_Canada">annual lists by Wikipedia contributors</a>, '
                     '<a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>.'),
    'same-wind': FULL_NOTICES['buoybench'],
    'frost-gap': FULL_NOTICES['buoybench'],
    'langley-trains': 'Transport Canada, <a href="https://tc.canada.ca/en/rail-transportation/grade-crossings/grade-crossings-inventory">2023 Grade Crossings Inventory</a>. ' + OGL_CANADA,
    'march-closing': '© Government of the Northwest Territories, Department of Infrastructure. <a href="https://gnwt.ca/resources/historical-open-and-close-dates-winter-roads-ice-roads-and-ice-crossings">Winter road dates</a>, December 16, 2026. Intervals calculated from the dates.',
    'one-run': FULL_NOTICES['ballparkdiary'],
    'fiona-tides': FULL_NOTICES['tidedial'],
    'garry-footsteps': ('Story and historical account from <a href="https://parks.canada.ca/lhn-nhs/mb/fortgarry/'
                        'culture/blog/effrayante-spooky">Parks Canada</a>. Map from '
                        '<a href="https://www.naturalearthdata.com/">Natural Earth</a>.'),
    'mailpath': 'Fictional sample message supplied by CoolCode.',
    'explainthelight': 'Fireball record from <a href="https://cneos.jpl.nasa.gov/fireballs/">NASA/JPL CNEOS</a>.',
    'observatoryatlas': 'Map from <a href="https://www.naturalearthdata.com/">Natural Earth</a>.',
    'roadplanhistory': 'Source data © Province of Nova Scotia, Department of Public Works.',
}


def options(items):
    return ''.join(f'<option value="{h(k)}">{h(v)}</option>' for k,v in items.items())


def guided_examples(topics, cards, tools):
    """Resolve an explicitly illustrated task to one public example in the same tool."""
    by_id = {tool['id']: tool for tool in with_sections(tools) if tool['access'] == 'browser'}
    guides = {}
    for slug, topic in topics.items():
        for task in topic['tasks']:
            if 'preview' not in task:
                continue
            key = task['preview']
            tool = by_id.get(task['tool'])
            if not isinstance(key, str) or key not in cards or not tool or key in guides:
                raise ValueError(f'{slug}: choose a distinct gallery preview for {task["tool"]}')
            url = urlsplit(cards[key]['href'])
            allowed = {tool['url'], *(tool['url'] + case['path'] for case in tool.get('use_cases', []))}
            if url.scheme or url.netloc or url.path not in allowed:
                raise ValueError(f'{slug}: preview {key} must open {task["tool"]}')
            guides[key] = f'/topics/{slug}/#try-{key}'
    return guides


def topic_preview(r):
    credit = PREVIEW_CREDITS.get(r['id'])
    note = f'<small>{credit}</small>' if credit else ''
    return (f'<figure class="topic-preview"><a href="{h(r["href"])}">'
            f'<img src="{ASSETS}{h(r["image"])}" width="720" height="450" '
            f'loading="lazy" decoding="async" alt="{h(r["alt"])}">'
            f'<span>Open {h(r["project"])} <span aria-hidden="true">→</span></span></a>{note}</figure>')


def card(r, featured, guide=None):
    key = r['id']
    credit = PREVIEW_CREDITS.get(key)
    # Keep source links outside the clickable card and within its grid row.
    note = f'<small>{credit}</small>' if credit else ''
    if guide:
        note = (f'<a class="guide-link" href="{h(guide)}">Follow the steps'
                f'<span class="sr-only"> for {h(r["project"])}</span></a>') + note
    height = ' style="height:auto"' if note else ''
    loading = '' if featured else ' loading="lazy"'
    return f'''<article data-group="{r['group']}" data-kind="{r['kind']}">
<a class="instrument"{height} href="{h(r['href'])}" aria-labelledby="{key}-title {key}-action">
<img{loading} src="{ASSETS}{r['image']}" alt="{h(r['alt'])}" width="720" height="450">
<span class="project">{h(r['project'])}</span>
<h3 id="{key}-title">{h(r['title'])}</h3>
<p>{h(r['description'])}</p>
<span class="action" id="{key}-action">{h(r['action'])} <span aria-hidden="true">→</span></span>
</a>{note}</article>'''


def build(stage, root, tools):
    data = json.loads((root/'data/visual-gallery.json').read_text())
    date.fromisoformat(data['modified'])
    groups = data['groups']
    known = {t['url'] + suffix for t in with_sections(tools) if t['access']=='browser'
             for suffix in ['', *(case['path'] for case in t.get('use_cases', []))]}
    known.update(guide['href'] for guide in connections.guides(root))
    known.update("/" + page.parent.relative_to(root).as_posix() + "/"
                 for page in (root / "topics/how-canada-works").glob("*/index.html"))
    cards = {}
    destinations = set()
    for r in data['cards']:
        key = r['id']
        path = urlsplit(r['href'])
        image = root/ASSETS.strip('/')/r['image']
        if (not re.fullmatch('[a-z0-9-]+',key) or key in cards or r['href'] in destinations
                or path.netloc or path.scheme or not path.path.startswith('/') or '..' in path.path.split('/')
                or path.path not in known
                or r['group'] not in groups or r['kind'] not in KINDS
                or not all(r[k].strip() for k in ('title','description','project','action','alt'))
                or not re.fullmatch(r'[a-z0-9-]+\.webp',r['image']) or not image.is_file()):
            raise ValueError(f'Check visual example {key}')
        cards[key] = r
        destinations.add(r['href'])
    guides = guided_examples(json.loads((root/'data/topics.json').read_text()), cards, tools)
    featured = data['featured']
    if len(set(featured)) != 3 or not set(featured) <= cards.keys():
        raise ValueError('Choose three different gallery examples')
    sections, jumps, ordered = [], [], []
    for slug, title in [('start','Try these first'), *groups.items()]:
        rows = ([cards[k] for k in featured] if slug=='start' else
                [r for k,r in cards.items() if r['group']==slug and k not in featured])
        if not rows:
            continue
        ordered.extend(rows)
        jumps.append(f'<li><a href="#{slug}">{h(title)}</a></li>')
        sections.append(f'<section class="gallery-group" aria-labelledby="{slug}"><h2 id="{slug}">{h(title)}</h2>'
                        '<div class="instruments">'+''.join(card(r,slug=='start',guides.get(r['id'])) for r in rows)+'</div></section>')
    url = ORIGIN+ROUTE
    title = 'Interactive charts, maps and visual data tools'
    description = f'Explore {len(cards)} interactive examples. Compare earthquake shaking, border waits, public spending and more. Pick a chart to open the records behind it.'
    schema = dict({'@context':'https://schema.org','@type':'CollectionPage'},url=url,name=title,
        description=description,inLanguage='en-CA',dateModified=data['modified'],
        breadcrumb={'@type':'BreadcrumbList','itemListElement':[
            {'@type':'ListItem','position':i,'name':name,'item':ORIGIN+path}
            for i,(name,path) in enumerate([('CoolCode','/'),('Topics','/topics/'),('Visual data tools',ROUTE)],1)]},
        mainEntity={'@type':'ItemList','numberOfItems':len(cards),'itemListElement':[
            {'@type':'ListItem','position':i,'item':{'@type':'WebPage','name':r['title'],
             'description':r['description'],'url':ORIGIN+r['href'],'image':ORIGIN+ASSETS+r['image']}}
            for i,r in enumerate(ordered,1)]})
    page = stage/ROUTE.strip('/')/'index.html'
    content = page.read_text()
    values = dict(TITLE=title,DESCRIPTION=description,COUNT=str(len(cards)),GUIDED=str(len(guides)),IMAGE=ASSETS+ordered[0]['image'],
                  ALT=h(ordered[0]['alt']),GROUPS=options(groups),KINDS=options(KINDS),JUMPS=''.join(jumps),
                  CARDS='\n'.join(sections),SCHEMA=json.dumps(schema,ensure_ascii=False).replace('<',r'\u003c'))
    for ext in ['css','js']:
        asset = stage/ASSETS.strip('/')/('gallery.'+ext)
        values[ext.upper()] = sha256(asset.read_bytes()).hexdigest()[:12]
    for k,v in values.items():
        content = content.replace('{{'+k+'}}',v)
    page.write_text(content)
    return dict(modified=data['modified'],images=[ORIGIN+ASSETS+r['image'] for r in ordered])
