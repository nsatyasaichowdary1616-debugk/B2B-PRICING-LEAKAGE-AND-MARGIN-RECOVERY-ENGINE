# Commands

Run from the repository root with Python 3.11 or later.

- Create an environment with `python -m venv .venv`.
- Activate it with `source .venv/bin/activate` on Linux or macOS.
- Install missing dependencies with `python -m pip install -r requirements.txt`.
- Generate inputs with `python -m src.generate_data`.
- Check pending changes with `git status --short`.
- Check staged whitespace with `git diff --cached --check`.

## Data

- Use deterministic synthetic B2B orders only.
- Keep the default seed at 42 and line count at 60,000.
- Override these with B2B_SEED and B2B_ROWS for experiments.
- Use B2B_RAW_DIR to isolate generated fixtures.
- Keep raw files and SQLite databases out of Git.
- Treat one line as one order for freight eligibility.
- Keep illustrative rates and thresholds in dim_discount_policy.csv.
- Read prices and costs from dim_price_list.csv.
- Match each SKU on inclusive effective dates.
- Match policy on both segment and category.
- Record all deductions as positive or zero USD amounts.
- Round line amounts to cents before aggregating.

## Quality

- Use vectorized pandas and NumPy operations.
- Avoid row loops and row-wise apply.
- Quarantine invalid lines with explicit reasons.
- Preserve the original gross amount for reconciliation.
- Reconcile raw gross to clean plus rejected gross within one cent.
- Verify invoice and pocket arithmetic on every clean line.
- Ensure repeat loads replace prior results without duplicating rows.
- Keep SQL compatible with SQLite and PostgreSQL.
- Verify reported numbers against generated outputs.
- Keep Power BI CSVs under 15 MB combined.

## Scope and safety

- Work on the requested phase only.
- Keep edits inside the repository.
- Never run remote Git operations or create pull requests.
- Commit once per completed phase only with existing author settings.
- Never change Git identity or global configuration.
- Never commit secrets, environment files or credentials.
- Limit direct dependencies to the four packages in requirements.txt.
- Keep explanations short enough for a portfolio walkthrough.
