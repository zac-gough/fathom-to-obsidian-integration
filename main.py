#!/usr/bin/env python3
"""
Fathom to Obsidian Connector

Fetches meetings from Fathom API and creates summary and transcript files
in Obsidian for each unlogged meeting.
"""

import json
import os
import re
import urllib3
from datetime import datetime
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

FATHOM_API_KEY = os.getenv("FATHOM_API_KEY")
FATHOM_BASE_URL = "https://api.fathom.ai/external/v1"

OBSIDIAN_URL = os.getenv("OBSIDIAN_URL")
OBSIDIAN_API_KEY = os.getenv("OBSIDIAN_API_KEY")

SUMMARIES_PATH = os.getenv("SUMMARIES_PATH")
TRANSCRIPTS_PATH = os.getenv("TRANSCRIPTS_PATH")
STATE_FILE = os.getenv("STATE_FILE")


def load_logged_meetings() -> set:
    """Load the set of already logged meeting IDs."""
    state_path = Path(STATE_FILE)
    if state_path.exists():
        with open(state_path, "r") as f:
            data = json.load(f)
            return set(data.get("logged_meeting_ids", []))
    return set()


def save_logged_meetings(meeting_ids: set) -> None:
    """Save the set of logged meeting IDs."""
    with open(STATE_FILE, "w") as f:
        json.dump({"logged_meeting_ids": list(meeting_ids)}, f, indent=2)


def get_fathom_meetings(include_summary: bool = True, include_transcript: bool = True) -> list:
    """Fetch meetings from Fathom API with summary and transcript."""
    headers = {"X-Api-Key": FATHOM_API_KEY}
    params = {
        "include_summary": str(include_summary).lower(),
        "include_transcript": str(include_transcript).lower(),
    }
    
    all_meetings = []
    cursor = None
    
    while True:
        if cursor:
            params["cursor"] = cursor
        
        response = requests.get(
            f"{FATHOM_BASE_URL}/meetings",
            headers=headers,
            params=params,
        )
        response.raise_for_status()
        data = response.json()
        
        all_meetings.extend(data.get("items", []))
        
        cursor = data.get("next_cursor")
        if not cursor:
            break
    
    return all_meetings


def sanitize_filename(title: str) -> str:
    """Sanitize a string to be used as a filename."""
    sanitized = re.sub(r'[<>:"/\\|?*]', "", title)
    sanitized = sanitized.strip()
    sanitized = sanitized[:100]
    return sanitized if sanitized else "untitled"


def format_transcript(transcript: list) -> str:
    """Format transcript items into markdown."""
    if not transcript:
        return "*No transcript available*"
    
    lines = []
    for item in transcript:
        speaker = item.get("speaker", {}).get("display_name", "Unknown")
        text = item.get("text", "")
        timestamp = item.get("timestamp", "")
        lines.append(f"**[{timestamp}] {speaker}:** {text}")
    
    return "\n\n".join(lines)


def create_obsidian_file(path: str, content: str) -> bool:
    """Create a file in Obsidian via the Local REST API."""
    headers = {
        "Authorization": f"Bearer {OBSIDIAN_API_KEY}",
        "Content-Type": "text/markdown",
    }
    
    url = f"{OBSIDIAN_URL}/vault/{path}"
    
    response = requests.put(
        url,
        headers=headers,
        data=content.encode("utf-8"),
        verify=False,
    )
    
    if response.status_code in (200, 201, 204):
        return True
    else:
        print(f"Failed to create {path}: {response.status_code} - {response.text}")
        return False


