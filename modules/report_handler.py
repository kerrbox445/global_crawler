"""
Daily community health report, built from the events table.
"""

from collections import Counter, defaultdict
from html import escape


def summarize_events(events: list[dict]) -> dict:
    """Aggregates raw events into per-group stats."""
    groups: dict[int, dict] = defaultdict(lambda: {
        "name": "",
        "counts": Counter(),
        "active_users": set(),
        "sentiment": Counter(),
        "keywords": Counter(),
    })

    for event in events:
        group = groups[event["group_id"]]
        group["name"] = event["group_name"] or str(event["group_id"])
        group["counts"][event["event_type"]] += 1

        if event["event_type"] == "message":
            group["active_users"].add(event["user_id"])
            if event.get("sentiment"):
                group["sentiment"][event["sentiment"]] += 1
            group["keywords"].update(event.get("keywords", []))

    return dict(groups)


def sentiment_line(sentiment: Counter) -> str:
    total = sum(sentiment.values())
    if not total:
        return "no analyzed messages"
    parts = [f"{label} {sentiment[label] * 100 // total}%" for label in ("Positive", "Neutral", "Negative")]
    return " · ".join(parts)


def format_report(summary: dict, day: str) -> str:
    """Telegram HTML report."""
    if not summary:
        return f"<b>📊 Community Report</b> <code>{day}</code>\n\nNo activity recorded."

    lines = [f"<b>📊 Community Report</b> <code>{day}</code>"]

    # busiest groups first
    ordered = sorted(summary.values(), key=lambda g: g["counts"]["message"], reverse=True)
    for group in ordered:
        counts = group["counts"]
        net_growth = counts["user_joined"] - counts["user_left"] - counts["user_banned"]

        lines += [
            "",
            f"<b>{escape(group['name'])}</b>",
            f"• Messages: <b>{counts['message']}</b> from {len(group['active_users'])} users",
            f"• Joined {counts['user_joined']} · Left {counts['user_left']} · "
            f"Banned {counts['user_banned']} (net {net_growth:+d})",
            f"• Sentiment: {sentiment_line(group['sentiment'])}",
        ]

        top_keywords = group["keywords"].most_common(5)
        if top_keywords:
            keyword_text = ", ".join(f"{escape(k)} ({n})" for k, n in top_keywords)
            lines.append(f"• Top topics: {keyword_text}")

        # simple alert: a negative-heavy day deserves a look from the mods
        total_sentiment = sum(group["sentiment"].values())
        if total_sentiment >= 20 and group["sentiment"]["Negative"] / total_sentiment >= 0.4:
            lines.append("⚠️ <b>High negative sentiment, check the chat</b>")

    return "\n".join(lines)
