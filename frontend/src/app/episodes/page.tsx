"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { apiUrl } from "@/lib/api";

interface Episode {
    id: number;
    title: string;
    status: string;
    source_url: string | null;
    target_reel_count: number;
    actual_reel_count: number;
    duration: number | null;
    created_at: string;
}

export default function EpisodesPage() {
    const [episodes, setEpisodes] = useState<Episode[]>([]);
    const [loading, setLoading] = useState(true);
    const [filter, setFilter] = useState<string>("all");

    useEffect(() => {
        fetchEpisodes();
    }, []);

    const fetchEpisodes = async () => {
        try {
            const res = await fetch(apiUrl("/api/v1/episodes/"));
            if (res.ok) {
                const data = await res.json();
                setEpisodes(data);
            }
        } catch {
            console.log("Backend not running");
        } finally {
            setLoading(false);
        }
    };

    const deleteEpisode = async (id: number) => {
        if (!confirm("Delete this episode and all its clips?")) return;

        try {
            const res = await fetch(apiUrl(`/api/v1/episodes/${id}`), {
                method: "DELETE",
            });
            if (res.ok) {
                setEpisodes(episodes.filter((e) => e.id !== id));
            }
        } catch (error) {
            console.error("Delete failed", error);
        }
    };

    const filteredEpisodes = filter === "all"
        ? episodes
        : episodes.filter(e => e.status === filter);

    const getStatusBadge = (status: string) => {
        const map: Record<string, { class: string; label: string }> = {
            pending: { class: "badge-warning", label: "Pending" },
            downloading: { class: "badge-info", label: "Downloading" },
            processing: { class: "badge-info", label: "Processing" },
            ready: { class: "badge-success", label: "Ready" },
            error: { class: "badge-error", label: "Error" },
        };
        return map[status] || { class: "badge-primary", label: status };
    };

    const formatDuration = (seconds: number | null) => {
        if (!seconds) return "--:--";
        const h = Math.floor(seconds / 3600);
        const m = Math.floor((seconds % 3600) / 60);
        const s = seconds % 60;
        return h > 0 ? `${h}:${m.toString().padStart(2, "0")}:${s.toString().padStart(2, "0")}` : `${m}:${s.toString().padStart(2, "0")}`;
    };

    return (
        <div className="space-y-8 animate-fade-in">
            {/* Header */}
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-3xl font-bold">Episodes</h1>
                    <p className="text-[var(--text-secondary)] mt-1">
                        Manage your podcast episodes and generate viral clips
                    </p>
                </div>
                <Link href="/episodes/new" className="btn btn-primary">
                    <span>+</span> Add Episode
                </Link>
            </div>

            {/* Filters */}
            <div className="flex gap-3 flex-wrap">
                {["all", "pending", "processing", "ready", "error"].map((status) => (
                    <button
                        key={status}
                        onClick={() => setFilter(status)}
                        className={`btn btn-sm ${filter === status ? "btn-primary" : "btn-secondary"}`}
                    >
                        {status.charAt(0).toUpperCase() + status.slice(1)}
                    </button>
                ))}
            </div>

            {/* Episode List */}
            {loading ? (
                <div className="text-center py-20">
                    <div className="inline-block w-10 h-10 border-4 border-emerald-500 border-t-transparent rounded-full animate-spin"></div>
                </div>
            ) : filteredEpisodes.length === 0 ? (
                <div className="card text-center py-16">
                    <div className="text-6xl mb-4">🎙️</div>
                    <h2 className="text-xl font-semibold mb-2">No Episodes Found</h2>
                    <p className="text-[var(--text-secondary)] mb-6">
                        {filter === "all"
                            ? "Add your first podcast episode to get started"
                            : `No episodes with status "${filter}"`}
                    </p>
                    <Link href="/episodes/new" className="btn btn-primary">
                        Add Episode
                    </Link>
                </div>
            ) : (
                <div className="grid gap-5">
                    {filteredEpisodes.map((episode) => {
                        const status = getStatusBadge(episode.status);
                        const progress = episode.target_reel_count > 0
                            ? (episode.actual_reel_count / episode.target_reel_count) * 100
                            : 0;

                        return (
                            <div key={episode.id} className="card hover:border-[var(--primary)]/50">
                                <div className="flex items-center gap-6">
                                    {/* Thumbnail */}
                                    <div className="w-24 h-24 rounded-lg bg-gradient-to-br from-emerald-500/20 to-teal-500/20 flex items-center justify-center text-4xl flex-shrink-0">
                                        🎙️
                                    </div>

                                    {/* Info */}
                                    <div className="flex-1 min-w-0">
                                        <div className="flex items-center gap-3 mb-1">
                                            <Link
                                                href={`/episodes/${episode.id}`}
                                                className="text-lg font-semibold hover:text-[var(--primary-light)] truncate"
                                            >
                                                {episode.title}
                                            </Link>
                                            <span className={`badge ${status.class}`}>{status.label}</span>
                                        </div>

                                        <p className="text-sm text-[var(--text-muted)] mb-3">
                                            Duration: {formatDuration(episode.duration)} •
                                            Created: {new Date(episode.created_at).toLocaleDateString()}
                                        </p>

                                        {/* Progress */}
                                        <div className="flex items-center gap-4">
                                            <div className="flex-1">
                                                <div className="progress-bar">
                                                    <div
                                                        className="progress-fill"
                                                        style={{ width: `${Math.min(progress, 100)}%` }}
                                                    ></div>
                                                </div>
                                            </div>
                                            <span className="text-sm text-[var(--text-secondary)]">
                                                {episode.actual_reel_count} / {episode.target_reel_count} clips
                                            </span>
                                        </div>
                                    </div>

                                    {/* Actions */}
                                    <div className="flex gap-2">
                                        <Link
                                            href={`/episodes/${episode.id}`}
                                            className="btn btn-secondary btn-sm"
                                        >
                                            View
                                        </Link>
                                        <button
                                            onClick={() => deleteEpisode(episode.id)}
                                            className="btn btn-danger btn-sm"
                                        >
                                            Delete
                                        </button>
                                    </div>
                                </div>
                            </div>
                        );
                    })}
                </div>
            )}
        </div>
    );
}
