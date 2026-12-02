"""Title quiz (같이 맞추기) answer contract for one recording: read view and editor input."""
from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_TEXT = 300
MAX_ALIASES = 20


def _clean(value: str | None) -> str | None:
    value = ' '.join((value or '').split())
    if any(ord(char) < 32 for char in value):
        raise ValueError('사용할 수 없는 문자가 있습니다.')
    return value or None


class QuizTitleAnswerEdit(BaseModel):
    model_config = ConfigDict(extra='forbid', hide_input_in_errors=True)

    # Version of the stored edit; null when the recording has only the base file answers.
    version: int | None = Field(ge=1, strict=True)
    clean_title: str | None = Field(default=None, max_length=MAX_TEXT)
    ko_translation: str | None = Field(default=None, max_length=MAX_TEXT)
    ko_reading: str | None = Field(default=None, max_length=MAX_TEXT)
    ko_hanja: str | None = Field(default=None, max_length=MAX_TEXT)
    aliases: list[str] = Field(default_factory=list, max_length=MAX_ALIASES)

    @field_validator('clean_title', 'ko_translation', 'ko_reading', 'ko_hanja')
    @classmethod
    def normalize_text(cls, value: str | None) -> str | None:
        return _clean(value)

    @field_validator('aliases')
    @classmethod
    def normalize_aliases(cls, values: list[str]) -> list[str]:
        result = []
        for value in values:
            value = _clean(value)
            if value and len(value) > MAX_TEXT:
                raise ValueError(f'별칭은 {MAX_TEXT}자 이하로 입력해 주세요.')
            if value and value not in result:
                result.append(value)
        return result


class QuizTitleAnswerRead(BaseModel):
    recording_id: int
    title: str
    # Null until someone edits it; then the stored row's version for conflict checks.
    version: int | None = None
    edited: bool = False
    clean_title: str | None = None
    ko_translation: str | None = None
    ko_reading: str | None = None
    ko_hanja: str | None = None
    aliases: list[str] = Field(default_factory=list)
