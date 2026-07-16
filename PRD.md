# Product Requirements Document (PRD)
# AI-Powered Viral Reel & Short Maker

> **Document Type**: Production-Grade Internal Tool Specification
> **Version**: 2.1
> **Target**: 12-Week Full Build
> **Platform**: macOS (Local Development)
> **Storage**: Local Filesystem (No Cloud)
> **Use Case**: High-Volume Podcast Reel Production (100+ reels per podcast)

---

## 📋 Executive Summary

A **production-grade internal tool** designed for **high-volume viral content extraction** from Hindi podcasts. The system processes long-form podcast videos (1-3 hours), analyzes scripts using advanced AI, and generates **100+ potential viral clips** per episode. Users can configure exact reel counts, review and rate suggestions, and the AI continuously learns from both user preferences and actual performance metrics.

> [!IMPORTANT]
> This system is built for **scale** - processing multi-hour podcasts and generating hundreds of clips efficiently. All features are production-ready from Day 1.

---

## 🎯 Problem Statement

**Current Pain Points for Podcast Creators:**

| Problem | Impact |
|---------|--------|
| 2-hour podcast = 3-5 manually found clips | 95% content wasted |
| 8+ hours to manually scrub and cut | Unsustainable workflow |
| No data on what actually works | Guessing game |
| Platform algorithm changes constantly | Can't adapt fast enough |
| Managing 100+ clips per episode | Organizational nightmare |

**This Tool Solves:**
- Automated extraction of 100+ viral moments per podcast
- AI ranking based on viral potential
- Learning loop from actual performance
- Organized batch workflow for high volume

---

## 👥 Target User Profile

| Attribute | Details |
|-----------|---------|
| **User Type** | Internal team / Solo podcast creator |
| **Content** | Hindi podcasts (1-3 hours each) |
| **Output Goal** | 100+ reels per podcast episode |
| **Platforms** | YouTube Shorts, Instagram Reels |
| **Frequency** | 2-4 podcasts per week |
| **Scale** | 400-1600 reels per month |

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    subgraph INPUT
        A[YouTube Podcast URL] --> B[Video Downloader]
        C[Hindi SRT/VTT File] --> D[Subtitle Parser]
    end

    subgraph PROCESSING
        B --> E[Video Processor]
        D --> F[Script Analyzer]
        E --> G[Scene Detector]
        F --> H[AI Analysis Engine]
        G --> H
    end

    subgraph AI_CORE
        H --> I[Viral Moment Detector]
        I --> J[Segment Ranker]
        J --> K[Clip Optimizer]
        K --> L{Reel Target Count}
    end

    subgraph USER_INTERACTION
        L --> M[Suggestion Dashboard]
        M --> N[Review & Approve]
        N --> O[Rating System]
        O --> P[Preference Learner]
    end

    subgraph GENERATION
        N --> Q[Batch Clip Generator]
        Q --> R[Clip Library]
        R --> S[Export Queue]
    end

    subgraph PUBLISHING
        S --> T[YouTube Shorts API]
        S --> U[Instagram Graph API]
        T --> V[Performance Tracker]
        U --> V
        V --> W[Performance Learner]
    end

    subgraph LEARNING_LOOP
        P --> H
        W --> H
    end
```

---

## 🔧 Core Features (Detailed)

### Module 1: Video Input & Processing

#### 1.1 Video Source Handler
```typescript
interface VideoInput {
  // Supported input methods
  source: 'youtube_url' | 'direct_upload' | 'google_drive' | 'dropbox';

  // Podcast metadata
  metadata: {
    podcastName: string;
    episodeNumber: number;
    episodeTitle: string;
    hostNames: string[];
    guestNames: string[];
    topics: string[];
    recordedDate: Date;
  };

  // Processing preferences
  config: {
    targetReelCount: number;        // 50, 100, 150, 200+
    minClipDuration: number;        // default: 15s
    maxClipDuration: number;        // default: 90s
    preferredDurations: number[];   // [15, 30, 45, 60]
    aspectRatio: '9:16' | '1:1';
    qualityPreset: 'standard' | 'high' | 'ultra';
  };
}
```

#### 1.2 Subtitle Processing
| Feature | Specification |
|---------|---------------|
| **Formats** | SRT, VTT, ASS, JSON (YouTube auto) |
| **Language** | Hindi (Devanagari + Romanized) |
| **Timestamp Precision** | Millisecond-level sync |
| **Speaker Diarization** | Auto-detect speaker changes |
| **Cleanup** | Remove filler words, normalize text |

#### 1.3 Video Analysis Pipeline
```
Video Processing Pipeline:
├── Download (yt-dlp, max 4K)
├── Audio Extraction (for speech analysis)
├── Scene Detection (PySceneDetect)
│   ├── Visual cut detection
│   ├── Audio energy spikes
│   └── Speaker change moments
├── Face Detection (for framing)
│   ├── Host/guest face tracking
│   └── Optimal crop region calculation
└── Thumbnail Frame Extraction
    └── Best frames per segment
```

---

### Module 2: AI Analysis Engine

#### 2.0 AI Provider Configuration

> [!IMPORTANT]
> **Flexible AI Backend**: Choose your AI provider or use manual input for full control.

```typescript
interface AIProviderConfig {
  // Active provider selection
  activeProvider: 'google_cli' | 'codex_cli' | 'openai_api' | 'anthropic_api' | 'manual';

