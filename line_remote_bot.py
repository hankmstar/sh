import socket as _sock
_sock.setdefaulttimeout(15)
import os
import re
import sys
import time
import json
import shutil
import threading
import subprocess
import urllib.parse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import requests

BASE_DIR = r"C:\Program Files\WDD\videoTest"
os.makedirs(BASE_DIR, exist_ok=True)

BOT_LOG_FILE = os.path.join(BASE_DIR, "line_bot.log")
try:
    log_stream = open(BOT_LOG_FILE, "a", encoding="utf-8", buffering=1)
    sys.stdout = log_stream
    sys.stderr = log_stream
except Exception:
    pass

LINE_ACCESS_TOKEN = "7bRI5x8YT9c/yN5QLpiUoU1b5CjCI4YZ1MrO7QUadY6kN2RSLCyvYFgIZo/kLr7NKNijh77IUZUwHeH+tmOcp3bHYoVZbSopDf/zD3fK1EFaenXMOnUgj2QtfOulIvaQuddOiI9y/5au8y9KN8jHCgdB04t89/1O/w1cDnyilFU=".strip()
WATCH_DIR = os.path.join(BASE_DIR, "WatchFolder")
INPUT_DIR = os.path.join(WATCH_DIR, "input")
DONE_DIR = os.path.join(WATCH_DIR, "done")
FACES_DIR = os.path.join(WATCH_DIR, "faces")
SWAP_INPUT_DIR = os.path.join(WATCH_DIR, "faceswap_input")
FAILED_DIR = r"\\192.168.0.111\wdd\videoTest\WatchFolder\failed"
COMFY_INPUT_DIR = r"\\192.168.0.111\wdd\ComfyUI\input"
COMFY_OUTPUT_DIR = r"\\192.168.0.111\wdd\ComfyUI\output"
LOG_FILE = os.path.join(WATCH_DIR, "watch_out.log")
SWAP_LOG_FILE = os.path.join(WATCH_DIR, "faceswap_out.log")
DL_SCRIPT = os.path.join(BASE_DIR, "sph-download", "dl.ps1")
FACESWAP_WORKER = os.path.join(WATCH_DIR, "auto_faceswap_worker.py")
LINE_SWAP_FACE = os.path.join(FACES_DIR, "line_faceswap.jpg")
MODE_FILE = os.path.join(WATCH_DIR, "line_bot_mode.txt")

ACCESS_SECRET = "9f8e7d6c5b4a3f2e1d0c9b8a7f6e5d4c"
PUBLIC_DOMAIN = "https://111-5090-server.tail40cf5e.ts.net"
CONDA_PY = r"C:\ProgramData\miniconda3\envs\comfyui\python.exe"
REACTOR_PY = r"C:\ProgramData\miniconda3\envs\reactor_env\python.exe"
FFMPEG_DIR = r"C:\ProgramData\miniconda3\envs\comfyui\Library\bin"

os.makedirs(FACES_DIR, exist_ok=True)
os.makedirs(SWAP_INPUT_DIR, exist_ok=True)


def _clear_dir_contents(target_dir):
    removed = 0
    if not target_dir or not os.path.exists(target_dir):
        return removed
    for fn in os.listdir(target_dir):
        fp = os.path.join(target_dir, fn)
        try:
            if os.path.isfile(fp) or os.path.islink(fp):
                os.remove(fp)
                removed += 1
            elif os.path.isdir(fp):
                shutil.rmtree(fp, ignore_errors=True)
                removed += 1
        except Exception as _e:
            print(f"[CLEAR_ERR] {fp}: {_e}", flush=True)
    return removed


def get_bot_mode():
    if os.path.exists(MODE_FILE):
        try:
            with open(MODE_FILE, "r", encoding="utf-8") as f:
                m = f.read().strip()
                if m in ("movie", "faceswap"):
                    return m
        except Exception:
            pass
    return "movie"


def set_bot_mode(mode):
    with open(MODE_FILE, "w", encoding="utf-8") as f:
        f.write(mode)


def _save_line_target_from_body(raw_body):
    try:
        data = json.loads(raw_body) if isinstance(raw_body, (str, bytes)) else raw_body
        for ev in (data.get("events") or []):
            src_obj = ev.get("source") or {}
            tid = src_obj.get("userId") or src_obj.get("groupId") or src_obj.get("roomId") or ""
            if tid and re.match(r"^[UCR][0-9a-f]{32}$", str(tid)):
                with open(os.path.join(BASE_DIR, "last_line_target.txt"), "w", encoding="utf-8") as tf:
                    tf.write(str(tid))
    except Exception:
        pass


def is_worker_running(script_name="auto_15min_worker.py"):
    ps_cmd = f"Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object {{ $_.CommandLine -like '*{script_name}*' }} | Measure-Object | Select-Object -ExpandProperty Count"
    res = subprocess.run(["powershell", "-Command", ps_cmd], capture_output=True, text=True)
    return res.stdout.strip() != "0"


def ensure_faceswap_worker():
    if not is_worker_running("auto_faceswap_worker.py"):
        ps_start = (
            f"Start-Process -FilePath '{REACTOR_PY}' "
            f"-ArgumentList '\"{FACESWAP_WORKER}\"' "
            f"-WorkingDirectory '{WATCH_DIR}' -WindowStyle Minimized"
        )
        subprocess.Popen(["powershell", "-Command", ps_start])
        return True
    return False


def get_sorted_mp4s():
    if not os.path.exists(DONE_DIR):
        return []
    mp4s = [os.path.join(DONE_DIR, f) for f in os.listdir(DONE_DIR) if f.lower().endswith(".mp4")]
    mp4s.sort(key=os.path.getmtime, reverse=True)
    return mp4s


def get_ffmpeg_exe():
    for c in (
        os.path.join(FFMPEG_DIR, "ffmpeg.exe"),
        r"C:\ProgramData\miniconda3\envs\comfyui\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v9.0.2.exe",
        shutil.which("ffmpeg"),
    ):
        if c and os.path.exists(c):
            return c
    return "ffmpeg"


def resolve_face_reference():
    face_to_use = LINE_SWAP_FACE
    if os.path.exists(face_to_use):
        return face_to_use
    if os.path.exists(FACES_DIR):
        existing_faces = sorted([
            os.path.join(FACES_DIR, f) for f in os.listdir(FACES_DIR)
            if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
        ])
        if existing_faces:
            return existing_faces[0]
    return None


def extract_youtube_id(yt_url):
    parsed = urllib.parse.urlparse(yt_url)
    host = (parsed.netloc or "").lower()
    path = parsed.path or ""
    if "youtu.be" in host:
        vid = path.strip("/").split("/")[0]
        if vid:
            return re.sub(r"[^A-Za-z0-9_-]", "", vid)
    if "/shorts/" in path:
        vid = path.split("/shorts/", 1)[1].split("/")[0]
        if vid:
            return re.sub(r"[^A-Za-z0-9_-]", "", vid)
    qs = urllib.parse.parse_qs(parsed.query or "")
    if "v" in qs and qs["v"]:
        return re.sub(r"[^A-Za-z0-9_-]", "", qs["v"][0])
    return f"yt_{datetime.now().strftime('%H%M%S')}"


