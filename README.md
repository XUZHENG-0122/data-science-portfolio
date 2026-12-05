# Guangzhou E-Bike Governance: Pain Points, Incidents, and Public Stances

**Author:** XU ZHENG (MC632580) | CISC7204 Class A – Team 02 (Team Coordinator & Project Tracker)  
**Institution:** University of Macau (Master of Science in Data Science – Precision Medicine)

---

## 1. Research Question
What governance pain points and incident types emerge in Guangzhou's e-bike discussions on online community platforms, how do different stakeholder groups diverge in their stances, and how are these issues spatially distributed across Guangzhou's administrative districts?

## 2. Dataset Source and Permissions
- **Source:** Publicly accessible user posts and comments collected from Xiaohongshu (RedNote) using Guangzhou e-bike governance search keywords.
- **Scale:** 22,127 raw records (`【2A】`), refined via de-duplication and deep noise removal to **20,314 valid records** (`【2B】` & `【2D】`).
- **Usage & Responsible Sharing:** All datasets are anonymized and used strictly for academic coursework (CISC7204). No personal credentials, Xiaohongshu cookies, or paid DeepSeek API keys are exposed in this repository.

## 3. Repository Structure
- `images/` – Key visualizations displayed on the GitHub Pages portfolio.
- `【2】Datasets ( annotated ) - with descriptions/` – Pre-modelling dataset (`2A`), cleaned dataset (`2B`), human annotation manual (`2C`), and final annotated dataset (`2D`).
- `【3】ipynb documents/` – Jupyter notebooks covering web crawling (`3A`), DeepSeek LLM semantic coding (`3B`), human-vs-LLM accuracy validation (`3C`), and reproducible data visualization (`3D`).
- `【4】Codebook - Research explanation documentation/` – Python scripts and codebook documentation.
- `【5】Visual diagrams - interpret the research findings/` – Generated charts and per-dimension confusion matrices.
- `requirements.txt` – Python library dependencies.

## 4. Methods and Tools
- **Data Wrangling:** Python (`pandas`, `numpy`, `openpyxl`) for multi-stage de-duplication and noise filtering.
- **Semantic Coding & Validation:** DeepSeek LLM structured annotation across six dimensions (speaker type, stance, governance pain points, event outcomes, district/location, and citizen recommendations), validated against **584 matched human-annotated posts** (confusion matrices archived in Folder `【5】`).
- **Visualization:** `matplotlib`, `wordcloud`, `pypinyin`, and `pillow` to produce Sankey diagrams, combined pie/word-cloud figures, and district-level heatmaps evaluated against Alberto Cairo's five design criteria.

## 5. Key Findings
- **Stakeholder Divergence:** General residents (12,451 records) predominantly express negative or opposing stances toward e-bikes, whereas e-bike owners (4,582 records) display mixed stances spanning neutral, supportive, and unfamiliarity with enforcement rules.
- **Top Governance Pain Points:** Across 8,856 coded pain-point labels, competing with motor traffic (16.8%), insufficient non-motorized infrastructure (15.9%), and sidewalk riding/parking (12.9%) rank highest.
- **Spatial Concentration:** Tianhe District leads in mentions of cycling infrastructure gaps (39) and motor-lane competition (33), while Liwan and Haizhu exhibit distinct local governance challenges.

## 6. Limitations
- **Platform Bias:** Findings reflect discussions on a single social media platform (Xiaohongshu) and do not represent official city-wide incident rates or the entire resident population.
- **NLP Constraints:** Short, ironic, and Cantonese-dialect comments reduce automated stance classification accuracy (micro-F1 = 0.45), which is transparently documented in our accuracy validation.

## 7. Reproduction Instructions
Notebooks `【3A】` and `【3B】` require a live Xiaohongshu session and a paid DeepSeek API key, so their outputs are preserved as frozen datasets in Folder `【2】`. To reproduce all analysis outputs and visualizations from the final annotated dataset (`【2D】`):

```bash
# 1. Clone the repository
git clone https://github.com/XUZHENG-0122/data-science-portfolio.git
cd data-science-portfolio

# 2. Create a virtual environment and install dependencies
python -m venv .venv
# Windows:
.\.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt

# 3. Launch Jupyter Lab and run Notebook 3D
jupyter lab
```
Open 【3】ipynb documents/【3D】Data visualization, description and assessment.ipynb and select Kernel → Restart & Run All. All figures will be freshly generated in 【3】ipynb documents/figures/.
