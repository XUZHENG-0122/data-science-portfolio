# Codebook — Research explanation documentation

**CISC7204 · Class A · Team 02**
*Identifying and Analyzing Governance Pain Points and Incidents of E-bikes*
*Based on Online Community Platform Data: A Case Study of Guangzhou, China*

This codebook documents **what each field means, how values were assigned, and how
the dataset was produced**. It is the reference for reading the data files in `【2】`
and for auditing the scripts in this folder.

---

## 1. Unit of analysis

Two levels are recorded in the same table:

- **Record** — one comment. 20,314 numbered records.
- **Discussion thread** — all comments under one post, identified by `数据组别`.
  2,534 threads; median 7 comments, largest 29 (excluding the self-collected batch
  described in §2).

Most statistics in the report are computed at the record level. Thread-level
analyses (single-incident extraction) use `数据组别`.

---

## 2. Dataset structure

`【2D】The final dataset ( annotated version ).xlsx`, worksheet `Sheet1`, 20,314 rows × 15 columns.

| Col | Field | Type | Description |
| --- | --- | --- | --- |
| A | `序号` | integer | Record number, 1–20,314 |
| B | `帖子ID` | text | Platform post identifier; empty for self-collected comments |
| C | `数据组别` | text | Thread group, `G1`–`G2534`; empty for self-collected comments |
| D | `原文` | text | Comment text, as posted |
| E | `发言者类型` | single label | Who is speaking — see §3.1 |
| F | `所持态度立场` | single label | Stance towards e-bike governance — see §3.2 |
| G | `治理痛点类型` | multi-label | Governance problems raised — see §3.3 |
| H | `新治理痛点类型` | multi-label | Extended pain-point labels (exploratory) — see §4.1 |
| I | `事件类型和后果` | multi-label | Incidents and outcomes — see §3.4 |
| J | `新事件类型和后果` | multi-label | Extended incident labels (exploratory) — see §4.2 |
| K | `城市及行政区` | text | City and district mentioned |
| L | `具体地点` | text | Specific place names mentioned |
| M | `具体单一事件` | text | One incident summarised per thread in 5W+1H form |
| N | `治理意见和建议（主类）` | multi-label | Governance demands, 10 main categories — see §3.6 |
| O | `治理意见和建议（子类）` | multi-label | Specific demand phrases (exploratory) |

**Multi-label fields** use `|` as the separator. A record may carry several labels;
label counts therefore exceed record counts.

---

## 3. Coding scheme

### 3.1 Speaker type (`发言者类型`, column E) — single label, 9 classes

| Label | Definition | Records |
| --- | --- | ---: |
| 市民 | Citizens. No identity is disclosed; includes comments that only criticise the city government or the urban environment | 12,451 |
| 电动自行车车主 | E-bike owners: riding, owning, or retrieving a towed bike | 4,559 |
| 潜在骑行群体 | Potential riders: considering, comparing or asking about buying | 1,271 |
| 行人 | Pedestrians: speaking as someone walking, or complaining about blocked sidewalks | 1,169 |
| 机动车司乘人员 | Motorists and passengers: explicitly driving or riding in a car | 467 |
| 有关部门 | Government departments: official tone, notices, policy releases | 211 |
| 新闻媒体 | News media: bylines, reporters, report format | 88 |
| 外地游客 | Out-of-town visitors: describing themselves as visiting Guangzhou | 75 |
| 电动自行车车主\|机动车司乘人员 | Dual identity: explicitly both rides and drives | 23 |

**Decision rule.** Identity must be stated in the text. "Cars block the lane" does
**not** make the speaker a motorist; only a first-person "I was driving" does.

### 3.2 Stance (`所持态度立场`, column F) — single label, 7 classes

