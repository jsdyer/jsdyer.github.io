# Test a GitHub referral

**[Open the CoolCode referrer test](https://coolcode.ca/about/#referrer-test)**

Click the link above directly from the rendered GitHub page. Copying and pasting the address into a new tab usually removes the referring site. A reload tests a different kind of navigation.

The result on the About page comes from this browser. If the browser supplied GitHub as the referring site, the test should show `github.com`. If it shows **No usable referrer**, there is no reliable way for the destination to tell that you clicked here. The fragment opens the test panel. It carries no source label, tracking code or visitor ID.

The page sends its usual single pageview where counting is enabled. The experiment creates no additional event. The browser can show your own result immediately. The [private report](https://coolcode.ca/admin/#statistics) names a referring site only after three covered pageviews from that site in one UTC day. Several pageviews can come from one person.
