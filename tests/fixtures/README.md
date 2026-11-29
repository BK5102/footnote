# Test fixtures

`companyfacts_synthetic_v1.json` and `companyfacts_synthetic_v2.json` are **synthetic**. They copy the structure of SEC company-facts JSON, but the company, CIK, accession numbers and values are invented for tests. They are never used as data. `v2` adds one new accession (a Q2 10-Q with a discrete quarter and a year-to-date fact) on top of `v1`, to test incremental loads.
