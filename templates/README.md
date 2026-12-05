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
| change_type | `replace` (whole paragraph substituted), `amend_words` (some words in a paragraph substituted), `delete`, `insert`, `append` (an Explanation, proviso or note added to a paragraph) |
| para_no | paragraph changed, or for `insert` the new paragraph's number, written like `5(11)`, `219J`, `5(11)(a)`, `4(1)(va)` |
| anchor_para | for `insert`: the paragraph it is inserted after, for your reference (not scored) |
| effective_date | YYYY-MM-DD |
| notes | e.g. "cross-reference 219J does not exist in new numbering" |

A row is correct when amendment_ref, change_type and para_no match (spaces ignored).

### Counting rules (how many rows one instruction gives)

| Instruction | Rows |
| --- | --- |
| A paragraph or sub-paragraph substituted | 1 `replace`, para_no of that paragraph |
| Some words substituted inside a paragraph | 1 `amend_words` |
| A paragraph deleted | 1 `delete` |
| A whole chapter deleted and substituted with a new chapter | 1 `replace`, para_no `Chapter V` |
| A chapter's paragraphs deleted "except ..." | 1 `delete` per top-level paragraph actually deleted |
| New definitions or sub-paragraphs inserted | 1 `insert` per new item, e.g. `4(1)(va)`, `4(1)(vb)`, `5(14)` |
| A new chapter or section inserted | 1 `insert` per new top-level paragraph in it, e.g. `5A`, `5B`, `5C` |
| An annex inserted | 1 `insert`, para_no `Annex-V` |
| An Explanation / proviso / note added | 1 `append`, para_no of the paragraph |

Write para_no the way it would be cited: `4(1)(xv)(A)` for "(xv)(A)" inserted under 4(1).

## data/corrections.csv: parser fixes (raw files are never edited)

| column | meaning |
| --- | --- |
| ref_no | document |
| para_no | paragraph as the parser produced it |
| field | `para_no` or `text` |
| wrong | what the parser produced |
| right | the correct value |
| reason | why |
