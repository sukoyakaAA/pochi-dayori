"""ぽち便りの Threads 自動投稿。threads/posts.json の予定の時間になった投稿を1つ出す。

  python scripts/threads_post.py            今日の分を投稿する
  python scripts/threads_post.py --dry-run  投稿せず、今日の分を表示する
  python scripts/threads_post.py --check    投稿せず、合言葉とアカウントを確かめる

- config.json の enabled が true で、つながったアカウントが username と同じときだけ投稿する。
- サイト（広告リンクあり）へのリンクや動画が付く投稿は、必ず【PR】で始める。
- 動画の処理に失敗したら、文字とリンクだけで投稿する。
- slot が noon の投稿は昼（12時以降）、書いていない投稿は夜（19時以降）に出す。
- 予定の時間から24時間を過ぎた投稿は、季節外れになるので出さない。
- 直前の投稿から1時間たっていないとき、同じ文章がもう出ているときは出さない。
- GitHub の予約実行が遅れて日本時間の0時〜10時台に動いたときは出さない（深夜や明け方に出ないように。遅れた分は次の昼以降の回で出る）。
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "threads"
CONF = json.loads((D / "config.json").read_text(encoding="utf-8"))
POSTS = json.loads((D / "posts.json").read_text(encoding="utf-8"))
LOG = D / "log.json"
JST = dt.timezone(dt.timedelta(hours=9))
SLOT = {"noon": 12, "night": 19}
API = os.environ.get("THREADS_API", "https://graph.threads.net/v1.0")
WAIT = float(os.environ.get("THREADS_WAIT", "10"))
TOKEN = os.environ.get("THREADS_ACCESS_TOKEN", "")


def note(msg, level="notice"):
    print(f"::{level}::{msg}" if os.environ.get("GITHUB_ACTIONS") else msg)


def api(method, path, **params):
    q = urllib.parse.urlencode({**params, "access_token": TOKEN})
    url = f"{API}/{path}"
    req = urllib.request.Request(url if method == "POST" else f"{url}?{q}",
                                 data=q.encode() if method == "POST" else None, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Threads API {e.code}: {e.read().decode(errors='replace').replace(TOKEN, '***')}") from None


def when(p):
    return dt.datetime.combine(dt.date.fromisoformat(p["date"]), dt.time(SLOT[p.get("slot", "night")]), JST)


def already_out(p):
    """記録の保存に失敗していても二重に出さないように、最近の投稿と見くらべる。"""
    try:
        recent = api("GET", "me/threads", fields="id,text", limit=10).get("data", [])
    except RuntimeError as e:
        note(f"最近の投稿を確かめられませんでした：{e}", "warning")
        return None
    head = p["text"][:30]
    return next((x["id"] for x in recent if (x.get("text") or "").startswith(head)), None)


def validate():
    ids = [p["id"] for p in POSTS]
    if len(set(ids)) != len(ids):
        raise SystemExit("投稿の id が重複しています")
    for p in POSTS:
        when(p)
        if (p.get("link") or p.get("video")) and not p["text"].startswith("【PR】"):
            raise SystemExit(f"{p['id']}：リンク付きの投稿は【PR】で始めてください")
        if len(p["text"]) + len(CONF["site"]) + 30 > 500:
            raise SystemExit(f"{p['id']}：文章が長すぎます")
        if p.get("video") and not (ROOT / p["video"]).exists():
            raise SystemExit(f"{p['id']}：動画がありません")


def make(kind, uid, **params):
    """下書きを作り、処理が終わるのを待って公開する。"""
    cid = api("POST", f"{uid}/threads", media_type=kind, **params)["id"]
    for _ in range(30):
        time.sleep(WAIT)
        st = api("GET", cid, fields="status,error_message")
        if st.get("status") == "FINISHED":
            return cid
        if st.get("status") in ("ERROR", "EXPIRED"):
            break
    raise RuntimeError(f"投稿の準備ができませんでした：{st.get('error_message') or st.get('status')}")


def prepare(p, uid):
    link = CONF["site"] + p["link"] if p.get("link") else ""
    tag = {"topic_tag": p["tag"]} if p.get("tag") else {}
    tries = []
    if p.get("video"):
        tries.append(("VIDEO", {"video_url": CONF["site"] + p["video"], "text": p["text"] + (f"\n\n{link}" if link else ""), **tag}))
    text = {"text": p["text"], **({"link_attachment": link} if link else {})}
    tries += [("TEXT", {**text, **tag}), ("TEXT", text)]
    for i, (kind, params) in enumerate(tries):
        try:
            return make(kind, uid, **params)
        except RuntimeError as e:
            if i == len(tries) - 1:
                raise
            note(f"別の形でやり直します：{e}", "warning")


def main():
    validate()
    log = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else []
    now = dt.datetime.now(JST)
    if os.environ.get("NOW"):
        now = dt.datetime.fromisoformat(os.environ["NOW"]).replace(tzinfo=JST)
    done = {x["id"] for x in log}
    due = [p for p in POSTS if p["id"] not in done and dt.timedelta(0) <= now - when(p) < dt.timedelta(hours=24)]
    left = [p for p in POSTS if p["id"] not in done and when(p) > now]

    if "--check" not in sys.argv:
        if not due:
            print(f"今（{now:%m/%d %H:%M}）出す投稿はありません。残り{len(left)}本。")
            return
        p = min(due, key=when)
        print(f"--- {p['id']} ---\n{p['text']}\nリンク：{p.get('link')}　動画：{p.get('video')}")
        if "--dry-run" in sys.argv or not CONF["enabled"]:
            print("投稿はしていません（下書きの表示だけ）。")
            return
        if any(x.get("at") and now - dt.datetime.fromisoformat(x["at"]) < dt.timedelta(hours=1) for x in log):
            print("さっき投稿したばかりなので、次の回にします。")
            return
        if os.environ.get("GITHUB_EVENT_NAME") == "schedule" and now.hour < 11:
            print(f"予約の実行が遅れて{now:%H時%M分}に動いたので、深夜・明け方は出さずに次の回にします。")
            return
    if not TOKEN:
        note("THREADS_ACCESS_TOKEN が未登録です", "warning")
        return
    me = api("GET", "me", fields="id,username")
    if "--check" in sys.argv:
        n = len(api("GET", "me/threads", fields="id,text", limit=10).get("data", []))
        nx = min(left, key=when, default=None)
        note(f"合言葉は使えます。@{me['username']}／最近の投稿{n}件を確認／次は{when(nx):%m/%d %H時}の{nx['id']}（投稿はしていません）" if nx else f"合言葉は使えます。@{me['username']}／予定の投稿はありません")
        return
    if me["username"] != CONF["username"]:
        note(f"アカウントが違うので投稿を止めました：@{me['username']}", "error")
        raise SystemExit(1)
    mid = already_out(p)
    if mid:
        note(f"もう投稿されていました：{p['id']}", "warning")
    else:
        cid = prepare(p, me["id"])
        mid = api("POST", f"{me['id']}/threads_publish", creation_id=cid)["id"]
    log.append({"id": p["id"], "at": now.isoformat(timespec="minutes"), "media_id": mid})
    LOG.write_text(json.dumps(log, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    note(f"投稿しました：{p['id']}")
    if len(left) <= 2:
        note(f"投稿の予定が残り{len(left)}本です", "warning")


if __name__ == "__main__":
    main()
