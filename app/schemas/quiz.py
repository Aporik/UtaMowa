"""Quiz contracts: taste-type test and the "who sang it" listening quiz (read-only)."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

AxisLetter = Literal['C', 'U', 'B', 'M', 'A', 'J', 'R', 'E', '-']
# Each axis is written as (negative pole, positive pole); a type code lists the axes in this order.
AXES: dict[str, tuple[str, str]] = {'energy': ('C', 'U'), 'mood': ('B', 'M'), 'origin': ('A', 'J'),
                                    'sound': ('R', 'E')}


class TasteSongAxes(BaseModel):
    model_config = ConfigDict(extra='forbid')
    song_id: int = Field(ge=1)
    title: str = Field(min_length=1)  # guard: must equal songs.title_native
    type: str = Field(pattern=r'^[CU-][BM-][AJ-][RE-]$')


class TasteAxesCatalog(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schema_version: Literal[1] = 1
    policy: str
    reviewed_on: str
    items: list[TasteSongAxes]

    @field_validator('items')
    @classmethod
    def unique_songs(cls, items):
        if len({item.song_id for item in items}) != len(items):
            raise ValueError('Duplicate song_id')
        return items


class AxisScores(BaseModel):
    energy: float = Field(ge=-1, le=1)
    mood: float = Field(ge=-1, le=1)
    origin: float = Field(ge=-1, le=1)
    sound: float = Field(ge=-1, le=1)


class PerformanceClip(BaseModel):
    archive_id: int
    video_id: str
    start_seconds: int
    artist_id: int
    artist_name: str | None = None
    artist_name_ko: str | None = None


class TasteSong(BaseModel):
    song_id: int
    title: str
    title_ko: str | None = None
    original_artist: str | None = None
    type: str
    matched_axes: int
    performance_count: int
    singer_count: int
    clip: PerformanceClip | None = None


class QuizArtist(BaseModel):
    id: int
    name: str
    name_ko: str | None = None
    avatar_url: str | None = None
    agency: str | None = None


class TasteArtistMatch(QuizArtist):
    similarity: float = Field(ge=0, le=1)
    profile: AxisScores
    labeled_performances: int
    song: TasteSong | None = None


class TasteResult(BaseModel):
    type_code: str
    scores: AxisScores
    artists: list[TasteArtistMatch]
    songs: list[TasteSong]
    analyzed_artists: int
    analyzed_songs: int


class SingerQuizSong(BaseModel):
    id: int
    title: str
    title_ko: str | None = None
    original_artist: str | None = None


class SingerQuestion(BaseModel):
    performance_id: int
    archive_id: int
    video_id: str
    start_seconds: int
    end_seconds: int | None = None
    broadcast_at: datetime | None = None
    song: SingerQuizSong
    choices: list[QuizArtist] = Field(min_length=2, max_length=4)
    answer_id: int


class SingerRound(BaseModel):
    difficulty: Literal['easy', 'normal', 'hard']
    questions: list[SingerQuestion]


class SingerPoolAgency(BaseModel):
    name: str
    artist_count: int


class SingerPool(BaseModel):
    artist_count: int
    min_performances: int
    agencies: list[SingerPoolAgency]
