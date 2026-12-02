"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { toast } from "sonner";

import { api } from "./api";
import { ACTIONS, STATUS_STYLE } from "./booking-status";
import type { BookingStatus } from "./types";

interface BookingEvent {
  type: "booking.updated";
  kind: "created" | "status_changed" | "cancelled";
  booking_id: number;
  reference: string;
  status: BookingStatus;
  service: string;
}

// Changes made in this tab already show their own toast; remember them briefly so the echo from
// the server doesn't toast twice.
const recentLocal = new Map<number, number>();
const ECHO_WINDOW_MS = 10_000;

export function markLocalChange(bookingId: number) {
  recentLocal.set(bookingId, Date.now());
}

function isEcho(bookingId: number): boolean {
  const at = recentLocal.get(bookingId);
  return at !== undefined && Date.now() - at < ECHO_WINDOW_MS;
}

function socketUrl(ticket: string): string {
  // Same origin by default (next.config.ts proxies /api, WebSockets included). A deployment
  // whose host can't proxy WebSockets sets NEXT_PUBLIC_WS_URL to the API's own origin.
  const base =
    process.env.NEXT_PUBLIC_WS_URL ||
    `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}`;
  return `${base.replace(/\/$/, "")}/api/v1/ws/bookings?ticket=${encodeURIComponent(ticket)}`;
}

/**
 * Keeps a WebSocket open while signed in and refetches whatever a booking change affects, so
 * tickets restamp and admin tables update without a refresh. Reconnects with backoff and refetches
 * after reconnecting, in case events were missed while offline.
 */
export function useLiveBookingUpdates(role: "CUSTOMER" | "ADMIN" | null) {
  const qc = useQueryClient();

  useEffect(() => {
    if (!role) return;
    let socket: WebSocket | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;
    let attempt = 0;
    let stopped = false;

    const refetchBookings = (bookingId?: number) => {
      if (bookingId) void qc.invalidateQueries({ queryKey: ["booking", bookingId] });
      for (const key of [
        "bookings",
        "booking-summary",
        "admin-bookings",
        "admin-status-counts",
        "slots",
        "admin-services",
      ]) {
        void qc.invalidateQueries({ queryKey: [key] });
      }
    };

    const notify = (event: BookingEvent) => {
      if (isEcho(event.booking_id)) return;
      if (role === "ADMIN") {
        if (event.kind === "created") toast(`New booking ${event.reference}: ${event.service}`);
        if (event.kind === "cancelled") toast(`${event.reference} was cancelled by the customer`);
        return;
      }
      if (event.kind === "status_changed" || event.kind === "cancelled") {
        const action = ACTIONS[event.status as keyof typeof ACTIONS];
        toast(`${event.reference}: ${action ? action.done : STATUS_STYLE[event.status].label}`);
      }
    };

    const scheduleReconnect = () => {
      if (stopped) return;
      const delay = Math.min(30_000, 1_000 * 2 ** attempt);
      attempt += 1;
      retryTimer = setTimeout(connect, delay);
    };

    async function connect() {
      if (stopped) return;
      let ticket: string;
      try {
        ({ ticket } = await api<{ ticket: string }>("/auth/ws-ticket", { method: "POST" }));
      } catch {
        // Signed out (handled elsewhere) or offline: try again later.
        scheduleReconnect();
        return;
      }
      if (stopped) return;

      socket = new WebSocket(socketUrl(ticket));
      socket.onopen = () => {
        if (attempt > 0) refetchBookings();
        attempt = 0;
      };
      socket.onmessage = (message) => {
        let event: BookingEvent | { type: "ping" };
        try {
          event = JSON.parse(message.data);
        } catch {
          return;
        }
        if (event.type !== "booking.updated") return;
        refetchBookings(event.booking_id);
        notify(event);
      };
      socket.onclose = () => {
        socket = null;
        scheduleReconnect();
      };
    }

    void connect();
    return () => {
      stopped = true;
      clearTimeout(retryTimer);
      socket?.close();
    };
  }, [role, qc]);
}

/** Mount point for the hook, usable from server-rendered layouts. */
export function LiveBookingUpdates({ role }: { role: "CUSTOMER" | "ADMIN" | null }) {
  useLiveBookingUpdates(role);
  return null;
}