def get_or_create_video_preview_url(mp4_path, public_base):
    fname = os.path.basename(mp4_path)
    v_url = f"{public_base}/{fname}"

    grid_name = re.sub(r"^Story_\d+min_(?:Sub|Epic)_", "Storyboard_36scenes_", fname).replace(".mp4", ".jpg")
    grid_path = os.path.join(DONE_DIR, grid_name)
    if os.path.exists(grid_path):
        os.utime(grid_path, None)
        return f"{public_base}/{grid_name}"

    m_swap = re.match(r"^FaceSwapHD_\d+_\d+_(.+)\.mp4$", fname)
    if m_swap:
        cover_name = f"Cover_{m_swap.group(1)}.jpg"
        cover_path = os.path.join(DONE_DIR, cover_name)
        if os.path.exists(cover_path):
            os.utime(cover_path, None)
            return f"{public_base}/{cover_name}"

    preview_name = f"ListPreview_{os.path.splitext(fname)[0]}.jpg"
    preview_path = os.path.join(DONE_DIR, preview_name)
    if not os.path.exists(preview_path):
        ffmpeg_exe = get_ffmpeg_exe()
        try:
            subprocess.run(
                [ffmpeg_exe, "-y", "-ss", "00:00:01", "-i", mp4_path, "-vframes", "1", "-q:v", "3", preview_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=20,
            )
        except Exception:
            pass

    if os.path.exists(preview_path) and os.path.getsize(preview_path) > 0:
        os.utime(preview_path, None)
        return f"{public_base}/{preview_name}"

    return v_url


def build_list_messages():
    in_files = sorted([f for f in os.listdir(INPUT_DIR) if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))]) if os.path.exists(INPUT_DIR) else []
    mp4s = get_sorted_mp4s()
    public_base = f"{PUBLIC_DOMAIN}/done/{ACCESS_SECRET}"

    done_blocks = []
    for idx, p in enumerate(mp4s[:5], start=1):
        fname = os.path.basename(p)
        mb = os.path.getsize(p) / (1024 * 1024)
        mtime = datetime.fromtimestamp(os.path.getmtime(p)).strftime("%m/%d %H:%M")
        done_blocks.append(f"[{idx}] {mtime} ({mb:.1f} MB)\n👉 {public_base}/{fname}")

    in_text = "\n".join([f"• {f}" for f in in_files[:8]]) if in_files else "（目前無排隊照片）"
    done_text = "\n\n".join(done_blocks) if done_blocks else "（尚無完成影片）"

    list_text = (
        f"📂 片場檔案清單（輸入 watch 編號 可調閱影片）\n"
        f"────────────────────\n"
        f"⏳ 排隊待算（共 {len(in_files)} 張）：\n{in_text}\n"
        f"────────────────────\n"
        f"🎬 最新完成（共 {len(mp4s)} 部，直接點擊觀看）：\n{done_text}"
    )

    msgs = [{"type": "text", "text": list_text}]
    if mp4s:
        latest_mp4 = mp4s[0]
        os.utime(latest_mp4, None)
        latest_fname = os.path.basename(latest_mp4)
        latest_v_url = f"{public_base}/{latest_fname}"
        latest_preview_url = get_or_create_video_preview_url(latest_mp4, public_base)
        msgs.append({
            "type": "video",
            "originalContentUrl": latest_v_url,
            "previewImageUrl": latest_preview_url,
        })
    return msgs


def get_file_list():
    return build_list_messages()[0]["text"]


def get_rtx5090_status():
    try:
        gpu_out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw", "--format=csv,noheader,nounits"],
            text=True
        ).strip().split(", ")
        gpu_info = f"負載 {gpu_out[0]}% | 顯存 {gpu_out[1]}/{gpu_out[2]} MB | {gpu_out[3]}°C | {gpu_out[4]}W"
    except Exception as e:
        gpu_info = f"讀取失敗 ({e})"

    movie_icon = "🟢 運行中" if is_worker_running("auto_15min_worker.py") else "🔴 已停止"
    swap_icon = "🟢 運行中" if is_worker_running("auto_faceswap_worker.py") else "🔴 已停止"
    cur_mode = "🎭 換臉模式" if get_bot_mode() == "faceswap" else "🎬 微電影模式"

    def tail_clean_log(path, n=3):
        if not os.path.exists(path):
            return "(尚無紀錄)"
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            raw = f.read().replace("\r", "\n")
            lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
            return "\n".join(lines[-n:]) if lines else "(尚無紀錄)"

    movie_logs = tail_clean_log(LOG_FILE, 2)
    swap_logs = tail_clean_log(SWAP_LOG_FILE, 3)
    recent_logs = f"【🎭 換臉引擎進度】\n{swap_logs}\n\n【🎬 微電影進度】\n{movie_logs}"

    in_cnt = len([f for f in os.listdir(INPUT_DIR) if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))]) if os.path.exists(INPUT_DIR) else 0
    swap_cnt = len([f for f in os.listdir(SWAP_INPUT_DIR) if f.lower().endswith(".mp4")]) if os.path.exists(SWAP_INPUT_DIR) else 0
    done_cnt = len(get_sorted_mp4s())

    return (
        f"🖥️ RTX 5090 (192.168.0.111) 即時狀態\n"
        f"────────────────────\n"
        f"📌 目前傳圖模式：{cur_mode}\n"
        f"🎬 微電影引擎：{movie_icon}\n"
        f"🎭 高清換臉引擎：{swap_icon}\n"
        f"🎮 顯卡狀態：{gpu_info}\n"
        f"📁 佇列：電影 {in_cnt} 張 | 換臉 {swap_cnt} 部 | 成品 {done_cnt} 部\n"
        f"────────────────────\n"
        f"📜 最新進度：\n{recent_logs}"
    )


def get_disk_and_ram():
    total, used, free = shutil.disk_usage("C:\\")
    c_free_gb = free / (1024**3)
    c_total_gb = total / (1024**3)
    ps_ram = "Get-CimInstance Win32_OperatingSystem | ForEach-Object { '{0:N1}/{1:N1} GB' -f (($_.TotalVisibleMemorySize - $_.FreePhysicalMemory)/1MB), ($_.TotalVisibleMemorySize/1MB) }"
    ram_res = subprocess.run(["powershell", "-Command", ps_ram], capture_output=True, text=True).stdout.strip()
    return (
        f"💾 192.168.0.111 硬碟空間狀態\n"
        f"────────────────────\n"
        f"💽 C 槽剩餘：{c_free_gb:.1f} GB / 共 {c_total_gb:.1f} GB\n"
        f"🧠 系統記憶體：{ram_res}"
    )


