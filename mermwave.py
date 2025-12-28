import json
import os
import random
import tempfile
from collections.abc import Sequence
from pathlib import Path

import tweepy
from dotenv import load_dotenv
from PIL import Image

JSONL_PATH = "/srv/media/frames-subs/index.jsonl"
BASE_URL = "https://twitter.com/mermwave/status/"

load_dotenv()


def get_frame(idx_path: Path | str) -> list[dict[str, str]]:
    idx_path = Path(idx_path) if not isinstance(idx_path, Path) else idx_path
    with idx_path.open("r", encoding="utf-8") as f:
        return [json.loads(line.strip()) for line in f]


def pick_frame(idx: Sequence[dict[str, str]]) -> dict[str, str]:
    frames = [f for f in idx if "url" not in f]
    if not frames:
        raise RuntimeError("No frames available!")
    return random.choice(frames)


def save_index(idx: Sequence[dict[str, str]], idx_path: Path | str) -> None:
    idx_path = Path(idx_path) if not isinstance(idx_path, Path) else idx_path
    with idx_path.open("w", encoding="utf-8") as f:
        for row in idx:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def get_twitter_api_v1() -> tweepy.API:
    auth = tweepy.OAuth1UserHandler(
        consumer_key=os.getenv("TWITTER_API_KEY"),
        consumer_secret=os.getenv("TWITTER_API_SECRET"),
        access_token=os.getenv("TWITTER_ACCESS_TOKEN"),
        access_token_secret=os.getenv("TWITTER_ACCESS_SECRET"),
    )
    return tweepy.API(auth)


def get_twitter_client_v2() -> tweepy.Client:
    return tweepy.Client(
        consumer_key=os.getenv("TWITTER_API_KEY"),
        consumer_secret=os.getenv("TWITTER_API_SECRET"),
        access_token=os.getenv("TWITTER_ACCESS_TOKEN"),
        access_token_secret=os.getenv("TWITTER_ACCESS_SECRET"),
    )


def upload_img(img_path: Path | str, *, alt_text: str = "", api: tweepy.API) -> str:
    img_path = Path(img_path)

    with Image.open(img_path) as img:
        img = img.convert("RGBA")

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp_path = Path(tmp.name)

        img.save(tmp_path)
        media = api.media_upload(filename=str(tmp_path))
        tmp_path.unlink()

    api.create_media_metadata(media.media_id, alt_text={"text": alt_text[:1_000]})
    return media.media_id_string


def post_tweet(text: str, img_ids: Sequence[str], *, client: tweepy.Client) -> str:
    response = client.create_tweet(text=text, media_ids=list(img_ids))
    response.raise_for_status()  # type: ignore
    tweet_id = response.data["id"]  # type: ignore
    return f"{BASE_URL}{tweet_id}"


def format_text(src_text: str, ts_text: str) -> str:
    lines: list[str] = []
    if "1992" in src_text:
        lines.append("📺 " + src_text)
    else:
        lines.append("🎬 " + src_text)
    lines.append("⏸ " + ts_text)
    return "\n".join(lines)


if __name__ == "__main__":
    api_v1 = get_twitter_api_v1()
    client_v2 = get_twitter_client_v2()

    index = get_frame(JSONL_PATH)
    frame = pick_frame(index)
    print(f"Posting frame: {frame['path']}")

    img_id = upload_img(frame["path"], alt_text=frame["content"], api=api_v1)
    tweet_text = format_text(frame["source"], frame["timestamp"])
    frame["url"] = post_tweet(tweet_text, [img_id], client=client_v2)

    save_index(index, JSONL_PATH)
    print("Done! " + frame["url"])
