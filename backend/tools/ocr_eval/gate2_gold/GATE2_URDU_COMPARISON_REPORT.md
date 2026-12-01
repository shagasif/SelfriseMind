# Gate 2 Urdu OCR Draft Verification — Visual Comparison Report

**Pages Visually Inspected:** `15`, `27`, `66`, `150` (original `300 DPI` renders in `backend/tools/ocr_eval/pilot_8pages/images/`).  
**Compared Sources:**
- **Original Image (Visual Reading):** Visually read directly from `page_15.png`, `page_27.png`, `page_66.png`, `page_150.png`.
- **Draft (`gate2_gold/gold/page_<N>.txt`):** Uploaded `UNVERIFIED DRAFT` files.
- **Hybrid OCR (`pilot_8pages/outputs/page_<N>_new.txt`):** Tesseract `ara` heading + `UTRNet-Large` Urdu lines.
- **Tesseract Baseline (`pilot_8pages/outputs/page_<N>_baseline.txt`):** Tesseract `urd+ara` (`300 DPI`, `--psm 3`).

> **Note:** Existing `gate2_gold/gold/page_*.txt` files were **not** modified. Quantitative CER/WER is **NOT EVALUATED**.

---

## Page 15 (Printed Page ١٣ · PDF Index 14 · 11 Lines Inspected)

### Findings vs. Original Image

| Location | Error Type | Original Text (Visual) | Draft (`gold/page_15.txt`) | Hybrid OCR (`page_15_new.txt`) | Tesseract Baseline (`page_15_baseline.txt`) |
| --- | --- | --- | --- | --- | --- |
| Heading L2 | Arabic/Urdu script dot substitution | `ترجم من الأردية إلى العربية:` | `ترجم` (OK) | `ترحم` (`ح` for `ج`) | `ترحم` (`ح` for `ج`) |
| Item 1 L3 | Numbering / punctuation | `( ١ ):` | `(1)` (ASCII, no `:`) | `(۱):` (OK) | `:)١(‏` |
| Item 1 L3–L5 | Merged words | `گھر کے`, `دیتا ہوں`, `تیار کیے`, `بار کوشش`, `کھانا بناؤں`, `آیا جو` | Properly spaced | `گھرکے`, `دیتاہوں`, `تیارکیے`, `بارکوشش`, `کھانابناؤں`, `آیاجو` | Heavily garbled (`يجي ريسك`, `با ولك تارك`) |
| Item 2 L6 | Substitutions | `اساتذہ` (twice) | `اساتذہ` (OK) | `اسانذہ` (`ن` for `ت`) | `اوراساتئره` / `اورا۔ا رہ` |
| Item 2 L7 | Extra word (Draft) | `مگر وہ کبھی اس عادت` | `مگر وہ کبھی بھی اس عادت` (extra `بھی`) | `مگروہ کبھی اس عادت` (merged `مگروہ`) | `م وى اس عاد تکی` |
| Item 2 L7 | Merged words | `اکثر اوقات`, `اور اساتذہ`, `کو جھوٹ`, `کرتے کہ`, `بے جا سختی` | Properly spaced | `اکثراوقات`, `اوراسانذہ`, `کوجھوٹ`, `کرتےکہ`, `بےجاسختی` | Garbled (`بے جا گن`) |
| Item 2 L8 | Substitution (Draft) | `اس کے نتیجہ میں` | `اس کے نتیجے میں` | `،اس کے نتیجہ میں` | `اس کے لج میں` |
| Item 2 L8 | Substitution (Draft) | `رعب اور غصے` | `ڈر اور غصے` | `کےرعب اورغصے` | `رحب اور نے` |
| Item 2 L9 | Merged words | `کا بھی`, `شکار ہو جاتے` | Properly spaced | `کابھی`, `شکارہوجاتے` | `ظار ہو جاتے` |
| Item 3 L10 | Split/merged word | `وہ اپنا وقار خراب` | `وہ اپنا وقار خراب` (OK) | `وہ اپناو قار خراب` | Line omitted in baseline |
| Item 3 L10–L11 | Merged words | `جو بچوں`, `کو جھوٹ`, `دیتا ہے`, `اور شریف`, `سمجھتا ہے` | Properly spaced | `جوبچوں`, `کوجھوٹ`, `دیتاہے`, `اورشریف`, `سمجھتاہے` | `او رش ري فآ دی بل متا ے` |

---

## Page 27 (Printed Page ٢٥ · PDF Index 26 · 11 Lines Inspected)

### Findings vs. Original Image

