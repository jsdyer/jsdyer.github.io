"""Render the signed-in panel in isolation. Supply public observations, no owner token."""
from datetime import datetime, timezone
from playwright.sync_api import expect


def check_verification(browser,base,screenshots):
    for width in (360,1280):
        context=browser.new_context(viewport={'width':width,'height':1000})
        page=context.new_page()
        errors=[]
        page.on("pageerror",lambda exc:errors.append(str(exc)))
        page.goto(base+'/admin/?tool=gamblingregulatorwatch#verification')
        page.evaluate("""async at=>{
            const src=document.querySelector('script[type=module]').src.replace('sign-in.mjs','verification.mjs');
            const {initializeVerification}=await import(src);
            document.querySelector('#gate').hidden=true;
            const root=document.querySelector('#dashboard');
            root.replaceChildren(document.querySelector('#dashboard-layout').content.cloneNode(true));
            root.hidden=false; document.querySelector('#verification-panel').open=true;
            const catalog=await (await fetch('/assets/tool-catalog.json')).json();
            const subject='gamblingregulatorwatch';
            const tools=Object.fromEntries(catalog.map(t=>[t.id,{source:'unknown',collect:'na',import:'limited',
                publish:'pass',page:'pass',visitor:'unknown'}]));
            tools[subject].collect='failed';
            const panel=initializeVerification({signal:new AbortController().signal},catalog,()=>{});
            panel.update({checked_at:at,integrity:{tools:[]},rows:[],verification:{version:1,checked_at:at,tools,
                samples:{},delivery:{},editions:{},recovered:[],open:[{tool:subject,stage:'collect',state:'failed',
                tier:3,detail:'Earlier copy · Curaçao',observations:3,since:at,last:at}]}});
        }""",datetime.now(timezone.utc).isoformat())
        expect(page.locator('#v-path button')).to_have_count(7)
        expect(page.locator('#v-heading')).to_contain_text('Gambling Regulator Watch')
        expect(page.locator('#v-findings')).to_contain_text('Earlier copy · Curaçao')
        for step in ('source','collect','import','publish','page','render','visitor'):
            b=page.locator('#v-path [data-stage='+step+']')
            b.click()
            expect(b).to_have_attribute('aria-pressed','true')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.locator('#v-search').fill('Curacao')
        expect(page.locator('#v-tool option')).to_have_count(1)
        page.locator('#v-search').fill('not-an-existing-tool-123')
        expect(page.locator('#v-selected')).to_be_hidden()
        page.locator('#v-search').fill('')
        page.select_option('#v-filter','week')
        expect(page.locator('#v-tool option')).to_have_count(1)
        page.locator('#v-queue-count').click()
        page.locator('#v-queue button').first.click()
        expect(page.locator('#v-path [data-stage=collect]')).to_be_focused()
        assert not errors, errors
        context.close()
