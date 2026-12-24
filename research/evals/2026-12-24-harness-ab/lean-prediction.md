# Second prototype (ak-lean): prediction written before any run, 2026-12-24 20:18 UTC
Keeps only the two parts credited for the lifecycle's one clear win (s1, subject-m): written rules, and one correctness review that
runs old and new code. Designed after seeing s1 and m1 failures, so those are in-sample. m2 failures were not looked at.
Subject-m, 2 repetitions each on s1, m1, m2. Measures: hidden tests; the T-SQL regression (s1d.py), the TypeError crash (s1c.py),
positional join (m1b.py); cost. Supports the idea if both s1 defects are absent in both runs at under 3x vanilla. Otherwise it does not.

Result of run 1 (20:40 UTC): failed. The crash is present and one of two invalid T-SQL forms remains.
Added after that: a repeat of s1 ak-full subject-m, to see whether the lifecycle's win repeats. Same two checks. Written before the run.
