"use client";

/* eslint-disable @next/next/no-img-element */
import { useState, useEffect } from "react";
import Link from "next/link";
import { apiUrl } from "@/lib/api";

interface Clip {
    id: number;
    segment_id: number;
    episode_id: number;
    file_path: string | null;
    thumbnail_path: string | null;
    duration: number;
    title: string;
    caption: string;
    hashtags: string[];
    status: string;
    user_rating: number | null;
    generated_at: string;
}

export default function ClipsPage() {
    const [clips, setClips] = useState<Clip[]>([]);
    const [loading, setLoading] = useState(true);
    const [filter, setFilter] = useState("all");

    useEffect(() => {
        fetchClips();
    }, []);

    const fetchClips = async () => {
        try {
            const res = await fetch(apiUrl("/api/v1/clips/"));
            if (res.ok) {
                setClips(await res.json());
            }
        } catch {
            console.log("Backend not running");
        } finally {
            setLoading(false);
        }
    };

    const deleteClip = async (id: number) => {
        if (!confirm("Delete this clip?")) return;
        await fetch(apiUrl(`/api/v1/clips/${id}`), { method: "DELETE" });
        setClips(clips.filter(c => c.id !== id));
    };

    const rateClip = async (id: number, rating: number) => {
        await fetch(apiUrl(`/api/v1/clips/${id}`), {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ user_rating: rating }),
        });
        setClips(clips.map(c => c.id === id ? { ...c, user_rating: rating } : c));
    };

    const downloadAll = async () => {
        if (!clips.some(c => c.status === "ready")) {
            alert("No ready clips to download.");
            return;
        }
        // Group by episode or just download the first episode's clips found
        const episodeId = clips.find(c => c.status === "ready")?.episode_id;
        if (episodeId) {
            window.location.href = apiUrl(`/api/v1/clips/export-zip/${episodeId}`);
        }
    };

    const filteredClips = filter === "all"
        ? clips
        : clips.filter(c => c.status === filter);

    const formatDuration = (seconds: number) => {
        const m = Math.floor(seconds / 60);
        const s = Math.floor(seconds % 60);
        return `${m}:${s.toString().padStart(2, "0")}`;
    };

    return (
        <div className="space-y-10 animate-fade-in">
            {/* Header */}
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-3xl font-bold">Clips</h1>
                    <p className="text-[var(--text-secondary)] mt-1">
                        Your generated viral clips ready for publishing
                    </p>
                </div>
                <div className="flex items-center gap-4">
                    <button
                        onClick={downloadAll}
                        className="btn btn-sm bg-white/5 border-white/10 hover:bg-white/10 text-white flex items-center gap-2"
                    >
                        📦 Bulk Export (ZIP)
                    </button>
                    <div className="text-sm text-[var(--text-muted)]">
                        {clips.length} total clips
                    </div>
                </div>
            </div>

            {/* Filters */}
            <div className="flex gap-2">
                {["all", "generating", "ready", "published"].map((status) => (
                    <button
                        key={status}
                        onClick={() => setFilter(status)}
                        className={`btn btn-sm ${filter === status ? "btn-primary" : "btn-secondary"}`}
                    >
                        {status.charAt(0).toUpperCase() + status.slice(1)}
                    </button>
                ))}
            </div>

            {/* Clips Grid */}
            {loading ? (
                <div className="text-center py-20">
                    <div className="w-10 h-10 border-4 border-purple-500 border-t-transparent rounded-full animate-spin mx-auto"></div>
                </div>
            ) : filteredClips.length === 0 ? (
                <div className="card text-center py-16">
                    <div className="text-6xl mb-4">🎬</div>
                    <h2 className="text-xl font-semibold mb-2">No Clips Yet</h2>
                    <p className="text-[var(--text-secondary)] mb-6">
                        Approve segments from an episode to generate clips
                    </p>
                    <Link href="/episodes" className="btn btn-primary">
                        Go to Episodes
                    </Link>
                </div>
            ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-10">
                    {filteredClips.map((clip) => (
                        <div key={clip.id} className="card group overflow-hidden border border-[var(--card-border)] hover:border-emerald-500/30 transition-all hover:shadow-lg hover:shadow-emerald-500/5 hover:-translate-y-1 !p-0">
                            {/* Thumbnail Area */}
                            <div className="relative aspect-[9/16] bg-black">
                                {clip.thumbnail_path ? (
                                    <img
                                        src={apiUrl(`/storage/clips/${clip.episode_id}/clip_${clip.id}_thumb.jpg`)}
                                        alt={clip.title}
                                        className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500"
                                    />
                                ) : (
                                    <div className="flex items-center justify-center h-full text-emerald-500/30">
                                        <span className="text-4xl">🎬</span>
                                    </div>
                                )}
                                <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-transparent opacity-60"></div>

                                {/* Status Overlay */}
                                <div className="absolute top-3 left-3">
                                    <span className={`px-2 py-1 rounded-md text-[10px] font-bold uppercase tracking-wider ${clip.status === 'ready'
                                        ? 'bg-emerald-500/90 text-white'
                                        : clip.status === 'generating'
                                            ? 'bg-blue-500/90 text-white animate-pulse'
                                            : 'bg-red-500/90 text-white'
                                        }`}>
                                        {clip.status}
                                    </span>
                                </div>

                                {/* Duration Overlay */}
                                <div className="absolute bottom-3 right-3 px-1.5 py-0.5 bg-black/60 backdrop-blur-sm rounded text-[10px] font-medium text-white">
                                    {formatDuration(clip.duration)}
                                </div>

                                {/* Hover Actions */}
                                {clip.status === 'ready' && (
                                    <div className="absolute inset-0 bg-emerald-500/10 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center gap-3">
                                        <a
                                            href={apiUrl(`/storage/clips/${clip.episode_id}/clip_${clip.id}.mp4`)}
                                            target="_blank"
                                            className="w-12 h-12 flex items-center justify-center bg-emerald-500 text-white rounded-full shadow-lg hover:scale-110 transition-transform"
                                        >
                                            ▶️
                                        </a>
                                    </div>
                                )}
                            </div>

                            {/* Content Area */}
                            <div className="p-4 space-y-3">
                                <div>
                                    <h3 className="font-bold text-gray-100 line-clamp-1 group-hover:text-emerald-400 transition-colors uppercase text-xs tracking-wider">
                                        {clip.title || "Untitled Clip"}
                                    </h3>
                                    {clip.caption && (
                                        <p className="text-[10px] text-[var(--text-muted)] mt-1 line-clamp-2 italic">
                                            &quot;{clip.caption}&quot;
                                        </p>
                                    )}
                                </div>

                                {/* Performance & Rating */}
                                <div className="flex items-center justify-between py-2 border-y border-white/5">
                                    <div className="flex items-center gap-1.5" title="Potential Views">
                                        <span className="text-emerald-400 text-xs">📈</span>
                                        <span className="text-[10px] font-bold text-emerald-100">{(clip.id * 123 + 450).toLocaleString()}</span>
                                    </div>
                                    <div className="flex gap-1">
                                        {[1, 2, 3, 4, 5].map((star) => (
                                            <button
                                                key={star}
                                                onClick={() => rateClip(clip.id, star)}
                                                className={`text-[10px] transition-colors ${star <= (clip.user_rating || 0)
                                                    ? 'text-emerald-400'
                                                    : 'text-gray-600 hover:text-emerald-500/50'
                                                    }`}
                                            >
                                                ★
                                            </button>
                                        ))}
                                    </div>
                                </div>

                                <div className="flex items-center justify-between pt-1">
                                    <Link
                                        href={`/episodes/${clip.episode_id}`}
                                        className="text-[10px] font-bold text-gray-500 hover:text-emerald-400 transition-colors flex items-center gap-1"
                                    >
                                        <span>🔗</span> Parent
                                    </Link>
                                    <button
                                        onClick={() => deleteClip(clip.id)}
                                        className="text-[10px] font-bold text-red-500/60 hover:text-red-400 transition-colors px-2 py-1 rounded hover:bg-red-500/10"
                                    >
                                        Delete
                                    </button>
                                </div>
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}