| Location | Error Type | Original Text (Visual) | Draft (`gold/page_27.txt`) | Hybrid OCR (`page_27_new.txt`) | Tesseract Baseline (`page_27_baseline.txt`) |
| --- | --- | --- | --- | --- | --- |
| Heading L1 | Arabic dot/letter substitution | `التدريب السابع:` | `التدريب السابع:` (OK) | `التدريب السابج:` (`ج` for `ع`) | `التدريب السابع:` (OK) |
| Heading L2 | Arabic dot substitution | `ترجم من الأردية إلى العربية:` | `ترجم` (OK) | `ترحم` (`ح` for `ج`) | `ترحم` (`ح` for `ج`) |
| Body L3 | Substitution (Draft) | `پرجوش ہو کر نیند سے اٹھا` | `پرجوش ہو کر صبح جلدی اٹھا` | `پرجوش ہوکر نیندسے اٹھا` | Completely garbled (`عي ته ين مل ست`) |
| Body L5 | Missing word (Draft) | `اور کچھ کھیل کر رہے تھے` | `اور کچھ کھیل رہے تھے` (missing `کر`) | `اور کچھ کھیل کررہے تھے` | Garbled |
| Body L6 | Substitutions (Draft) | `اور مجھے تسلی دی اور سلیبس میں سے کچھ باتیں سکھائی۔` | `اور مجھے تتلی اور سلسلیں میں سے کچھ باتیں سکھائیں۔` | `اور مجھے تسلی دی اورسلیبس میں سے کچھ باتیں سکھائی۔` | Garbled |
| Body L9 | Substitution (Hybrid) | `میری امی گھر کے دروازے پر` | `میری امی گھر کے دروازے پر` (OK) | `میری ای گھر کے دروازے پر` (missing `م`) | `و انم أل رسك در واس به` |
| Body L3–L11 | Merged words (Hybrid) | `نیند سے`, `اور پہلی`, `بار میں`, `بٹھایا اور`, `اور سلیبس`, `کے بعد`, `اور ان`, `دیا اور کینٹین`, `گھر لے`, `دیکھا تو`, `نے اپنے`, `کو اسکول`, `کا سن`, `کر بہت` | Properly spaced | `نیندسے`, `اورپہلی`, `بارمیں`, `بٹھایااور`, `اورسلیبس`, `کےبعد`, `اوران`, `دیااورکینٹین`, `گھرلے`, `دیکھاتو`, `نےاپنے`, `کوکسول` (`کوسکول`), `کاسن`, `کربہت` | Garbled + extra `ملل ©` at end |

---

## Page 66 (Printed Page ٦٤ · PDF Index 65 · 9+1 Lines Inspected)

### Findings vs. Original Image

| Location | Error Type | Original Text (Visual) | Draft (`gold/page_66.txt`) | Hybrid OCR (`page_66_new.txt`) | Tesseract Baseline (`page_66_baseline.txt`) |
| --- | --- | --- | --- | --- | --- |
| Top Header | Extra noisy line | *(Decorative pill header)* | *(Excluded)* | `تدريبات 7 الدرس الأول الوحدة الخامسة عشرة` | `<>` |
| Heading L2 | Arabic dot substitution | `ترجم من الأردية إلى العربية:` | `ترجم` (OK) | `ترحم` (`ح` for `ج`) | `ترحم` (`ح` for `ج`) |
| Body L5 (New) | Substitutions (Hybrid) | `عموماً زیادہ تر توجّہ بچّوں کو اچھا کھلانے، پہنانے اور مہنگے` | `عموماً زیادہ تر توجہ بچوں کو اچھا کھلانے، پہنانے اور مہنگے` | `عموںاًزیادہ ترتوجہ بچوں کواچھاکھلانے، پہنانےاورمنہگے` (`عموںاً`, `منہگے`) | `موا زباده تر جره...` |
| Body L6 (New) | Substitution (Hybrid) | `ذمّہ داری` | `ذمہ داری` | `ذئے داری` | `دارئابي` |
| Body L7 (New) | Substitution (Hybrid) | `محبّت کرنا سکھائیں` | `محبت کرنا سکھائیں` | `مجت کرناسکھائیں` (`مجت`) | `ب ت كنا مايل` |
| Body L7 (New) | Diacritic / `UNCERTAIN` | `اللہ تعالی` (no visible khari zabar; `قرآنِ` has kasra) | `اللہ تعالیٰ`, `قرآن` | `اللہ تعالی`, `قرآنِ` | `الند تعالى` |
| Body L10 (New) | Substitutions (Hybrid) | `روشن ہو سکتا ہے۔` | `روشن ہو سکتا ہے۔` (OK) | `روسن ہوسلتاہے۔` (`روسن`, `ہوسلتاہے`) | `زوع مرو تال` + `يتا 33 ال` |
| Body L4–L10 | Merged words (Hybrid) | `اور عمل`, `سیکھتا ہے، اپنے`, `افراد کو جو کچھ`, `دیکھتا ہے، وہی`, `کرتا ہے`, `اور اہم`, `کو دین`, `کرنا سکھائیں`, `اور آخرت`, `کا شعور پیدا کریں`, `کو اچھی`, `اور اچھی` | Properly spaced | `اورعمل`, `سیکھتاہے،اپنے`, `افرادکوجوکچھ`, `دیکھتاہے،وہی`, `کرتاہے`, `اوراہم`, `کودین`, `کرناسکھائیں`, `اورآخرت`, `کاشعورپیداکریں`, `کواچھی`, `اوراچھی` | Garbled |

