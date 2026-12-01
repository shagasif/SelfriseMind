# Gate 2 Final Review Checklist (Urdu Pilot Pages: 15, 27, 66, 150)

**Status:** All four candidate files in `backend/tools/ocr_eval/gate2_gold/proposed/` are **`UNVERIFIED`**.  
Existing `gate2_gold/gold/page_*.txt` files were **not** modified, CER/WER was **not** calculated, and Gate 3 was **not** started.

---

## Remaining Items for Human Double-Check (Per Page & Line)

### Page 15 (`page_15_candidate_UNVERIFIED.txt` · Image: `pilot_8pages/images/page_15.png`)
- **Top pill header (`y < 230`):** Confirm delimiter/order for `الوحدة الثالثة عشرة الدرس الأوّل تدريبات` (and shadda on `الأوّل`).
- **Body Item `( ١ ):` (`L3` in candidate), `( ٢ ):` (`L6`), `( ٣ ):` (`L10`):** Confirm whether parenthesized Arabic-Indic numerals keep inner spaces `( ١ ):` or compact `(١):`.
- **Bottom-left page badge (`y > 2500`):** Confirm `١٣` inclusion.
- **Unresolved unreadable words:** None (`0` `[UNCERTAIN]` tokens).

### Page 27 (`page_27_candidate_UNVERIFIED.txt` · Image: `pilot_8pages/images/page_27.png`)
- **Top pill header (`y < 230`):** Confirm `الوحدة الثالثة عشرة الدرس الثاني تدريبات`.
- **Body L3 (`L6` in candidate):** Confirm literal printed wording `کھیل کر رہے تھے` (preserved without grammatical editing).
- **Body L4 (`L7` in candidate):** Confirm final word `سکھائی۔` (vs `سکھائیں۔`).
- **Bottom-left page badge (`y > 2500`):** Confirm `٢٥` inclusion.
- **Unresolved unreadable words:** None (`0` `[UNCERTAIN]` tokens).

### Page 66 (`page_66_candidate_UNVERIFIED.txt` · Image: `pilot_8pages/images/page_66.png`)
- **Top pill header (`y < 230`):** Confirm `الوحدة الخامسة عشرة الدرس الأوّل تدريبات` (shadda on `الأوّل`).
- **Body L1–L4 (`L4–L7` in candidate):** Confirm printed Urdu diacritics on `بچّہ`, `توجّہ`, `بچّوں`, `ذمّہ`, `محبّت`, `قرآنِ`, and confirm `اللہ تعالی` (no khari zabar visible in 300 DPI render).
- **Bottom-left page badge (`y > 2500`):** Confirm `٦٤` inclusion.
- **Unresolved unreadable words:** None (`0` `[UNCERTAIN]` tokens).

### Page 150 (`page_150_candidate_UNVERIFIED.txt` · Image: `pilot_8pages/images/page_150.png`)
- **Top pill header (`y < 230`):** Confirm `الوحدة السابعة عشرة الدرس الثالث تدريبات`.
- **Body L5–L6 (`L8–L9` in candidate):** Confirm `اللہ تعالی` (no khari zabar visible in 300 DPI render) and literal `شروع میں ان ظالموں کو` / `اپنے بال بچوں`.
- **Bottom-left page badge (`y > 2500`):** Confirm `١٤٨` inclusion.
- **Unresolved unreadable words:** None (`0` `[UNCERTAIN]` tokens).

---

## Reminder Before Using as Gold
1. Review each `page_<N>_candidate_UNVERIFIED.txt` against its 300 DPI image.
2. Remove the `[UNVERIFIED CANDIDATE — REQUIRES HUMAN REVIEW]` first line only after human sign-off.
3. Save the signed-off file into `backend/tools/ocr_eval/gate2_gold/gold/page_<N>.txt`.