def push_line_messages(target_id, messages):
    if not target_id:
        return
    url = "https://api.line.me/v2/bot/message/push"
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {LINE_ACCESS_TOKEN}"}
    try:
        r = requests.post(url, headers=headers, json={"to": target_id, "messages": messages}, timeout=15)
        if r.status_code != 200:
            print(f"[LINE_PUSH_ERR] {r.status_code}: {r.text}", flush=True)
    except Exception as e:
        print(f"[LINE_PUSH_EXC] {e}", flush=True)


def run_sph_and_faceswap(target_id, sph_url, face_path):
    print(f"[{datetime.now()}] [SPH_TASK_START] url={sph_url} face={face_path}", flush=True)
    try:
        before_files = set(os.listdir(DONE_DIR)) if os.path.exists(DONE_DIR) else set()
        clean_url = re.split(r"[?#]", sph_url)[0].rstrip("/")
        vid_id = clean_url.split("/")[-1]

        cmd = ["powershell", "-ExecutionPolicy", "Bypass", "-File", DL_SCRIPT, "-Url", sph_url, "-FaceImage", face_path]
        env_copy = os.environ.copy()
        env_copy["SPH_TARGET_URL"] = sph_url
        env_copy["SPH_TARGET_FACE"] = face_path
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=180, env=env_copy)
        if res.returncode != 0:
            full_err = (res.stderr or "") + "\n" + (res.stdout or "")
            err_tail = full_err.strip()[-300:]
            if re.search(r"cookie|login|unauth|forbidden|401|403|token|expired|登入|憑證", full_err, re.IGNORECASE):
                push_line_messages(target_id, [{
                    "type": "text",
                    "text": (
                        f"🔑 【元寶 Cookie 已過期】無法下載視頻號 ({vid_id})！\n"
                        f"────────────────────\n"
                        f"請在本機電腦重新登入網頁版微信元寶，取得最新 yuanbao.cookie 後複製到：\n"
                        f"\\\\192.168.0.111\\c$\\Users\\user\\.config\\sph-download\\yuanbao.cookie\n"
                        f"（更新完成後直接重新貼上網址即可）"
                    )
                }])
            else:
                push_line_messages(target_id, [{"type": "text", "text": f"❌ 視頻號下載失敗 ({vid_id})：\n{err_tail}"}])
            return

        woke_note = "（已同步喚醒 RTX 5090 換臉引擎）" if ensure_faceswap_worker() else ""
        push_line_messages(target_id, [{"type": "text", "text": f"✅ 影片 ({vid_id}) 下載完成！\n🎭 正在使用高清換臉中，算好會直接傳給你{woke_note}"}])

        for _ in range(720):
            time.sleep(5)
            if not os.path.exists(DONE_DIR):
                continue
            now_files = set(os.listdir(DONE_DIR))
            new_mp4s = [
                f for f in (now_files - before_files)
                if f.startswith("FaceSwapHD_") and vid_id in f and f.endswith(".mp4")
            ]
            if new_mp4s:
                latest = sorted(new_mp4s)[-1]
                full_path = os.path.join(DONE_DIR, latest)
                os.utime(full_path, None)
                mb = os.path.getsize(full_path) / (1024 * 1024)
                public_base = f"{PUBLIC_DOMAIN}/done/{ACCESS_SECRET}"
                v_url = f"{public_base}/{latest}"

                cover_src = os.path.join(BASE_DIR, "sph-download", "output", vid_id, "cover.jpg")
                preview_url = v_url
                if os.path.exists(cover_src):
                    cover_done_name = f"Cover_{vid_id}.jpg"
                    shutil.copy2(cover_src, os.path.join(DONE_DIR, cover_done_name))
                    preview_url = f"{public_base}/{cover_done_name}"

                msgs = [
                    {
                        "type": "text",
                        "text": f"🎉 高清換臉完工！\n📁 {latest}\n📦 大小：{mb:.1f} MB\n▶️ 直接點擊播放（24h 有效）：\n{v_url}"
                    },
                    {
                        "type": "video",
                        "originalContentUrl": v_url,
                        "previewImageUrl": preview_url
                    }
                ]
                push_line_messages(target_id, msgs)
                return

        push_line_messages(target_id, [{"type": "text", "text": f"⏰ 等待逾時：影片 ({vid_id}) 仍在排隊或算圖中，稍後可輸入 list 查看成品。"}])
    except Exception as e:
        push_line_messages(target_id, [{"type": "text", "text": f"⚠️ 換臉任務異常：{e}"}])