  // Provider-specific settings
  providers: {
    // Google Gemini via CLI
    google_cli: {
      enabled: boolean;
      model: 'gemini-pro' | 'gemini-1.5-pro' | 'gemini-1.5-flash';
      command: 'gemini';  // CLI command
      maxTokens: number;
      temperature: number;
    };

    // OpenAI Codex CLI
    codex_cli: {
      enabled: boolean;
      model: 'gpt-4' | 'gpt-4-turbo' | 'gpt-4o';
      command: 'codex';  // CLI command
      maxTokens: number;
      temperature: number;
    };

    // Direct OpenAI API
    openai_api: {
      enabled: boolean;
      apiKey: string;      // Stored in config/settings.json
      model: string;
      endpoint: string;    // For custom endpoints
    };

    // Direct Anthropic API
    anthropic_api: {
      enabled: boolean;
      apiKey: string;
      model: 'claude-3-opus' | 'claude-3-sonnet' | 'claude-3-haiku';
    };

    // Manual AI Input (any AI of choice)
    manual: {
      enabled: boolean;
      // User copies transcript to their AI, pastes response back
      inputFormat: 'json' | 'markdown';
      outputFormat: 'json';
      promptTemplate: string;  // Saved prompt for easy copy-paste
    };
  };

  // Fallback chain
  fallbackOrder: ('google_cli' | 'codex_cli' | 'openai_api' | 'manual')[];
}
```

**AI Provider Options:**

| Provider | Method | Best For | Cost |
|----------|--------|----------|------|
| **Google CLI** | `gemini` CLI command | Fast, cheap analysis | Low |
| **Codex CLI** | `codex` CLI command | Code-aware analysis | Medium |
| **OpenAI API** | Direct API calls | GPT-4 quality | Medium-High |
| **Anthropic API** | Direct API calls | Claude quality | Medium-High |
| **Manual Input** | Copy-paste workflow | Any AI (ChatGPT, local LLMs, etc.) | Free/Variable |

**Manual Input Workflow:**
```
1. System generates prompt with transcript chunk
2. User copies prompt to any AI interface (ChatGPT, Claude, Llama, etc.)
3. AI provides viral segment analysis
4. User pastes JSON response back into system
5. System processes and displays suggestions

Prompt Template (auto-generated):
┌─────────────────────────────────────────────────────────┐
│  [Copy This Prompt]                                     │
│                                                         │
│  Analyze this Hindi podcast transcript for viral        │
│  moments. Return JSON with timestamps, scores, etc.     │
│  ...                                                    │
│                                                         │
│  TRANSCRIPT:                                            │
│  {transcript_chunk}                                     │
└─────────────────────────────────────────────────────────┘

Response Input:
┌─────────────────────────────────────────────────────────┐
│  [Paste AI Response Here]                               │
│                                                         │
│  {                                                      │
│    "segments": [...]                                    │
│  }                                                      │
│                                                         │
│  [Parse Response]                                       │
└─────────────────────────────────────────────────────────┘
```

**Settings UI for AI Configuration:**
```
┌─────────────────────────────────────────────────────────────────┐
│  AI PROVIDER SETTINGS                                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Active Provider: [Google CLI ▼]                                │
│                                                                 │
│  ┌─ Google CLI ──────────────────────────────────────────────┐ │
│  │  ✅ Enabled                                                │ │
│  │  Model: [gemini-1.5-pro ▼]                                 │ │
│  │  CLI Command: gemini                                       │ │
│  │  [Test Connection]                                         │ │
│  └────────────────────────────────────────────────────────────┘ │
│                                                                 │
│  ┌─ Codex CLI ───────────────────────────────────────────────┐ │
│  │  ☐ Enabled                                                 │ │
│  │  Model: [gpt-4o ▼]                                         │ │
│  │  CLI Command: codex                                        │ │
│  │  [Test Connection]                                         │ │
│  └────────────────────────────────────────────────────────────┘ │
│                                                                 │
│  ┌─ Manual Input ────────────────────────────────────────────┐ │
│  │  ☐ Enabled (Use any AI via copy-paste)                    │ │
│  │  [Edit Prompt Template]                                    │ │
│  └────────────────────────────────────────────────────────────┘ │
│                                                                 │
│  Fallback Order: Google CLI → Codex CLI → Manual               │
│                                                                 │
│  [Save Settings]                                                │
└─────────────────────────────────────────────────────────────────┘
```

#### 2.1 Reel Count Configuration

> [!NOTE]
> **Key Feature**: User-configurable target reel count with intelligent distribution.

```typescript
interface ReelTargetConfig {
  // How many reels do you want?
  targetCount: number;  // 50 | 100 | 150 | 200 | 'unlimited'

  // Distribution preferences
  distribution: {
    // By viral potential
    topTier: number;      // Top 20% viral score (guaranteed picks)
    midTier: number;      // 60-80% viral score
    experimentalTier: number; // 40-60% (for learning)

    // By content type
    hooks: number;        // Strong opening statements
    punchlines: number;   // Humorous moments
    insights: number;     // Valuable knowledge drops
    emotional: number;    // High-emotion moments
    controversial: number; // Debate-worthy takes
    quotable: number;     // Shareable one-liners
  };

  // Duration mix
  durationMix: {
    short15s: number;     // 15-20s clips (40%)
    medium30s: number;    // 25-35s clips (35%)
    long60s: number;      // 45-60s clips (20%)
    extended90s: number;  // 60-90s clips (5%)
  };
}
```

#### 2.2 Viral Detection Algorithm

**Multi-Factor Viral Score Calculation:**

```
VIRAL_SCORE = Σ (Factor_Weight × Factor_Score)

