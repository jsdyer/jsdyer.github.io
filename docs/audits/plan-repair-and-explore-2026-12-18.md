# Five new tools and a fridge comparison

By Jeffrey Dyer · 18 December 2026

## When did the Argyle interchange appear in the plan?

Open [Highway 103 at Argyle](https://coolcode.ca/roadplanhistory/#project=argyle). The 2025–26 plan listed work in 2025–26. In the next edition, the [previous-year status table on PDF page 33](https://novascotia.ca/tran/highways/5yearplan/highway-plan-2026-27.pdf#page=33) says “Moved Out”. The same edition lists the project in 2028–29, 2029–30 and 2030–31 on PDF pages 24, 27 and 30. A listing can cover one phase of a project. Check the wording before drawing conclusions about start or completion dates.

Search for Aerotech. The same table reports “Completed” for the connector. Filter for Yarmouth to find Argyle again. The [five editions](https://coolcode.ca/roadplanhistory/#sources) cover major projects. The archive has 188 planning entries and 68 status entries. A project can appear several times. For a visual check, open [Seal Island](https://coolcode.ca/roadplanhistory/#project=seal-island) and follow the camera link. A recent image cannot establish a construction milestone.

## When does one extra year make the repair worth it?

In [Repair Receipt](https://coolcode.ca/repairreceipt/), start with the fictional refrigerator. The new unit costs $1,200 for ten years of expected service. Under the example’s straight-line assumption each year of service costs $120. The old unit costs $30 more per year to run. A four-year repair therefore breaks even at 4 × ($120 − $30) = $360. At a $400 quote, replacement saves $40 over four years. Change the repair life to five years and repair saves $50.

Compare the amount due today with the cost of the service used. The remaining-life credit is an estimate. It does not put cash back in the buyer’s pocket.

## Can two energy labels change the answer?

Open [Appliance Plate](https://coolcode.ca/applianceplate/#a=2359704&b=4005825) and compare the annual electricity use of ENERGY STAR models [2359704](https://www.energystar.gov/productfinder/product/certified-residential-refrigerators/details/2359704) and [4005825](https://www.energystar.gov/productfinder/product/certified-residential-refrigerators/details/4005825). The labels give 439 and 298 kWh per year. The 141 kWh difference costs $28.20 per year at 20¢ per kWh. Swap the models twice and confirm that the purchase price difference changes sign each time.

Follow the repair link. Only both public IDs and energy ratings travel in the fragment. With Repair Receipt’s own example rate of 15¢ per kWh and four years of service, the break-even quote becomes 4 × ($120 − $21.15) = $395.40. Check the label link to return to the same two models. Quotes and utility rates stay on their original page.

## Will the same component cable work on two GameCubes?

Compare the [North American DOL-001](https://coolcode.ca/consolechronicle/#model=gc-us-001&display=component) and DOL-101 in Console Chronicle. Check the actual socket and the manual. The first model has Digital AV Out for the component cable. The later DOL-101 lacks that socket. Select composite instead, then follow the signal into [Analog Bench](https://coolcode.ca/analogbench/#mode=connect&source=game&output=composite&target=hdmi). Check the direction of conversion and whether the display accepts the signal.

## Can you balance a lighthouse on your hand?

The [Illusion Lab](https://coolcode.ca/illusionlab/) example compares the projected height of an 18 m lighthouse at 75 m with the width of an 18 cm palm at 0.75 m. Each length divided by its distance gives 0.24. Move the tower to 150 m and it projects at half the palm width. Move the hand to 1.5 m to match them again. Check the side view for alignment. Print the shot card or save it as a PNG before heading out.

## Which parts of a story are documented?

In [Haunt Atlas](https://coolcode.ca/hauntatlas/), compare the sound of footsteps in the Lower Fort Garry story with the dates and locations of the buildings. Look up Banff Springs and reveal the evidence. Compare it with Montmorency Falls. Look for an independent record of each event. A source telling a ghost story documents that version of the tale.

## Repeat the checks

Run the six visitor tasks with Playwright and Chromium installed. The runs use the public tools at 360 and 1280 CSS pixels. They leave external publisher pages for manual source checks. The Seal Island and Analog Bench links are separate release checks.

```sh
python3 scripts/replay_litmus.py --tool roadplanhistory --tool repairreceipt \
  --tool applianceplate --tool consolechronicle --tool illusionlab --tool hauntatlas \
  --report /tmp/plan-repair-and-explore.json
```
