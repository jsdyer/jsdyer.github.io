"""Construct a collection from one reviewed edition, with short, checkable evidence."""


def collection(slug, topic, publisher, source, snapshot):
    cards = []

    def add(key, path, title, fact, method, question, answer, alternatives, evidence):
        proof = [dict(label=label, value=str(value)) for label, value in evidence]
        cards.append(
            dict(
                id=f"{slug}-{key}",
                topic=topic,
                title=title,
                fact=fact,
                method=method,
                question=question,
                answer=str(answer),
                options=[str(answer), *alternatives],
                evidence=proof,
                record="https://coolcode.ca/" + path,
                source=source,
                publisher=publisher,
                snapshot=snapshot,
            )
        )

    return cards, add