def create_summary_note(meeting: dict, date_str: str, filename: str) -> str:
    """Generate markdown content for a summary note."""
    title = meeting.get("title", "Untitled Meeting")
    meeting_title = meeting.get("meeting_title") or title
    url = meeting.get("url", "")
    share_url = meeting.get("share_url", "")
    recording_id = meeting.get("recording_id", "")
    
    summary_obj = meeting.get("default_summary", {})
    summary_md = ""
    if summary_obj:
        summary_md = summary_obj.get("markdown_formatted", "*No summary available*")
    else:
        summary_md = "*No summary available*"
    
    invitees = meeting.get("calendar_invitees", [])
    invitee_list = "\n".join([f"- {inv.get('name', inv.get('email', 'Unknown'))}" for inv in invitees]) or "- None"
    
    recorded_by = meeting.get("recorded_by", {})
    recorder_name = recorded_by.get("name", "Unknown")
    
    content = f"""---
title: "{meeting_title}"
date: {date_str}
recording_id: {recording_id}
fathom_url: {url}
share_url: {share_url}
type: meeting-summary
---

# {meeting_title}

**Date:** {date_str}
**Recorded by:** {recorder_name}
**Fathom Link:** [{url}]({url})

## Attendees
{invitee_list}

## Summary
{summary_md}

---
*Transcript: [[{filename}|View Transcript]]*
        """
    return content


def create_transcript_note(meeting: dict, date_str: str, filename: str) -> str:
    """Generate markdown content for a transcript note."""
    title = meeting.get("title", "Untitled Meeting")
    meeting_title = meeting.get("meeting_title") or title
    url = meeting.get("url", "")
    recording_id = meeting.get("recording_id", "")
    
    transcript = meeting.get("transcript", [])
    transcript_md = format_transcript(transcript)
    
    content = f"""---
title: "{meeting_title}"
date: {date_str}
recording_id: {recording_id}
fathom_url: {url}
type: meeting-transcript
---

# {meeting_title} - Transcript

**Date:** {date_str}
**Fathom Link:** [{url}]({url})

---
*Summary: [[{filename}|View Summary]]*

---

## Transcript

{transcript_md}
        """
    return content


def process_meeting(meeting: dict, logged_ids: set) -> bool:
    """Process a single meeting and create Obsidian notes."""
    recording_id = meeting.get("recording_id")
    
    if recording_id in logged_ids:
        return False
    
    title = meeting.get("title", "Untitled Meeting")
    meeting_title = meeting.get("meeting_title") or title
    created_at = meeting.get("created_at", "")
    
    if created_at:
        dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        date_str = dt.strftime("%Y-%m-%d")
    else:
        date_str = datetime.now().strftime("%Y-%m-%d")
    
    safe_title = sanitize_filename(meeting_title)
    filename = f"{date_str} - {safe_title}"
    
    summary_path = f"{SUMMARIES_PATH}/{filename}.md"
    transcript_path = f"{TRANSCRIPTS_PATH}/{filename}.md"
    
    summary_content = create_summary_note(meeting, date_str, filename)
    transcript_content = create_transcript_note(meeting, date_str, filename)
    
    summary_ok = create_obsidian_file(summary_path, summary_content)
    transcript_ok = create_obsidian_file(transcript_path, transcript_content)
    
    if summary_ok and transcript_ok:
        print(f"✓ Created notes for: {meeting_title} ({date_str})")
        return True
    else:
        print(f"✗ Failed to create notes for: {meeting_title}")
        return False


def main():
    """Main entry point."""
    if not FATHOM_API_KEY:
        print("Error: FATHOM_API_KEY not set in environment")
        return
    
    if not OBSIDIAN_API_KEY:
        print("Error: OBSIDIAN_API_KEY not set in environment")
        return
    
    print("Fetching meetings from Fathom...")
    meetings = get_fathom_meetings()
    print(f"Found {len(meetings)} meetings")
    
    logged_ids = load_logged_meetings()
    print(f"Already logged: {len(logged_ids)} meetings")
    
    new_count = 0
    for meeting in meetings:
        recording_id = meeting.get("recording_id")
        if recording_id and recording_id not in logged_ids:
            if process_meeting(meeting, logged_ids):
                logged_ids.add(recording_id)
                new_count += 1
    
    save_logged_meetings(logged_ids)
    
    print(f"\nDone! Created notes for {new_count} new meetings.")


if __name__ == "__main__":
    main()