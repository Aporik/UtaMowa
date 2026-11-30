from app.services import utawaku_recommend as svc


def rows():
    # artist 1: mostly vocaloid; artist 2: mostly anime; artist 3: too little history
    data = [(1, 10, 40), (1, 11, 5), (1, 12, 1), (2, 11, 30), (2, 12, 20), (2, 10, 2), (3, 10, 5)]
    return [dict(artist_id=a, name=f'A{a}', name_ko=None, agency='X' if a != 2 else None, song_id=s, n=n)
            for a, s, n in data]


SONGS = [dict(song_id=10, title='voc', title_ko=None, artist_name='P'),
         dict(song_id=11, title='ani', title_ko='애니', artist_name='Q'),
         dict(song_id=12, title='calm', title_ko=None, artist_name='R')]
TAGS = {10: ('voc', ['vocaloid', 'upbeat']), 11: ('ani', ['anime', 'jpop']), 12: ('renamed', ['calm'])}


def index():
    return {**svc.build_index(rows(), SONGS, TAGS), 'tag_source': 'test'}


def test_tags_require_matching_title_and_counts_are_summed():
    idx = index()
    assert idx['songs'][12]['tags'] == []  # stored title changed: tag not applied
    assert idx['songs'][10]['performance_count'] == 47 and idx['songs'][10]['singer_count'] == 3
    assert idx['singers'][1]['total'] == 46


def test_tag_recommendation_ranks_by_share_and_skips_small_history():
    result = svc.recommend(index(), tags=['vocaloid'])
    assert [item['artist_id'] for item in result['items']] == [1, 2]
    assert result['candidate_count'] == 2
    top = result['items'][0]
    assert top['matched_performances'] == 40 and top['top_songs'][0]['song_id'] == 10


def test_tag_groups_weight_partial_matches():
    # genre=vocaloid + energy=calm: song 10 matches 1 of 2 groups, so it counts half
    result = svc.recommend(index(), tags=['vocaloid', 'calm'])
    assert result['items'][0]['artist_id'] == 1
    assert svc._tag_weight(['vocaloid', 'upbeat'], svc._selected_groups(['vocaloid', 'calm'])) == 0.5


def test_song_recommendation_and_agency_filter():
    result = svc.recommend(index(), song_ids=[11, 12])
    assert result['items'][0]['artist_id'] == 2
    assert result['items'][0]['score'] == 1.0
    independent = svc.recommend(index(), song_ids=[11], agency='independent')
    assert [item['artist_id'] for item in independent['items']] == [2]
    assert svc.recommend(index(), song_ids=[999])['items'] == []


def test_song_page_filters_and_options():
    idx = index()
    page = svc.song_page(idx, q='애니')
    assert [song['song_id'] for song in page['items']] == [11]
    assert svc.song_page(idx, tags=['vocaloid'])['total'] == 1
    assert svc.song_page(idx, tags=['anime', 'vocaloid'])['total'] == 2  # same group: OR
    assert svc.song_page(idx, tags=['anime', 'upbeat'])['total'] == 0  # across groups: AND
    opts = svc.options(idx)
    assert {tag['value']: tag['group'] for tag in opts['tags']}['melancholic'] == 'emotion'
    assert opts['tagged_song_count'] == 2
    assert {tag['value']: tag['song_count'] for tag in opts['tags']}['anime'] == 1


def test_published_tag_file_is_valid():
    source, items = svc.tag_catalog()
    assert source and items


def test_profiles_mark_feature_tags_and_versatile_mode():
    idx = index()
    # artist 1 sings mostly the vocaloid song, so vocaloid stands out against the pooled share
    features = {tag['value'] for tag in idx['profiles'][1]['feature_tags']}
    assert 'vocaloid' in features and idx['profiles'][1]['balanced'] is False
    assert svc.profile(idx, 3)['available'] is False  # under the history threshold
    assert svc.profile(idx, 999)['available'] is False
    alone = svc.recommend(idx, mode='versatile')
    assert alone['items'] and alone['items'][0]['matched_performances'] == alone['items'][0]['total_performances']
    mixed = svc.recommend(idx, tags=['vocaloid'], mode='versatile')
    assert {item['artist_id'] for item in mixed['items']} == {1, 2}


def test_versatility_prefers_even_repertoires():
    data = [(1, 10, 40), (1, 11, 40), (2, 10, 80)]  # 1: half vocaloid, half anime; 2: vocaloid only
    rows = [dict(artist_id=a, name=f'A{a}', name_ko=None, agency=None, song_id=s, n=n) for a, s, n in data]
    idx = {**svc.build_index(rows, SONGS[:2], TAGS), 'tag_source': 'test'}
    assert idx['profiles'][1]['versatility'] > idx['profiles'][2]['versatility']
    assert [item['artist_id'] for item in svc.recommend(idx, mode='versatile')['items']] == [1, 2]
