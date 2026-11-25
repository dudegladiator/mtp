# Research paper collection

The four core PDFs are stored beside this index. File checksums, page counts, source URLs, retrieval time, and version identifiers are recorded in [manifest.json](manifest.json). Existing PDF content and author attribution are preserved.

## Reading order and sources

| Key | Reference and role | Collected PDF | Source |
| --- | --- | --- | --- |
| G2017 | Olivier Guéant, *Optimal market making*. Inventory-control foundation. | [43 pages](gueant-2017-optimal-market-making.pdf) | [arXiv 1605.01862v5](https://arxiv.org/abs/1605.01862v5) |
| BEGV2021 | Philippe Bergault, David Evangelista, Olivier Guéant, Douglas Vieira, *Closed-form approximations in multi-asset market making*. Computational foundation. The journal article is cited as 2021; this collection uses the 2022 arXiv revision. | [36 pages](bergault-et-al-2022-closed-form-approximations-v5.pdf) | [arXiv 1810.04383v5](https://arxiv.org/abs/1810.04383v5) |
| BC2026 | Alexander Barzykin and Axel Ciceri, *Bond Market Making with a Hit-Ratio Target*. Main X paper, collected as a preprint. | [17 pages](barzykin-ciceri-2026-hit-ratio-target-v2.pdf) | [arXiv 2604.20406v2](https://arxiv.org/abs/2604.20406v2) |
| N2026 | Bouna Niang, *Quality-Adjusted Hit-Ratio Targeting in Corporate Bond Market Making*. Main Y extension, collected as a preprint. | [37 pages](niang-2026-quality-adjusted-hit-ratio-v1.pdf) | [arXiv 2605.30643v1](https://arxiv.org/abs/2605.30643v1) |

The matching arXiv version pages identify the redistribution record. G2017 and BEGV2021 list the arXiv nonexclusive distribution license. BC2026 and N2026 list CC BY 4.0. Individual authors and original rights statements remain attributed in the PDFs.

## Version notes

Treat the downloaded bytes and SHA-256 as the local reference. Online HTML conversions, later author copies, and publisher versions may differ. N2026's collected PDF title page is dated 1 June 2026, while the arXiv record identifies v1 submitted on 28 May 2026. Earlier research also encountered an HTML rendering with a different title-page date. Equation and figure locators must be checked against this collected PDF.

BEGV2021's filename records the 2022 arXiv revision to avoid confusing it with the journal year. The citation key retains the journal-year convention used in the project discussion.

## What to read and implement

### G2017

Read the model setup, the inventory-penalty objective, the reduced HJB, and its numerical examples. The paper covers several formulations; the initial project selects the linear-wealth inventory-penalty case. Derive its cash/inventory transitions and quote optimality conditions before extending the objective.

Proposed evidence is a single-bond quote-versus-inventory comparison, symmetry and sign checks, and consistency between simulation and a fixed-policy forward law. The source audit selects the IG Model B markers in Figures 8 and 9 and records their inputs. [Source](https://arxiv.org/abs/1605.01862v5)

### BEGV2021

Read the quadratic approximation in Section 3, the extensions relevant to request sizes, and the two-asset numerical study in Section 6. This supplies the planned approximation-versus-reference benchmark.

The selected implementation will derive the coefficient equations, compare quote errors and achieved objectives, and examine cross-inventory effects in two bonds. Preserve the original Section 6 units in a separate reproduction configuration. [Source](https://arxiv.org/abs/1810.04383v5)

### BC2026

Read Section 2 for the service objective, reduced HJB, dual variable, and approximation; use Section 3 for numerical reproduction targets. The paper models an instantaneous expected service penalty. Its numerical examples provide the starting point for the raw-target implementation.

Proposed targets are Figures 1 to 5, including quote curves, weighted service, dual behavior, and penalty sensitivity. Audit unspecified numerical details in the source audit. Zero target strength should recover the corresponding risk-only model. [Source](https://arxiv.org/abs/2604.20406v2)

### N2026

Read Sections 1.2 and 2 to 8 for the relationship to BC2026 and the selected weighted model, Section 9 for comparisons, Section 12 for limitations, and Appendices A and B for numerical guidance. Its full larger synthetic generator remains to be located.

Reconstruct a small, fully specified two-flow example first. Proposed checks include equal-weight reduction, scalar-dual verification, service allocation, and comparisons at matched attained service. Exact larger-table reproduction is conditional on recovering sufficient source inputs. [Source](https://arxiv.org/abs/2605.30643v1)

## Reproduction checklist

The [Source audit](../docs/source-audit.md) records equations, parameter values, units, reference availability, and unresolved numerical inputs.

| Target | Planned stage | Status |
| --- | --- | --- |
| G2017 Figures 8 and 9, single-bond IG Model B markers | Reference control and baseline validation | 16 graphical observations agree under a declared zero-terminal-cost assumption; original terminal convention remains unconfirmed |
| BEGV2021 Section 6 numerical/approximate comparison | Approximation and two-bond benchmark | Two-bond benchmark and 24 selected Figure 8 to 11 graphical observations available; remaining ordinates and Monte Carlo PnL figures outside scope |
| BC2026 Figures 1 to 5 | Raw-target implementation and reproduction | Conditional reconstruction: 28 selected Figures 1 to 3 and 5 observations agree within graphical uncertainty, Figure 4 sensitivity reconstructed; missing volatility/normalization/numerical conventions remain unconfirmed |
| N2026 small synthetic mechanism | Quality-target implementation and comparison | Weighted dual, numerical HJB, reduction checks and equally informed comparison available in a declared two-flow scenario; matched-service study pending |
| N2026 larger frontier/tables | Comparison study, conditional on complete inputs | Generator and exact-match feasibility unresolved |

For each completed target, record the source PDF checksum, configuration, command, expected result, observed result, error/tolerance, and any chosen assumptions. Distinguish a numerical match from a qualitative reconstruction.

## Supporting MTP-2 reading

Cartea, Donnelly, and Jaimungal, *Algorithmic Trading with Model Uncertainty* (2017), is relevant to the uncertainty-aware continuation. It is supplementary reading outside the four-paper MTP-1 collection. [Author-accessible repository](https://ora.ox.ac.uk/objects/uuid%3A32248d98-3e1a-499a-ae2f-8cddd64beb4c)

Novelty of the proposed MTP-2 question remains to be checked against this and more recent work.
