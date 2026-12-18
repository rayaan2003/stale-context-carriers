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
- [ ] Create the public repository, push the package, and replace
      "[REPOSITORY URL TO BE ADDED BEFORE SUBMISSION]" in `paper-v1.0.md` ("Data and code"),
      then rerun `build.py` and recompile
- [ ] Choose a licence for the code and data
- [ ] Decide whether a contact email is printed under the author name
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