Factors:
├── Emotional Intensity (w=0.20)
│   ├── Laughter detection
│   ├── Surprise moments
│   ├── Anger/passion spikes
│   └── Emotional storytelling
│
├── Hook Strength (w=0.18)
│   ├── Opening statement power
│   ├── Question patterns ("Kya aapko pata hai...")
│   ├── Controversial opener
│   └── Pattern interrupt
│
├── Quotability (w=0.15)
│   ├── Memorable one-liners
│   ├── Tweetable statements
│   ├── Wisdom nuggets
│   └── Relatable observations
│
├── Engagement Triggers (w=0.15)
│   ├── Call to action phrases
│   ├── Opinion-provoking statements
│   ├── Debate starters
│   └── Comment bait patterns
│
├── Topic Relevance (w=0.12)
│   ├── Trending topic alignment
│   ├── Evergreen content check
│   ├── Seasonal relevance
│   └── News-jacking potential
│
├── Audio Quality (w=0.10)
│   ├── Clear speech segments
│   ├── No overlapping talk
│   ├── Good energy/pacing
│   └── Natural pause points
│
└── Visual Engagement (w=0.10)
    ├── Expressive moments
    ├── Gesture highlights
    ├── Reaction shots
    └── Visual variety
```

#### 2.3 AI Prompt Engineering for Hindi Content

```typescript
const VIRAL_ANALYSIS_PROMPT = `
You are an expert Hindi podcast clip curator specializing in viral short-form content.

PODCAST CONTEXT:
- Show: {podcastName}
- Episode: {episodeTitle}
- Hosts: {hosts}
- Guest: {guest}
- Topics: {topics}

TRANSCRIPT SEGMENT:
{transcript_chunk}

ANALYZE and identify ALL potentially viral moments. For each moment, provide:

1. TIMESTAMP: [start_time - end_time]
2. VIRAL_TYPE: [hook/punchline/insight/emotional/controversial/quotable]
3. TRANSCRIPT_EXCERPT: The exact text
4. VIRAL_SCORE: 1-100 with breakdown
5. HOOK_SUGGESTION: Rewritten opening if needed
6. HASHTAG_SUGGESTIONS: 5 relevant hashtags
7. CAPTION_DRAFT: Instagram/YouTube description
8. WHY_VIRAL: 2-3 sentences explaining viral potential

TARGET: Find {targetCount} clips from this {duration} hour podcast.
PRIORITY: Quality over quantity, but meet the target.

Return as structured JSON array.
`;
```

#### 2.4 Content Categorization

| Category | Description | Example Pattern |
|----------|-------------|-----------------|
| **🔥 Hot Take** | Controversial opinion | "Main kehta hoon ki..." |
| **💡 Knowledge Drop** | Valuable insight | "Actually, the truth is..." |
| **😂 Comedy Gold** | Funny moment | Laughter + punchline |
| **😢 Emotional Peak** | Story climax | Voice change + pause |
| **🎯 Quotable** | One-liner | Short, impactful statement |
| **❓ Cliffhanger** | Suspense builder | Question + pause |
| **🔄 Relatable** | Common experience | "Har kisi ke saath hota hai..." |
| **⚡ Energy Spike** | High intensity | Raised voice + fast speech |

---

### Module 3: Suggestion Dashboard

#### 3.1 Dashboard Layout

```
┌─────────────────────────────────────────────────────────────────┐
│  PODCAST: The XYZ Show - Episode 47                             │
│  Duration: 2h 15m | Target Reels: 100 | Found: 127              │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────┐  FILTERS: [All] [Hooks] [Insights] [Comedy]   │
│  │             │  SORT BY: [Viral Score ▼] [Duration] [Time]   │
│  │   VIDEO     │  TARGET:  [●●●●●●●●○○] 80/100 selected        │
│  │   PLAYER    │                                                │
│  │             │  ┌─────────────────────────────────────────┐   │
│  │   advancement │  │ TIMELINE WITH SEGMENTS                   │ │
│  │             │  │ ████░░░██░███░░░░████░██████░░░░░███░░  │   │
│  └─────────────┘  └─────────────────────────────────────────┘   │
│                                                                 │
│  SEGMENT LIST:                                                  │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │ ☑ #1  00:05:23 - 00:05:52  "Yeh baat..." 🔥 Score: 94      ││
│  │      [Hook] [Controversial] 29s  ⭐⭐⭐⭐⭐  [Preview] [Edit]  ││
│  ├─────────────────────────────────────────────────────────────┤│
│  │ ☑ #2  00:12:45 - 00:13:15  "Maine socha..." 💡 Score: 91   ││
│  │      [Insight] [Quotable] 30s  ⭐⭐⭐⭐⭐  [Preview] [Edit]    ││
│  ├─────────────────────────────────────────────────────────────┤│
│  │ ☐ #3  00:18:02 - 00:18:35  "Haha exactly..." 😂 Score: 87  ││
│  │      [Comedy] 33s  ⭐⭐⭐⭐☆  [Preview] [Edit]                 ││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                 │
│  [Select All Top 100] [Approve Selected] [Generate Clips]      │
└─────────────────────────────────────────────────────────────────┘
```

#### 3.2 Segment Card Details

```typescript
interface SegmentCard {
  // Identification
  id: string;
  rank: number;

  // Timing
  startTime: number;
  endTime: number;
  duration: number;

  // Content
  transcriptExcerpt: string;
  fullTranscript: string;
  speakerName: string;

  // AI Analysis
  viralScore: number;
  confidenceScore: number;
  categories: ViralCategory[];
  aiReasoning: string;

  // Suggested enhancements
  suggestedHook: string;
  suggestedCaption: string;
  suggestedHashtags: string[];
  suggestedTitle: string;

  // Editing
  trimSuggestion: {
    optimalStart: number;
    optimalEnd: number;
    reason: string;
  };

