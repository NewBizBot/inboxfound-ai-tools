"""Refresh the standalone notebook after a change to the skill's CSV reader."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def generate():
    cells = []

    def cell(kind, identifier, text):
        entry = {"id": identifier, "cell_type": kind, "metadata": {}, "source": text.strip().splitlines(keepends=True)}
        if kind == "code":
            entry.update(execution_count=None, outputs=[])
        cells.append(entry)

    cell("markdown", "intro", """
# Which emails are worth checking again?
**InboxFound · CSV recovery lab**

Run all cells to audit a fictional export. See the unresolved share, exclude duplicates and calculate the maximum cost of a second check. No API key, packages or live mailbox checks are required.

For a real file, choose a format and enable upload in step 2. Colab transfers uploads to a Google-hosted runtime. Use authorized files only, keep your notebook private and disconnect and delete the runtime when done. For processing on your device, use the [browser audit](https://inboxfound.com/tools/catch-all-email-recovery?utm_source=colab&utm_medium=notebook) or [offline skill](https://github.com/NewBizBot/inboxfound-ai-tools/tree/main/skills/inboxfound).
""")
    skill = (HERE.parent / "skills/inboxfound/scripts/preview.py").read_text()
    reader = skill[skill.index("SOURCES ="):skill.index("def main()")]
    cell("code", "rules", """
#@title 1. Load the audit rules
import csv
import io
import re
from collections import Counter
from decimal import Decimal

""" + reader)
    cell("code", "input", '''
#@title 2. Choose a sample or upload your export
source = "zerobounce" #@param ["apollo", "zerobounce", "millionverifier", "generic"]
upload_file = False #@param {type:"boolean"}
price_per_decisive_result = "0.002" #@param {type:"string"}
headers = {"apollo": "Email,Email Status", "zerobounce": "Email Address,ZB Status",
           "millionverifier": "Email,Result", "generic": "email,status"}
sample = headers[source] + """
row1@example.org,catch_all
row2@example.org,unknown
row3@example.org,valid
row4@example.org,invalid
row5@example.org,catch_all
row5@example.org,unknown
"""
def read_export():
    if not upload_file:
        return sample.encode()
    from google.colab import files
    uploaded = files.upload()
    if len(uploaded) != 1:
        raise ValueError("Choose one CSV or TSV.")
    raw = next(iter(uploaded.values()))
    if len(raw) > 1_000_000:
        raise ValueError("Keep only email, verdict and any InboxFound status column. Maximum 1 MB.")
    return raw

summary, eligible = None, []
price = Decimal(price_per_decisive_result)
if not price.is_finite() or price < 0 or price > 1:
    raise ValueError("Enter the USD rate per decisive verdict, between 0 and 1.")
summary, eligible = audit(read_export(), source)
print("Your export" if upload_file else "Sample data")
print(f"Rows in list       {summary['rows']:,}")
print(f"Unresolved         {summary['unresolved']:,} ({summary['unresolved_percent']}%)")
print(f"Excluded           {summary['excluded_unresolved']:,}")
print(f"Ready to recheck   {summary['eligible']:,}")
print(f"Cost ceiling       USD {price * len(eligible):,.6f}")
''')
    cell("markdown", "interpret", """
### Interpret the estimate
Repeated addresses are excluded in full. The reader also skips malformed addresses and previously checked rows. An unresolved label alone cannot establish deliverability. Only a confirmed valid result from a new check counts as recovered.

The rate above is editable. Check [current prices](https://inboxfound.com/pricing?utm_source=colab&utm_medium=notebook) before budgeting. The ceiling assumes every eligible address gets a valid or invalid result.

### 3. Optional filtered download
Enable the next cell to save just email and status. The CSV contains addresses, so keep it private. If you decide to run actual checks, open [Bulk Verify](https://inboxfound.com/app/bulk?utm_source=colab&utm_medium=notebook), upload the file and review the cost before confirming.
""")
    cell("code", "download", '''
#@title Download eligible rows in Colab
download_csv = False #@param {type:"boolean"}
if download_csv and eligible:
    import tempfile
    from pathlib import Path
    from google.colab import files
    # The Colab download is asynchronous. A private temporary folder survives until runtime deletion.
    output = Path(tempfile.mkdtemp()) / "inboxfound-recovery.csv"
    with output.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["email", "status"])
        writer.writerows(eligible)
    files.download(str(output))
''')
    return {"cells": cells, "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}}, "nbformat": 4, "nbformat_minor": 5}


if __name__ == "__main__":
    (HERE / "InboxFound_CSV_Audit.ipynb").write_text(json.dumps(generate(), indent=1, ensure_ascii=False) + "\n")
