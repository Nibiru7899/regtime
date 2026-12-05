# Templates for the hand-kept files in data/

Copy these into `data/` (which git ignores) and fill them by hand.

```powershell
New-Item -ItemType Directory -Force data\raw, data\gold
copy templates\manifest.csv data\manifest.csv
copy templates\corrections.csv data\corrections.csv
copy templates\changes_hand.csv data\gold\changes_hand.csv
```

## data/manifest.csv: one row per downloaded document

| column | meaning |
| --- | --- |
| ref_no | RBI reference number exactly as printed, e.g. `RBI/2025-26/123 DoR.XYZ.REC.1/...` |
| title | Title as printed |
| type | `direction`, `amendment` or `circular` |
| entity_type | e.g. `SFB` |
| issue_date | YYYY-MM-DD |
| effective_date | YYYY-MM-DD, the date the changes take effect for everyone |
| early_adoption | `yes` if the document lets a bank adopt it earlier in full, else `no` |
| amends | for an amendment: ref_no of the Direction it changes (that Direction must also be in the manifest); blank otherwise |
| file | file name inside `data/raw/` |
| source_url | the page you downloaded it from |
| downloaded_on | YYYY-MM-DD |
| notes | anything odd (wrong cross-references, unclear dates) |

## data/gold/changes_hand.csv: the phase 1 score key (your own reading)

One row per change an amendment makes. Fill it from reading the amendment, never from the parser's output.

| column | meaning |
| --- | --- |
| amendment_ref | ref_no of the amendment (as in the manifest) |
| target_ref | ref_no of the Direction it changes |
| change_type | `replace` (whole paragraph substituted), `amend_words` (some words in a paragraph substituted), `delete`, `insert` |
| para_no | paragraph changed, or for `insert` the new paragraph's number, written like `5(11)`, `219J`, `5(11)(a)` |
| anchor_para | for `insert` only: the paragraph it is inserted after (blank otherwise) |
| effective_date | YYYY-MM-DD |
| notes | e.g. "cross-reference 219J does not exist in new numbering" |

## data/corrections.csv: parser fixes (raw files are never edited)

| column | meaning |
| --- | --- |
| ref_no | document |
| para_no | paragraph as the parser produced it |
| field | `para_no` or `text` |
| wrong | what the parser produced |
| right | the correct value |
| reason | why |