  // User interaction
  status: 'pending' | 'approved' | 'rejected' | 'modified';
  userRating: 1 | 2 | 3 | 4 | 5 | null;
  userNotes: string;

  // Preview
  thumbnailUrl: string;
  previewUrl: string;
}
```

#### 3.3 Batch Operations

| Action | Description |
|--------|-------------|
| **Select Top N** | Auto-select top N by viral score |
| **Select by Category** | Select all of specific type (hooks, comedy, etc.) |
| **Select by Duration** | Filter by clip length range |
| **Shuffle Selection** | Random sample from approved pool |
| **Smart Fill** | AI fills remaining quota based on diversity |
| **Export Selection** | Download selection as JSON/CSV |
| **Bulk Approve** | Approve all currently filtered |
| **Bulk Reject** | Reject all currently filtered |

---

### Module 4: Clip Generation Engine

#### 4.1 Processing Pipeline

```mermaid
flowchart LR
    A[Approved Segments] --> B[Queue Manager]
    B --> C[Parallel Workers x5]
    C --> D[FFmpeg Processing]
    D --> E[9:16 Smart Crop]
    E --> F[Audio Normalization]
    F --> G[Intro/Outro Optional]
    G --> H[Quality Check]
    H --> I[Clip Library]
```

#### 4.2 Smart Cropping (9:16 Optimization)

```typescript
interface SmartCropConfig {
  // Face tracking
  faceTracking: {
    enabled: true;
    primaryFace: 'host' | 'guest' | 'active_speaker';
    fallback: 'center' | 'rule_of_thirds';
  };

  // Motion handling
  motionHandling: {
    panSpeed: 'slow' | 'medium' | 'fast';
    smoothing: number; // 0-1
    anticipation: boolean; // predict speaker changes
  };

  // Layout presets
  layoutPreset: {
    singleSpeaker: 'center_focus';
    twoSpeakers: 'split_or_follow';
    groupShot: 'wide_with_zoom';
  };

  // Safe zones
  safeZones: {
    topMargin: 150;    // pixels for platform UI
    bottomMargin: 200; // pixels for captions
    textOverlay: boolean;
  };
}
```

#### 4.3 Audio Processing

| Process | Specification |
|---------|---------------|
| **Normalization** | Target: -14 LUFS (platform optimal) |
| **Noise Reduction** | Light denoise for podcast audio |
| **Compression** | Gentle 2:1 ratio for consistency |
| **Fade In/Out** | 0.3s fade for clean edges |
| **Background Music** | Optional subtle underscore |

#### 4.4 Optional Enhancements

```typescript
interface ClipEnhancements {
  // Captions
  captions: {
    enabled: boolean;
    style: 'minimal' | 'bold' | 'animated' | 'karaoke';
    language: 'hindi' | 'english' | 'both';
    position: 'bottom' | 'center' | 'dynamic';
    font: string;
    highlightKeywords: boolean;
  };

  // Branding
  branding: {
    watermark: string | null;
    watermarkPosition: 'top_left' | 'top_right' | 'bottom_right';
    watermarkOpacity: number;
    introClip: string | null;  // 2-3s branding intro
    outroClip: string | null;  // CTA outro
  };

  // Effects
  effects: {
    zoomOnKeywords: boolean;
    shakeOnEmphasis: boolean;
    colorGrading: 'none' | 'warm' | 'cool' | 'dramatic';
  };
}
```

---

### Module 5: Clip Library & Management

#### 5.1 Library Structure

```
Clip Library
├── By Podcast
│   ├── Show Name
│   │   ├── Episode 47 (127 clips)
│   │   ├── Episode 46 (98 clips)
│   │   └── ...
│   └── ...
├── By Status
│   ├── Ready to Post (234)
│   ├── Scheduled (45)
│   ├── Published (1,892)
│   ├── Archived (3,421)
│   └── Rejected (567)
├── By Performance
│   ├── 🔥 Viral (100K+ views)
│   ├── ⭐ High Performer (10K-100K)
│   ├── ✓ Average (1K-10K)
│   └── ❌ Underperformed (<1K)
└── By Category
    ├── Hooks
    ├── Comedy
    ├── Insights
    └── ...
```

#### 5.2 Clip Card UI

```
┌──────────────────────────────────────────────────────────┐
│  ┌────────────┐                                          │
│  │            │  Title: "The truth about success..."     │
│  │  THUMBNAIL │  Duration: 32s | Score: 94              │
│  │   ▶ Play   │  Category: 💡 Insight, 🎯 Quotable      │
│  │            │                                          │
│  └────────────┘  Source: EP47 @ 00:23:45                │
│                                                          │
│  Rating: ⭐⭐⭐⭐⭐  Status: ✅ Published                    │
│                                                          │
│  Performance:                                            │
│  ├── YouTube: 45.2K views | 3.2K likes | 234 comments   │
│  └── Instagram: 28.1K views | 1.8K likes | 89 comments │
│                                                          │
│  [Re-edit] [Schedule] [View Analytics] [Archive]        │
└──────────────────────────────────────────────────────────┘
```

#### 5.3 Bulk Export Options

| Format | Use Case |
|--------|----------|
| **ZIP Archive** | Download all clips with metadata JSON |
| **Google Drive Sync** | Auto-sync to Drive folder |
| **Dropbox Sync** | Auto-sync to Dropbox folder |
| **Direct to Editor** | Open in Premiere/DaVinci via proxy |
| **API Export** | Programmatic access for external tools |

---

### Module 6: Rating & Learning System

#### 6.1 Multi-Signal Rating

```typescript
interface UserFeedback {
  // Explicit signals (high weight)
  explicitRating: 1 | 2 | 3 | 4 | 5;
  approved: boolean;
  selectedForPosting: boolean;

