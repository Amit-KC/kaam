"use client";

import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from "@tanstack/react-query";

import { api } from "./api";
import { markLocalChange } from "./live-updates";
import type {
  AdminBooking,
  AdminUser,
  Area,
  Booking,
  BookingDetail,
  BookingStatus,
  BookingSummary,
  Category,
  DaySlots,
  Page,
  ServiceAdmin,
  ServiceDetail,
  ServiceListItem,
  StatusCounts,
  User,
} from "./types";

// ---- auth -------------------------------------------------------------------------------------

export function useMe(enabled = true) {
  return useQuery({
    queryKey: ["me"],
    queryFn: () => api<User>("/auth/me"),
    enabled,
    staleTime: 5 * 60_000,
    retry: false,
  });
}

// ---- catalogue --------------------------------------------------------------------------------

export function useCategories() {
  return useQuery({
    queryKey: ["categories"],
    queryFn: () => api<Category[]>("/categories"),
    staleTime: 5 * 60_000,
  });
}

export function useAreas() {
  return useQuery({
    queryKey: ["areas"],
    queryFn: () => api<Area[]>("/areas"),
    staleTime: 60 * 60_000,
  });
}

export interface ServiceQuery {
  q?: string;
  category?: string[];
  min_price?: string;
  max_price?: string;
  available_today?: boolean;
  sort?: string;
  page?: number;
  page_size?: number;
}

export function useServices(params: ServiceQuery) {
  return useQuery({
    queryKey: ["services", params],
    queryFn: ({ signal }) =>
      api<Page<ServiceListItem>>("/services", { query: { ...params }, signal }),
    placeholderData: keepPreviousData,
  });
}

export function useService(ref: string) {
  return useQuery({
    queryKey: ["service", ref],
    queryFn: () => api<ServiceDetail>(`/services/${encodeURIComponent(ref)}`),
  });
}

export function useSlots(ref: string, date: string | null) {
  return useQuery({
    queryKey: ["slots", ref, date],
    queryFn: () => api<DaySlots>(`/services/${encodeURIComponent(ref)}/slots`, { query: { date } }),
    enabled: !!date,
    placeholderData: keepPreviousData,
  });
}

// ---- customer bookings ------------------------------------------------------------------------

export type BookingScope = "upcoming" | "past" | "cancelled";

export function useMyBookings(scope: BookingScope, page: number, pageSize = 10) {
  return useQuery({
    queryKey: ["bookings", scope, page, pageSize],
    queryFn: () => api<Page<Booking>>("/bookings", { query: { scope, page, page_size: pageSize } }),
    placeholderData: keepPreviousData,
  });
}

export function useBookingSummary() {
  return useQuery({
    queryKey: ["booking-summary"],
    queryFn: () => api<BookingSummary>("/bookings/summary"),
  });
}

export function useBooking(id: number, admin = false) {
  return useQuery({
    queryKey: ["booking", id],
    queryFn: () => api<BookingDetail>(admin ? `/admin/bookings/${id}` : `/bookings/${id}`),
    enabled: Number.isFinite(id) && id > 0,
  });
}

export interface BookingCreateInput {
  service_id: number;
  scheduled_start: string;
  area_id: number;
  address_line: string;
  notes?: string;
}

export function invalidateBookings(qc: QueryClient) {
  return Promise.all([
    qc.invalidateQueries({ queryKey: ["bookings"] }),
    qc.invalidateQueries({ queryKey: ["booking-summary"] }),
    qc.invalidateQueries({ queryKey: ["admin-bookings"] }),
    qc.invalidateQueries({ queryKey: ["admin-status-counts"] }),
    qc.invalidateQueries({ queryKey: ["slots"] }),
    qc.invalidateQueries({ queryKey: ["admin-services"] }),
  ]);
}

export function useCreateBooking() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: BookingCreateInput) =>
      api<BookingDetail>("/bookings", { method: "POST", body: input }),
    onSuccess: (booking) => {
      markLocalChange(booking.id);
      qc.setQueryData(["booking", booking.id], booking);
      void invalidateBookings(qc);
    },
  });
}

export function useCancelBooking() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, reason }: { id: number; reason?: string }) =>
      api<BookingDetail>(`/bookings/${id}/cancel`, {
        method: "POST",
        body: reason ? { reason } : {},
      }),
    onSuccess: (booking) => {
      markLocalChange(booking.id);
      qc.setQueryData(["booking", booking.id], booking);
      // Update the ticket in place so its stamp lands where the customer is looking; the lists
      // are marked stale and refetch on the next visit instead of yanking the ticket away now.
      qc.setQueriesData<Page<Booking>>({ queryKey: ["bookings"] }, (page) =>
        page
          ? { ...page, items: page.items.map((b) => (b.id === booking.id ? booking : b)) }
          : page,
      );
      void qc.invalidateQueries({ queryKey: ["bookings"], refetchType: "none" });
      void qc.invalidateQueries({ queryKey: ["booking-summary"] });
      void qc.invalidateQueries({ queryKey: ["slots"] });
    },
  });
}

