# Fixtures, personal data and APIs

## Fixture files (`tests/fixtures/<source>/`)

Built by the qa-analyst from the samples in `data/landing/<source>/`, committed by the data-engineer with the tests.

- **Small**: about 20 rows per file at most, each one there for a case.
- **Same format as the source**: encoding, separator, decimal comma, BOM, header row, footer lines, quoting. The bytes that make the source hard to read are the point: after writing the file, check them (`file`, or by reading its bytes), since an editor can re-encode it silently.
- **Anonymized**: fake names, emails on `example.com`, fictitious phone numbers, identifiers replaced in the same format (length, prefix, leading zeros). Keep amounts and dates, or shift them consistently without moving a value across a boundary under test. No real personal data, no secret, no token, including in the headers of a recorded API response.
- **Documented**: a `README.md` in the folder lists each file and, for each row or record, the case it carries.

## Large inputs

A threshold or a volume bound needs more rows than a fixture file holds. Build them in `conftest.py` with Polars (`pl.int_range`, `pl.repeat`), deterministically: never random sampling, never a big file in `tests/fixtures/`.

## Personal data

For each column marked `[PII]` in a contract, test what the contract says:

- **Absent from gold** (the default): the schema assertion against the contract already proves it. No separate `not in columns` test.
- **Hashed in gold**: the expected hash is a literal in the test, computed once by hand from the normalized value, with that value in a comment. The input holds two spellings of the same value (`" Jane.Doe@Example.com"`, `"jane.doe@example.com"`): both must give the literal.
- **Never in the logs**: run `run()` with `caplog.set_level(logging.DEBUG)` and assert that no `[PII]` value of the fixture appears in any `record.getMessage()`, rejected rows included.
- **Kept in bronze, silver and `_rejected`**: nothing to test beyond the schema.

## APIs

A test never calls the real API.

- Monkeypatch the fetch function to return recorded responses from `tests/fixtures/<source>/`: one JSON file per response, named after its scenario (`orders_page_1.json`, `orders_page_2_last.json`).
- Errors (429, 5xx, timeout) are raised by the fake function, not stored as files.
- Patch the name **where the module under test looks it up**: `monkeypatch.setattr("{{ cookiecutter.project_slug }}.bronze.shop_api.fetch_page", fake)`, not in the library or the module that defines it, or the real call still happens.
- A test that needs more than three patches means the design has no seam for it: report a testability gap, don't patch internals.
