"use client";

import { useState, useEffect, use, useCallback } from "react";
import Link from "next/link";
import { apiUrl } from "@/lib/api";

interface Segment {
    id: number;
    start_time: number;
    end_time: number;
    duration: number;
    transcript: string;
    viral_score: number;
    categories: string[];
    ai_reasoning: string;
    suggested_hook: string;
    suggested_caption: string;
    status: string;
    user_rating: number | null;
}

interface Episode {
    id: number;
    title: string;
    status: "pending" | "downloading" | "processing" | "transcribing" | "ready" | "error";
    target_reel_count: number;
    actual_reel_count: number;
    duration: number | null;
    video_file: string | null;
    subtitle_file: string | null;
    error_message: string | null;
}

interface Clip {
    id: number;
    segment_id: number;
    file_path: string | null;
    status: string;
    title: string | null;
    duration: number | null;
}

export default function EpisodeDetailPage({ params }: { params: Promise<{ id: string }> }) {
    const resolvedParams = use(params);
    const episodeId = resolvedParams.id;

    const [episode, setEpisode] = useState<Episode | null>(null);
    const [segments, setSegments] = useState<Segment[]>([]);
    const [clips, setClips] = useState<Clip[]>([]);
    const [selectedSegments, setSelectedSegments] = useState<Set<number>>(new Set());
    const [loading, setLoading] = useState(true);
    const [processing, setProcessing] = useState(false);
    const [generatingClips, setGeneratingClips] = useState(false);
    const [retrying, setRetrying] = useState(false);
    const [transcribing, setTranscribing] = useState(false);
    const [selectedLanguage, setSelectedLanguage] = useState("auto");
    const [languages, setLanguages] = useState<Record<string, string>>({});
    const [filter, setFilter] = useState("all");
    const [sortBy, setSortBy] = useState("viral_score");

    const fetchData = useCallback(async () => {
        try {
            const [epRes, segRes, clipsRes] = await Promise.all([
                fetch(apiUrl(`/api/v1/episodes/${episodeId}`)),
                fetch(apiUrl(`/api/v1/segments/?episode_id=${episodeId}&limit=500`)),
                fetch(apiUrl(`/api/v1/clips/?episode_id=${episodeId}`)),
            ]);

            if (epRes.ok) setEpisode(await epRes.json());
            if (segRes.ok) setSegments(await segRes.json());
            if (clipsRes.ok) {
                const clipsData = await clipsRes.json();
                setClips(clipsData);
                // Check if any clips are still generating
                const hasGenerating = clipsData.some((c: Clip) => c.status === "generating");
                setGeneratingClips(hasGenerating);
            }
        } catch (error) {
            console.error("Failed to fetch", error);
        } finally {
            setLoading(false);
        }
    }, [episodeId]);

    const fetchLanguages = useCallback(async () => {
        try {
            const res = await fetch(apiUrl("/api/v1/episodes/transcription/languages"));
            if (res.ok) setLanguages(await res.json());
        } catch (error) {
            console.error("Failed to fetch languages", error);
        }
    }, []);

    useEffect(() => {
        fetchData();
        fetchLanguages();
        const interval = setInterval(() => {
            if (episode?.status === "downloading" || episode?.status === "processing" || episode?.status === "transcribing" || generatingClips) {
                fetchData();
            }
        }, 3000);
        return () => clearInterval(interval);
    }, [episode?.status, fetchData, fetchLanguages, generatingClips]);

    const transcribeWithWhisper = async () => {
        setTranscribing(true);
        try {
            const res = await fetch(apiUrl(`/api/v1/episodes/${episodeId}/transcribe?language=${selectedLanguage}`), {
                method: "POST",
            });
            if (res.ok) {
                fetchData();
            }
        } catch (error) {
            console.error("Transcription failed", error);
        } finally {
            setTranscribing(false);
        }
    };

    const retryEpisode = async () => {
        setRetrying(true);
        try {
            const res = await fetch(apiUrl(`/api/v1/episodes/${episodeId}/retry`), {
                method: "POST",
            });
            if (res.ok) {
                fetchData();
            }
        } catch (error) {
            console.error("Retry failed", error);
        } finally {
            setRetrying(false);
        }
    };

    const startProcessing = async () => {
        setProcessing(true);
        try {
            await fetch(apiUrl(`/api/v1/episodes/${episodeId}/process`), {
                method: "POST",
            });
            fetchData();
        } catch {
            setProcessing(false);
        }
    };

    const approveSegment = async (segmentId: number) => {
        await fetch(apiUrl(`/api/v1/segments/${segmentId}/approve`), { method: "POST" });
        setSegments(segments.map(s => s.id === segmentId ? { ...s, status: "approved" } : s));
    };

    const rejectSegment = async (segmentId: number) => {
        await fetch(apiUrl(`/api/v1/segments/${segmentId}/reject`), { method: "POST" });
        setSegments(segments.map(s => s.id === segmentId ? { ...s, status: "rejected" } : s));
    };

    const rateSegment = async (segmentId: number, rating: number) => {
        await fetch(apiUrl(`/api/v1/segments/${segmentId}`), {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ user_rating: rating }),
        });
        setSegments(segments.map(s => s.id === segmentId ? { ...s, user_rating: rating } : s));
    };

    const bulkApprove = async () => {
        await fetch(apiUrl("/api/v1/segments/bulk-approve"), {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ segment_ids: Array.from(selectedSegments) }),
        });
        setSegments(segments.map(s => selectedSegments.has(s.id) ? { ...s, status: "approved" } : s));
        setSelectedSegments(new Set());
    };

    const approveTop = async (count: number) => {
        await fetch(apiUrl(`/api/v1/segments/approve-top/${episodeId}?count=${count}`), {
            method: "POST",
        });
        fetchData();
    };

    const generateClips = async () => {
        setGeneratingClips(true);
        await fetch(apiUrl(`/api/v1/clips/generate-from-episode/${episodeId}`), {
            method: "POST",
        });
        // Fetch immediately to show the generating status
        fetchData();
    };

    const toggleSelect = (id: number) => {
        const newSet = new Set(selectedSegments);
        if (newSet.has(id)) newSet.delete(id);
        else newSet.add(id);
        setSelectedSegments(newSet);
    };

    const selectAll = () => {
        if (selectedSegments.size === filteredSegments.length) {
            setSelectedSegments(new Set());
        } else {
            setSelectedSegments(new Set(filteredSegments.map(s => s.id)));
        }
    };

    const formatTime = (seconds: number) => {
        const m = Math.floor(seconds / 60);
        const s = Math.floor(seconds % 60);
        return `${m}:${s.toString().padStart(2, "0")}`;
    };

    const getViralScoreColor = (score: number) => {
        if (score >= 80) return "high";
        if (score >= 50) return "medium";
        return "low";
    };

    const getStatusBadgeClass = (status: string) => {
        switch (status) {
            case "ready": return "badge-success";
            case "error": return "badge-error";
            case "downloading":
            case "processing": return "badge-info";
            default: return "badge-warning";
        }
    };

    const filteredSegments = segments
        .filter(s => filter === "all" || s.status === filter)
        .sort((a, b) => {
            if (sortBy === "viral_score") return b.viral_score - a.viral_score;
            if (sortBy === "start_time") return a.start_time - b.start_time;
            return 0;
        });

    const stats = {
        total: segments.length,
        pending: segments.filter(s => s.status === "pending").length,
        approved: segments.filter(s => s.status === "approved").length,
        rejected: segments.filter(s => s.status === "rejected").length,
    };

    if (loading) {
        return (
            <div className="flex items-center justify-center h-64">
                <div className="w-10 h-10 border-4 border-emerald-500 border-t-transparent rounded-full animate-spin"></div>
            </div>
        );
    }

    if (!episode) {
        return <div className="text-center py-20">Episode not found</div>;
    }

    return (
        <div className="space-y-12 animate-fade-in">
            {/* Header */}
            <div className="flex items-start justify-between">
                <div>
                    <Link href="/episodes" className="text-[var(--text-secondary)] hover:text-white mb-2 inline-block">
                        ← Back to Episodes
                    </Link>
                    <h1 className="text-2xl font-bold">{episode.title}</h1>
                    <div className="flex items-center gap-4 mt-2">
                        <span className={`badge ${getStatusBadgeClass(episode.status)}`}>
                            {episode.status}
                        </span>
                        {(episode.status === "downloading" || episode.status === "processing") && (
                            <div className="flex items-center gap-2 text-[var(--text-muted)]">
                                <div className="w-4 h-4 border-2 border-emerald-500 border-t-transparent rounded-full animate-spin"></div>
                                <span className="text-sm">
                                    {episode.status === "downloading" ? "Downloading video..." : "AI analyzing..."}
                                </span>
                            </div>
                        )}
                        <span className="text-[var(--text-muted)]">
                            {episode.actual_reel_count} segments found
                        </span>
                    </div>
                </div>

                <div className="flex gap-2">
                    {episode.status === "error" && (
                        <button onClick={retryEpisode} className="btn btn-warning" disabled={retrying}>
                            {retrying ? "Retrying..." : "🔄 Retry"}
                        </button>
                    )}
                    {episode.status === "ready" && segments.length === 0 && (
                        <button onClick={startProcessing} className="btn btn-primary" disabled={processing}>
                            {processing ? "Processing..." : "🤖 Start AI Analysis"}
                        </button>
                    )}
                    {stats.approved > 0 && (
                        <button onClick={generateClips} className="btn btn-success">
                            🎬 Generate {stats.approved} Clips
                        </button>
                    )}
                </div>
            </div>

            {/* Error Message */}
            {episode.status === "error" && episode.error_message && (
                <div className="card !p-4 bg-red-500/10 border-red-500/50">
                    <div className="flex items-start gap-3">
                        <span className="text-2xl">⚠️</span>
                        <div className="flex-1">
                            <h3 className="font-semibold text-red-400 mb-1">Error</h3>
                            <p className="text-sm text-[var(--text-secondary)] whitespace-pre-wrap break-words max-h-40 overflow-auto">
                                {episode.error_message}
                            </p>
                        </div>
                        <button onClick={retryEpisode} className="btn btn-warning btn-sm" disabled={retrying}>
                            {retrying ? "..." : "Retry"}
                        </button>
                    </div>
                </div>
            )}

            {/* Status Info */}
            {(episode.status === "downloading" || episode.status === "processing" || episode.status === "transcribing") && (
                <div className="card !p-4 bg-blue-500/10 border-blue-500/30">
                    <div className="flex items-center gap-3">
                        <div className="w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
                        <div>
                            <h3 className="font-semibold text-blue-400">
                                {episode.status === "downloading" ? "Downloading Video" :
                                    episode.status === "transcribing" ? "Generating Subtitles with Whisper" : "AI Processing"}
                            </h3>
                            <p className="text-sm text-[var(--text-muted)]">
                                {episode.status === "downloading"
                                    ? "This may take a few minutes depending on video length..."
                                    : episode.status === "transcribing"
                                        ? "Transcribing audio with OpenAI Whisper... This may take a few minutes."
                                        : "Analyzing transcript for viral moments..."}
                            </p>
                        </div>
                    </div>
                </div>
            )}

            {/* No Subtitles - Offer Whisper Transcription */}
            {episode.status === "ready" && episode.video_file && !episode.subtitle_file && (
                <div className="card !p-4 bg-orange-500/10 border-orange-500/30">
                    <div className="flex items-start gap-3">
                        <span className="text-2xl">🎙️</span>
                        <div className="flex-1">
                            <h3 className="font-semibold text-orange-400 mb-1">No Subtitles Found</h3>
                            <p className="text-sm text-[var(--text-secondary)] mb-3">
                                Generate subtitles using OpenAI Whisper to enable AI clip selection.
                            </p>
                            <div className="flex items-center gap-3 flex-wrap">
                                <select
                                    value={selectedLanguage}
                                    onChange={(e) => setSelectedLanguage(e.target.value)}
                                    className="bg-[var(--card-bg)] border border-white/10 rounded-lg px-3 py-2 text-sm"
                                >
                                    {Object.entries(languages).map(([code, name]) => (
                                        <option key={code} value={code}>{name}</option>
                                    ))}
                                </select>
                                <button
                                    onClick={transcribeWithWhisper}
                                    className="btn btn-primary"
                                    disabled={transcribing}
                                >
                                    {transcribing ? "Starting..." : "🎙️ Generate Subtitles with Whisper"}
                                </button>
                            </div>
                        </div>
                    </div>
                </div>
            )}

            {/* Stats */}
            <div className="grid grid-cols-4 gap-8">
                <div className="card text-center">
                    <p className="text-2xl font-bold">{stats.total}</p>
                    <p className="text-sm text-[var(--text-muted)]">Total</p>
                </div>
                <div className="card text-center border-yellow-500/30">
                    <p className="text-2xl font-bold text-yellow-400">{stats.pending}</p>
                    <p className="text-sm text-[var(--text-muted)]">Pending</p>
                </div>
                <div className="card text-center border-green-500/30">
                    <p className="text-2xl font-bold text-green-400">{stats.approved}</p>
                    <p className="text-sm text-[var(--text-muted)]">Approved</p>
                </div>
                <div className="card text-center border-red-500/30">
                    <p className="text-2xl font-bold text-red-400">{stats.rejected}</p>
                    <p className="text-sm text-[var(--text-muted)]">Rejected</p>
                </div>
            </div>

            {/* Clips Status Section */}
            {clips.length > 0 && (
                <div className="card !p-4">
                    <div className="flex items-center justify-between mb-4">
                        <h3 className="text-lg font-semibold flex items-center gap-2">
                            🎬 Clips
                            {generatingClips && (
                                <div className="w-4 h-4 border-2 border-emerald-500 border-t-transparent rounded-full animate-spin"></div>
                            )}
                        </h3>
                        <Link href="/clips" className="text-sm text-teal-400 hover:text-teal-300">
                            View All Clips →
                        </Link>
                    </div>

                    <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                        <div className="bg-[var(--card-bg)] rounded-lg p-3 text-center border border-white/5">
                            <p className="text-xl font-bold text-cyan-400">{clips.filter(c => c.status === "ready").length}</p>
                            <p className="text-xs text-[var(--text-muted)]">Ready</p>
                        </div>
                        <div className="bg-[var(--card-bg)] rounded-lg p-3 text-center border border-yellow-500/30">
                            <p className="text-xl font-bold text-yellow-400">{clips.filter(c => c.status === "generating").length}</p>
                            <p className="text-xs text-[var(--text-muted)]">Generating</p>
                        </div>
                        <div className="bg-[var(--card-bg)] rounded-lg p-3 text-center border border-red-500/30">
                            <p className="text-xl font-bold text-red-400">{clips.filter(c => c.status === "error").length}</p>
                            <p className="text-xs text-[var(--text-muted)]">Failed</p>
                        </div>
                        <div className="bg-[var(--card-bg)] rounded-lg p-3 text-center border border-white/10">
                            <p className="text-xl font-bold">{clips.length}</p>
                            <p className="text-xs text-[var(--text-muted)]">Total</p>
                        </div>
                    </div>

                    {/* Generating Clips Progress */}
                    {generatingClips && (
                        <div className="mt-4 bg-emerald-500/10 rounded-lg p-4 border border-emerald-500/30">
                            <div className="flex items-center gap-3">
                                <div className="w-6 h-6 border-2 border-emerald-500 border-t-transparent rounded-full animate-spin"></div>
                                <div>
                                    <p className="font-medium text-emerald-300">Generating clips...</p>
                                    <p className="text-sm text-[var(--text-muted)]">
                                        {clips.filter(c => c.status === "ready").length} of {clips.length} complete
                                    </p>
                                </div>
                            </div>
                            <div className="mt-3 bg-emerald-900/30 rounded-full h-2 overflow-hidden">
                                <div
                                    className="bg-gradient-to-r from-emerald-500 to-teal-500 h-full transition-all duration-300"
                                    style={{ width: `${(clips.filter(c => c.status === "ready").length / clips.length) * 100}%` }}
                                ></div>
                            </div>
                        </div>
                    )}
                </div>
            )}

            {/* Quick Actions */}
            {stats.pending > 0 && (
                <div className="card bg-gradient-to-r from-emerald-500/10 to-teal-500/10">
                    <div className="flex items-center justify-between">
                        <span className="text-[var(--text-secondary)]">Quick Actions:</span>
                        <div className="flex gap-2">
                            <button onClick={() => approveTop(50)} className="btn btn-sm btn-secondary">
                                ✅ Approve Top 50
                            </button>
                            <button onClick={() => approveTop(100)} className="btn btn-sm btn-secondary">
                                ✅ Approve Top 100
                            </button>
                            <button onClick={() => approveTop(stats.total)} className="btn btn-sm btn-success">
                                ✅ Approve All
                            </button>
                        </div>
                    </div>
                </div>
            )}

            {/* Filters */}
            <div className="flex items-center justify-between">
                <div className="flex gap-3">
                    {["all", "pending", "approved", "rejected"].map((f) => (
                        <button
                            key={f}
                            onClick={() => setFilter(f)}
                            className={`btn btn-sm ${filter === f ? "btn-primary" : "btn-secondary"}`}
                        >
                            {f.charAt(0).toUpperCase() + f.slice(1)}
                        </button>
                    ))}
                </div>

                <div className="flex items-center gap-4">
                    <select
                        value={sortBy}
                        onChange={(e) => setSortBy(e.target.value)}
                        className="input !w-auto"
                    >
                        <option value="viral_score">Sort by Viral Score</option>
                        <option value="start_time">Sort by Time</option>
                    </select>

                    {selectedSegments.size > 0 && (
                        <button onClick={bulkApprove} className="btn btn-success btn-sm">
                            ✅ Approve {selectedSegments.size} Selected
                        </button>
                    )}
                </div>
            </div>

            {/* Segments List */}
            {filteredSegments.length === 0 ? (
                <div className="card text-center py-16">
                    <div className="text-6xl mb-4">🔍</div>
                    <h3 className="text-xl font-semibold mb-2">No Segments Yet</h3>
                    <p className="text-[var(--text-secondary)]">
                        {episode.status === "ready"
                            ? "Click 'Start AI Analysis' to find viral moments"
                            : "Upload subtitles and wait for processing"}
                    </p>
                </div>
            ) : (
                <div className="space-y-10">
                    {/* Select All */}
                    <div className="flex items-center gap-2">
                        <input
                            type="checkbox"
                            checked={selectedSegments.size === filteredSegments.length && filteredSegments.length > 0}
                            onChange={selectAll}
                            className="w-5 h-5 accent-emerald-500"
                        />
                        <span className="text-sm text-[var(--text-muted)]">
                            Select All ({filteredSegments.length})
                        </span>
                    </div>

                    {filteredSegments.map((segment) => (
                        <div
                            key={segment.id}
                            className={`card !p-8 ${segment.status === "approved" ? "border-green-500/30" : segment.status === "rejected" ? "border-red-500/30 opacity-60" : ""}`}
                        >
                            <div className="flex gap-8">
                                {/* Checkbox */}
                                <input
                                    type="checkbox"
                                    checked={selectedSegments.has(segment.id)}
                                    onChange={() => toggleSelect(segment.id)}
                                    className="w-5 h-5 accent-emerald-500 mt-1"
                                />

                                {/* Content */}
                                <div className="flex-1">
                                    <div className="flex items-center gap-4 mb-2">
                                        <span className="text-sm font-mono bg-[var(--bg-tertiary)] px-2 py-1 rounded">
                                            {formatTime(segment.start_time)} - {formatTime(segment.end_time)}
                                        </span>
                                        <span className="badge badge-primary">
                                            {segment.categories?.[0] || "general"}
                                        </span>
                                        <div className="viral-score flex-1 max-w-xs">
                                            <div className="viral-score-bar">
                                                <div
                                                    className={`viral-score-fill ${getViralScoreColor(segment.viral_score)}`}
                                                    style={{ width: `${segment.viral_score}%` }}
                                                ></div>
                                            </div>
                                            <span className="text-sm font-bold">{segment.viral_score}</span>
                                        </div>
                                    </div>

                                    {segment.suggested_hook && (
                                        <p className="text-[var(--primary-light)] font-medium mb-1">
                                            🪝 {segment.suggested_hook}
                                        </p>
                                    )}

                                    <p className="text-[var(--text-secondary)] text-sm mb-2 line-clamp-2">
                                        {segment.transcript}
                                    </p>

                                    {segment.ai_reasoning && (
                                        <p className="text-xs text-[var(--text-muted)] italic mb-2">
                                            💡 {segment.ai_reasoning}
                                        </p>
                                    )}

                                    {/* Rating Loop (Module 6) */}
                                    <div className="flex items-center gap-2 mt-2 pt-2 border-t border-white/5">
                                        <span className="text-[10px] text-[var(--text-muted)] uppercase tracking-wider">Rate Suggestion:</span>
                                        <div className="flex gap-1">
                                            {[1, 2, 3, 4, 5].map((star) => (
                                                <button
                                                    key={star}
                                                    onClick={(e) => {
                                                        e.stopPropagation();
                                                        rateSegment(segment.id, star);
                                                    }}
                                                    className={`text-sm transition-colors ${star <= (segment.user_rating || 0)
                                                        ? 'text-emerald-400'
                                                        : 'text-gray-600 hover:text-emerald-500/50'
                                                        }`}
                                                >
                                                    ★
                                                </button>
                                            ))}
                                        </div>
                                    </div>
                                </div>

                                {/* Actions */}
                                <div className="flex flex-col gap-2">
                                    {segment.status === "pending" && (
                                        <>
                                            <button
                                                onClick={() => approveSegment(segment.id)}
                                                className="btn btn-success btn-sm"
                                            >
                                                ✅
                                            </button>
                                            <button
                                                onClick={() => rejectSegment(segment.id)}
                                                className="btn btn-danger btn-sm"
                                            >
                                                ❌
                                            </button>
                                        </>
                                    )}
                                    {segment.status === "approved" && (
                                        <span className="text-green-400 text-sm">Approved</span>
                                    )}
                                    {segment.status === "rejected" && (
                                        <span className="text-red-400 text-sm">Rejected</span>
                                    )}
                                </div>
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}
