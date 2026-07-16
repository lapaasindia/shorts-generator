"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { apiUrl } from "@/lib/api";

interface Episode {
  id: number;
  title: string;
  status: string;
  target_reel_count: number;
  actual_reel_count: number;
  created_at: string;
}

interface Stats {
  total_episodes: number;
  total_segments: number;
  total_clips: number;
  pending_approval: number;
}

export default function Dashboard() {
  const [episodes, setEpisodes] = useState<Episode[]>([]);
  const [stats, setStats] = useState<Stats>({
    total_episodes: 0,
    total_segments: 0,
    total_clips: 0,
    pending_approval: 0,
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const res = await fetch(apiUrl("/api/v1/episodes/?limit=5"));
      if (res.ok) {
        const data = await res.json();
        setEpisodes(data);
        setStats(prev => ({ ...prev, total_episodes: data.length }));
      }
    } catch {
      console.log("Backend not running yet");
    } finally {
      setLoading(false);
    }
  };

  const getStatusBadge = (status: string) => {
    const statusMap: Record<string, string> = {
      pending: "badge-warning",
      downloading: "badge-info",
      processing: "badge-info",
      ready: "badge-success",
      error: "badge-error",
    };
    return statusMap[status] || "badge-primary";
  };

  return (
    <div className="space-y-10 animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold bg-gradient-to-r from-emerald-400 to-teal-400 bg-clip-text text-transparent">
            Dashboard
          </h1>
          <p className="text-[var(--text-secondary)] mt-1">
            AI-Powered Viral Reel Generator
          </p>
        </div>
        <Link href="/episodes/new" className="btn btn-primary">
          <span>+</span> New Episode
        </Link>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <StatCard
          title="Total Episodes"
          value={stats.total_episodes}
          icon="🎙️"
          color="emerald"
        />
        <StatCard
          title="Segments Found"
          value={stats.total_segments}
          icon="✂️"
          color="teal"
        />
        <StatCard
          title="Clips Generated"
          value={stats.total_clips}
          icon="🎬"
          color="lime"
        />
        <StatCard
          title="Pending Review"
          value={stats.pending_approval}
          icon="👀"
          color="amber"
        />
      </div>

      {/* Recent Episodes */}
      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Recent Episodes</h2>
          <Link href="/episodes" className="text-sm text-[var(--primary-light)] hover:underline">
            View All →
          </Link>
        </div>

        {loading ? (
          <div className="text-center py-12">
            <div className="inline-block w-8 h-8 border-4 border-purple-500 border-t-transparent rounded-full animate-spin"></div>
            <p className="mt-4 text-[var(--text-secondary)]">Loading...</p>
          </div>
        ) : episodes.length === 0 ? (
          <div className="text-center py-12">
            <div className="text-6xl mb-4">🎙️</div>
            <h3 className="text-xl font-semibold mb-2">No Episodes Yet</h3>
            <p className="text-[var(--text-secondary)] mb-6">
              Upload your first podcast to start generating viral reels
            </p>
            <Link href="/episodes/new" className="btn btn-primary">
              Create First Episode
            </Link>
          </div>
        ) : (
          <div className="space-y-3">
            {episodes.map((episode) => (
              <Link
                key={episode.id}
                href={`/episodes/${episode.id}`}
                className="block p-5 bg-[var(--bg-secondary)] rounded-xl hover:bg-[var(--bg-tertiary)] transition-all border border-transparent hover:border-[var(--primary)]/20"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-4">
                    <div className="w-12 h-12 rounded-lg bg-gradient-to-br from-emerald-500/20 to-teal-500/20 flex items-center justify-center text-2xl">
                      🎙️
                    </div>
                    <div>
                      <h3 className="font-semibold">{episode.title}</h3>
                      <p className="text-sm text-[var(--text-muted)]">
                        {episode.actual_reel_count} / {episode.target_reel_count} reels
                      </p>
                    </div>
                  </div>
                  <span className={`badge ${getStatusBadge(episode.status)}`}>
                    {episode.status}
                  </span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>

      {/* Quick Actions */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <QuickActionCard
          title="Upload Podcast"
          description="Add a new YouTube video or upload files"
          icon="📤"
          href="/episodes/new"
        />
        <QuickActionCard
          title="Review Segments"
          description="Approve or reject AI-detected moments"
          icon="✅"
          href="/episodes"
        />
        <QuickActionCard
          title="Configure AI"
          description="Set up Google CLI, Codex, or manual mode"
          icon="🤖"
          href="/settings"
        />
      </div>
    </div>
  );
}

function StatCard({ title, value, icon, color }: {
  title: string;
  value: number;
  icon: string;
  color: "emerald" | "teal" | "lime" | "amber";
}) {
  const colorMap = {
    emerald: "from-emerald-500/20 to-emerald-500/5 border-emerald-500/30 text-emerald-400",
    teal: "from-teal-500/20 to-teal-500/5 border-teal-500/30 text-teal-400",
    lime: "from-lime-500/20 to-lime-500/5 border-lime-500/30 text-lime-400",
    amber: "from-amber-500/20 to-amber-500/5 border-amber-500/30 text-amber-400",
  };

  return (
    <div className={`card bg-gradient-to-br ${colorMap[color]} border`}>
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm text-[var(--text-secondary)]">{title}</p>
          <p className="text-3xl font-bold mt-1">{value}</p>
        </div>
        <div className="text-4xl">{icon}</div>
      </div>
    </div>
  );
}

function QuickActionCard({ title, description, icon, href }: {
  title: string;
  description: string;
  icon: string;
  href: string;
}) {
  return (
    <Link href={href} className="card group hover:border-[var(--primary)] cursor-pointer">
      <div className="flex items-start gap-4">
        <div className="w-12 h-12 rounded-xl bg-[var(--bg-tertiary)] flex items-center justify-center text-2xl group-hover:scale-110 transition-transform">
          {icon}
        </div>
        <div>
          <h3 className="font-semibold group-hover:text-[var(--primary-light)] transition-colors">
            {title}
          </h3>
          <p className="text-sm text-[var(--text-muted)] mt-1">{description}</p>
        </div>
      </div>
    </Link>
  );
}