// ---- admin ------------------------------------------------------------------------------------

export interface AdminBookingQuery {
  status?: string[];
  date_from?: string;
  date_to?: string;
  q?: string;
  sort?: string;
  page?: number;
  page_size?: number;
}

export function useAdminBookings(params: AdminBookingQuery) {
  return useQuery({
    queryKey: ["admin-bookings", params],
    queryFn: ({ signal }) =>
      api<Page<AdminBooking>>("/admin/bookings", { query: { ...params }, signal }),
    placeholderData: keepPreviousData,
  });
}

export function useStatusCounts(params: Omit<AdminBookingQuery, "status" | "sort" | "page">) {
  return useQuery({
    queryKey: ["admin-status-counts", params],
    queryFn: () => api<StatusCounts>("/admin/bookings/status-counts", { query: { ...params } }),
    placeholderData: keepPreviousData,
  });
}

export function useUpdateBookingStatus() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (vars: {
      id: number;
      status: BookingStatus;
      expected_status: BookingStatus;
      note?: string;
    }) =>
      api<BookingDetail>(`/admin/bookings/${vars.id}/status`, {
        method: "PATCH",
        body: { status: vars.status, expected_status: vars.expected_status, note: vars.note },
      }),
    onSuccess: (booking) => {
      markLocalChange(booking.id);
      qc.setQueryData(["booking", booking.id], booking);
      // Update the row in any cached admin list in place, then refetch in the background.
      qc.setQueriesData<Page<AdminBooking>>({ queryKey: ["admin-bookings"] }, (page) =>
        page
          ? { ...page, items: page.items.map((b) => (b.id === booking.id ? booking : b)) }
          : page,
      );
      void invalidateBookings(qc);
    },
  });
}

export interface AdminServiceQuery {
  q?: string;
  category?: string[];
  is_active?: boolean;
  sort?: string;
  page?: number;
  page_size?: number;
}

export function useAdminServices(params: AdminServiceQuery) {
  return useQuery({
    queryKey: ["admin-services", params],
    queryFn: () => api<Page<ServiceAdmin>>("/admin/services", { query: { ...params } }),
    placeholderData: keepPreviousData,
  });
}

export interface ServiceInput {
  name: string;
  category_id: number;
  description: string;
  included: string[];
  price: number;
  duration_minutes: number;
  is_active: boolean;
}

function invalidateCatalogue(qc: QueryClient) {
  return Promise.all([
    qc.invalidateQueries({ queryKey: ["admin-services"] }),
    qc.invalidateQueries({ queryKey: ["services"] }),
    qc.invalidateQueries({ queryKey: ["service"] }),
    qc.invalidateQueries({ queryKey: ["categories"] }),
  ]);
}

export function useSaveService() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id?: number; data: Partial<ServiceInput> }) =>
      id
        ? api<ServiceAdmin>(`/admin/services/${id}`, { method: "PATCH", body: data })
        : api<ServiceAdmin>("/admin/services", { method: "POST", body: data }),
    onSuccess: () => void invalidateCatalogue(qc),
  });
}

export function useToggleService() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, is_active }: { id: number; is_active: boolean }) =>
      api<ServiceAdmin>(`/admin/services/${id}`, { method: "PATCH", body: { is_active } }),
    onMutate: async ({ id, is_active }) => {
      await qc.cancelQueries({ queryKey: ["admin-services"] });
      const snapshot = qc.getQueriesData<Page<ServiceAdmin>>({ queryKey: ["admin-services"] });
      qc.setQueriesData<Page<ServiceAdmin>>({ queryKey: ["admin-services"] }, (page) =>
        page
          ? { ...page, items: page.items.map((s) => (s.id === id ? { ...s, is_active } : s)) }
          : page,
      );
      return { snapshot };
    },
    onError: (_err, _vars, context) => {
      context?.snapshot.forEach(([key, data]) => qc.setQueryData(key, data));
    },
    onSettled: () => void invalidateCatalogue(qc),
  });
}

export function useDeleteService() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api<void>(`/admin/services/${id}`, { method: "DELETE" }),
    onSuccess: () => void invalidateCatalogue(qc),
  });
}

export interface UserQuery {
  q?: string;
  role?: string;
  sort?: string;
  page?: number;
  page_size?: number;
}

export function useUsers(params: UserQuery) {
  return useQuery({
    queryKey: ["users", params],
    queryFn: () => api<Page<AdminUser>>("/users", { query: { ...params } }),
    placeholderData: keepPreviousData,
  });
}
