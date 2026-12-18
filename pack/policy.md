# DateGate rules for merging CSV exports

## DG-01: ISO dates
A valid strict YYYY-MM-DD string is already explicit Gregorian civil time. Retain it unchanged, regardless of the row's source contract.

## DG-02: Source contract
Apply the documented format associated with the source system, not the reader's locale. MDY and DMY can assign distinct dates to the same spelling. YMD requires a four-digit Gregorian year. ROC_YMD uses a positive Republic of China year of at most three digits and converts by adding 1911. Validate every result against the Gregorian calendar.

## DG-03: Ambiguous date
Ambiguous date without a source contract: 03/04/2026 can be March 4 or April 3. Hold the row and retain both interpretations. Obtain the documented format from the owner of that export. Never guess from spreadsheet defaults, the file's majority, or the reader's country.

## DG-04: Unconfirmed source format
If only one plausible calendar date survives but the spelling is not strict ISO and no source contract exists, still hold it. Unambiguous to this parser does not mean the source declared the format.

## DG-05: Invalid date
Hold impossible dates (such as February 29 in a non-leap year), unsupported shapes, and two-digit Gregorian years. Do not coerce them to a nearby date.

## DG-06: Missing date
Hold a blank date for review; do not replace it with today's date.

## DG-07: Contract conflict
If the declared format yields no valid date but an alternative format does, hold the row. This can indicate unexpected source schema drift. Do not silently switch the contract or publish the alternative.