---

## Page 150 (Printed Page ١٤٨ · PDF Index 149 · 11 Lines Inspected)

### Findings vs. Original Image

| Location | Error Type | Original Text (Visual) | Draft (`gold/page_150.txt`) | Hybrid OCR (`page_150_new.txt`) | Tesseract Baseline (`page_150_baseline.txt`) |
| --- | --- | --- | --- | --- | --- |
| Heading L2 | Arabic dot substitution | `ترجم من الأردية إلى العربية:` | `ترجم` (OK) | `ترحم` (`ح` for `ج`) | `ترحم` (`ح` for `ج`) |
| Body L6 (New) | Missing words (Draft) | `خدا پر ہمارا ایمان کمزور ہو جاتا ہے` | `ہمارا ایمان کمزور ہو جاتا ہے` (missing `خدا پر`) | `خدا پر ہمارا ایمان کمزورہوجاتاہے` | `خدا يد بارا ايان نور` |
| Body L7 (New) | Substitution (Draft) | `خدائی فیصلے کی حکمتوں کو سمجھنا پڑے گا` | `خدائی فیصلے کی حکمت کو سمجھنا پڑے گا` (`حکمت` vs `حکمتوں`) | `خدائی فیصلے کی حکمتوں کو سمجھناپڑے گا` | `او رخدائ تبجا كى تكنو لكو جناي` |
| Body L7 (New) | Missing words & substitution (Draft) | `پیش نظر شروع میں ان ظالموں کو مہلت` | `پیش نظر ظلم کو مہلت` (missing `شروع میں ان`, `ظلم` vs `ظالموں`) | `پیش نظر شروع میں ان ظالموں کو مہلت` | `مح فيس أن رش ر ودع ميل ان الهو لك “بلت` |
| Body L8 (New) | Substitution (Hybrid) | `گرفت سے بچ نہیں پاتے` | `گرفت سے بچ نہیں پاتے` (OK) | `گرفت سے پچ نہیں پاتے` (`پچ` for `بچ`) | `گرفت سے...` |
| Body L10 (New) | Extra words (Draft) | `اور خود بھی اپنے بال بچوں، رشتہ داروں، ملازموں، نوکروں` | `اور خود بھی اپنے اہل و بال بچوں، رشتہ داروں، ملازموں، نوکروں` (extra `اہل و`) | `اورخود بھی اپنے بال بچوں، رشتہ داروں،ملازموں،نوکروں` | `اب بل ب#ل .رثع دارول ,لاز مول` |
| Body L11 (New) | Unreadable short line (Hybrid) | `نہ کریں۔` | `نہ کریں۔` (OK) | `ہرمیںا۔` (short 2-word line misrecognized) | `دكرل-` + `حجري` |
| Body L3–L10 | Merged words (Hybrid) | `جاتا ہے`, `اختیار کرنا`, `جو لوگ`, `تو ہم`, `اور انہیں`, `سزا نہیں`, `کمزور ہو جاتا ہے`, `پڑے گا اور خدائی`, `اور ڈھیل`, `دیتا ہے`, `کرتا ہے`, `پھر وہ`, `خدا کی`, `ہوتا دیکھ`, `کر مظلوم`, `مدد کریں، اپنی`, `کو روکنے`, `بھرپور کوشش`, `اور خود`, `رشتہ داروں، ملازموں، نوکروں`, `پر کسی` | Properly spaced | `جاتاہے`, `اختیارکرنا`, `جولوگ`, `توہم`, `اورانہیں`, `سزانہیں`, `کمزورہوجاتاہے`, `پڑے گااورخدائی`, `اورڈھیل`, `دیتاہے`, `کرتاہے`, `پھروہ`, `خداکی`, `ہوتادیکھ`, `کرمظلوم`, `مددکریں،اپنی`, `کوروکنے`, `بھرپورکوشش`, `اورخود`, `رشتہ داروں،ملازموں،نوکروں`, `پرکسی` | Garbled |

---

## Uncertain Items Flagged (`UNCERTAIN`)

- **Printed optional Urdu tashkeel/diacritics:** On `page_66.png` (`بچّہ`, `توجّہ`, `بچّوں`, `ذمّہ`, `محبّت`, `قرآنِ`) and `page_27.png` / `page_150.png` (`اللہ تعالی` vs `اللہ تعالیٰ`), whether the gold evaluation protocol preserves optional shadda/kasra/khari-zabar marks or uses standard unvocalized Urdu orthography is marked `UNCERTAIN` for human confirmation.
- **Top decorative pill headers & printed page numbers:** Whether `الوحدة ... / الدرس ... / تدريبات` and printed page numbers (`١٣`, `٢٥`, `٦٤`, `١٤٨`) should be included in gold transcriptions is marked `UNCERTAIN` for human confirmation.