| Label | Definition | Records |
| --- | --- | ---: |
| 中立 | Neutral. States facts or both sides; also used for sellers/transfer posts | 4,084 |
| 单纯负面评价 | Negative evaluation of enforcement or of the urban environment, without attacking e-bikes themselves | 4,057 |
| 反对电动自行车 | Opposes e-bikes: condemns the chaos, calls for bans or blanket restrictions | 3,386 |
| 立场不明 | Unclear stance: emoji-only, single words, or unreadable | 2,868 |
| 支持有关部门管控 | Supports enforcement: checks, fines, crackdowns | 2,244 |
| 不清楚执法规则 | Asks about rules: registration, fines, whether riding is allowed | 1,941 |
| 支持电动自行车 | Supports e-bikes: convenient, wants to buy, praises them | 1,734 |

**Key distinction.** *Opposes e-bikes* targets the vehicle; *negative evaluation*
targets enforcement or the city environment.

### 3.3 Governance pain points (`治理痛点类型`, column G) — multi-label, 12 classes + 无法识别

The original closed taxonomy. Covers **riding behaviour and road infrastructure**.

| Label | Definition | Mentions |
| --- | --- | ---: |
| 无法识别 | No identifiable governance problem, or plain chatter | 14,254 |
| 和机动车抢道 | Mixing with motor traffic, cutting in, sudden lane changes | 1,488 |
| 缺乏非机动车基础设施 | Missing, too narrow, or unusable cycle lanes and parking space | 1,406 |
| 占人行道停车或行驶 | Parking on or riding along sidewalks | 1,141 |
| 缺乏道路安全培训 | Dangerous riding: overloading, carrying passengers, carrying goods | 1,014 |
| 电动自行车不按交通信号灯行驶 | Running red lights, ignoring signals | 665 |
| 驾驶改装电动自行车 | Modified vehicles, added canopies | 640 |
| 驶入禁行区 | Entering expressways, tunnels, bridges and other prohibited zones | 582 |
| 机动车占非机动车道停车 | Motor vehicles parked in cycle lanes | 511 |
| 逆行 | Riding against traffic | 451 |
| 遮挡号牌 | Obscured plates, plates covered by masks | 377 |
| 超速行驶 | Speeding | 328 |
| 不戴头盔 | No helmet | 253 |

### 3.4 Events and outcomes (`事件类型和后果`, column I) — multi-label, 8 classes + 无法识别

Records **things that have actually happened**, not opinions.

| Label | Definition | Mentions |
| --- | --- | ---: |
| 无法识别 | No concrete incident mentioned | 16,119 |
| 被有关部门扣车或处罚 | Vehicle seized, towed or fined | 2,484 |
| 发生交通事故 | Collision with a vehicle or pedestrian | 664 |
| 存在购买电动自行车需求 | Explicit buying intent found in the thread | 476 |
| 出售电动自行车 | Seller transferring their own e-bike | 422 |
| 当事人在事故中死亡 | Fatality | 164 |
| 当事人驾车逃逸 | Rider fled the scene | 116 |
| 当事人在事故中受伤 | Injury | 110 |
| 火灾 | Fire | 70 |

**Rule.** Near-misses ("almost hit me") are **not** recorded as incidents; only
events that took place count.

### 3.5 Location (`城市及行政区` K, `具体地点` L)

- **City / district** — extracted, not inferred. Guangzhou's 11 districts are
  written in the form `广州市天河区`; other cities are recorded as written.
- **Specific place** — place names appearing verbatim in the text, separated by `|`.
  District names are not repeated here. `无` when no place is mentioned.

### 3.6 Governance recommendations (`治理意见和建议（主类）`, column N) — multi-label, 10 classes

Demands raised by commenters, consolidated from 3,151 sub-category phrases.

| Main category | What it covers | Mentions |
| --- | --- | ---: |
| 加强执法与监管 | Enforcement intensity, standards, targeted checks | 9,219 |
| 完善道路与设施 | Cycle lanes, road layout, charging facilities | 1,413 |
| 禁行与限制 | Full bans, zoned restrictions, opposition to blanket rules | 1,387 |
| 规范上牌与登记 | Registration process, plates, out-of-town plates | 1,332 |
| 提升骑行者素质 | Education, publicity, riding conduct | 1,003 |
| 完善法规与标准 | Legislation, liability, penalties, vehicle standards | 811 |
| 保障路权 | Right of way for pedestrians and cyclists | 741 |
| 规范停放与充电 | Parking management, home charging | 628 |
| 其他 | Residual | 468 |
| 优化公共交通 | Bus capacity, metro connections | 171 |

