# Step 5.48 — Universal combination-strength parsing

## Change

Medicine search parsing now captures every strength expression in the query instead of stopping at the first match. This preserves common combination-product input formats such as `500 mg + 125 mg` and `500 mg/125 mg`, while removing strength tokens and dangling separators from the medicine-name query.

## Scope and limitations

This is an input-normalization improvement only. It does not claim that a product has been resolved by RxNorm, nor does it infer which strength belongs to which ingredient. Final product selection still depends on source-backed RxNorm product candidates and ingredient relationships. Queries with multiple strengths are retained as a normalized combined string; downstream candidate matching must confirm exact equivalence.

## Regression coverage

Five tests cover single strength, additive combination strength, ratio strength, brand plus strength/form, and name-only input.
