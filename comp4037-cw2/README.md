# COMP4037 Research Methods CW2 — Inside the 358% Surge

A treemap-based analysis of how Chapter I (Infectious & Parasitic
Diseases) hospital admissions in England grew between 1998/99 and 2023/24.


## Unique observation

Chapter I's 358% growth is dominated by a small number of codes:
A41 *Other sepsis* alone contributes 43% of the total increase;
the top five codes contribute 87%. A41's simultaneous rise in
admissions, fall in length of stay, and fall in emergency-admission
share are jointly consistent with diagnostic reclassification
(Sepsis Six, 2012) or genuine improvement in early sepsis recognition.

## Repository contents

- `code/` — analysis scripts (data extraction, aggregation, rendering)
- `output/` — figure files (PNG, PDF, interactive HTML)
- `data/` — JSON file
- `AI_DECLARATION.md` — declaration of AI assistance

## How to reproduce

1. Download the 26 HES Admitted Patient Care workbooks (1998/99–2023/24)
   from NHS Digital and place them in a single folder.
2. Run `python code/extract_hes_v2.py /path/to/hes/folder`.
   This produces `hes_3char_all_years.csv`.
3. Run `python code/prep_payload.py` to build `treemap_payload.json`.
4. Run `python code/render_v7.py` to produce `treemap_v7.png` and
   `treemap_v7.pdf`.
5. Run `python code/build_interactive_html_v3.py` to produce the
   interactive version.

Tested with Python 3.10, pandas 2.x, matplotlib 3.10.

## Data source and attribution

The aggregated data in `data/treemap_payload.json` is derived from
NHS Hospital Episode Statistics (Admitted Patient Care, England),
specifically the Primary Diagnosis (3-character) tables for financial
years 1998/99 to 2023/24, published by NHS Digital under the
Open Government Licence v3.0.

The JSON file contains only block-level and code-level aggregates for
ICD-10 Chapter I (A00–B99) — it does not contain raw or
patient-identifiable data.

Original source:
https://digital.nhs.uk/data-and-information/publications/statistical/hospital-admitted-patient-care-activity

Contains public sector information licensed under the Open Government
Licence v3.0. © Crown copyright NHS Digital.

## Acknowledgement

This coursework was supported by AI assistance. See AI_DECLARATION.md
for full details of the assistance scope and the errors I identified
and corrected during development.

## Author

Ouwen Chen, MSc Computer Science, University of Nottingham
COMP4037 Research Methods, 2026

## License

Code: MIT License.
Figures and text: CC BY 4.0.