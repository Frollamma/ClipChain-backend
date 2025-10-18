import requests
from datetime import datetime

BASE_URL = "http://127.0.0.1:8000"


def log_response(endpoint, response):
    print(f"\n[REQUEST] {endpoint}")
    print(f"Status code: {response.status_code}")
    try:
        print("Response JSON:", response.json())
    except Exception:
        print("Response Text:", response.text)
    print("-" * 60)


def create_user(user_id):
    r = requests.post(f"{BASE_URL}/users/{user_id}/create")
    log_response(f"POST /users/{user_id}/create", r)


def add_video(user_id, video_url, prompt):
    payload = {
        "video_url": video_url,
        "prompt": prompt,
        "timestamp": datetime.utcnow().isoformat(),
    }
    r = requests.post(f"{BASE_URL}/users/{user_id}/videos", json=payload)
    log_response(f"POST /users/{user_id}/videos", r)


def like_video(video_id):
    r = requests.post(f"{BASE_URL}/videos/{video_id}/like")
    log_response(f"POST /videos/{video_id}/like", r)


def increment_streak(user_id):
    r = requests.post(f"{BASE_URL}/users/{user_id}/streak/increment")
    log_response(f"POST /users/{user_id}/streak/increment", r)


def get_user(user_id):
    r = requests.get(f"{BASE_URL}/users/{user_id}")
    log_response(f"GET /users/{user_id}", r)
    return r.json() if r.status_code == 200 else None


def get_trending(limit=5):
    r = requests.get(f"{BASE_URL}/videos/trending", params={"limit": limit})
    log_response(f"GET /videos/trending?limit={limit}", r)
    return r.json() if r.status_code == 200 else None


if __name__ == "__main__":
    print("=== CCT Video API Client ===")

    user_id = "alice"

    # 1. Create a user
    create_user(user_id)

    # 2. Increment streak a few times (simulate daily claim)
    print("\n--- Testing Streak System ---")
    increment_streak(user_id)  # first claim
    increment_streak(user_id)  # second claim same day (no increment)

    # 3. Add two videos
    print("\n--- Adding Videos ---")
    add_video(user_id, "https://example.com/video1.mp4", "cat dancing on table")
    add_video(user_id, "https://example.com/video2.mp4", "dog surfing in space")

    # 4. Like videos
    print("\n--- Liking Videos ---")
    like_video(1)
    like_video(2)
    like_video(2)  # like twice to make #2 trend higher

    # 5. Retrieve user info
    print("\n--- Fetching User Info ---")
    user_info = get_user(user_id)
    if user_info:
        print("User Summary:")
        print(f"User: {user_info['user_id']} | Streak: {user_info['streak']}")
        for v in user_info["videos"]:
            print(f"  Video {v['video_id']}: {v['prompt']} ({v['likes']} likes)")

    # 6. Get trending videos
    print("\n--- Trending Videos ---")
    trending = get_trending(limit=5)
    if trending:
        print("Top Trending:")
        for v in trending:
            print(f"  ID {v['video_id']} | Likes: {v['likes']} | Prompt: {v['prompt']}")

    print("\n=== END OF DEBUG SESSION ===")