  // Implicit signals (medium weight)
  previewWatchTime: number;      // seconds spent on preview
  editsMade: boolean;            // did user modify timestamps?
  captionEdited: boolean;        // did user change caption?

  // Post-publish signals (highest weight)
  actuallyPosted: boolean;
  performanceRating: 'viral' | 'good' | 'average' | 'poor';
  wouldPostAgain: boolean;

  // Contextual
  feedbackNotes: string;
  rejectionReason?: string;
}
```

#### 6.2 Preference Learning Model

```
User Preference Vector:
├── Content Preferences
│   ├── Prefers: hooks (0.85), comedy (0.72), insights (0.68)
│   ├── Avoids: controversial (0.23), emotional (0.34)
│   └── Neutral: quotable (0.50)
│
├── Duration Preferences
│   ├── Sweet spot: 25-35 seconds (0.89)
│   ├── Acceptable: 15-25s (0.65), 35-45s (0.58)
│   └── Avoids: >60s (0.21)
│
├── Style Preferences
│   ├── Fast-paced (0.76) vs Slow-build (0.31)
│   ├── Bold hooks (0.82) vs Subtle (0.28)
│   └── Single speaker (0.71) vs Conversation (0.54)
│
└── Quality Thresholds
    ├── Min viral score: 75
    ├── Min confidence: 0.80
    └── Max overlap with previous: 30%
```

#### 6.3 Continuous Learning Pipeline

```mermaid
flowchart TD
    A[User Action] --> B{Action Type}
    B -->|Rating| C[Update Preference Weights]
    B -->|Rejection| D[Negative Signal]
    B -->|Approval| E[Positive Signal]
    B -->|Edit| F[Preference Refinement]

    C --> G[Preference Model]
    D --> G
    E --> G
    F --> G

    G --> H[Personalized Scoring]
    H --> I[Better Suggestions]
    I --> J[Higher Approval Rate]
    J --> K[More Data]
    K --> A
```

---

### Module 7: Performance Tracking

#### 7.1 Metrics Collection

```typescript
interface PerformanceMetrics {
  // Platform data
  clipId: string;
  platform: 'youtube' | 'instagram';
  postId: string;
  postedAt: Date;

  // Time-series metrics
  metricsTimeline: {
    hour1: MetricSnapshot;
    hour6: MetricSnapshot;
    hour24: MetricSnapshot;
    hour48: MetricSnapshot;
    day7: MetricSnapshot;
    day30: MetricSnapshot;
  };

  // Core metrics
  currentMetrics: {
    views: number;
    likes: number;
    comments: number;
    shares: number;
    saves: number;

    // Engagement rates
    likeRate: number;      // likes / views
    commentRate: number;   // comments / views
    shareRate: number;     // shares / views

    // Watch metrics
    avgWatchTime: number;
    watchThroughRate: number;

    // Growth metrics
    followerGain: number;
    profileVisits: number;
  };

  // Derived scores
  viralityScore: number;       // Composite viral metric
  engagementScore: number;     // Engagement quality
  growthScore: number;         // Channel growth impact
}
```

#### 7.2 Performance Dashboard

```
┌─────────────────────────────────────────────────────────────────┐
│  PERFORMANCE OVERVIEW - Last 30 Days                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Total Views: 2.4M    Engagement: 8.2%    Follower Gain: +12K  │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                    VIEWS OVER TIME                       │   │
│  │    ▄▄▄                  ▄▄▄▄▄▄▄                         │   │
│  │  ▄█████▄▄           ▄▄██████████▄▄▄                     │   │
│  │ ████████████▄▄▄▄▄█████████████████████▄▄                │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  TOP PERFORMERS THIS WEEK:                                     │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ 🥇 "Truth bomb about..." - 234K views, 18K likes        │   │
│  │ 🥈 "When they said..."   - 189K views, 12K likes        │   │
│  │ 🥉 "This is why..."      - 156K views, 9.8K likes       │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  INSIGHTS:                                                     │
│  • Hooks with questions perform 34% better                     │
│  • 25-35s clips getting 2.3x engagement                        │
│  • Comedy clips posted at 7 PM peak 45% higher                 │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

#### 7.3 Performance-Based Learning

```typescript
interface PerformanceLearning {
  // What worked?
  successPatterns: {
    topPerformingCategories: string[];
    optimalDuration: { min: number; max: number };
    bestPostingTimes: { platform: string; times: string[] }[];
    winningHookStyles: string[];
    viralTopics: string[];
  };

  // What didn't work?
  failurePatterns: {
    underperformingCategories: string[];
    problematicDurations: number[];
    avoidTopics: string[];
    weakHookPatterns: string[];
  };

  // Model adjustments
  weightAdjustments: {
    categoryWeights: Record<string, number>;
    durationPreference: number[];
    hookStyleWeights: Record<string, number>;
    viralScoreThreshold: number;
  };

  // A/B test results
  experimentResults: {
    testName: string;
    variantA: { config: any; performance: number };
    variantB: { config: any; performance: number };
    winner: 'A' | 'B';
    confidence: number;
  }[];
}
```

---

### Module 8: Publishing System

#### 8.1 Multi-Platform Publisher

