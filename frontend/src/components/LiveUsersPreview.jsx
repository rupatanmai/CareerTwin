import React, { useCallback, useEffect, useRef, useState } from "react";
import { io } from "socket.io-client";
import { apiClient } from "../api/client.js";
import ActivityIndicator from "./ActivityIndicator.jsx";

export default function LiveUsersPreview() {
  const [totalOnline, setTotalOnline] = useState(null);
  const inFlightRef = useRef(false);

  const fetchOnlineCount = useCallback(async () => {
    if (inFlightRef.current) return;
    inFlightRef.current = true;
    try {
      const res = await apiClient.getPublicLiveUsers(10000);
      const count = res?.total_online ?? res?.stats?.total_online ?? 0;
      setTotalOnline(count);
    } catch {
      // Keep last known value or show fallback dash if unreachable
    } finally {
      inFlightRef.current = false;
    }
  }, []);

  useEffect(() => {
    fetchOnlineCount();

    const socket = io(apiClient.socketOrigin, {
      auth: { public: true },
      transports: ["websocket", "polling"],
      reconnection: true,
      reconnectionDelay: 3000,
      reconnectionDelayMax: 15000,
      reconnectionAttempts: 5,
      timeout: 10000,
    });

    socket.on("presence:update", () => {
      fetchOnlineCount();
    });

    const pollTimer = setInterval(fetchOnlineCount, 20000);

    return () => {
      clearInterval(pollTimer);
      socket.disconnect();
    };
  }, [fetchOnlineCount]);

  return (
    <div className="flex justify-center">
      <div
        aria-label="Live Users Count"
        className="inline-flex items-center gap-2.5 rounded-full border border-indigo-500/30 bg-slate-900/90 px-4 py-1.5 shadow-md"
      >
        <ActivityIndicator status="online" />
        <span className="text-xs font-semibold tracking-wider text-slate-200">
          LIVE USERS:{" "}
          <span className="text-emerald-400">
            {totalOnline === null ? "—" : totalOnline}
          </span>{" "}
          ONLINE
        </span>
      </div>
    </div>
  );
}
