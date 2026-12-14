from dataclasses import dataclass
from datetime import datetime
import os
from typing import Iterable, Iterator, List, Optional, Set
from dotenv import load_dotenv
import spotipy
from spotipy.oauth2 import SpotifyOAuth


SCOPES = (
    "user-library-read "
    "user-top-read "
    "playlist-modify-private "
    "playlist-modify-public"
)
SPOTIFY_BATCH_LIMIT = 100
SPOTIFY_PAGE_LIMIT = 50


@dataclass(frozen=True)
class TrackItem:
    uri: str
    name: str
    artist: str

    def format_line(self) -> str:
        return f"{self.name} - {self.artist}"


def chunked(items: List[str], size: int) -> Iterator[List[str]]:
    for idx in range(0, len(items), size):
        yield items[idx : idx + size]


def parse_bool(value: Optional[str], default: bool = True) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def parse_positive_int(value: Optional[str], default: int) -> int:
    if value is None:
        return default
    try:
        parsed = int(value)
        return parsed if parsed > 0 else default
    except ValueError:
        return default


def build_spotify_client(cache_path: str = ".cache") -> spotipy.Spotify:
    client_id = os.getenv("SPOTIPY_CLIENT_ID") or os.getenv("CLIENT_ID")
    client_secret = os.getenv("SPOTIPY_CLIENT_SECRET") or os.getenv("CLIENT_SECRET")
    redirect_uri = os.getenv("SPOTIPY_REDIRECT_URI", "http://127.0.0.1:8888/callback")

    if not client_id or not client_secret:
        raise RuntimeError(
            "Defina SPOTIPY_CLIENT_ID e SPOTIPY_CLIENT_SECRET no ambiente ou no arquivo .env."
        )

    auth_manager = SpotifyOAuth(
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=redirect_uri,
        scope=SCOPES,
        cache_path=cache_path,
        open_browser=True,
    )
    return spotipy.Spotify(auth_manager=auth_manager)


def fetch_saved_tracks(sp: spotipy.Spotify, limit: int = 15) -> List[TrackItem]:
    tracks: List[TrackItem] = []
    offset = 0

    while len(tracks) < limit:
        batch_size = min(SPOTIFY_PAGE_LIMIT, limit - len(tracks))
        response = sp.current_user_saved_tracks(limit=batch_size, offset=offset)
        items = response.get("items") or []
        if not items:
            break

        for item in items:
            track = item.get("track")
            if not track or not track.get("uri"):
                continue
            artists = track.get("artists") or []
            artist_name = artists[0].get("name", "Unknown Artist") if artists else "Unknown Artist"
            tracks.append(
                TrackItem(
                    uri=track["uri"],
                    name=track.get("name", "Unknown Track"),
                    artist=artist_name,
                )
            )

        offset += len(items)
        if len(items) < batch_size:
            break

    return tracks


def fetch_unique_top_tracks(
    sp: spotipy.Spotify,
    target_count: int = 15,
    excluded_uris: Optional[Set[str]] = None,
    time_range: str = "short_term",
) -> List[TrackItem]:
    seen_uris: Set[str] = set(excluded_uris or ())
    selected: List[TrackItem] = []
    offset = 0

    while len(selected) < target_count:
        response = sp.current_user_top_tracks(
            limit=SPOTIFY_PAGE_LIMIT,
            offset=offset,
            time_range=time_range,
        )
        items = response.get("items") or []
        if not items:
            break

        for track in items:
            uri = track.get("uri")
            if not uri or uri in seen_uris:
                continue
            seen_uris.add(uri)
            artists = track.get("artists") or []
            artist_name = artists[0].get("name", "Unknown Artist") if artists else "Unknown Artist"
            selected.append(
                TrackItem(
                    uri=uri,
                    name=track.get("name", "Unknown Track"),
                    artist=artist_name,
                )
            )
            if len(selected) >= target_count:
                break

        offset += len(items)
        if len(items) < SPOTIFY_PAGE_LIMIT:
            break

    return selected


def find_user_playlist_by_name(
    sp: spotipy.Spotify,
    owner_id: str,
    target_name: str,
) -> Optional[str]:
    offset = 0

    while True:
        response = sp.current_user_playlists(limit=SPOTIFY_PAGE_LIMIT, offset=offset)
        items = response.get("items") or []
        if not items:
            return None

        for playlist in items:
            owner = playlist.get("owner") or {}
            if playlist.get("name") == target_name and owner.get("id") == owner_id:
                return playlist.get("id")

        offset += len(items)
        if len(items) < SPOTIFY_PAGE_LIMIT:
            return None


def sync_playlist_items(
    sp: spotipy.Spotify,
    playlist_id: str,
    uris: List[str],
    description: str,
) -> None:
    sp.playlist_change_details(playlist_id=playlist_id, description=description)

    batches = list(chunked(uris, SPOTIFY_BATCH_LIMIT))
    if not batches:
        sp.playlist_replace_items(playlist_id=playlist_id, items=[])
        return

    sp.playlist_replace_items(playlist_id=playlist_id, items=batches[0])
    for extra_batch in batches[1:]:
        sp.playlist_add_items(playlist_id=playlist_id, items=extra_batch)


def print_section(title: str, tracks: Iterable[TrackItem]) -> None:
    print(f"\n=== {title} ===")
    for idx, track in enumerate(tracks, start=1):
        print(f"{idx:02d}. {track.format_line()}")


def main() -> None:
    load_dotenv()

    top_target = parse_positive_int(os.getenv("TOP_TRACKS_TARGET"), default=15)
    saved_limit = parse_positive_int(os.getenv("SAVED_TRACKS_LIMIT"), default=15)
    is_public = parse_bool(os.getenv("PLAYLIST_PUBLIC"), default=True)

    sp = build_spotify_client(cache_path=".cache")

    user = sp.current_user()
    user_id = user["id"]
    display_name = user.get("display_name") or user_id

    saved_tracks = fetch_saved_tracks(sp, limit=saved_limit)
    saved_uris = {track.uri for track in saved_tracks}

    top_tracks = fetch_unique_top_tracks(
        sp,
        target_count=top_target,
        excluded_uris=saved_uris,
        time_range="short_term",
    )

    combined_tracks = top_tracks + saved_tracks
    uris = [track.uri for track in combined_tracks]

    playlist_name = f"{display_name}'s AutoPlaylist"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    description = f"Procedurally generated at {timestamp}"

    playlist_id = find_user_playlist_by_name(sp, owner_id=user_id, target_name=playlist_name)
    if playlist_id:
        sync_playlist_items(sp, playlist_id=playlist_id, uris=uris, description=description)
        action = "updated"
    else:
        created = sp.user_playlist_create(
            user=user_id,
            name=playlist_name,
            public=is_public,
            collaborative=False,
            description=description,
        )
        playlist_id = created["id"]
        for batch in chunked(uris, SPOTIFY_BATCH_LIMIT):
            sp.playlist_add_items(playlist_id=playlist_id, items=batch)
        action = "created"

    print_section("Top Tracks (deduplicated)", top_tracks)
    print_section("Saved Tracks", saved_tracks)
    print(f"\nPlaylist {action}: https://open.spotify.com/playlist/{playlist_id}")


if __name__ == "__main__":
    main()