---

## 4. Derived and exploratory fields

### 4.1 Extended pain points (`新治理痛点类型`, column H)

334 distinct labels covering **institutional** problems the original 12 classes
cannot express — registration, enforcement practice, policy, market, charging,
vehicle standards. Examples: `上牌流程繁琐`, `执法标准不一`, `扣车后取车难`,
`假牌泛滥`, `入户充电隐患`.

These labels were induced by the model and consolidated manually. Where a label
matched an original class it was moved back into column G (1,051 records), so
column H holds only genuinely new categories.

**Status: exploratory.** Reported descriptively (word clouds), not covered by the
accuracy validation.

### 4.2 Extended incidents (`新事件类型和后果`, column J)

10 labels, dominated by `车辆与配件被盗`. Same status as §4.1.

### 4.3 Single incident (`具体单一事件`, column M)

For each thread, one concrete incident summarised in 5W+1H form:
time / place / actors / what happened / cause / consequence. Unstated elements are
left blank rather than filled with guesses. 8,484 records carry a summary; the
remainder are threads with no concrete incident.

---

## 5. Cleaning and counting rules

**Label parsing.** Labels are split on `|` (and on `、`, `，`, `,` when annotators
used them), whitespace is trimmed, and `无法识别` is excluded from counts.

**Percentages.** The denominator is the total number of valid label assignments in
the relevant column — not the number of records. A record with three labels
contributes to three categories.

**Record counts reported in this codebook** are mentions, so they sum to more than
20,314 for multi-label columns.

**Missing values.** Empty cell = the dimension does not apply to that record.
`无法识别` = the dimension applies but no label could be assigned. The two are not
interchangeable.

---

## 6. Pipeline and script index

Scripts are numbered in execution order. All are in this folder.

| No. | Script | Input → Output |
| --- | --- | --- |
| 1 | Web crawler | 18 hashtags → raw crawl results |
| 2 | Extract raw data | crawl results → `【2A】` |
| 3 | De-duplication | `【2A】` → de-duplicated corpus |
| 4 | First noise removal | de-duplicated corpus → 22,127 records |
| 5 | DeepSeek semantic modelling | 22,127 records → six coded dimensions |
| 6 | Deep noise removal | 22,127 → `【2B】` (20,314 records) |
| 7 | Single-incident extraction | `【2B】` → column M |
| 8 | Governance advice extraction | `【2B】` → columns N, O |
| 9 | Extended pain points | `【2B】` → columns H, J |
| 10 | Comprehensive data improvement | second-pass speaker/stance coding → `【2D】` |
| 11 | Accuracy validation | `【2D】` + human batches → confusion matrices |
| 12 | Data visualization | `【2D】` → figures |

Step 5 is the only stage that consumes API quota; its output is frozen in `【2D】`.

---

## 7. Counting conventions used in the figures

- **Sankey diagram** — counts every speaker–stance pair within each record. 23
  records carry a dual identity, giving 20,337 pairs from 20,314 records.
- **Pies** — share of valid label assignments in the relevant column.
- **Word clouds** — whole phrases ranked by frequency; font size scales as
  `(count / max_count) ** 0.33`; layout seeds are fixed (17 / 39 / 22) so the
  images are reproducible.

---

## 8. Reproducibility

`【3D】` reproduces every figure from `【2D】` alone. `【3A】`–`【3C】` document stages that
depend on a live crawler session, an API key and human annotators; their inputs and
outputs are preserved as data files instead. See `【1】/README.md` for the test-run guide.

---

## 9. Known limitations

- Single-platform corpus; participation and collection criteria shape distributions.
- Several records may describe the same real-world incident.
- Short, ironic and Cantonese comments bound achievable agreement, especially on
  the stance and incident dimensions.
- The extended label sets (§4) are exploratory and were not validated.
