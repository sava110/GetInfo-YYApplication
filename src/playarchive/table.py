from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from playarchive.sheets import COLUMNS, format_sheet_date
from playarchive.youtube import CHANNEL_ID, video_url

_GAP = "番号が飛んで見えます（間の版の文面は取れていません）"


def render_markdown(document: dict, *, generated_at: str | None = None) -> str:
    apps = document.get("apps") if isinstance(document, dict) else {}
    if not isinstance(apps, dict):
        apps = {}
    stamp = _to_tokyo_clock(generated_at)
    lines = [
        "# 更新履歴",
        "",
        f"生成: {stamp}",
        "",
        "GitHub のリポジトリ画面でこの README を開くと表として表示されます。",
        "",
        "## いまの最新",
        "",
        "| 対象 | 更新日 / 公開日 | Ver. / 動画 | 内容 |",
        "| --- | --- | --- | --- |",
    ]
    for label, app_id in COLUMNS:
        app = apps.get(app_id) or {}
        latest = app.get("latest") or {}
        lines.append(
            "| "
            + " | ".join(
                [
                    _cell(label),
                    _cell(format_sheet_date(latest.get("updated"))),
                    _entry_reference(app_id, latest),
                    _cell(latest.get("recentChanges")),
                ]
            )
            + " |"
        )
    lines.extend(["", "---", ""])
    for label, app_id in COLUMNS:
        app = apps.get(app_id) or {}
        history = list(app.get("history") or [])
        lines.append(f"## {label}")
        lines.append("")
        lines.append(f"`{app_id}`")
        lines.append("")
        if not history:
            lines.append("まだ履歴がありません。")
            lines.append("")
            continue
        if app_id == CHANNEL_ID:
            lines.extend(["| 記録した日時 | 公開日 | 動画 | タイトル |", "| --- | --- | --- | --- |"])
            for entry in reversed(history):
                lines.append(
                    "| " + " | ".join([
                        _cell(_iso_to_tokyo(entry.get("fetchedAt"))),
                        _cell(format_sheet_date(entry.get("updated"))),
                        _entry_reference(app_id, entry),
                        _cell(entry.get("recentChanges")),
                    ]) + " |"
                )
            lines.append("")
            continue
        lines.extend(
            [
                "| 記録した日時 | アプデ日 | Ver. | 欠番 | 内容 |",
                "| --- | --- | --- | --- | --- |",
            ]
        )
        for entry in reversed(history):
            gap = _GAP if entry.get("gapSuspected") else ""
            lines.append(
                "| "
                + " | ".join(
                    [
                        _cell(_iso_to_tokyo(entry.get("fetchedAt"))),
                        _cell(format_sheet_date(entry.get("updated"))),
                        _cell(entry.get("version")),
                        _cell(gap),
                        _cell(entry.get("recentChanges")),
                    ]
                )
                + " |"
            )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def write_markdown(document: dict, path: Path, *, generated_at: str | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_markdown(document, generated_at=generated_at), encoding="utf-8")


def _entry_reference(app_id: str, entry: dict) -> str:
    version = entry.get("version") or ""
    if app_id == CHANNEL_ID:
        url = video_url(version)
        return f"[YouTube]({url})" if url else ""
    return _cell(version)


def _to_tokyo_clock(value: str | None) -> str:
    tokyo = ZoneInfo("Asia/Tokyo")
    if isinstance(value, str) and value.strip():
        text = value.strip().replace("Z", "+00:00")
        try:
            moment = datetime.fromisoformat(text)
        except ValueError:
            return value.strip()
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
    else:
        moment = datetime.now(tokyo)
    return moment.astimezone(tokyo).strftime("%Y-%m-%d %H:%M JST")


def _iso_to_tokyo(value) -> str:
    if not isinstance(value, str) or not value:
        return ""
    text = value.strip().replace("Z", "+00:00")
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return value
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(ZoneInfo("Asia/Tokyo")).strftime("%y/%m/%d %H:%M")


def _cell(value) -> str:
    if value is None:
        text = ""
    else:
        text = str(value)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>")
    text = text.replace("|", "\\|")
    return text