def run_yt_and_faceswap(target_id, yt_url, face_path):
    print(f"[{datetime.now()}] [YT_SWAP_START] url={yt_url} face={face_path}", flush=True)
    os.makedirs(SWAP_INPUT_DIR, exist_ok=True)
    yt_tmp_dir = os.path.join(WATCH_DIR, "yt_tmp")
    os.makedirs(yt_tmp_dir, exist_ok=True)

    raw_vid_id = extract_youtube_id(yt_url)
    stem = f"YT_{raw_vid_id}_{datetime.now().strftime('%H%M%S')}"
    out_tmpl = os.path.join(yt_tmp_dir, f"{stem}.%(ext)s")
    final_swap_mp4 = os.path.join(SWAP_INPUT_DIR, f"{stem}.mp4")
    paired_face_jpg = os.path.join(SWAP_INPUT_DIR, f"{stem}.jpg")

    try:
        before_files = set(os.listdir(DONE_DIR)) if os.path.exists(DONE_DIR) else set()
        dl_cmd = [
            CONDA_PY, "-m", "yt_dlp",
            "--no-playlist",
            "-f", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
            "--merge-output-format", "mp4",
            "--ffmpeg-location", FFMPEG_DIR,
            "-o", out_tmpl,
            yt_url,
        ]
        res = subprocess.run(dl_cmd, capture_output=True, text=True, timeout=240)
        if res.returncode != 0:
            err_tail = ((res.stderr or "") + "\n" + (res.stdout or "")).strip()[-300:]
            push_line_messages(target_id, [{"type": "text", "text": f"❌ YouTube MP4 下載失敗 ({raw_vid_id})：\n{err_tail}"}])
            return

        candidates = [
            os.path.join(yt_tmp_dir, f) for f in os.listdir(yt_tmp_dir)
            if f.startswith(stem) and os.path.isfile(os.path.join(yt_tmp_dir, f))
        ]
        if not candidates:
            push_line_messages(target_id, [{"type": "text", "text": f"❌ YouTube MP4 下載完成但找不到輸出檔案 ({raw_vid_id})。"}])
            return

        downloaded_file = sorted(candidates, key=os.path.getsize, reverse=True)[0]
        if downloaded_file.lower().endswith(".mp4"):
            shutil.move(downloaded_file, final_swap_mp4)
        else:
            ffmpeg_exe = get_ffmpeg_exe()
            conv_cmd = [
                ffmpeg_exe, "-y",
                "-i", downloaded_file,
                "-c:v", "copy",
                "-c:a", "aac", "-b:a", "192k",
                final_swap_mp4,
            ]
            conv_res = subprocess.run(conv_cmd, capture_output=True, text=True, timeout=180)
            if conv_res.returncode != 0 or not os.path.exists(final_swap_mp4):
                conv_reencode = [
                    ffmpeg_exe, "-y",
                    "-i", downloaded_file,
                    "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k",
                    final_swap_mp4,
                ]
                subprocess.run(conv_reencode, capture_output=True, text=True, timeout=240)
            try:
                os.remove(downloaded_file)
            except Exception:
                pass

        for extra_f in os.listdir(yt_tmp_dir):
            if extra_f.startswith(stem):
                try:
                    os.remove(os.path.join(yt_tmp_dir, extra_f))
                except Exception:
                    pass

        if not os.path.exists(final_swap_mp4) or os.path.getsize(final_swap_mp4) == 0:
            push_line_messages(target_id, [{"type": "text", "text": f"❌ YouTube 轉存 MP4 失敗 ({raw_vid_id})。"}])
            return

        shutil.copy2(face_path, paired_face_jpg)
        woke_note = "（已同步喚醒 RTX 5090 換臉引擎）" if ensure_faceswap_worker() else ""
        push_line_messages(target_id, [{
            "type": "text",
            "text": f"✅ YouTube MP4 下載完成！\n🎭 已送入高清換臉佇列 ({stem})，算好會直接傳給你{woke_note}"
        }])

        for _ in range(720):
            time.sleep(5)
            if not os.path.exists(DONE_DIR):
                continue
            now_files = set(os.listdir(DONE_DIR))
            new_mp4s = [
                f for f in (now_files - before_files)
                if f.startswith("FaceSwapHD_") and stem in f and f.endswith(".mp4")
            ]
            if new_mp4s:
                latest = sorted(new_mp4s)[-1]
                full_path = os.path.join(DONE_DIR, latest)
                os.utime(full_path, None)
                mb = os.path.getsize(full_path) / (1024 * 1024)
                public_base = f"{PUBLIC_DOMAIN}/done/{ACCESS_SECRET}"
                v_url = f"{public_base}/{latest}"
                preview_url = get_or_create_video_preview_url(full_path, public_base)

                msgs = [
                    {
                        "type": "text",
                        "text": f"🎉 YouTube 高清換臉完工！\n📁 {latest}\n📦 大小：{mb:.1f} MB\n▶️ 直接點擊播放（24h 有效）：\n{v_url}"
                    },
                    {
                        "type": "video",
                        "originalContentUrl": v_url,
                        "previewImageUrl": preview_url
                    }
                ]
                push_line_messages(target_id, msgs)
                return

        push_line_messages(target_id, [{"type": "text", "text": f"⏰ 等待逾時：影片 ({stem}) 仍在排隊或算圖中，稍後可輸入 list 查看成品。"}])
    except Exception as e:
        push_line_messages(target_id, [{"type": "text", "text": f"⚠️ YouTube 換臉任務異常：{e}"}])


def save_line_bgm(message_id, orig_name="custom_bgm.m4a"):
    bgm_dir = os.path.join(WATCH_DIR, "bgm")
    os.makedirs(bgm_dir, exist_ok=True)
    for old in os.listdir(bgm_dir):
        if old.startswith("NEXT_BGM_"):
            os.remove(os.path.join(bgm_dir, old))
    ext = os.path.splitext(orig_name)[1] or ".m4a"
    save_name = f"NEXT_BGM_{datetime.now().strftime('%H%M%S')}{ext}"
    save_path = os.path.join(bgm_dir, save_name)
    url = f"https://api-data.line.me/v2/bot/message/{message_id}/content"
    headers = {"Authorization": f"Bearer {LINE_ACCESS_TOKEN}"}
    res = requests.get(url, headers=headers, stream=True, timeout=30)
    res.raise_for_status()
    with open(save_path, "wb") as f:
        for chunk in res.iter_content(chunk_size=8192):
            if chunk:
                f.write(chunk)
    return save_name


def download_youtube_bgm(query_or_url):
    bgm_dir = os.path.join(WATCH_DIR, "bgm")
    os.makedirs(bgm_dir, exist_ok=True)
    for old in os.listdir(bgm_dir):
        if old.startswith("NEXT_BGM_"):
            os.remove(os.path.join(bgm_dir, old))

    ts = datetime.now().strftime("%H%M%S")
    out_tmpl = os.path.join(bgm_dir, f"NEXT_BGM_{ts}.%(ext)s")
    target = query_or_url if query_or_url.startswith("http") else f"ytsearch1:{query_or_url}"

    title_cmd = [CONDA_PY, "-m", "yt_dlp", "--no-playlist", "--get-title", target]
    title_res = subprocess.run(title_cmd, capture_output=True, text=True, timeout=30)
    track_title = title_res.stdout.strip().splitlines()[0] if title_res.returncode == 0 and title_res.stdout.strip() else "YouTube 音樂"

    dl_cmd = [
        CONDA_PY, "-m", "yt_dlp",
        "--no-playlist",
        "-f", "bestaudio/best",
        "--extract-audio",
        "--audio-format", "mp3",
        "--audio-quality", "192K",
        "--ffmpeg-location", FFMPEG_DIR,
        "--download-sections", "*00:00-04:30",
        "-o", out_tmpl,
        target,
    ]
    res = subprocess.run(dl_cmd, capture_output=True, text=True, timeout=90)
    if res.returncode != 0:
        raise RuntimeError(res.stderr[-300:] if res.stderr else "yt-dlp 下載失敗")

    saved_files = [f for f in os.listdir(bgm_dir) if f.startswith(f"NEXT_BGM_{ts}")]
    if not saved_files:
        raise RuntimeError("音軌轉檔完成但找不到輸出檔案")
    return saved_files[0], track_title


def download_line_faceswap_image(message_id):
    os.makedirs(FACES_DIR, exist_ok=True)
    url = f"https://api-data.line.me/v2/bot/message/{message_id}/content"
    headers = {"Authorization": f"Bearer {LINE_ACCESS_TOKEN}"}
    res = requests.get(url, headers=headers, stream=True, timeout=30)
    res.raise_for_status()
    with open(LINE_SWAP_FACE, "wb") as f:
        for chunk in res.iter_content(chunk_size=8192):
            if chunk:
                f.write(chunk)
    archive_copy = os.path.join(FACES_DIR, f"LINE_Face_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg")
    shutil.copy2(LINE_SWAP_FACE, archive_copy)
    return os.path.basename(archive_copy)


