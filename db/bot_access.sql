-- ─────────────────────────────────────────────────────────────────────────
-- المنارة — صلاحية البوت
--
-- The danger in pointing a bot at the database is not the bot, it is the
-- credentials it carries. A Telegram token lives in a config file, gets
-- pasted into a chat, ends up in a screenshot. Whoever holds it must not be
-- able to read every teacher's students.
--
-- So the bot gets no table access and no view access. It gets three functions
-- that take the Telegram chat id and nothing else. There is no teacher_id
-- parameter to tamper with: a chat can only ever reach the teacher who linked
-- it. Read-only, by construction.
-- ─────────────────────────────────────────────────────────────────────────

-- من ربط حسابه بأي محادثة ─────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS bot_link (
    id          serial PRIMARY KEY,
    user_id     int NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    channel     varchar(16) NOT NULL DEFAULT 'telegram',   -- telegram / whatsapp
    chat_id     varchar(64) NOT NULL,
    label       varchar(120),
    created_at  timestamptz DEFAULT now(),
    last_seen   timestamptz,
    UNIQUE (channel, chat_id)
);
COMMENT ON TABLE bot_link IS
  'ربط محادثة بحساب معلّم. الصفّ الواحد هنا هو كل ما يملكه البوت من هوية.';


-- طلبة المعلّم المرتبط بهذه المحادثة ───────────────────────────────────────
CREATE OR REPLACE FUNCTION bot_students(p_channel text, p_chat_id text)
RETURNS TABLE (grade text, section text, student_sid text, student text,
               earned numeric, full_total numeric, percent numeric,
               band text, missing_count bigint)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
    SELECT s.grade::text, s.section::text, s.student_sid::text, s.student::text,
           s.earned, s.full_total, s.percent, s.band::text, s.missing_count
    FROM bot_student s
    JOIN bot_link l ON l.user_id = s.teacher_id
    WHERE l.channel = p_channel AND l.chat_id = p_chat_id AND s.active
    ORDER BY s.grade, s.section, s.seat_no;
$$;

-- شعب المعلّم ──────────────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION bot_sections(p_channel text, p_chat_id text)
RETURNS TABLE (grade text, section text, students bigint, graded bigint,
               average numeric, at_risk bigint, missing_marks numeric)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
    SELECT b.grade::text, b.section::text, b.students, b.graded,
           b.average, b.at_risk, b.missing_marks
    FROM bot_section b
    JOIN bot_link l ON l.user_id = b.teacher_id
    WHERE l.channel = p_channel AND l.chat_id = p_chat_id
    ORDER BY b.grade, b.section;
$$;

-- من يحتاج متابعة ──────────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION bot_attention(p_channel text, p_chat_id text, p_limit int DEFAULT 10)
RETURNS TABLE (grade text, section text, student_sid text, student text,
               percent numeric, band text, missing text[])
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
    SELECT a.grade::text, a.section::text, a.student_sid::text, a.student::text,
           a.percent, a.band::text, a.missing
    FROM bot_attention a
    JOIN bot_link l ON l.user_id = a.teacher_id
    WHERE l.channel = p_channel AND l.chat_id = p_chat_id
    LIMIT LEAST(COALESCE(p_limit, 10), 50);
$$;

-- الدور: لا جداول، لا views، ثلاث دوال فقط ────────────────────────────────
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'manarah_bot') THEN
        CREATE ROLE manarah_bot LOGIN;
    END IF;
END $$;

REVOKE ALL ON ALL TABLES    IN SCHEMA public FROM manarah_bot;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM manarah_bot;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM manarah_bot;
REVOKE ALL ON SCHEMA public FROM manarah_bot;

GRANT USAGE ON SCHEMA public TO manarah_bot;
GRANT EXECUTE ON FUNCTION bot_students(text, text)       TO manarah_bot;
GRANT EXECUTE ON FUNCTION bot_sections(text, text)       TO manarah_bot;
GRANT EXECUTE ON FUNCTION bot_attention(text, text, int) TO manarah_bot;
