"""视频内容校验：文件头不是证据，交给 ffmpeg 实际解码。"""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import imageio_ffmpeg

_DURATION = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
_FRAME = re.compile(r"^frame=\s*(\d+)", re.MULTILINE)


class MediaError(ValueError):
    """上传的视频无法被本地解码器读出。"""


def ffmpeg_exe() -> str:
    return os.getenv("TIME_MARK_FFMPEG") or imageio_ffmpeg.get_ffmpeg_exe()


def probe_video(path: Path) -> int:
    """完整解码视频画面，返回 ffmpeg 报告的实际时长（毫秒）。

    只看魔数会让“改后缀的坏文件”混进版本库；这里必须让解码器读到视频流，
    并至少解出一帧。纯音频容器、零帧视频和损坏文件都不能登记为审片版本。
    """
    command = [
        ffmpeg_exe(), "-hide_banner", "-nostats", "-v", "info",
        "-progress", "pipe:1", "-i", str(path), "-map", "0:v:0", "-f", "null", "-",
    ]
    try:
        proc = subprocess.run(command, capture_output=True, text=True, timeout=45, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise MediaError(f"视频解码器不可用或超时：{exc}") from None
    stderr = proc.stderr or ""
    duration = _DURATION.search(stderr)
    if proc.returncode != 0 or duration is None:
        if "matches no streams" in stderr or "Stream map" in stderr:
            raise MediaError("文件没有视频画面；纯音频不能作为审片版本") from None
        tail = stderr.strip().splitlines()
        detail = tail[-1][:160] if tail else "没有输出"
        raise MediaError(f"文件内容不是可播放的视频（ffmpeg 解码失败：{detail}）") from None
    frames = [int(value) for value in _FRAME.findall(proc.stdout or "")]
    if not frames or max(frames) < 1:
        raise MediaError("文件没有可解码的视频画面；纯音频不能作为审片版本")
    hours, minutes, seconds = duration.groups()
    duration_ms = round((int(hours) * 3600 + int(minutes) * 60 + float(seconds)) * 1000)
    if duration_ms < 1000 or duration_ms > 600_000:
        raise MediaError("视频实际时长必须在 1 秒到 10 分钟之间")
    return duration_ms
