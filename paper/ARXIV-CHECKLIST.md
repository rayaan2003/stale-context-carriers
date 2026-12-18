# arXiv submission checklist

Done
- [x] Manuscript v1.0: `paper-v1.0.md` -> `main.tex` -> `main.pdf` (11 pages)
- [x] Table 1 and the confirmatory contrasts cross-checked by script against
      `results/analysis-exact-corrected.json`; primary result reported as inconclusive
- [x] All 10 references verified against arXiv records (titles, authors, quoted numbers)
- [x] Source bundle `arxiv-submission.tar.gz` (main.tex + fig/task-grid.pdf); only standard
      packages (geometry, fontenc, lmodern, microtype, booktabs, graphicx, enumitem, hyperref)
- [x] Reproducibility package assembled locally: README.md, .gitignore, SHA256SUMS (5,096 files,
      84 MB), both label sets, both analysis versions, validation packets and keys, analysis plan
- [x] No API keys, local paths or email addresses in the files to be released

Needs the author
- [x] Repository created and pushed: https://github.com/rayaan2003/stale-context-carriers
      (link is in "Data and code"); licences: MIT for code, CC BY 4.0 for data and paper
- [ ] Make the repository public before submitting (it was created private)
- [x] Author block: name, Doris Labs (linked), London, UK, contact email
- [ ] Confirm Doris Labs is content to be named as the affiliation
- [ ] arXiv account; primary category cs.SE (cross-list cs.AI or cs.CL optional); a first
      submission to cs.SE may need an endorsement
- [ ] Upload `arxiv-submission.tar.gz`, check arXiv's own compiled PDF (built here with tectonic;
      arXiv uses pdfLaTeX, not tested locally), paste the abstract into the metadata form
- [ ] arXiv licence choice (CC BY 4.0 is the usual one)

Known unresolved issues, stated in the paper
- Primary test inconclusive; patch-level effect rests on five tasks
- Carrier and delivery channel are confounded
- Outcome validation by model annotators, not humans; lookup checker sensitivity unknown
- Analysis plan has no external timestamp
- One vendor, one harness, Python bug-fix tasks only
