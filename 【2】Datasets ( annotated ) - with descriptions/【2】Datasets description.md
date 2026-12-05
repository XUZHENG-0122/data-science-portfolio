# Dataset descriptions

## Files

| File | Records | Description |
| --- | ---: | --- |
| `【2A】Pre-modelling dataset（22127 records）.xlsx` | 22,127 | Raw corpus after de-duplication and the first noise screen. Contains the original comments before semantic coding. |
| `【2B】Data after deep noise removal (20,314 records).xlsx` | 20,314 | Corpus after the second (deep) noise removal. Pure hashtag posts, advertising and off-topic threads are removed. |
| `【2C】Annotation manual.docx` | — | The coding manual given to the human annotators: field definitions, three worked examples, ten quiz items and a list of common errors. |
| `【2D】The final dataset ( annotated version ).xlsx` | 20,314 | **The working dataset.** All six dimensions coded, including the extended pain-point and event labels. Every figure in `【5】` is derived from this file. |

## Worksheet structure

All workbooks use `Sheet1`. Column A holds the record number; the annotation
columns start at E.

| Col | Field | Type |
| --- | --- | --- |
| A | `序号` | record number 1–20,314 |
| B | `帖子ID` | platform post identifier |
| C | `数据组别` | thread group `G1`–`G2534` |
| D | `原文` | comment text |
| E | `发言者类型` | single label, 9 classes |
| F | `所持态度立场` | single label, 7 classes |
| G | `治理痛点类型` | multi-label, 12 classes + 无法识别 |
| H | `新治理痛点类型` | multi-label, extended labels (exploratory) |
| I | `事件类型和后果` | multi-label, 8 classes + 无法识别 |
| J | `新事件类型和后果` | multi-label, extended labels (exploratory) |
| K | `城市及行政区` | city and district |
| L | `具体地点` | specific place names |
| M | `具体单一事件` | one incident per thread in 5W+1H form |
| N | `治理意见和建议（主类）` | multi-label, 10 categories |
| O | `治理意见和建议（子类）` | multi-label, specific demand phrases |

Multi-label fields separate values with `|`. A record may carry several labels, so
label counts exceed the record count.

Full field definitions and coding rules are in
`../【4】Codebook - Research explanation documentation/【4】Codebook.md`.
