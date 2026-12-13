# smart-appliance-scheduler-ga
Genetic Algorithm (GA) that schedules home appliances to cut energy cost and avoid peak load. CS3501 Intro to AI term project, PSAU.


# Folders Of The Project

- *Practice:*
Where you write your functions to test them or see thier results before writing them into our main files.



# How to run

```bash
pip install matplotlib                    # only dependency of the program
python smart_home_ga.py                   # one run: prints the schedule, saves results/
python smart_home_ga.py --test            # hand-calculated test cases
python smart_home_ga.py --experiments     # tuning table, 10 seeds, brute force check
python -m pycodestyle smart_home_ga.py    # PEP 8 check
```

# Deliverables

- `smart_home_ga.py`: the program (one file).
- `deliverables/CS3501_Report_A1.docx` / `.pdf`: the report.
- `deliverables/CS3501_Slides_A1.pptx` / `.pdf`: the 12 slides.
- Rebuild both from fresh runs: `python deliverables/build_deliverables.py`,
  then `powershell -File deliverables/export_pdf.ps1` for the PDFs.
