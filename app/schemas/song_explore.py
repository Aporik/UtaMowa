from datetime import datetime
from pydantic import BaseModel, Field
from app.schemas.music_tags import GenreTag, MoodTag, MusicTagSource


class SongPerformerRead(BaseModel):
    id: int
    name: str
    display_name: str | None = None


class SongExploreRead(BaseModel):
    genres: list[GenreTag] = Field(default_factory=list)
    moods: list[MoodTag] = Field(default_factory=list)
    music_tag_sources: list[MusicTagSource] = Field(default_factory=list)
    key: str
    title: str
    title_ko: str | None = None
    artist_name: str
    youtube_video_id: str | None = None
    view_count: int | None = None
    views_updated_at: datetime | None = None
    performance_count: int | None = None
    artist_count: int | None = None
    archive_id: int | None = None
    start_seconds: int | None = None
    published_at: datetime | None = None
    recording_id: int | None = Field(default=None, description='오리지널 곡을 대표하는 녹음 ID')
    lyrics_recording_id: int | None = Field(default=None, description='오리지널 곡: 가사가 등록된 녹음 ID. 없으면 null')
    title_translation_ko: str | None = Field(default=None, description='오리지널 곡: 같이 맞추기 정답의 제목 한국어 번역(검수 전 자료 또는 편집본)')
    title_reading_ko: str | None = Field(default=None, description='오리지널 곡: 같이 맞추기 정답의 제목 한글 독음')
    artist_name_ko: str | None = Field(default=None, description='커버·오리지널: 가창 아티스트의 한국어 이름(없는 이름은 원어 그대로). 하나도 없으면 null')
    song_title_ko: str | None = Field(default=None, description='커버: 영상 제목에서 찾은 원곡의 한국어 제목(곡 마스터 title_ko). 찾지 못하면 null')