```typescript
interface PublishConfig {
  // Platform settings
  platforms: {
    youtube: {
      enabled: boolean;
      channelId: string;
      defaultVisibility: 'public' | 'unlisted' | 'private';
      notifySubscribers: boolean;
      categoryId: string;
    };
    instagram: {
      enabled: boolean;
      accountId: string;
      shareToFeed: boolean;
      shareToStory: boolean;
    };
  };

  // Content templates
  templates: {
    youtube: {
      titleTemplate: string;      // "{{hook}} | {{podcastName}} #shorts"
      descriptionTemplate: string;
      defaultTags: string[];
      hashtagTemplate: string;
    };
    instagram: {
      captionTemplate: string;
      hashtagSet: string[];
      mentionAccounts: string[];
    };
  };

  // Scheduling
  scheduling: {
    enabled: boolean;
    postsPerDay: number;
    preferredTimes: string[];     // ["09:00", "13:00", "19:00"]
    timezone: string;
    avoidDates: Date[];
    gapBetweenPosts: number;      // minutes
  };

  // Cross-posting
  crossPosting: {
    simultaneousPost: boolean;
    platformDelay: number;        // seconds between platform posts
    adaptContent: boolean;        // adjust for platform differences
  };
}
```

#### 8.2 Publishing Queue

```
┌─────────────────────────────────────────────────────────────────┐
│  PUBLISHING QUEUE                                               │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  TODAY - Feb 8, 2026                                           │
│  ├── ✅ 09:00 - "Hook clip #1" → YT ✓ | IG ✓                   │
│  ├── ✅ 13:00 - "Insight clip #2" → YT ✓ | IG ✓                │
│  ├── 🕐 19:00 - "Comedy clip #3" → Scheduled                   │
│  └── 🕐 21:00 - "Quote clip #4" → Scheduled                    │
│                                                                 │
│  TOMORROW - Feb 9, 2026                                        │
│  ├── 🕐 09:00 - "Hook clip #5" → Scheduled                     │
│  └── 🕐 13:00 - [Empty Slot]                                   │
│                                                                 │
│  [+ Add to Queue] [Auto-Fill Week] [Optimize Times]            │
└─────────────────────────────────────────────────────────────────┘
```

#### 8.3 Post-Publish Tracking

| Timing | Action |
|--------|--------|
| **Immediately** | Confirm post success, capture post ID |
| **1 Hour** | First metrics pull |
| **6 Hours** | Early performance assessment |
| **24 Hours** | Full day metrics, initial verdict |
| **48 Hours** | Performance trend confirmation |
| **7 Days** | Final performance classification |
| **30 Days** | Long-term impact analysis |

---

## 📊 Data Models (Complete)

### Core Entities

```typescript
// Podcast/Episode
interface Podcast {
  id: string;
  name: string;
  description: string;
  hosts: string[];
  language: 'hindi';
  youtubeChannelId: string;
  instagramAccountId: string;
  createdAt: Date;
}

interface Episode {
  id: string;
  podcastId: string;
  episodeNumber: number;
  title: string;
  description: string;
  guests: string[];
  topics: string[];
  sourceUrl: string;
  duration: number;
  subtitleFile: string;
  processedAt: Date;
  status: 'pending' | 'processing' | 'ready' | 'error';
  targetReelCount: number;
  actualReelCount: number;
}

// Segments & Clips
interface Segment {
  id: string;
  episodeId: string;
  startTime: number;
  endTime: number;
  duration: number;
  transcript: string;
  speakerName: string;

  // AI analysis
  viralScore: number;
  confidenceScore: number;
  categories: string[];
  aiReasoning: string;
  suggestedHook: string;
  suggestedCaption: string;
  suggestedHashtags: string[];

  // User interaction
  status: 'pending' | 'approved' | 'rejected' | 'modified';
  userRating: number | null;
  userModifications: {
    startTimeAdjusted: number | null;
    endTimeAdjusted: number | null;
    captionEdited: string | null;
  };

  // Timestamps
  createdAt: Date;
  reviewedAt: Date | null;
}

interface Clip {
  id: string;
  segmentId: string;
  episodeId: string;

  // File info
  filePath: string;
  thumbnailPath: string;
  fileSize: number;
  format: string;
  resolution: string;

  // Metadata
  title: string;
  caption: string;
  hashtags: string[];
  duration: number;

  // Status
  status: 'generating' | 'ready' | 'scheduled' | 'published' | 'archived';
  userRating: number | null;

  // Timestamps
  generatedAt: Date;
  scheduledAt: Date | null;
  publishedAt: Date | null;
}

// Publishing & Performance
interface PublishedPost {
  id: string;
  clipId: string;
  platform: 'youtube' | 'instagram';
  platformPostId: string;
  postUrl: string;

  // Content as posted
  title: string;
  caption: string;
  hashtags: string[];

  // Timing
  publishedAt: Date;
  lastMetricsUpdate: Date;

  // Current metrics
  views: number;
  likes: number;
  comments: number;
  shares: number;
  saves: number;

  // Derived
  engagementRate: number;
  viralityScore: number;
  performanceCategory: 'viral' | 'high' | 'average' | 'low';
}

interface MetricsSnapshot {
  postId: string;
  capturedAt: Date;
  hoursAfterPost: number;

  views: number;
  likes: number;
  comments: number;
  shares: number;
  saves: number;

  avgWatchTime: number;
  watchThroughRate: number;
  followerGain: number;
}

// Learning Models
interface UserPreferences {
  userId: string;

  // Category weights (0-1)
  categoryPreferences: {
    hooks: number;
    comedy: number;
    insights: number;
    emotional: number;
    controversial: number;
    quotable: number;
  };

  // Duration preferences
  durationPreferences: {
    preferred: { min: number; max: number };
    acceptable: { min: number; max: number };
  };

  // Thresholds
  minViralScore: number;
  minConfidence: number;

  // Learned patterns
  successPatterns: string[];
  failurePatterns: string[];

  // Update tracking
  lastUpdated: Date;
  dataPoints: number;
}
```

---

## 🛠️ Technical Architecture