def download_line_image(message_id):
    os.makedirs(INPUT_DIR, exist_ok=True)
    url = f"https://api-data.line.me/v2/bot/message/{message_id}/content"
    headers = {"Authorization": f"Bearer {LINE_ACCESS_TOKEN}"}
    res = requests.get(url, headers=headers, stream=True, timeout=30)
    res.raise_for_status()
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"LINE_Upload_{ts}_{message_id[-4:]}.jpg"
    save_path = os.path.join(INPUT_DIR, filename)
    with open(save_path, "wb") as f:
        for chunk in res.iter_content(chunk_size=8192):
            if chunk:
                f.write(chunk)
    mq_file = os.path.join(WATCH_DIR, "multi_story_queue.txt")
    if os.path.exists(mq_file):
        try:
            with open(mq_file, "r", encoding="utf-8") as mf:
                q_genres = [line.strip() for line in mf if line.strip()]
            os.remove(mq_file)
            if len(q_genres) >= 2:
                sfile = os.path.join(WATCH_DIR, "next_story.txt")
                if os.path.exists(sfile):
                    os.remove(sfile)
                base_no_ext = os.path.splitext(save_path)[0]
                w_base = os.path.join(WATCH_DIR, os.path.basename(base_no_ext))
                with open(w_base + "_01.story", "w", encoding="utf-8") as sf:
                    sf.write(q_genres[0])
                for idx, g_name in enumerate(q_genres[1:], start=2):
                    clone_img = f"{base_no_ext}_part{idx:02d}.jpg"
                    shutil.copy2(save_path, clone_img)
                    with open(f"{w_base}_{idx:02d}.story", "w", encoding="utf-8") as sf:
                        sf.write(g_name)
        except Exception as _me:
            print("Multi-story fanout error:", _me, flush=True)
    return filename


ALL_GENRE_NAMES = {
    "1": "懸疑", "2": "爆笑", "3": "宮鬥", "4": "狗血",
    "5": "熱血", "6": "文藝", "7": "奇幻",
    "8": "古代大俠飛簷走壁", "9": "超級英雄覺醒飛天", "10": "賽博龐克末日狂飆",
    "11": "星際艦長蟲洞遠征",
    "12": "羅馬角鬥士競技場",
    "13": "末日廢土狂怒飛車",
    "14": "奇幻大法師龍焰聖殿",
    "15": "極地特務冰川突圍",
    "16": "齊天大聖天宮大鬧",
    "17": "蒸汽龐克天空之城",
    "18": "深海潛航亞特蘭提斯",
    "19": "荒野大鏢客夕陽決鬥",
    "20": "生化危機黎明破曉",
    "21": "三國無雙長坂坡單騎",
    "22": "維京戰神極光峽灣",
    "23": "幕府將軍櫻花決鬥",
    "24": "埃及法老金字塔神殿",
    "25": "加勒比海盜幽靈船長",
    "26": "星際大戰絕地光劍",
    "27": "巨型機甲環太平洋",
    "28": "火山浩劫末日逃生",
    "29": "時間特警時空裂縫",
    "30": "賽車之王F1摩納哥夜賽",
    "31": "皮克斯3D動畫主角",
    "32": "吉卜力手繪童話風",
    "33": "蟻人視角微縮廚房冒險",
    "34": "奧斯卡紅毯好萊塢巨星",
    "35": "中華一番特級廚師",
    "36": "深情歌手MV演唱會(對嘴唱歌)",
    "37": "KTV包廂飆高音(對嘴唱歌)",
    "38": "單口喜劇脫口秀(對嘴講笑話)",
    "39": "古代說書相聲大師(對嘴說書)",
    "40": "新聞主播頭條播報(對嘴播新聞)",
}


def parse_multi_story_cmd(raw_cmd):
    s = raw_cmd.strip()
    if not re.match(r'^[0-9,\s\-，、]+$', s):
        return None
    tokens = re.split(r'[,\s，、]+', s)
    chosen = []
    for t in tokens:
        if not t:
            continue
        if '-' in t:
            parts = t.split('-')
            if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                a, b = int(parts[0]), int(parts[1])
                if 1 <= a <= 40 and 1 <= b <= 40 and abs(b - a) <= 15:
                    step = 1 if b >= a else -1
                    for n in range(a, b + step, step):
                        k = str(n)
                        if k in ALL_GENRE_NAMES and k not in chosen:
                            chosen.append(k)
        elif t in ALL_GENRE_NAMES:
            if t not in chosen:
                chosen.append(t)
    return chosen if len(chosen) >= 2 else None


def reply_line_messages(reply_token, messages):
    url = "https://api.line.me/v2/bot/message/reply"
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {LINE_ACCESS_TOKEN}"}
    _r = requests.post(url, headers=headers, json={"replyToken": reply_token, "messages": messages}, timeout=10)
    if _r.status_code != 200:
        print(f"[LINE_REPLY_ERR] {_r.status_code}: {_r.text}", flush=True)


def reply_line(reply_token, text):
    reply_line_messages(reply_token, [{"type": "text", "text": text}])


def serve_done_file(handler, rel_path):
    parts = rel_path.split("/", 1)
    if len(parts) != 2 or parts[0] != ACCESS_SECRET:
        handler.send_response(403)
        handler.end_headers()
        handler.wfile.write(b"Forbidden: Invalid Security Token")
        return

    filename = os.path.basename(urllib.parse.unquote(parts[1]))
    file_path = os.path.join(DONE_DIR, filename)
    if not os.path.isfile(file_path):
        handler.send_response(404)
        handler.end_headers()
        handler.wfile.write(b"File Not Found")
        return

    if time.time() - os.path.getmtime(file_path) > 86400:
        handler.send_response(403)
        handler.end_headers()
        handler.wfile.write(b"Link Expired (24h limit)")
        return

    file_size = os.path.getsize(file_path)
    ctype = "video/mp4" if filename.lower().endswith(".mp4") else "image/jpeg"
    range_header = handler.headers.get("Range")

    if range_header and range_header.startswith("bytes="):
        rparts = range_header.replace("bytes=", "").split("-")
        start = int(rparts[0]) if rparts[0] else 0
        end = int(rparts[1]) if len(rparts) > 1 and rparts[1] else file_size - 1
        length = end - start + 1
        handler.send_response(206)
        handler.send_header("Content-Type", ctype)
        handler.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
        handler.send_header("Content-Length", str(length))
        handler.send_header("Accept-Ranges", "bytes")
        handler.end_headers()
        with open(file_path, "rb") as f:
            f.seek(start)
            handler.wfile.write(f.read(length))
    else:
        handler.send_response(200)
        handler.send_header("Content-Type", ctype)
        handler.send_header("Content-Length", str(file_size))
        handler.send_header("Accept-Ranges", "bytes")
        handler.end_headers()
        with open(file_path, "rb") as f:
            shutil.copyfileobj(f, handler.wfile)


