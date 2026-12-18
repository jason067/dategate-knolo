# DateGate
**Stop ambiguous dates from silently changing months when CSV exports are merged.**

Orders from two systems carry the same raw string, `03/04/2026`. One means March 4; the other means April 3. DateGate reads the **declared source format**, not the computer’s locale. If a third source gives the same value without declaring a format, DateGate holds it for review and returns both candidates. It also holds rows that conflict with the source’s declared format, so format drift is visible instead of silently repaired.

| Source | Raw date | Outcome |
| --- | --- | --- |
| US outlet (MDY) | 03/04/2026 | 2026-03-04 |
| UK outlet (DMY) | 03/04/2026 | 2026-04-03 |
| Unknown export | 03/04/2026 | Hold: two candidates (DG-03) |
| US outlet (MDY) | 21/08/2026 | Hold: conflicts with declared format (DG-07) |
| Taiwan outlet (ROC_YMD) | 113/02/29 | 2024-02-29 |

## Try it (Python 3.9+; no Python dependencies)
```sh
python3 dategate.py examples/merged.csv --contracts examples/contracts.json
python3 -B -m unittest -v
```
The fictional sample yields 4 normalized rows and 5 holds. Pass `--require-clean` to return exit status 2 when there are any holds (and 1 on a malformed file or invalid configuration). The source stays unchanged. The JSON report preserves input, rule ID and candidate dates. Use `id,source,date` in a UTF-8 CSV; UTF-8 BOM is accepted. A source can declare MDY, DMY, YMD or ROC_YMD. Strict ISO Gregorian inputs are accepted as already explicit. This checks civil dates, not times, offsets, spreadsheet serials or a source declaration's real-world accuracy. Example inputs are entirely synthetic.

On Windows, use `py -3` instead of `python3` if needed.

## Knolo Challenge: Lane 3
The standalone Knowledge Image gives an agent the same rules the deterministic CLI reports, including why to hold an uncertain row rather than auto-fixing it. The shipped image is `proof/skills.v5`. Three recorded queries retrieve the source-contract, ambiguity, and conflict rules. [Pins](proof/pin.json) and [full verify/cite outputs](proof/verification.json) ship alongside the receipts. See [the official share/mount guide](https://github.com/HiveForensics-AI/knolo-core/blob/main/docs/guides/pack-share-mount.md) and [receipt workflow](https://github.com/HiveForensics-AI/knolo-core/blob/main/docs/guides/receipt-bundle.md).

Tested with Node.js 24 and the pinned Knolo versions. Install only the pinned dependencies; replay itself uses local MCP over stdio and doesn't call a model, cloud service or registry.
```sh
npm ci --ignore-scripts
node node_modules/@knolo/cli/bin/knolo.mjs receipt verify proof/DG-03.receipt.json --pack proof/skills.v5
node node_modules/@knolo/cli/bin/knolo.mjs receipt cite proof/DG-03.receipt.json --pack proof/skills.v5
python3 replay.py --out replayed --use-shipped-pack
```
The replay checks the top retrieved rule for each query, exports fresh redacted receipts, runs verify and cite, and requires a one-byte-mutated image to fail verification. Fresh receipts need not have the same IDs. To build an image from source instead, run `python3 replay.py --out rebuilt`; a newly built image may have different pins. The receipt proves integrity of the retrieval against the specific image; it does not decide whether a business source’s date declaration is true. Date decisions are tested separately.

License for the submission: Apache-2.0 (see [LICENSE](LICENSE)). OpenAI ChatGPT built and tested the submission with the human entrant directing the work; no private data, account details, or conversation logs are included. Format and policy notes are original text; Knolo is a third-party dependency and is not bundled.
