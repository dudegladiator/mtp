# Final LaTeX report

`format.tex` is the supplied formatting reference. `report.tex` is the MTP report draft built from the verified research documentation and saved result packs.

The title page identifies the author as a Dual Degree student pursuing a B.Tech. in Industrial Engineering and an M.Tech. in Financial Engineering. The academic year is 2026--2027.

## Build

From this directory, build the report with:

```bash
make pdf
```

Build the Beamer presentation with:

```bash
make slides
```

Build both documents with:

```bash
make all
```

The generated files are `report.pdf` and `slides.pdf`.

Clean auxiliary files while preserving the PDFs with:

```bash
make clean
```

Figures are referenced from the repository's existing `results/` and `docs/images/` directories. The bibliography is loaded from `papers/references.bib`.
