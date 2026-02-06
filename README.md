# Fathom to Obsidian Connector

Automatically sync your Fathom meeting recordings to Obsidian, creating separate summary and transcript notes for each meeting.

## Features

- Fetches all meetings from Fathom API with summaries and transcripts
- Creates two files per meeting in Obsidian:
  - `meetings/summaries/{date} - {title}.md` - Meeting summary with attendees and action items
  - `meetings/transcripts/{date} - {title}.md` - Full transcript with timestamps
- Tracks logged meetings to avoid duplicates
- Cross-links between summary and transcript notes using Obsidian wiki links

## Prerequisites

1. **Fathom API Key**: Get from [Fathom Settings](https://fathom.video/settings/api)
2. **Obsidian Local REST API Plugin**: Install from Obsidian Community Plugins
   - Enable the plugin and copy your API key from its settings

## Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Configure environment variables in `.env`:
   ```
   FATHOM_API_KEY=your-fathom-api-key-here
   OBSIDIAN_API_KEY=your-obsidian-api-key-here
   OBSIDIAN_URL=your-obsidian-url-here
   SUMMARIES_PATH=path to write to in Obsidian vault
   TRANSCRIPTS_PATH=path to write to in Obsidian vault
   STATE_FILE=logged_meetings.json
   ```

3. Make sure Obsidian is running with the Local REST API plugin enabled

## Usage

Run the connector:
```bash
python main.py
```

The script will:
1. Fetch all meetings from Fathom
2. Skip any meetings already logged (tracked in `logged_meetings.json`)
3. Create summary and transcript notes in Obsidian for new meetings

## Note Structure

### Summary Note
- YAML frontmatter with metadata
- Meeting title, date, recorder
- Attendee list
- AI-generated summary from Fathom
- Link to transcript

### Transcript Note
- YAML frontmatter with metadata
- Meeting title, date
- Link to summary
- Full timestamped transcript with speaker names