### System Components

```mermaid
graph TB
    subgraph Frontend ["Frontend (Next.js)"]
        UI[React UI]
        VideoPlayer[Custom Video Player]
        Timeline[Timeline Editor]
        Dashboard[Analytics Dashboard]
    end

    subgraph API ["API Layer (FastAPI)"]
        REST[REST Endpoints]
        WS[WebSocket Server]
        Auth[Auth Middleware]
    end

    subgraph Workers ["Background Workers"]
        VideoWorker[Video Processor]
        AIWorker[AI Analyzer]
        ClipWorker[Clip Generator]
        MetricsWorker[Metrics Collector]
    end

    subgraph AI ["AI Services"]
        GPT[OpenAI GPT-4]
        Claude[Anthropic Claude]
        IndicNLP[Hindi NLP]
    end

    subgraph Storage ["Local Storage"]
        SQLite[(SQLite DB)]
        FileSystem[(Local Filesystem)]
    end

    subgraph External ["External APIs"]
        YouTube[YouTube Data API]
        Instagram[Instagram Graph API]
        YTAnalytics[YouTube Analytics]
    end

    Frontend --> API
    API --> Workers
    Workers --> AI
    Workers --> Storage
    Workers --> External
    API --> Storage
```

### Tech Stack Details (Mac Optimized)

| Layer | Technology | Purpose |
|-------|------------|---------|
| **Frontend** | Next.js 14+ | React framework with App Router |
| **UI Library** | shadcn/ui + Tailwind | Component system |
| **Video Player** | Video.js + custom plugins | Timeline, preview |
| **State** | Zustand | Global state management |
| **API** | FastAPI (Python) | REST + WebSocket |
| **Queue** | Python asyncio + threading | Async job processing (no Redis needed) |
| **Video Processing** | FFmpeg (Homebrew) + MoviePy | Clip generation |
| **AI Integration** | Google CLI / Codex CLI / OpenAI API / Manual | Flexible provider choice |
| **Hindi NLP** | IndicNLP + Whisper | Language processing |
| **Database** | SQLite | Lightweight local DB |
| **Cache** | In-memory (Python dict/lru_cache) | Simple caching |
| **Storage** | Local filesystem (`./storage/`) | All media files |
| **Auth** | Simple token (internal use) | Minimal auth |
| **Monitoring** | Console logs + file logs | Simple logging |

### Local Storage Structure

```
./storage/                           # All media stored locally
├── downloads/                       # Raw downloaded videos
│   └── {episode_id}/
│       ├── video.mp4               # Original video
│       ├── audio.wav               # Extracted audio
│       └── subtitles.srt           # Subtitle file
├── processed/                       # Processing intermediates
│   └── {episode_id}/
│       ├── scenes.json             # Scene detection data
│       ├── faces.json              # Face tracking data
│       └── analysis.json           # AI analysis cache
├── clips/                           # Generated clips
│   └── {episode_id}/
│       ├── {clip_id}.mp4           # Final clip
│       ├── {clip_id}_thumb.jpg     # Thumbnail
│       └── {clip_id}_preview.mp4   # Low-res preview
├── exports/                         # Ready for publishing
│   └── {date}/
│       └── {clip_id}.mp4
├── cache/                           # AI response cache
│   └── {hash}.json
└── logs/                            # Application logs
    ├── app.log
    └── processing.log

./data/                              # SQLite database
├── reelmaker.db                    # Main database
└── reelmaker.db-wal                # Write-ahead log

./config/                            # Configuration
├── settings.json                   # App settings
├── youtube_oauth.json              # YouTube credentials
└── instagram_tokens.json           # Instagram credentials
```

### Mac Prerequisites

```bash
# Install via Homebrew
brew install ffmpeg          # Video processing
brew install python@3.11    # Python runtime
brew install node@20        # Node.js for frontend

# Python dependencies
pip install fastapi uvicorn moviepy yt-dlp langchain openai

# Node dependencies
npm install next react video.js tailwindcss
```

### API Endpoints (Key)

```yaml
# Video Processing
POST   /api/v1/episodes                    # Create new episode
POST   /api/v1/episodes/{id}/process       # Start processing
GET    /api/v1/episodes/{id}/status        # Processing status
GET    /api/v1/episodes/{id}/segments      # Get all segments

# Segments
GET    /api/v1/segments                    # List with filters
PATCH  /api/v1/segments/{id}               # Update segment
POST   /api/v1/segments/{id}/approve       # Approve segment
POST   /api/v1/segments/{id}/reject        # Reject segment
POST   /api/v1/segments/bulk-approve       # Bulk approve

# Clips
POST   /api/v1/clips/generate              # Generate clips
GET    /api/v1/clips                       # List clips
GET    /api/v1/clips/{id}                  # Get clip details
DELETE /api/v1/clips/{id}                  # Delete clip

# Publishing
POST   /api/v1/publish                     # Publish clip(s)
POST   /api/v1/schedule                    # Schedule clip(s)
GET    /api/v1/queue                       # Get publish queue
DELETE /api/v1/queue/{id}                  # Remove from queue

# Analytics
GET    /api/v1/analytics/overview          # Dashboard data
GET    /api/v1/analytics/clip/{id}         # Clip performance
GET    /api/v1/analytics/trends            # Trend analysis
POST   /api/v1/analytics/sync              # Force metrics sync

# Learning
GET    /api/v1/preferences                 # User preferences
POST   /api/v1/feedback                    # Submit feedback
GET    /api/v1/insights                    # AI insights
```

---

## 🚀 Implementation Plan

> [!IMPORTANT]
> **Production-grade internal tool** - Complete build in 12 weeks with all features operational.

