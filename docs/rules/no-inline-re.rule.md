## HARD RULE: NO INLINE REGULAR EXPRESSIONS
- Never write a regular expression inside business logic, an `if`,
  a validation block, a controller, or a test of something else.
- Every regex must be hidden behind a small, purpose-built function
  whose name states the intent, not the mechanism.
- Callers must never see a pattern. They see meaning:
  `is_valid_email(x)` — not `re.match(r"...", x)`.

## FUNCTION NAMING
- Verb + subject: `is_valid_phone_number`, `extract_order_ids`,
  `strip_trailing_whitespace`, `looks_like_iso_date`.
- Never name a function after the tool: no `check_regex`,
  `validate_with_pattern`, `regex_helper`.
- One function = one pattern = one question answered.
