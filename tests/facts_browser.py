"""Exercise the facts collection, its source links and one complete quiz."""
from urllib.parse import urljoin, urlsplit

from playwright.sync_api import expect


def check_facts(browser, base):
    page = browser.new_page(viewport={"width": 375, "height": 812}, has_touch=True)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    try:
        bank = page.goto(base + "/facts/bank.json").json()
        page.goto(base + "/facts/")
        featured = page.locator('#fact-feature [data-feature="link"]')
        original = featured.get_attribute("href")
        first_row = next(row for row in bank if row["permalink"] == original)
        for field in ("record", "source"):
            assert page.locator(f'#fact-feature [data-feature="{field}"]').get_attribute("href") == first_row[field]
        page.locator("#fact-shuffle").click()
        expect(featured).not_to_have_attribute("href", original)

        shuffled = next(row for row in bank if row["permalink"] == featured.get_attribute("href"))
        assert shuffled["topic"] != first_row["topic"]
        expect(page.locator('#fact-feature [data-feature="record"]')).to_contain_text(shuffled["toolName"])
        library = page.locator("#library-query")
        library.fill("zzzzz-no-results")
        expect(page.locator("#library-count")).to_have_text("0 matching facts")
        library.fill(shuffled["toolName"].lower())
        target = page.locator(f'#library-matches a[href="{shuffled["permalink"]}"]')
        expect(target).to_have_text(shuffled["fact"])
        target.click()
        proof = page.locator("#" + shuffled["id"])
        expect(proof.locator("details")).to_have_attribute("open", "")
        page.evaluate("Object.defineProperty(navigator, 'clipboard', {value:{writeText: async url => {window.copied = url}}})")
        proof.locator(".copy-fact").click()
        assert page.evaluate("window.copied") == page.url
        page.evaluate("() => { navigator.clipboard.writeText = async () => {throw Error('blocked')} }")
        proof.locator(".copy-fact").click()
        assert proof.locator("input[readonly]").input_value() == page.url
        expect(proof.locator(".proof-links a").first).to_have_text("Open in " + shuffled["toolName"])

        page.goto(base + "/facts/questions/")
        page.locator("#fact-search").fill("donations")
        answer = page.locator(".reader-question:visible").filter(has_text="7,486,063.66")
        answer.locator("summary").press("Enter")
        expect(answer.get_by_text("Check the evidence")).to_be_visible()
        expect(answer.get_by_text("Explore the record")).to_have_attribute("href", next(
            r["record"] for r in bank if r["id"] == "party-contributions-pooled"))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        page.locator("#fact-search").fill("Hamilton bike")
        page.locator('[data-kind="explore"]').click()
        expect(page.locator(".reader-question:visible")).to_have_count(1)
        expect(page.locator(".tool-question:visible")).to_have_attribute("href", "/dockdiary/cities/hamilton/")
        assert "Hamilton" not in page.url
        page.locator('[data-kind="answers"]').click()
        expect(page.locator("#fact-empty")).to_be_visible()
        page.go_back()
        expect(page.locator(".tool-question:visible")).to_have_count(1)
        page.locator("#fact-search").fill("")
        page.locator("#question-group").select_option("Maps and movement")
        expect(page.locator('a[href="/roadpulse/ontario/"].tool-question')).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        page.goto(base + "/facts/questions/?try=1")
        expect(page.locator(".reader-question:visible")).to_have_count(7)
        page.locator("#fact-search").fill("tuition")
        row = page.locator(".reader-question:visible")
        row.locator("summary").click()
        row.get_by_text("Try the numbers and see sources").click()
        model = page.locator('[data-model="tuition"]')
        expect(model.locator("output")).to_contain_text("136,164")
        model.get_by_label("Years").fill("2")
        expect(model.locator("output")).to_contain_text("68,082")
        model.get_by_text("Restore example").click()
        expect(model.locator("output")).to_contain_text("136,164")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        topic = bank[0]["topicSlug"]
        topic_records = [row for row in bank if row["topicSlug"] == topic]
        page.goto(base + f"/facts/{topic}/")
        search = page.locator("#fact-search")
        search.fill("zzzzz-unmatched-fact-zzzzz")
        expect(page.locator("#fact-empty")).to_be_visible()
        expect(page.locator("[data-fact-card]:visible")).to_have_count(0)
        search.fill(topic_records[0]["title"])
        expect(page.locator("#" + topic_records[0]["id"])).to_be_visible()
        search.fill("")
        expect(page.locator("[data-fact-card]:visible")).to_have_count(len(topic_records))

        page.goto(base + f"/facts/quiz/?topic={topic}")
        expect(page.locator("#quiz-topic")).to_have_value(topic)
        choices = page.locator("#quiz-options button")
        seen = set()
        rounds = min(5, len(topic_records))
        score = 0
        for n in range(rounds):
            expect(page.locator("#quiz-round")).to_have_text(f"Question {n + 1} of {rounds}")
            expect(choices).to_have_count(4)
            question = page.locator("#quiz-question").inner_text()
            row = next(row for row in topic_records if row["question"] == question)
            assert row["id"] not in seen, question
            seen.add(row["id"])
            assert set(choices.all_inner_texts()) == set(row["options"]), question
            answer = row["answer"] if n else next(v for v in row["options"] if v != row["answer"])
            selected = page.locator("#quiz-options").get_by_role("button", name=answer, exact=True)
            selected.focus()
            selected.press("Enter")
            score += int(answer == row["answer"])
            expect(page.locator("#quiz-score")).to_have_text(f"{score} correct")
            expect(page.locator("#quiz-reveal")).to_be_visible()
            expect(page.locator("#quiz-feedback")).not_to_be_empty()
            expect(page.locator("#quiz-fact")).to_contain_text(row["fact"])
            expect(page.locator("#quiz-method")).to_contain_text(row["method"])
            expect(page.locator("#quiz-options [data-result=correct]")).to_contain_text(row["answer"])
            assert all(option.is_disabled() for option in choices.all())
            assert urlsplit(page.locator("#quiz-proof").get_attribute("href")).path == urlsplit(row["permalink"]).path
            assert urlsplit(page.locator("#quiz-proof").get_attribute("href")).fragment == row["id"]
            assert page.locator("#quiz-record").get_attribute("href") == row["record"]
            assert page.locator("#quiz-source").get_attribute("href") == row["source"]
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), question
            page.locator("#quiz-next").click()
        summary = page.locator("#quiz-summary")
        expect(summary).to_contain_text(f"You got {score} of {rounds} right")
        assert {urlsplit(a.get_attribute("href")).fragment for a in summary.locator("a").all()} == seen
        page.locator("#quiz-again").click()
        expect(page.locator("#quiz-reveal")).to_be_hidden()
        expect(choices.first).to_be_enabled()
        expect(page.locator("#quiz-score")).to_have_text("0 correct")
        for _ in range(2):
            replayed = set()
            available = len(topic_records) - len(seen)
            for _ in range(rounds):
                question = page.locator("#quiz-question").inner_text()
                row = next(row for row in topic_records if row["question"] == question)
                assert row["id"] not in replayed
                replayed.add(row["id"])
                choices.first.click()
                page.locator("#quiz-next").click()
            assert len(replayed - seen) == min(rounds, available)
            seen.update(replayed)
            page.locator("#quiz-again").click()
        page.locator("#quiz-topic").select_option("")
        expect(page.locator("#quiz-question")).to_be_visible()
        assert "topic=" not in page.url
        assert not errors, errors
    finally:
        page.close()

    # Browse directly to evidence without executing JavaScript.
    context = browser.new_context(java_script_enabled=False)
    try:
        page = context.new_page()
        row = topic_records[0]
        page.goto(urljoin(base, row["permalink"]))
        item = page.locator("#" + row["id"])
        expect(item).to_be_visible()
        expect(item).to_contain_text(row["fact"])
        assert row["source"] in item.locator("a").evaluate_all("(links) => links.map(a => a.href)")
        assert row["record"] in item.locator("a").evaluate_all("(links) => links.map(a => a.href)")
        page.goto(base + "/facts/questions/")
        expect(page.locator('.tool-question[href="/dockdiary/cities/hamilton/"]')).to_be_visible()
        page.goto(base + "/facts/quiz/")
        expect(page.locator('noscript a[href*="/facts/"]').first).to_be_visible()
    finally:
        context.close()
