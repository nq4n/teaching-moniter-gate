-- ─────────────────────────────────────────────────────────────────────────
-- المنارة — طبقة القراءة للبوت
--
-- البوت يقرأ من هنا فقط. لا يرى الجداول الخام، ولا يكتب شيئًا.
--
-- The point of this file: the measurement is not Python logic sitting on top
-- of the data, it IS the data. Marks, maxima and dates are rows, so the whole
-- calculation — banked out of the term, standing on what was measured, the
-- mastery band, what is missing — is expressible here, once. A bot reading
-- these views can never drift from what the teacher sees on the website,
-- because there is only one definition.
--
-- Two numbers that must never be confused:
--   earned  — what the student has banked out of the full term (out of 100)
--   percent — how they are doing in what has actually been measured so far
-- In week 3 most tools are unapplied, so `earned` is small for everyone. Read
-- it as "failing" and you will panic over a class that is doing fine.
-- ─────────────────────────────────────────────────────────────────────────

-- 1. درجة واحدة لطالب في أداة ──────────────────────────────────────────────
CREATE OR REPLACE VIEW bot_student_mark AS
SELECT
    u.id                AS teacher_id,
    u.username          AS teacher,
    g.id                AS grade_id,
    g.name              AS grade,
    sec.id              AS section_id,
    sec.name            AS section,
    st.id               AS student_id,
    st.sid              AS student_sid,
    st.name             AS student,
    st.seat_no,
    st.active,
    t.id                AS tool_id,
    t.name              AS tool,
    t.kind              AS tool_kind,
    t.max_score         AS tool_max,
    t.applied_date,
    e.score,
    e.percentage,
    e.source,
    -- a tool whose date has passed and has no mark is a gap the teacher owes
    (e.id IS NULL AND t.applied_date IS NOT NULL AND t.applied_date <= CURRENT_DATE)
                        AS is_missing
FROM student st
JOIN section sec ON sec.id = st.section_id
JOIN grade   g   ON g.id   = sec.grade_id
JOIN "user"  u   ON u.id   = g.user_id
JOIN tool    t   ON t.grade_id = g.id          -- every official tool of the grade,
LEFT JOIN score_entry e                        -- marked or not
       ON e.tool_id = t.id AND e.student_id = st.id;


-- 2. الطالب: مجموعه ومستواه ────────────────────────────────────────────────
CREATE OR REPLACE VIEW bot_student AS
SELECT
    teacher_id, teacher, grade_id, grade, section_id, section,
    student_id, student_sid, student, seat_no, active,

    COUNT(score)                               AS marked,
    COUNT(*)                                   AS tools_total,
    ROUND(SUM(COALESCE(score, 0))::numeric, 2) AS earned,
    ROUND(SUM(tool_max)::numeric, 2)           AS full_total,

    -- standing: only over what was actually measured
    CASE WHEN SUM(CASE WHEN score IS NOT NULL THEN tool_max END) > 0
         THEN ROUND((SUM(score) / SUM(CASE WHEN score IS NOT NULL THEN tool_max END)
                     * 100)::numeric, 1) END   AS percent,

    CASE
      WHEN COUNT(score) = 0 THEN NULL
      WHEN SUM(score) / NULLIF(SUM(CASE WHEN score IS NOT NULL THEN tool_max END),0) * 100 >= 85
           THEN 'متقدّم'
      WHEN SUM(score) / NULLIF(SUM(CASE WHEN score IS NOT NULL THEN tool_max END),0) * 100 >= 70
           THEN 'متمكّن'
      WHEN SUM(score) / NULLIF(SUM(CASE WHEN score IS NOT NULL THEN tool_max END),0) * 100 >= 55
           THEN 'قيد التطوّر'
      ELSE 'مبتدئ'
    END                                        AS band,

    COUNT(*) FILTER (WHERE is_missing)         AS missing_count,
    ARRAY_REMOVE(ARRAY_AGG(CASE WHEN is_missing THEN tool END), NULL) AS missing
FROM bot_student_mark
GROUP BY teacher_id, teacher, grade_id, grade, section_id, section,
         student_id, student_sid, student, seat_no, active;


-- 3. الشعبة ────────────────────────────────────────────────────────────────
CREATE OR REPLACE VIEW bot_section AS
SELECT
    teacher_id, teacher, grade_id, grade, section_id, section,
    COUNT(*)                                       AS students,
    COUNT(percent)                                 AS graded,
    ROUND(AVG(percent)::numeric, 1)                AS average,
    MAX(full_total)                                AS full_total,
    COUNT(*) FILTER (WHERE band = 'متقدّم')        AS advanced,
    COUNT(*) FILTER (WHERE band = 'متمكّن')        AS capable,
    COUNT(*) FILTER (WHERE band = 'قيد التطوّر')   AS developing,
    COUNT(*) FILTER (WHERE band = 'مبتدئ')         AS beginner,
    COUNT(*) FILTER (WHERE percent < 55)           AS at_risk,
    SUM(missing_count)                             AS missing_marks
FROM bot_student
WHERE active
GROUP BY teacher_id, teacher, grade_id, grade, section_id, section;


-- 4. من يحتاج متابعة ───────────────────────────────────────────────────────
CREATE OR REPLACE VIEW bot_attention AS
SELECT teacher_id, teacher, grade, section, student_sid, student,
       percent, band, earned, full_total, missing_count, missing
FROM bot_student
WHERE active AND (percent < 55 OR missing_count > 0)
ORDER BY COALESCE(percent, 999), missing_count DESC;


-- 5. الأداة: كيف أدّت الشعبة فيها ───────────────────────────────────────────
CREATE OR REPLACE VIEW bot_tool AS
SELECT teacher_id, teacher, grade, section_id, section,
       tool_id, tool, tool_kind, tool_max, applied_date,
       COUNT(score)                        AS marked,
       COUNT(*)                            AS roster,
       ROUND(AVG(percentage)::numeric, 1)  AS average,
       ROUND(MIN(score)::numeric, 2)       AS lowest,
       ROUND(MAX(score)::numeric, 2)       AS highest
FROM bot_student_mark
WHERE active
GROUP BY teacher_id, teacher, grade, section_id, section,
         tool_id, tool, tool_kind, tool_max, applied_date;
