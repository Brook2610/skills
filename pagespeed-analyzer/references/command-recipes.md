# Command recipes

Run these commands from the skill directory, or replace the script path with its absolute installed path. Output paths are relative to the caller's working directory. Never put API keys in command arguments.

## Analysis and automation

```powershell
python scripts/run_pagespeed.py https://example.com --strategy both --mode analysis
python scripts/run_pagespeed.py https://example.com --strategy mobile --mode summary --locale en-US
python scripts/run_pagespeed.py https://example.com --output-format json > report.json
```

The last command redirects only the JSON array. Diagnostics stay on stderr; check the process exit code as well as each entry's `status`.

## Raw reports

```powershell
python scripts/run_pagespeed.py https://example.com --save-raw --output-dir "./reports with spaces" --output-format json
python scripts/run_pagespeed.py https://example.com --mode full --output-dir ./reports --output-format json
```

Raw reports are redacted, retain the PSI response structure, and have unique filenames. Full mode emits a manifest, not an inline copy of the raw data. Summary/analysis normally write only stdout.

## Offline analysis (no key or network)

```powershell
python scripts/run_pagespeed.py --input-file ./reports/saved-mobile.json --strategy mobile --mode analysis --output-format json
```

Use a saved PSI response object, not an analyzer summary array or bare Lighthouse JSON. Supply the strategy the original report measured. Offline analysis never runs a new audit; timestamps remain those of the input. Do not specify a URL or `both` with `--input-file`.

## Retry tuning and optional keyless request

```powershell
python scripts/run_pagespeed.py https://example.com --max-retries 5 --retry-backoff-base-seconds 2 --retry-backoff-max-seconds 30 --timeout 120
python scripts/run_pagespeed.py https://example.com --strategy mobile --allow-keyless --max-retries 0
```

`--max-retries` is additional attempts (0-10). Wait/timeout values must be finite, <=600 seconds; timeout is strictly positive and base wait cannot exceed the cap. A keyless request can fail on shared quota. A configured key is still used when `--allow-keyless` is present.
