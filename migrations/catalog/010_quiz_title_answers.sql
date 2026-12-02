-- Hand-edited answers for the title quiz (같이 맞추기), one row per recording. The unreviewed base answers
-- stay in app/resources/quiz/original_title_answers.json; a row here overrides that recording's entry.
-- Kept apart from songs.title_ko and song_aliases on purpose: these are loose quiz answers, not master data.
-- Every edit is recorded in catalog_imports/catalog_changes by the service.
SET LOCAL search_path = public, pg_catalog;

CREATE TABLE public.quiz_title_answers (
  id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  recording_id INTEGER NOT NULL UNIQUE REFERENCES public.recordings(id) ON DELETE RESTRICT,
  clean_title TEXT CHECK (clean_title IS NULL OR length(btrim(clean_title)) BETWEEN 1 AND 300),
  ko_translation TEXT CHECK (ko_translation IS NULL OR length(btrim(ko_translation)) BETWEEN 1 AND 300),
  ko_reading TEXT CHECK (ko_reading IS NULL OR length(btrim(ko_reading)) BETWEEN 1 AND 300),
  ko_hanja TEXT CHECK (ko_hanja IS NULL OR length(btrim(ko_hanja)) BETWEEN 1 AND 300),
  aliases TEXT[] NOT NULL DEFAULT '{}' CHECK (cardinality(aliases) <= 20),
  created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
  version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1)
);
CREATE TRIGGER quiz_title_answers_touch BEFORE UPDATE ON public.quiz_title_answers
  FOR EACH ROW EXECUTE FUNCTION public.catalog_touch_version();

COMMENT ON TABLE public.quiz_title_answers IS '같이 맞추기 제목 정답의 사람 편집본(녹음별). 기본 정답 파일의 같은 녹음 항목을 대체';
COMMENT ON COLUMN public.quiz_title_answers.recording_id IS '정답이 속한 녹음. recordings.id';
COMMENT ON COLUMN public.quiz_title_answers.clean_title IS '부제·버전 표기를 뺀 제목. 비면 녹음 제목';
COMMENT ON COLUMN public.quiz_title_answers.ko_translation IS '제목의 한국어 번역(정답으로 인정)';
COMMENT ON COLUMN public.quiz_title_answers.ko_reading IS '제목의 한글 독음(정답으로 인정)';
COMMENT ON COLUMN public.quiz_title_answers.ko_hanja IS '한자 제목의 한국 한자음(정답으로 인정)';
COMMENT ON COLUMN public.quiz_title_answers.aliases IS '추가로 인정할 정답 표기(최대 20개)';
COMMENT ON COLUMN public.quiz_title_answers.version IS '편집 충돌 확인용 버전. 수정마다 1 증가';
