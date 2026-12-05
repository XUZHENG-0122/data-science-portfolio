# XU ZHENG — Data Science Portfolio

## About Me
I am a Master's student in Data Science (Precision Medicine) at the University of Macau with an undergraduate background in Biology. I focus on turning unstructured real-world data into structured, reproducible analyses and clear visual stories to support practical decision-making.

## Technical Skills
- **Programming & Analysis:** Python (Pandas, NumPy, Scikit-learn), Jupyter Notebook
- **Data Wrangling & Validation:** Text de-duplication, noise removal, human-in-the-loop accuracy evaluation
- **Data Visualization & Storytelling:** Matplotlib, Sankey diagrams, heatmaps, geospatial storytelling (Alberto Cairo's principles)
- **Collaboration & Tools:** GitHub, GitHub Pages, project coordination and documentation

---

## Featured Project: E-bike Governance Pain Points and Incidents in Guangzhou

### Research Question
What governance pain points and incident types emerge in Guangzhou's e-bike discussions on online community platforms, how do stakeholder stances diverge, and how are these issues distributed across city districts?

### Approach
As Team Coordinator & Project Tracker for Class A - Team 02 (CISC7204), I coordinated our 6-member workflow from raw data acquisition to final visual storytelling. We crawled **22,127** raw posts and comments from Xiaohongshu (RedNote), performed de-duplication and deep noise removal down to **20,314** clean records, applied DeepSeek LLM semantic coding across six dimensions, and validated model accuracy against **584** human-annotated posts before generating reproducible visualizations in Python.

### Visualizations

#### 1. Stakeholder Divergence: Speaker Types vs. Stances
![Speaker Types and Stances](images/【Figure%201】.jpg)

#### 2. Spatial Distribution: Governance Pain Points Across Guangzhou Districts
![Governance Pain Points Heatmap](images/【Figure%206】.jpg)

### Key Findings
- **Stakeholder Divergence:** General residents (12,451 records) lean heavily toward negative comments and opposing e-bikes, whereas e-bike owners (4,582 records) show mixed stances spanning neutral, supportive, and unfamiliarity with enforcement rules.
- **Top Pain Points:** Across 8,856 coded pain-point labels, competing with motor traffic (16.8%), lack of non-motorized infrastructure (15.9%), and sidewalk riding/parking (12.9%) rank highest.
- **Spatial Concentration:** Tianhe District stands out with 39 mentions of cycling infrastructure gaps and 33 mentions of motor-lane competition, while Liwan and Haizhu show distinct local pain-point profiles.

### Limitation
The dataset reflects public discussions on a single social media platform (Xiaohongshu) and does not represent official city-wide incident rates or the full resident population. Short, ironic, and Cantonese comments also limit automated stance classification accuracy (micro-F1 = 0.45).

### Project Repository
- [View Full Code, Datasets, and README on GitHub](https://github.com/XUZHENG-0122/data-science-portfolio)

### Status
Completed (CISC7204 Semester Project, Autumn 2026)
