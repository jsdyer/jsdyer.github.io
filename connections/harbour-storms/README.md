# Halifax storm timeline

The browser reads the published Storm Tracks gauge archive on each load. New storms appear automatically when they include Bedford Institute station 00491 and use the same quarter-hour format. If the gauge interval or period convention changes, update hourly() in app.js. Counts pasted into the page stay in memory.

Follow the parent README to build and publish. Check the peak link against Storm Tracks. In the original Fiona window the maximum is +0.634 m at 2022-09-24 04:30 UTC. The original Dorian window reaches +1.377 m at 2019-09-07 20:30 UTC. Each window has 48 hourly rows. Fill the template, enter zero for one hour and leave another blank. Only the first should count as supplied. Test duplicate hours, negatives and out-of-window timestamps, then change storms and confirm the input clears.

The hour selector starts at the highest observed difference. It reads the same
rows as the hourly table. Check the first and last hours, return to Peak,
then try an hour with no samples and a visitor-supplied count of zero. Confirm
the replay link uses the UTC instant of the selected reading. Storm changes
reset the selection and clear supplied counts.
