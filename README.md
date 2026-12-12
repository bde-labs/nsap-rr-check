An NSAP line has a `0x` prefix, hex digits, and dots that are only there so a person can read the address.

![Checks](https://github.com/bde-labs/nsap-rr-check/actions/workflows/checks.yml/badge.svg) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen) ![MIT](https://img.shields.io/badge/license-MIT-blue)

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/nsap-rr-check nsap-rr-check samples/clean.txt
pipx install git+https://github.com/bde-labs/nsap-rr-check
python3 -B -m nsap_rr_check samples/clean.txt
```

The clean command prints:

```text
nsap:a1b2c3d4
```

## What it checks

The value must have a `0x` prefix and use only the hex alphabet. Dots are ignored, and the remaining digit count must be even.

## Scope and non-goals

The NSAP type is Historic, and the IANA row says DEPRECATED. This tool does not query DNS, build a reverse name, or parse `NSAP-PTR`. It does not enforce an octet minimum or maximum.

## Contributing

Issues, fixtures, and pull requests are welcome. Run `bash check` before submitting changes.
