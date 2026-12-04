"""Keep acknowledgements in the unlisted preview, outside the public directory.

Edit templates/personal-thanks.html to add a credit. Describe a verified
contribution in your own words and link to its public use. Leave private
correspondence and personal contact details out of the repository.
"""
import shutil


def write(stage, root):
    # Run before add_preview_controls so themes and printing work here too.
    folder = stage / "v2/thanks"
    folder.mkdir(parents=True, exist_ok=True)
    for source, destination in (("html", "index.html"), ("css", "thanks.css")):
        shutil.copyfile(root / f"templates/personal-thanks.{source}", folder / destination)