### Sprint 1-2: Core Infrastructure (Week 1-4)

| Component | Deliverables | Priority |
|-----------|--------------|----------|
| **Backend Setup** | FastAPI server, SQLite DB, local storage dirs | P0 |
| **Video Pipeline** | yt-dlp download, SRT parser, FFmpeg (Homebrew) | P0 |
| **Queue System** | Python asyncio workers, job management | P0 |
| **Episode Management** | CRUD, status tracking, metadata | P0 |
| **Basic Frontend** | Next.js setup, routing, base UI | P0 |

### Sprint 3-4: AI Analysis Engine (Week 5-8)

| Component | Deliverables | Priority |
|-----------|--------------|----------|
| **Script Analysis** | Hindi NLP pipeline, text processing | P0 |
| **Viral Detection** | GPT-4/Claude integration, prompt engineering | P0 |
| **Scoring System** | Multi-factor scoring algorithm | P0 |
| **Segment Generation** | Target count config, category distribution | P0 |
| **Suggestion UI** | Timeline view, segment cards, preview | P0 |

### Sprint 5-6: Clip Generation (Week 9-12)

| Component | Deliverables | Priority |
|-----------|--------------|----------|
| **Smart Cropping** | Face detection, 9:16 optimization | P0 |
| **Batch Processing** | Parallel generation, progress tracking | P0 |
| **Clip Library** | Full management UI, filtering, export | P0 |
| **Rating System** | 5-star rating, feedback collection | P0 |
| **Preference Learning** | Initial ML model, weight updates | P1 |

### Sprint 7-8: Publishing & Analytics (Week 13-16)

| Component | Deliverables | Priority |
|-----------|--------------|----------|
| **YouTube Integration** | OAuth, upload, scheduling | P0 |
| **Instagram Integration** | Graph API, Reels publishing | P0 |
| **Publishing Queue** | Schedule management, cross-posting | P0 |
| **Metrics Collection** | Automated sync, time-series storage | P0 |
| **Analytics Dashboard** | Performance views, insights | P0 |

### Sprint 9-10: Learning & Polish (Week 17-20)

| Component | Deliverables | Priority |
|-----------|--------------|----------|
| **Performance Learning** | Metrics → model feedback loop | P0 |
| **A/B Testing** | Experiment framework | P1 |
| **Advanced Insights** | Pattern detection, recommendations | P1 |
| **UI Polish** | Final UI/UX refinements | P0 |
| **Documentation** | User guide, API docs | P0 |

---

## ⚠️ Risk Mitigation

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| YouTube API rate limits | High | Medium | Request queueing, caching, batch operations |
| Instagram API restrictions | Medium | High | Apply for official partnership, fallback manual flow |
| AI cost overruns | Medium | Medium | Caching, batch processing, cost monitoring |
| Hindi NLP accuracy | Medium | Medium | Multiple model fallbacks, user corrections |
| Video processing bottleneck | Medium | Medium | Horizontal scaling, priority queues |
| Storage costs | Low | Medium | Retention policies, compression, tiered storage |

---

## 🔐 Security & Operations

### Security Measures
- OAuth tokens encrypted at rest (AES-256)
- API authentication via JWT + API keys
- Rate limiting on all endpoints
- Input sanitization for all user content
- Audit logging for all operations

### Operational Config
| Setting | Default | Description |
|---------|---------|-------------|
| **Max parallel videos** | 3 | Concurrent video processing |
| **Max parallel clips** | 10 | Concurrent clip generation |
| **Video retention** | 7 days | Source video auto-delete |
| **Clip retention** | 90 days | Clip auto-archive |
| **Metrics sync interval** | 6 hours | Performance data refresh |
| **Model cache TTL** | 24 hours | AI response caching |

---

## 📈 Success Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Segments per hour podcast | 60-80 | AI extraction rate |
| User approval rate | >70% | Approved / Suggested |
| Processing time per clip | <30s | Generation speed |
| Viral hit rate (>10K views) | >15% | Published clips success |
| Time saved per episode | >8 hours | Vs manual workflow |
| System uptime | 99.5% | Availability |

---

## 📝 Appendix

### A. Hindi Viral Content Patterns

| Pattern | Hindi Trigger Phrases | Viral Potential |
|---------|----------------------|-----------------|
| **Controversy** | "Sach toh yeh hai ki...", "Jo log kehte hain..." | Very High |
| **Revelation** | "Aapko pata nahi hoga...", "Secret yeh hai..." | High |
| **Emotion** | "Mujhe bahut dukh hua...", "Dil se bolunga..." | High |
| **Debate** | "Main agree nahi karta...", "Galat hai yeh..." | Very High |
| **Story** | "Ek baar aisa hua ki...", "Mere saath..." | Medium-High |
| **Wisdom** | "Zindagi mein seekha hai...", "Sabse important..." | Medium |

### B. Optimal Clip Specifications

| Platform | Duration | Aspect | Quality |
|----------|----------|--------|---------|
| YouTube Shorts | 30-45s ideal | 9:16 | 1080x1920 |
| Instagram Reels | 15-30s ideal | 9:16 | 1080x1920 |
| Cross-platform | 25-35s safe | 9:16 | 1080x1920 |

### C. Performance Benchmarks

| Category | Views (7d) | Classification |
|----------|------------|----------------|
| Viral | >100K | 🔥 Exceptional |
| High | 10K-100K | ⭐ Success |
| Average | 1K-10K | ✓ Standard |
| Low | <1K | ❌ Underperformed |

---

*Document Version: 2.0*
*Created: February 8, 2026*
*Last Updated: February 8, 2026*
*Target Completion: 20 Weeks*