HELP_TEXT = (
    "🎬 RTX 5090 影視片場遙控指令表\n"
    "────────────────────\n"
    "🎭 換臉（faceswap）👉 切換為換臉模式（傳照片鎖定主角臉）\n"
    "🎬 微電影（movie）👉 切回微電影模式（傳照片自動拍電影）\n"
    "🔗 貼上微信視頻號網址 👉 自動抓片＋高清換臉並傳回播放\n"
    "🎥 貼上 YouTube 網址 👉 自動抓 MP4＋高清換臉並傳回播放\n"
    "────────────────────\n"
    "📖 story（劇本）👉 查看 1~40 號劇本與變身場景\n"
    "🔢 直接輸入 1~40（或 8 25 35 連拍）👉 鎖定劇本\n"
    "🎵 bgm 歌名／網址 👉 自動抓歌當微電影配樂\n"
    "🎶 直接傳送 MP3 👉 指定下一支影片配樂\n"
    "📊 status（狀態）👉 查顯卡溫度與目前進度\n"
    "📂 list（清單）👉 交出最新 5 部成品連結與最新片預覽\n"
    "🎬 watch 編號 👉 調閱指定編號影片與故事板\n"
    "🎙️ voice 女聲/男聲/關 👉 切換 AI 旁白配音\n"
    "💾 disk（硬碟）👉 查 C 槽空間與記憶體\n"
    "▶️ start（啟動）👉 喚醒微電影監控引擎\n"
    "⏹️ stop（停止）👉 關閉引擎並釋放顯存\n"
    "🧹 kill（清顯存）👉 強制清理殘留算圖程式\n"
    "🗑️ clear（清空）👉 清空待處理佇列照片\n"
    "🔄 reboot（重開機）👉 10 秒後重啟主機\n"
    "🆔 id 👉 查詢目前群組 GroupID\n"
    "📖 help（指令）👉 顯示本說明選單"
)


class WebhookHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/done/"):
            serve_done_file(self, self.path[6:])
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"RTX 5090 LINE Remote OK")

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode("utf-8")
        with open(os.path.join(BASE_DIR, "webhook_debug.log"), "a", encoding="utf-8") as _dbg:
            _dbg.write(body + "\n---\n")
        _m_id = re.search(r'"(?:groupId|userId|roomId)"\s*:\s*"([UCR][0-9a-f]{32})"', body)
        if _m_id:
            with open(os.path.join(BASE_DIR, "last_line_target.txt"), "w", encoding="utf-8") as _f:
                _f.write(_m_id.group(1))
        _save_line_target_from_body(body)
        try:
            data = json.loads(body)
            for event in data.get("events", []):
                if event.get("type") != "message":
                    continue

                src = event.get("source", {})
                gid = src.get("groupId", "")
                _tid = gid or src.get("userId", "") or src.get("roomId", "")
                if _tid:
                    with open(os.path.join(BASE_DIR, "last_line_target.txt"), "w", encoding="utf-8") as _f:
                        _f.write(str(_tid).strip())
                rtoken = event["replyToken"]
                msg = event["message"]
                msg_type = msg.get("type")

                if msg_type == "image":
                    cur_mode = get_bot_mode()
                    if cur_mode == "faceswap":
                        try:
                            saved_face = download_line_faceswap_image(msg["id"])
                            reply_line(
                                rtoken,
                                f"🎭 【換臉主角照已更新】\n"
                                f"📁 存檔：{saved_face}\n"
                                f"🔗 現在請直接貼上微信視頻號或 YouTube 網址，系統會自動抓片並換成這張臉！\n"
                                f"（輸入「微電影」可切回原本拍電影模式）"
                            )
                        except Exception as e:
                            reply_line(rtoken, f"❌ 換臉照片下載失敗：{e}")
                    else:
                        try:
                            saved_name = download_line_image(msg["id"])
                            extra_note = ""
                            if not is_worker_running("auto_15min_worker.py"):
                                subprocess.Popen(["powershell", "-ExecutionPolicy", "Bypass", "-File", os.path.join(BASE_DIR, "start_movie.ps1")])
                                extra_note = "\n⚡ 偵測到微電影引擎未啟動，已同步為您喚醒！"
                            in_cnt = len([f for f in os.listdir(INPUT_DIR) if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))])
                            reply_line(
                                rtoken,
                                f"📸 已收到照片並送入【微電影片場】！\n"
                                f"📁 存檔：{saved_name}\n"
                                f"🎬 目前排隊中：共 {in_cnt} 部\n"
                                f"（若想設定換臉主角照，請先輸入「換臉」再傳照片）{extra_note}"
                            )
                        except Exception as e:
                            reply_line(rtoken, f"❌ 照片下載失敗：{e}")

                elif msg_type in ("audio", "file"):
                    fname = msg.get("fileName", "line_audio.m4a")
                    if msg_type == "audio" or fname.lower().endswith((".mp3", ".m4a", ".wav", ".aac", ".flac", ".ogg")):
                        try:
                            saved_bgm = save_line_bgm(msg["id"], fname)
                            reply_line(rtoken, f"🎶 已收到指定配樂！\n📁 曲目：{saved_bgm}\n🎬 下一部開拍的微電影將自動使用這首歌曲！")
                        except Exception as e:
                            reply_line(rtoken, f"❌ 音樂下載失敗：{e}")

                elif msg_type == "text":
                    raw_text = re.sub(r"@\S+", "", msg["text"]).strip()
                    cmd = raw_text.lower()

                    if cmd in ("換臉", "換臉模式", "faceswap", "swap"):
                        set_bot_mode("faceswap")
                        has_face = "✅ 已設定過主角照" if resolve_face_reference() else "⚠️ 尚未設定主角照"
                        reply_line(
                            rtoken,
                            f"🎭 已切換為【高清換臉模式】！\n"
                            f"👤 目前狀態：{has_face}\n"
                            f"1️⃣ 傳送一張人臉照片 👉 更新換臉主角\n"
                            f"2️⃣ 貼上微信視頻號或 YouTube 網址 👉 自動抓片＋換臉\n"
                            f"（輸入「微電影」可隨時切回拍微電影模式）"
                        )
                        continue

                    if cmd in ("微電影", "電影模式", "movie"):
                        set_bot_mode("movie")
                        reply_line(rtoken, "🎬 已切回【微電影拍攝模式】！接下來傳送照片將自動排隊拍攝微電影。")
                        continue

                    # 1. 保留原本微信視頻號分享連結流程
                    sph_match = re.search(r"https?://(?:channels\.weixin\.qq\.com|weixin\.qq\.com)/(?:sph|web/pages)/[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]+", raw_text)
                    if sph_match:
                        sph_url = sph_match.group(0)
                        face_to_use = resolve_face_reference()
                        if not face_to_use:
                            reply_line(rtoken, "⚠️ 尚未設定換臉主角照片！請先輸入「換臉」並傳送一張人臉照片給我。")
                            continue

                        reply_line(
                            rtoken,
                            f"🚀 收到微信視頻號連結！\n"
                            f"🔗 網址：{sph_url}\n"
                            f"👤 套用人臉：{os.path.basename(face_to_use)}\n"
                            f"⏳ 正在背景下載影片並送入 RTX 5090 高清換臉，完工會直接把影片傳給你！"
                        )
                        threading.Thread(target=run_sph_and_faceswap, args=(_tid, sph_url, face_to_use), daemon=True).start()
                        continue

                    # 2. 明確指定 bgm/music/配樂/音樂 指令時仍走原本抓歌配樂
                    yt_match = re.search(r"(https?://(?:www\.|m\.)?(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/shorts/)[^\s]+)", raw_text)
                    if cmd.startswith(("bgm ", "music ", "配樂 ", "音樂 ")):
                        target = yt_match.group(1) if yt_match else raw_text.split(None, 1)[1].strip()
                        try:
                            saved_bgm, track_title = download_youtube_bgm(target)
                            reply_line(
                                rtoken,
                                f"🎵 已自動從 YouTube 擷取配樂！\n"
                                f"🎼 曲名：{track_title}\n"
                                f"📁 存檔：{saved_bgm}\n"
                                f"🎬 下一支微電影將自動套用此背景音樂！"
                            )
                        except Exception as e:
                            reply_line(rtoken, f"❌ YouTube 音樂抓取失敗：{e}")
                        continue

                    # 3. 直接貼上 YouTube 連結時，下載 MP4 並送進現有換臉流程
                    if yt_match:
                        yt_url = yt_match.group(1)
                        face_to_use = resolve_face_reference()
                        if not face_to_use:
                            reply_line(rtoken, "⚠️ 尚未設定換臉主角照片！請先輸入「換臉」並傳送一張人臉照片給我。")
                            continue

                        reply_line(
                            rtoken,
                            f"🚀 收到 YouTube 連結！\n"
                            f"🔗 網址：{yt_url}\n"
                            f"👤 套用人臉：{os.path.basename(face_to_use)}\n"
                            f"⏳ 正在背景下載 MP4 並送入 RTX 5090 高清換臉，完工會直接把影片傳給你！"
                        )
                        threading.Thread(target=run_yt_and_faceswap, args=(_tid, yt_url, face_to_use), daemon=True).start()
                        continue

                    if cmd in ("全清", "clearall", "clear all", "全部清除"):
                        del_in = _clear_dir_contents(INPUT_DIR)
                        del_done = _clear_dir_contents(DONE_DIR)
                        del_proc = _clear_dir_contents(os.path.join(WATCH_DIR, "processing"))
                        del_swap = _clear_dir_contents(SWAP_INPUT_DIR)
                        del_faces = _clear_dir_contents(FACES_DIR)
                        del_sph = _clear_dir_contents(os.path.join(BASE_DIR, "sph-download", "output"))
                        del_p_in = _clear_dir_contents(os.path.join(WATCH_DIR, "processed_inputs"))
                        del_failed = _clear_dir_contents(FAILED_DIR)
                        del_comfy_in = _clear_dir_contents(COMFY_INPUT_DIR)
                        del_comfy_out = _clear_dir_contents(COMFY_OUTPUT_DIR)
                        for fn in os.listdir(WATCH_DIR):
                            if fn.endswith(".story") or fn in ("multi_story_queue.txt", "next_story.txt"):
                                try:
                                    os.remove(os.path.join(WATCH_DIR, fn))
                                except Exception:
                                    pass
                        ps_restart = (
                            "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
                            "Where-Object { $_.CommandLine -like '*auto_15min_worker.py*' -or $_.CommandLine -like '*auto_faceswap_worker.py*' } | "
                            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }; "
                            "Start-Sleep -Seconds 1; "
                            "Start-Process -FilePath 'C:\\ProgramData\\miniconda3\\envs\\comfyui\\python.exe' "
                            "-ArgumentList '\"C:\\Program Files\\WDD\\videoTest\\WatchFolder\\auto_15min_worker.py\"' "
                            "-WorkingDirectory 'C:\\Program Files\\WDD\\videoTest\\WatchFolder' -WindowStyle Minimized; "
                            "Start-Process -FilePath 'C:\\ProgramData\\miniconda3\\envs\\reactor_env\\python.exe' "
                            "-ArgumentList '\"C:\\Program Files\\WDD\\videoTest\\WatchFolder\\auto_faceswap_worker.py\"' "
                            "-WorkingDirectory 'C:\\Program Files\\WDD\\videoTest\\WatchFolder' -WindowStyle Minimized"
                        )
                        subprocess.Popen(["powershell", "-Command", ps_restart])
                        reply_line(
                            rtoken,
                            f"🧹 已執行【全清】徹底大掃除！\n"
                            f"━━━━━━━━━━━━━━\n"
                            f"🖼️ 微電影排隊照：清除 {del_in} 個\n"
                            f"🎭 換臉排隊檔案：清除 {del_swap} 個\n"
                            f"👤 換臉人臉庫：清除 {del_faces} 張\n"
                            f"📥 視頻號原始下載：清除 {del_sph} 組\n"
                            f"📂 已處理來源備份：清除 {del_p_in} 個\n"
                            f"⚠️ 失敗紀錄檔案：清除 {del_failed} 個\n"
                            f"🎬 已完成影片/圖：清除 {del_done} 個檔案\n"
                            f"🗂️ 進行中暫存：清除 {del_proc} 組\n"
                            f"🧩 ComfyUI input：清除 {del_comfy_in} 個\n"
                            f"🧩 ComfyUI output：清除 {del_comfy_out} 個\n"
                            f"🔄 微電影與高清換臉雙引擎皆已重置為乾淨待命狀態！"
                        )
                        continue

                    if cmd in ("help", "指令", "功能", "選單", "?"):
                        reply_line(rtoken, HELP_TEXT)
                        continue
                    if cmd in ("status", "狀態", "進度", "5090"):
                        reply_line(rtoken, get_rtx5090_status())
                        continue
                    if cmd in ("list", "清單", "列表", "成品"):
                        reply_line_messages(rtoken, build_list_messages())
                        continue
                    if cmd in ("story", "menu", "劇本", "場景"):
                        menu_lines = ["🎭 請直接回覆數字 1~40 鎖定下一部微電影劇本："]
                        for idx_i in range(1, 41):
                            k_str = str(idx_i)
                            if k_str in ALL_GENRE_NAMES:
                                tag = "（保留本尊換裝）" if idx_i >= 8 else ""
                                menu_lines.append(f"{k_str} 👉 {ALL_GENRE_NAMES[k_str]}{tag}")
                        menu_lines.append("0 👉 恢復預設隨機抽籤")
                        reply_line(rtoken, "\n".join(menu_lines))
                        continue

                    cleaned_num_text = re.sub(r"^(?:場景|故事|劇本)\s*", "", raw_text.strip())
                    cleaned_num_text = cleaned_num_text.translate(str.maketrans("０１２３４５６７８９", "0123456789"))
                    _multi_keys = parse_multi_story_cmd(cleaned_num_text)
                    if _multi_keys:
                        _multi_names = [ALL_GENRE_NAMES[k] for k in _multi_keys if k in ALL_GENRE_NAMES]
                        if len(_multi_names) >= 2:
                            mq_file = os.path.join(WATCH_DIR, "multi_story_queue.txt")
                            with open(mq_file, "w", encoding="utf-8") as _mqf:
                                _mqf.write("\n".join(_multi_names) + "\n")
                            sfile = os.path.join(WATCH_DIR, "next_story.txt")
                            with open(sfile, "w", encoding="utf-8") as _sf:
                                _sf.write(_multi_names[0])
                            _desc_lines = "\n".join([f"{i+1}. [{k}] {ALL_GENRE_NAMES[k]}" for i, k in enumerate(_multi_keys)])
                            reply_line(rtoken, f"🎬 已鎖定 {len(_multi_names)} 部連拍劇本：\n{_desc_lines}\n📸 請傳送 1 張照片，系統將依序自動拍攝！")
                            continue
                    if cleaned_num_text == "0" or (cleaned_num_text.isdigit() and cleaned_num_text in ALL_GENRE_NAMES):
                        mq_file = os.path.join(WATCH_DIR, "multi_story_queue.txt")
                        if os.path.exists(mq_file):
                            os.remove(mq_file)
                        sfile = os.path.join(WATCH_DIR, "next_story.txt")
                        if cleaned_num_text == "0":
                            if os.path.exists(sfile):
                                os.remove(sfile)
                            reply_line(rtoken, "🎲 已恢復為【預設隨機抽籤劇本】！請直接傳送照片。")
                        else:
                            chosen_name = ALL_GENRE_NAMES[cleaned_num_text]
                            with open(sfile, "w", encoding="utf-8") as _sf:
                                _sf.write(chosen_name)
                            reply_line(rtoken, f"🎭 已鎖定下一部劇本為：【{chosen_name}】！\n📸 請直接傳送照片開拍（將保留照片人物長相變身演出）！")
                        continue

                    if cmd.startswith(("watch", "看片", "播放")):
                        mp4s = get_sorted_mp4s()
                        nums = re.findall(r"\d+", cmd)
                        idx = int(nums[0]) if nums else 1
                        if not mp4s:
                            reply_line(rtoken, "📭 目前片場裡還沒有已完成的影片喔！")
                        elif idx < 1 or idx > len(mp4s):
                            reply_line(rtoken, f"⚠️ 編號超出範圍，目前共有 {len(mp4s)} 部影片（請輸入 watch 1 ~ watch {len(mp4s)}）。")
                        else:
                            target_mp4 = mp4s[idx - 1]
                            os.utime(target_mp4, None)
                            fname = os.path.basename(target_mp4)
                            public_base = f"{PUBLIC_DOMAIN}/done/{ACCESS_SECRET}"
                            v_url = f"{public_base}/{fname}"
                            grid_name = re.sub(r"^Story_\d+min_(?:Sub|Epic)_", "Storyboard_36scenes_", fname).replace(".mp4", ".jpg")
                            grid_path = os.path.join(DONE_DIR, grid_name)
                            msgs = [{
                                "type": "text",
                                "text": f"🎬 第 [{idx}/{len(mp4s)}] 部影片調閱完成（已開通 24h 觀看）：\n📁 {fname}\n▶️ 點擊播放：\n{v_url}"
                            }]
                            if os.path.exists(grid_path):
                                os.utime(grid_path, None)
                                g_url = f"{public_base}/{grid_name}"
                                msgs.append({"type": "video", "originalContentUrl": v_url, "previewImageUrl": g_url})
                                msgs.append({"type": "image", "originalContentUrl": g_url, "previewImageUrl": g_url})
                            reply_line_messages(rtoken, msgs)
                        continue

                    if cmd.startswith(("voice", "旁白")):
                        vfile = os.path.join(WATCH_DIR, "voice_mode.txt")
                        if any(k in cmd for k in ["男", "male"]):
                            with open(vfile, "w", encoding="utf-8") as vf:
                                vf.write("male")
                            reply_line(rtoken, "🎙️ 已切換 AI 旁白聲線為：【台灣磁性男聲 (雲哲)】")
                        elif any(k in cmd for k in ["關", "off", "無"]):
                            with open(vfile, "w", encoding="utf-8") as vf:
                                vf.write("off")
                            reply_line(rtoken, "🔇 已關閉 AI 語音旁白（保留字幕與背景音樂）")
                        else:
                            with open(vfile, "w", encoding="utf-8") as vf:
                                vf.write("female")
                            reply_line(rtoken, "🎙️ 已切換 AI 旁白聲線為：【台灣溫柔女聲 (曉臻)】")
                        continue

                    if cmd in ("disk", "硬碟", "空間", "容量"):
                        reply_line(rtoken, get_disk_and_ram())
                        continue
                    if cmd in ("start", "啟動"):
                        subprocess.Popen(["powershell", "-ExecutionPolicy", "Bypass", "-File", os.path.join(BASE_DIR, "start_movie.ps1")])
                        reply_line(rtoken, "▶️ 已發送啟動指令給 RTX 5090 微電影引擎，請稍候 10 秒後輸入 status 確認！")
                        continue
                    if cmd in ("stop", "停止"):
                        subprocess.Popen(["powershell", "-ExecutionPolicy", "Bypass", "-File", os.path.join(BASE_DIR, "stop_movie.ps1")])
                        reply_line(rtoken, "⏹️ 已發送停止指令，正在關閉算圖引擎並釋放 32GB 顯存！")
                        continue
                    if cmd in ("kill", "清顯存", "釋放顯存"):
                        subprocess.Popen(["powershell", "-ExecutionPolicy", "Bypass", "-File", os.path.join(BASE_DIR, "stop_movie.ps1")])
                        reply_line(rtoken, "🧹 已強制終止所有 Python 算圖與服務，請稍候 5 秒輸入 status 確認顯存歸零！")
                        continue
                    if cmd in ("clear", "清空", "清除佇列"):
                        cnt = _clear_dir_contents(INPUT_DIR)
                        reply_line(rtoken, f"🗑️ 已清空待處理佇列，共移除 {cnt} 個檔案（不影響正在算與已完成的影片）！")
                        continue
                    if cmd in ("reboot", "重開機", "重啟主機"):
                        reply_line(rtoken, "🔄 收到指令！192.168.0.111 將於 10 秒後重新啟動，開機完成後會自動在背景恢復。")
                        subprocess.Popen(["shutdown", "/r", "/t", "10"])
                        continue
                    if cmd in ("id", "groupid"):
                        reply_line(rtoken, f"🆔 目前群組 ID：\n{gid}")
                        continue
                    # 新增自訂指令範例：放在這裡，維持相同縮排
                    if cmd in ("ping", "測試"):
                        reply_line(rtoken, "🏓 線上正常運作中！")
                        continue
        except Exception as e:
            print(f"[{datetime.now()}] Webhook 處理錯誤: {e}", flush=True)

        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    while True:
        try:
            server = ReusableThreadingHTTPServer(("127.0.0.1", 8899), WebhookHandler)
            print(f"[{datetime.now()}] LINE 遠端接收與指令中心已啟動於 http://127.0.0.1:8899", flush=True)
            server.serve_forever()
        except Exception as e:
            print(f"[{datetime.now()}] 伺服器異常中斷，3 秒後自動重啟: {e}", flush=True)
            time.sleep(3)